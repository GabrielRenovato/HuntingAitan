"""Ativação assíncrona: confirma foco sem comandar os jogos reais."""
import sys,queue,threading,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from window_activation import activate_game
from aika_multiview import Viewer


class ActivationTests(unittest.TestCase):
    def setUp(self):
        self.api=Mock();self.api.IsIconic.return_value=False
        self.api.GetForegroundWindow.return_value=10;self.now=0.
    def wait(self,t):self.now+=t
    def run_activation(self,pid_for=lambda hwnd:20):
        return activate_game(30,20,api=self.api,pid_for=pid_for,clock=lambda:self.now,wait=self.wait)
    def test_aguarda_confirmacao_atrasada_sem_juntar_filas(self):
        self.api.GetForegroundWindow.side_effect=lambda:30 if self.now>=.15 else 10
        self.assertEqual(self.run_activation(),30)
        self.api.AttachThreadInput.assert_not_called()
        self.api.ShowWindowAsync.assert_not_called()
        args=self.api.SetWindowPos.call_args.args
        self.assertEqual(args[:6],(30,0,0,0,0,0));self.assertEqual(args[6]&3,3)
    def test_janela_minimizada_restaura_de_forma_assincrona(self):
        self.api.IsIconic.return_value=True;self.api.GetForegroundWindow.return_value=30
        self.assertEqual(self.run_activation(),30)
        self.api.ShowWindowAsync.assert_called_once_with(30,9)
    def test_recusa_tem_prazo_e_nao_envia_teclas_ou_cliques(self):
        with self.assertRaises(OSError):self.run_activation()
        self.assertGreaterEqual(self.now,.8);self.assertLess(self.now,1.)
        self.assertEqual(self.api.SetForegroundWindow.call_count,3)
        self.api.PostMessageW.assert_not_called();self.api.AttachThreadInput.assert_not_called()
    def test_hwnd_reciclado_nao_ativa_outro_cliente(self):
        validar=Mock(side_effect=[20,99])
        with self.assertRaises(ValueError):self.run_activation(validar)
        self.api.SetForegroundWindow.assert_not_called()
    def viewer(self):
        v=Viewer.__new__(Viewer);v.sources={'erza':dict(hwnd=30,pid=20)}
        v.activation_busy=False;v.activation_results=queue.Queue(maxsize=1)
        v.topmost=Mock();v.topmost.get.return_value=True;v.root=Mock()
        v.notify=Mock();v.refresh_requested=threading.Event();return v
    def test_abrir_desliga_sobreposicao_e_entrega_falha_na_fila(self):
        v=self.viewer()
        class Thread:
            def __init__(self,*,target,**kwargs):self.target=target
            def start(self):self.target()
        with patch('aika_multiview.window_pid',return_value=20),patch('aika_multiview.activate_game',side_effect=OSError('recusado')),patch('aika_multiview.threading.Thread',Thread):
            v.activate('erza')
        v.root.attributes.assert_called_once_with('-topmost',False)
        key,source,error=v.activation_results.get_nowait()
        self.assertEqual((key,error),('erza','recusado'));self.assertEqual(source['pid'],20)
    def test_vinculo_vencido_da_feedback_e_pede_atualizacao(self):
        v=self.viewer()
        with patch('aika_multiview.window_pid',return_value=99),patch('aika_multiview.activate_game') as ativar:
            v.activate('erza')
        self.assertTrue(v.refresh_requested.is_set());v.notify.assert_called_once();ativar.assert_not_called()


if __name__=='__main__':unittest.main()
