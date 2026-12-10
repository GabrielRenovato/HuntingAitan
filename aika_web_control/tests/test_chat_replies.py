import queue
import sys
import tempfile
import unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chat_monitor import ChatStore
from chat_replies import ReplyService
from native_chat_send import packet,assemble


class ReplyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.folder=Path(self.temp.name)
        self.chat=SimpleNamespace(store=ChatStore(self.folder/'chat.sqlite3'))
        with self.chat.store.db() as db:db.execute("INSERT INTO chat_events(account,at,channel,sender,text) VALUES('domination',?,'whisper','alfeim','opa')",(datetime.now(timezone.utc).isoformat(),))
        self.devices=[dict(uid='meu_celular',chat_since_id=0,prefs={})]
        self.service=ReplyService(self.chat,self.folder,{},lambda:self.devices,factory=Mock())
    def tearDown(self):self.temp.cleanup()
    def request(self,**kwargs):
        at=datetime.now(timezone.utc)
        return dict(dict(reply_to=1,text='oi!',status='pending',created_at=at,expires_at=at+timedelta(seconds=120)),**kwargs)
    def claim(self,id_='a',**kwargs):return self.service.claim('meu_celular',id_,self.request(**kwargs))
    def test_destinatario_e_conta_vem_do_evento_real(self):
        job=self.claim();self.assertEqual(('domination','whisper','alfeim'),(job['account'],job['channel'],job['recipient']))
        with self.assertRaises(ValueError):self.claim('b',recipient='alguem')
    def test_mesmo_id_nao_reenvia_inclusive_apos_reinicio(self):
        self.assertIsNotNone(self.claim());self.assertIsNone(self.claim())
        again=ReplyService(self.chat,self.folder,{},lambda:self.devices)
        self.assertIsNone(again.claim('meu_celular','a',self.request()))
        with again.db() as db:self.assertEqual('uncertain',db.execute('SELECT status FROM replies').fetchone()[0])
    def test_recusa_outro_celular_e_historico_anterior_ao_pareamento(self):
        with self.assertRaises(ValueError):self.service.claim('estranho','a',self.request())
        self.devices[0]['chat_since_id']=2
        with self.assertRaises(ValueError):self.claim()
    def test_expiracao_e_relogio(self):
        with self.assertRaises(ValueError):self.claim(created_at=datetime.now(timezone.utc)-timedelta(minutes=4))
        with self.assertRaises(ValueError):self.claim(expires_at=datetime.now(timezone.utc)-timedelta(seconds=1))
    def test_bloqueia_multilinha_emoji_e_payload_arbitrario(self):
        for value in ['oi\nF12','oi\x00','😀','x'*121,'']:
            with self.assertRaises((ValueError,UnicodeEncodeError)):self.claim(text=value)
        for recipient in ['abc def','/outro','a'*17,'[W]']:
            with self.assertRaises(ValueError):packet('erza','whisper',recipient,'oi')
    def test_pacote_de_chat_normal_usa_tamanho_canal_e_texto_limitado(self):
        raw=packet('domination','whisper','alfeim','olá')
        self.assertEqual(len(raw),168);self.assertEqual(raw[:8],bytes.fromhex('a80000000000860f'))
        self.assertEqual(raw[12],1);self.assertEqual(raw[20:24],bytes.fromhex('ff99ffff'))
        self.assertEqual(raw[24:40].rstrip(b'\0'),b'alfeim');self.assertEqual(raw[40:].rstrip(b'\0'),'olá'.encode('cp1252'))
        local=packet('erza','local','qualquer','/texto literal')
        self.assertEqual(local[12],0);self.assertEqual(local[24:40].rstrip(b'\0'),b'ErzaSama')
    def test_hook_compila_sem_substituir_wndproc(self):
        code=assemble(0x10000000,0x10001000,0x2d0000)
        self.assertGreater(len(code),0x500);self.assertLess(len(code),4096)
    def test_callback_duplicado_nao_enfileira_duas_vezes(self):
        ref=Mock();doc=SimpleNamespace(id='abc',to_dict=self.request,reference=ref)
        self.service.receive('meu_celular',[doc]);self.service.receive('meu_celular',[doc])
        self.assertEqual(self.service.queues['domination'].qsize(),1)

if __name__=='__main__':unittest.main()
