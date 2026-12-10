import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from huntingaitan.rotas.operacoes_npc import captura_servico

class CapturaServicoTeste(unittest.TestCase):
    def test_segundo_plano_usa_mesmo_worker_isolado_da_liola(self):
        cap=MagicMock()
        with patch('huntingaitan.visao.captura_isolada.CapturaIsolada',return_value=cap) as fabrica:
            with self.assertRaisesRegex(RuntimeError,'interromper'):
                with captura_servico(SimpleNamespace(hwnd=10,pid=20),True,None,None) as imagem:
                    self.assertIs(imagem,cap.__enter__.return_value)
                    raise RuntimeError('interromper')
        fabrica.assert_called_once_with(10,20)
        cap.__exit__.assert_called_once()

if __name__=='__main__':unittest.main()
