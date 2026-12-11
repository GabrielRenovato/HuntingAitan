import struct,threading,unittest
from types import SimpleNamespace
from unittest.mock import Mock
from huntingaitan.visao.controle_avisos import ObservadorAvisos
from huntingaitan.entrada.ponte_camera import PonteCamera,OperacaoPonteRecusada
from tests import test_entrada_motor as entrada_testes

class ProtecaoCapturaTeste(unittest.TestCase):
    def monitor(self,nativo=True):
        detector=Mock();detector.localizar.side_effect=lambda tela,**kw:tela
        return ObservadorAvisos(threading.Event(),lambda:True,Mock(),detector=detector,falha_bloqueia=not nativo)

    def test_captura_falhando_repetidamente_nao_bloqueia_motor_binario(self):
        m=self.monitor();m.bloqueio.set()
        entrada,_,_=entrada_testes.EntradaTeste().criar()
        entrada.permitido=lambda:not m.bloqueio.is_set()
        for _ in range(20):
            m.falhou(RuntimeError('Imagem do Aika parou de atualizar'))
            self.assertFalse(m.bloqueio.is_set())
            self.assertTrue(entrada.keyDown('f4'))
            entrada.keyUp('f4')
        self.assertIsNotNone(m.erro)

    def test_aviso_real_exige_duas_leituras_mesmo_com_falha_entre_elas(self):
        m=self.monitor();m.observar(dict(tipo='cte_elter',ponto=(10,10)))
        m.falhou(RuntimeError('captura'));self.assertTrue(m.bloqueio.is_set())
        m.observar(None);m.falhou(RuntimeError('captura'))
        self.assertTrue(m.bloqueio.is_set())
        m.observar(None);self.assertTrue(m.bloqueio.is_set())
        m.observar(None);self.assertFalse(m.bloqueio.is_set())

    def test_modo_visual_continua_bloqueado_sem_imagem(self):
        m=self.monitor(nativo=False);m.falhou(RuntimeError('captura'))
        self.assertTrue(m.bloqueio.is_set())

class RejeicaoAlvoTeste(unittest.TestCase):
    def test_alvo_recusado_nao_derruba_motor_nem_impede_cura(self):
        entrada,_,_=entrada_testes.EntradaTeste().criar()
        entrada.ponte.focar=Mock(side_effect=OperacaoPonteRecusada('rejeitada'))
        self.assertFalse(entrada.recuperar_alvo(dict(id=7829)))
        self.assertEqual(entrada.ultima_resposta['motivo'],'alvo_recusado_pela_ponte')
        self.assertTrue(entrada.keyDown('f4'))

    def test_timeout_real_nao_e_disfarcado_de_recusa(self):
        entrada,_,_=entrada_testes.EntradaTeste().criar()
        entrada.ponte.focar=Mock(side_effect=RuntimeError('Thread do jogo nao confirmou; ponte suspensa'))
        with self.assertRaisesRegex(RuntimeError,'ponte suspensa'):
            entrada.recuperar_alvo(dict(id=7829))

    def test_excecao_tipificada_somente_com_sequencia_e_operacao_confirmadas(self):
        for concluido,op,status,tipificada in [(1,1,0xffffffff,True),(0,1,0xffffffff,False),(1,7,0xffffffff,False)]:
            p=PonteCamera.__new__(PonteCamera)
            p.seq=0;p.lock=threading.Lock();p.instalada=True;p.incerta=False;p.pid=7;p.thread=8;p.hwnd=9;p.msg=10;p.token=11;p.d=1000
            def thread(hwnd,pid):pid._obj.value=7;return 8
            p.dados=SimpleNamespace(read=lambda a,n:struct.pack('<4I',1,concluido,op,status),u32=lambda a:0)
            p.u=SimpleNamespace(GetWindowThreadProcessId=thread,SendMessageTimeoutW=lambda *args:1)
            p.escrever=Mock()
            with self.assertRaises(RuntimeError) as erro:p.pedir(1)
            self.assertEqual(isinstance(erro.exception,OperacaoPonteRecusada),tipificada)

if __name__=='__main__':unittest.main()
