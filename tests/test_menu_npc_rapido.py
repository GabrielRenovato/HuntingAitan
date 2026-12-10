"""O menu conhecido dispensa OCR; a alternativa lê só a região do vendedor."""
import unittest
from unittest.mock import patch
import cv2
import numpy as np
from huntingaitan.rotas.interface_npc import InterfaceNPC


class MenuRapidoTeste(unittest.TestCase):
    def test_duas_opcoes_atuais_sao_reconhecidas_sem_ocr(self):
        ui=InterfaceNPC();im=np.zeros((960,1280,3),np.uint8)
        for nome,y in [('reparar',800),('tienda',850)]:
            t=ui.menu_atual[nome];h,w=t.shape
            im[y:y+h,600:600+w]=cv2.cvtColor(t,cv2.COLOR_GRAY2BGR)
        with patch.object(ui,'ler',side_effect=AssertionError('OCR desnecessário')):
            self.assertIsNotNone(ui.menu(im,'reparar'))
            self.assertIsNotNone(ui.menu(im,'loja'))

    def test_sem_modelo_ocr_fica_na_regiao_inferior(self):
        ui=InterfaceNPC();im=np.zeros((960,1280,3),np.uint8)
        def achar(tela,nome,**kw):
            return dict(ponto=(640,60)) if nome=='npc_dialogo_atual' else None
        with patch.object(ui,'achar_npc',side_effect=achar),patch.object(ui,'ler',return_value=[dict(nome='tienda',ponto=(640,850))]) as ler:
            self.assertEqual(ui.menu(im,'loja'),(640,850))
        roi=ler.call_args.args[1]
        self.assertEqual(roi,(192,576,1088,960))

    def test_espera_passiva_nao_dispara_ocr_sem_menu(self):
        ui=InterfaceNPC();im=np.zeros((960,1280,3),np.uint8)
        with patch.object(ui,'ler',side_effect=AssertionError('OCR na espera')):
            self.assertIsNone(ui.menu(im,'loja',False))

    def test_paisagem_sem_menu_nao_inicializa_ocr(self):
        ui=InterfaceNPC();im=np.zeros((960,1280,3),np.uint8)
        with patch.object(ui,'ler',side_effect=AssertionError('OCR sem conversa')):
            self.assertIsNone(ui.menu(im,'loja'))

    def test_moldura_da_conversa_libera_alternativa_de_texto(self):
        ui=InterfaceNPC();im=np.zeros((960,1280,3),np.uint8)
        t=ui.tpl['npc_dialogo_atual'];h,w=t.shape
        im[60:60+h,590:590+w]=cv2.cvtColor(t,cv2.COLOR_GRAY2BGR)
        with patch.object(ui,'ler',return_value=[dict(nome='reparartodo',ponto=(640,850))]):
            self.assertEqual(ui.menu(im,'reparar'),(640,850))


if __name__=='__main__':unittest.main()
