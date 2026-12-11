import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from huntingaitan.entrada.prontidao_janela import janela_responde


class ProntidaoTeste(unittest.TestCase):
    def preparar(self,pid=7,retorno=1):
        def conferir(hwnd,ptr):ptr._obj.value=pid;return 8
        return SimpleNamespace(GetWindowThreadProcessId=Mock(side_effect=conferir),SendMessageTimeoutW=Mock(return_value=retorno))
    def test_sonda_somente_wm_null_com_prazo_curto(self):
        u=self.preparar();d=SimpleNamespace(hwnd=9,pid=7)
        self.assertTrue(janela_responde(d,u))
        self.assertEqual(u.SendMessageTimeoutW.call_args.args[:6],(9,0,0,0,0x23,250))
        self.assertEqual(u.GetWindowThreadProcessId.call_count,2)
    def test_timeout_e_recuperavel_sem_comando(self):
        self.assertFalse(janela_responde(SimpleNamespace(hwnd=9,pid=7),self.preparar(retorno=0)))
    def test_janela_de_outro_cliente_nunca_recebe_sonda(self):
        u=self.preparar(pid=99)
        with self.assertRaisesRegex(RuntimeError,'substituída'):janela_responde(SimpleNamespace(hwnd=9,pid=7),u)
        u.SendMessageTimeoutW.assert_not_called()

if __name__=='__main__':unittest.main()
