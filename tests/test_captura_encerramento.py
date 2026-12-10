import unittest
from unittest.mock import Mock
from huntingaitan.visao.captura_janela import CapturaJanela

class EncerramentoTeste(unittest.TestCase):
    def test_para_e_aguarda_thread_antes_de_liberar(self):
        cap=object.__new__(CapturaJanela)
        cap.fechada=False
        cap.controle=Mock()
        history=[]
        cap.controle.stop.side_effect=lambda:history.append(('stop',cap.fechada))
        cap.controle.wait.side_effect=lambda:history.append(('wait',cap.fechada))
        cap.__exit__()
        self.assertEqual(history,[('stop',True),('wait',True)])
        self.assertIsNone(cap.controle)
