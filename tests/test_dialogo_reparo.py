"""Regressão do painel real: pergunta aberta, custo zero e botão Confirmar."""
import unittest
from pathlib import Path
from unittest.mock import patch
import cv2
from huntingaitan.rotas.interface_npc import InterfaceNPC

class DialogoReparoTeste(unittest.TestCase):
    def setUp(self):
        # Estes testes descrevem o cliente no Windows; no Wine a leitura por OCR
        # tem alternativas proprias para a fonte diferente.
        wine=patch('huntingaitan.plataforma.rodando_no_wine',return_value=False);wine.start();self.addCleanup(wine.stop)
        super().setUp()

    def test_reconhece_painel_real_sem_modelo_do_botao(self):
        im=cv2.imread(str(Path(__file__).parent/'fixtures/npc/reparo_custo_zero.png'))
        ui=InterfaceNPC()
        with patch.object(ui,'achar',return_value=None):
            resultado=ui.dialogo_reparo_texto(im)
        self.assertIsNotNone(resultado)
        self.assertEqual(resultado['custo'],0)
        self.assertLess(abs(resultado['confirmar'][0]-601),5)
        self.assertLess(abs(resultado['cancelar'][0]-705),5)

    def test_nao_inventa_custo_ausente(self):
        im=cv2.imread(str(Path(__file__).parent/'fixtures/npc/reparo_custo_zero.png'))
        im[288:315,600:715]=0
        ui=InterfaceNPC()
        with patch.object(ui,'achar',return_value=None):
            self.assertIsNone(ui.dialogo_reparo_texto(im))

    def test_sem_titulo_nao_executa_ocr(self):
        import numpy as np
        ui=InterfaceNPC()
        with patch.object(ui,'achar_npc',return_value=None),patch.object(ui,'ler',side_effect=AssertionError('OCR desnecessário')):
            self.assertIsNone(ui.dialogo(np.zeros((960,1280,3),dtype=np.uint8),'reparo'))

if __name__=='__main__':unittest.main()
