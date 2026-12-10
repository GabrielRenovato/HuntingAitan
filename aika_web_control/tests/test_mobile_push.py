import asyncio
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import httpx
from drop_monitor import DropStore
from mobile_push import MobileStore,MobileRelay,FirebaseHTTP,preferences,matches,message,decode_value,write_firebase_config
from drops_server import create_app


class MobileTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.store=DropStore(self.folder/'drops.sqlite3')
        self.monitor=SimpleNamespace(store=self.store,start=Mock(),close=Mock(),snapshot=lambda:dict(self.store.snapshot(),accounts={},server_time='2026-12-05T18:00:00+00:00'))
        self.cloud=SimpleNamespace(verify=Mock(return_value='uid1'),send=Mock(),mirror=Mock(),settings=Mock(return_value=None))
        self.relay=MobileRelay(self.monitor,self.folder/'private',factory=lambda config:self.cloud)

    def tearDown(self):self.temp.cleanup()

    def configure(self):
        self.relay.folder.joinpath('firebase.json').write_text(json.dumps(dict(project_id='teste',app_id='app',api_key='key',sender_id='sender',credentials='never-read')),encoding='utf-8')
        self.relay.reload()

    def event(self,name='Arma Enterrada',account='erza',id_=100):
        return dict(id=1,account=account,at='2026-12-05T18:00:00+00:00',item_id=id_,name=name,quantity=1)

    def new_drop(self):
        self.store.observe('erza','client',[])
        self.store.observe('erza','client',[dict(id=100,name='Arma Enterrada',quantity=1)])

    def test_regras_por_nome_id_acento_conta_e_habilitacao(self):
        p=preferences(dict(keywords=['ENTERRÁDA'],item_ids=[55],accounts=['erza']))
        self.assertTrue(matches(self.event(),p))
        self.assertTrue(matches(self.event(name='Outra arma',id_=55),p))
        self.assertFalse(matches(self.event(name='Comum'),p))
        self.assertFalse(matches(self.event(account='swethc'),p))
        self.assertFalse(matches(self.event(),dict(p,enabled=False)))

    def test_regras_invalidas_sao_recusadas(self):
        for value in (dict(item_ids=[True]),dict(keywords=['']),dict(accounts=['outra']),dict(enabled='sim'),dict(keywords=['x']*51)):
            with self.assertRaises(ValueError):preferences(value)

    def test_fila_persistente_nao_duplica_envios_ja_confirmados(self):
        self.configure();self.relay.store.register('uid1','token-valid-123',{},0);self.new_drop()
        self.relay.step();self.relay.step()
        self.cloud.send.assert_called_once()
        self.assertEqual(self.cloud.send.call_args.args[0]['id'],1)
        other=MobileRelay(self.monitor,self.relay.folder,factory=lambda config:self.cloud)
        other.step();self.cloud.send.assert_called_once()
        self.assertFalse(other.store.pending())

    def test_falha_de_rede_mantem_aviso_pendente_com_backoff(self):
        self.configure();self.relay.store.register('uid1','token-valid-123',{},0);self.new_drop()
        self.cloud.send.side_effect=TimeoutError('Sem internet');self.relay.step()
        self.assertEqual(self.relay.last_error,'Sem internet')
        with self.relay.store.db() as db:
            row=db.execute('SELECT * FROM deliveries').fetchone()
            self.assertEqual(row['status'],'pending');self.assertEqual(row['attempts'],1)
            self.assertGreater(row['next_at'],time.time())
            db.execute('UPDATE deliveries SET next_at=0')
        self.cloud.send.side_effect=None;self.relay.step()
        self.assertEqual(self.cloud.send.call_count,2)
        self.assertFalse(self.relay.store.pending())

    def test_novo_celular_nao_recebe_historico_antigo(self):
        self.configure();self.new_drop()
        self.relay.store.register('uid1','token-valid-123',{},self.relay.latest())
        self.relay.step();self.cloud.send.assert_not_called()

    def test_desequipar_nao_envia_push_mas_outro_colar_igual_envia(self):
        self.configure();self.relay.store.register('uid1','token-valid-123',{},0)
        necklace=dict(id=100,name='Colar Enterrada',quantity=1)
        self.store.observe('erza','client',[],equipped=[necklace])
        self.store.observe('erza','client',[necklace],equipped=[])
        self.relay.step();self.cloud.send.assert_not_called()
        self.store.observe('erza','client',[],equipped=[necklace])
        self.store.observe('erza','client',[necklace],equipped=[necklace])
        self.relay.step();self.cloud.send.assert_called_once()
        self.assertEqual(self.cloud.send.call_args.args[0]['quantity'],1)

    def test_mudanca_somente_do_token_preserva_filtros(self):
        self.configure();self.relay.store.register('uid1','token-valid-123',dict(keywords=['outra']),0)
        self.cloud.settings.return_value=dict(fcm_token='token-refresh-456')
        self.relay.step()
        device=self.relay.store.devices()[0]
        self.assertEqual(device['prefs']['keywords'],['outra']);self.assertEqual(device['token'],'token-refresh-456')

    def test_tag_estavel_e_payload_sem_credenciais_privadas(self):
        value=message(self.event(),'token-valid-123')['message']
        self.assertEqual(value['android']['notification']['tag'],'drop_1')
        self.assertEqual(value['data']['quantity'],'1')
        self.assertIn('ErzaSama',value['notification']['title'])
        self.assertNotIn('private_key',json.dumps(value))

    def test_pareamento_exige_codigo_valido_e_firebase_configurado(self):
        p=self.relay.pairing()
        self.assertEqual(len(p['code']),8)
        with self.assertRaises(ValueError):self.relay.register(dict(code=p['code'],id_token='a'*20,fcm_token='token-valid-123'), 'local')
        self.configure();response=self.relay.register(dict(code=p['code'],id_token='a'*20,fcm_token='token-valid-123'), 'local')
        self.assertTrue(response['paired'])
        self.assertNotIn('credentials',self.relay.public_config())
        with self.assertRaises(ValueError):self.relay.check_code('bad','another')

    def test_codigo_expirado_e_limite_de_tentativas(self):
        self.relay.pairing()
        for i in range(5):
            with self.assertRaises(ValueError):self.relay.check_code('bad','peer')
        with self.assertRaisesRegex(ValueError,'Muitas tentativas'):self.relay.check_code('bad','peer')
        path=self.relay.folder/'pairing.json';path.write_text(json.dumps(dict(code='12345678',expires_at=0)))
        with self.assertRaisesRegex(ValueError,'expirado'):self.relay.check_code('12345678','other')

    def test_dispositivo_invalido_nao_e_cadastrado(self):
        with self.assertRaises(ValueError):self.relay.store.register('../../outra','token-valid-123',{},0)
        with self.assertRaises(ValueError):self.relay.store.register('uid','token com espaco',{},0)

    def test_valores_do_firestore(self):
        self.assertEqual(decode_value({'arrayValue':{'values':[{'integerValue':'55'},{'stringValue':'enterrada'}]}}),[55,'enterrada'])
        self.assertIs(decode_value({'booleanValue':False}),False)

    def test_config_invalida_nao_grava_chave(self):
        with self.assertRaises(ValueError):write_firebase_config({},dict(type='service_account',project_id='other'),self.folder/'secret')
        self.assertFalse(self.folder.joinpath('secret').exists())

    def test_token_assinado_tolera_relogio_pequeno_mas_recusa_futuro_expiracao_e_outro_projeto(self):
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
        from google.auth import crypt,jwt
        key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        pem=key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption())
        public=key.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
        signer=crypt.RSASigner.from_string(pem,key_id='test')
        now=int(time.time())
        claims=dict(sub='uid1',aud='teste',iss='https://securetoken.google.com/teste',iat=now+30,exp=now+3600)
        http=FirebaseHTTP.__new__(FirebaseHTTP);http.project='teste'
        with patch('google.oauth2.id_token._fetch_certs',return_value={'test':public}):
            self.assertEqual(http.verify(jwt.encode(signer,claims)), 'uid1')
            for change in (dict(iat=now+180),dict(iat=now-3600,exp=now-180),dict(aud='outro'),dict(iss='https://outro.example')):
                with self.assertRaises(ValueError):http.verify(jwt.encode(signer,dict(claims,**change)))

    def test_api_bloqueia_codigo_e_configuracao_fora_do_pc(self):
        app=create_app(self.monitor,self.relay)
        async def run():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app,client=('100.100.100.100',1234)),base_url='http://localhost') as client:
                for route in ('/mobile','/api/mobile/setup'):
                    self.assertEqual((await client.get(route)).status_code,403)
                self.assertEqual((await client.post('/api/mobile/configure',json={})).status_code,403)
                self.assertNotIn('pairing',(await client.get('/api/mobile/status')).json())
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app,client=('127.0.0.1',1234)),base_url='http://localhost') as client:
                self.assertIn('pairing',(await client.get('/api/mobile/setup')).json())
                self.assertEqual((await client.get('/api/mobile/setup',headers={'Origin':'https://outro.example'})).status_code,403)
                self.assertEqual((await client.post('/api/mobile/bootstrap',json={'code':'invalid'})).status_code,400)
                self.assertEqual((await client.post('/api/mobile/configure',content=b'x'*64001)).status_code,413)
        asyncio.run(run())


if __name__=='__main__':unittest.main()
