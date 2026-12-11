import copy
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from huntingaitan.leitura.modal_morte import localizar_morte
from huntingaitan.leitura.paineis_nativos import HASH_MULTI
from huntingaitan.rotas.recuperacao_morte import recuperar,executar_recuperavel,destino_retomada,observar_contexto
from tests.test_paineis_nativos import Dados


class MorteTeste(unittest.TestCase):
    def test_modal_exige_morte_tipo_certo_e_modo_normal(self):
        d=Dados();d.pid=20;d.hwnd=30;d.base=0x400000
        d.put(d.cena+0x104,0x500000);d.put(0x500000+0x498,0)
        d.painel(0x69c,1,0x600000);d.put(0x600000+0x1c0,5)
        self.assertIsNotNone(localizar_morte(d))
        d.put(0x500000+0x498,1);self.assertIsNone(localizar_morte(d))
        d.put(0x500000+0x498,0);d.put(0x600000+0x1c0,6);self.assertIsNone(localizar_morte(d))
        d.put(0x600000+0x1c0,5);d.put(0x32267c4,1)
        with self.assertRaises(RuntimeError):localizar_morte(d)

    def preparar(self):
        self.p=dict(auto_revive=True,background_keys=True,patrol_mode='base',auto_base=False,base=[2715,1287],radius=20,client_pid=20,client_hwnd=30)
        self.c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='personagem_sem_vida')
        self.c.stop.set();self.em=0.;self.vivo=False;self.pos=(2700,1287);self.envios=0;self.eventos=[]
        self.d=SimpleNamespace(pid=20,hwnd=30,caminho=Path('C:/GoLevel/AikaOnline/AIKACL.exe'),close=Mock(),
            snapshot=lambda:dict(player=dict(hp=100 if self.vivo else 0,position=self.pos)))
        self.ponte=Mock();self.ponte.reviver_local_salvo.side_effect=self.revive
    def revive(self):self.envios+=1;self.vivo=True;return True
    def esperar(self,t):self.em+=t
    def recuperar(self,motor,janela_pronta=None,retomar_vivo=False,renovar=None):
        with patch('huntingaitan.rotas.recuperacao_morte.interrompido',return_value=False),patch('huntingaitan.leitura.modal_morte.localizar_morte',return_value=dict(painel=4)),patch('huntingaitan.rotas.retomada_morte.RotaRetomada',return_value=object()) as rota:
            self.rota_mock=rota
            return recuperar(self.p,self.c,self.eventos.append,criar_leitor=lambda:self.d,criar_ponte=lambda d:self.ponte,
                executar_motor=motor,executar_renovacao=renovar,relogio=lambda:self.em,esperar=self.esperar,janela_pronta=janela_pronta or (lambda d:True),retomar_vivo=retomar_vivo)

    def preparar_verit(self):
        self.preparar();self.p.update(renew_giovanni=True,patrol_mode='termes_verit_leste')
        self.c.revive_context=dict(pid=20,hwnd=30,modo='termes_verit_leste',pos=[2912,897])
        self.pos=(2681,683);self.bencao=False
        self.d.estados_controle=lambda:dict(active_skill_ids=[4960] if self.bencao else [])

    def test_sem_bencao_renova_na_base_antes_de_retornar_e_preserva_setor(self):
        self.preparar_verit();m=Mock()
        def renovar(p,c,e,base_saida):
            self.assertEqual(base_saida,(2682,676));self.assertEqual(c.giovanni_resume_context['position'],[2912,897])
            self.bencao=True;self.pos=(2908,897);return True
        with tempfile.TemporaryDirectory() as folder,patch.dict('os.environ',AIKA_DATA_DIR=folder):
            self.assertTrue(self.recuperar(m,renovar=renovar))
        m.assert_not_called();self.rota_mock.assert_not_called()
        self.assertEqual(self.eventos[-1]['state'],'reviver_concluido')

    def test_com_bencao_presente_nao_compra_e_retorna_pela_passagem_dos_verits(self):
        self.preparar_verit();self.bencao=True;renew=Mock()
        def motor(*a,**kw):self.c.reason='entrada_alcancada'
        self.assertTrue(self.recuperar(motor,renovar=renew));renew.assert_not_called()
        self.assertEqual(self.rota_mock.call_args.kwargs['via'],((2821,854),))

    def test_bencao_indisponivel_nao_e_tratada_como_ausente_nem_libera_retorno(self):
        self.preparar_verit();self.d.estados_controle=Mock(side_effect=RuntimeError('Cena carregando'));renew=Mock();motor=Mock()
        with self.assertRaisesRegex(RuntimeError,'confirmar a bênção'):self.recuperar(motor,renovar=renew)
        renew.assert_not_called();motor.assert_not_called()

    def test_renovacao_sem_confirmar_bencao_nao_libera_caca(self):
        self.preparar_verit();motor=Mock()
        with tempfile.TemporaryDirectory() as folder,patch.dict('os.environ',AIKA_DATA_DIR=folder):
            with self.assertRaisesRegex(RuntimeError,'não confirmou vida e bênção'):self.recuperar(motor,renovar=Mock(return_value=True))
        motor.assert_not_called()

    def test_parada_durante_renovacao_nao_e_limpada_pela_retomada(self):
        self.preparar_verit();motor=Mock()
        def renovar(*a,**kw):self.c.stop.set();return True
        with tempfile.TemporaryDirectory() as folder,patch.dict('os.environ',AIKA_DATA_DIR=folder):
            self.assertFalse(self.recuperar(motor,renovar=renovar))
        self.assertTrue(self.c.stop.is_set());motor.assert_not_called()

    def test_sem_bencao_fora_de_base_conhecida_nao_arrisca_pergaminho_nem_caminhada(self):
        self.preparar_verit();self.pos=(2785,779);motor=Mock();renew=Mock()
        with self.assertRaisesRegex(RuntimeError,'fora da base segura'):self.recuperar(motor,renovar=renew)
        motor.assert_not_called();renew.assert_not_called()
    def test_retomada_explicita_vivo_usa_contexto_e_nao_envia_ressurreicao(self):
        self.preparar();self.vivo=True
        self.c.revive_context=dict(pid=20,hwnd=30,modo='base',pos=[2715,1287])
        def motor(*a,**kw):self.c.reason='entrada_alcancada'
        self.assertTrue(self.recuperar(motor,retomar_vivo=True));self.assertEqual(self.envios,0)
        self.ponte.reviver_local_salvo.assert_not_called()
    def test_retomada_explicita_recusa_contexto_de_outro_cliente(self):
        self.preparar();self.vivo=True;self.c.revive_context=dict(pid=99,hwnd=30,modo='base',pos=[2715,1287])
        with self.assertRaisesRegex(RuntimeError,'Sem contexto'):self.recuperar(Mock(),retomar_vivo=True)
    def test_envia_reviver_uma_vez_e_retoma_apos_janela_estavel(self):
        self.preparar()
        def motor(p,e,c,percurso):self.pos=(2715,1287);c.reason='entrada_alcancada'
        m=Mock(side_effect=motor)
        self.assertTrue(self.recuperar(m));self.assertEqual(self.envios,1);m.assert_called_once()
        self.ponte.close.assert_called_once();self.assertFalse(self.c.stop.is_set())
        self.assertEqual(self.eventos[-1]['state'],'reviver_concluido')
        self.assertGreaterEqual(self.em,1.0)
    def test_vida_e_posicao_estaveis_nao_bastam_sem_resposta_da_janela(self):
        self.preparar();m=Mock()
        def motor(*a,**kw):
            self.assertGreaterEqual(self.em,3.0);self.c.reason='entrada_alcancada'
        m.side_effect=motor
        self.assertTrue(self.recuperar(m,lambda d:self.em>=2.0));m.assert_called_once()
        self.assertEqual(self.envios,1)
    def test_timeout_persistente_nao_instala_ponte_nem_inicia_motor_de_retorno(self):
        self.preparar();m=Mock()
        with self.assertRaisesRegex(RuntimeError,'45 segundos'):self.recuperar(m,lambda d:False)
        m.assert_not_called();self.ponte.reviver_local_salvo.assert_called_once()
    def test_perda_de_resposta_reinicia_confirmacao_sem_repetir_reviver(self):
        self.preparar();m=Mock()
        def motor(*a,**kw):
            self.assertGreaterEqual(self.em,1.9);self.c.reason='entrada_alcancada'
        m.side_effect=motor
        self.assertTrue(self.recuperar(m,lambda d:not .7<=self.em<.9));self.assertEqual(self.envios,1)
    def test_leitura_transitoria_apos_reviver_aguarda_sem_reinstalar_ponte(self):
        self.preparar();m=Mock()
        def snapshot():
            if self.vivo and self.em<.8:raise RuntimeError('Cena indisponivel para leitura')
            return dict(player=dict(hp=100 if self.vivo else 0,position=self.pos))
        self.d.snapshot=snapshot
        def motor(*a,**kw):
            self.assertGreaterEqual(self.em,1.8);self.c.reason='entrada_alcancada'
        m.side_effect=motor
        self.assertTrue(self.recuperar(m));self.assertEqual(self.envios,1)
    def test_parada_durante_carregamento_impede_reconexao(self):
        self.preparar();m=Mock()
        def sonda(d):self.c.stop.set();return False
        self.assertFalse(self.recuperar(m,sonda));m.assert_not_called()
    def test_nao_retoma_quando_navegacao_nao_confirma_chegada(self):
        self.preparar();self.assertFalse(self.recuperar(Mock()))
        self.assertNotIn('reviver_concluido',[e.get('state') for e in self.eventos])
    def test_modal_sem_resposta_nao_repete_reviver(self):
        self.preparar();self.ponte.reviver_local_salvo.side_effect=lambda:True
        with self.assertRaisesRegex(RuntimeError,'45 segundos'):self.recuperar(Mock())
        self.ponte.reviver_local_salvo.assert_called_once()
    def test_cada_circuito_retorna_ao_proprio_ponto(self):
        self.assertEqual(destino_retomada(dict(patrol_mode='jardim_aereo'),(3500,3200)),(1837,1092))
        for modo in ('termes_penza','termes_verit','termes_verit_leste','cinzenta_croshu_trio','cinzenta_croshu_sul','cinzenta_buto_todos','ungor_plantas','ungor_croshu'):
            p=destino_retomada(dict(patrol_mode=modo),(2715,1287))
            self.assertEqual(len(p),2)
    def test_supervisor_preserva_parada_manual_e_reexecuta_apos_morte(self):
        self.preparar();self.c.stop.clear();self.c.reason=None;n=[0]
        def rodada():
            n[0]+=1
            self.c.reason='personagem_sem_vida' if n[0]==1 else 'botao_parar';self.c.stop.set()
        def recovery(*a):self.c.stop.clear();return True
        with patch('huntingaitan.rotas.recuperacao_morte.interrompido',return_value=False):
            executar_recuperavel(self.p,self.c,self.eventos.append,rodada,recuperador=recovery)
        self.assertEqual(n[0],2);self.assertTrue(self.c.stop.is_set())
    def test_parar_do_usuario_nunca_e_limpado(self):
        self.preparar();self.c.stop.clear();r=Mock()
        def rodada():self.c.reason='personagem_sem_vida';self.c.stop.set();self.c.user_stop_requested=True
        with patch('huntingaitan.rotas.recuperacao_morte.interrompido',side_effect=lambda c:getattr(c,'user_stop_requested',False)):
            executar_recuperavel(self.p,self.c,self.eventos.append,rodada,recuperador=r)
        r.assert_not_called();self.assertTrue(self.c.stop.is_set())

    def test_ponto_salvo_isolado_por_cliente_e_modo(self):
        self.preparar();self.p['patrol_mode']='termes_verit_leste'
        with tempfile.TemporaryDirectory() as pasta,patch.dict('os.environ',AIKA_DATA_DIR=pasta):
            observar_contexto(self.p,self.c,dict(event='telemetry',position=[2864,821],hp=1,base=[2864,821]))
            contexto=self.c.revive_context.copy()
            self.assertEqual(contexto['pid'],20);self.assertEqual(contexto['modo'],'termes_verit_leste')
            observar_contexto(self.p,self.c,dict(event='telemetry',position=[3442,688],hp=1))
            self.assertEqual(self.c.revive_context,contexto)
            self.assertTrue((Path(pasta)/'app_sessions/retomada_morte_20.json').exists())

    def test_supervisor_nao_esconde_erro_quando_personagem_esta_vivo(self):
        self.preparar();self.c.stop.clear();self.vivo=True
        with patch('huntingaitan.rotas.recuperacao_morte.interrompido',return_value=False):
            with self.assertRaisesRegex(RuntimeError,'erro real'):
                executar_recuperavel(self.p,self.c,self.eventos.append,Mock(side_effect=RuntimeError('erro real')),
                                     criar_leitor=lambda:self.d)
