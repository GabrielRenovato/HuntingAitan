"""Capturas reais: leitura direta das linhas sem busca de texto na tela toda."""
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import cv2
import numpy as np
from huntingaitan.rotas.interface_npc import InterfaceNPC
from huntingaitan.rotas.texto_npc_rapido import dialogo, reconhecer


class TextoNPCrapidoTeste(unittest.TestCase):
    def setUp(self):
        # Estes testes descrevem o cliente no Windows; no Wine a leitura por OCR
        # tem alternativas proprias para a fonte diferente.
        wine=patch('huntingaitan.plataforma.rodando_no_wine',return_value=False);wine.start();self.addCleanup(wine.stop)
        super().setUp()

    def imagem(self,nome):
        return cv2.imread(str(Path(__file__).parent/'fixtures'/nome))

    def test_nome_preco_e_custo_reais_sem_detector_ocr(self):
        ui=InterfaceNPC()
        with patch.object(ui,'ler',side_effect=AssertionError('Detector de texto desnecessário')):
            venda=ui.dialogo(self.imagem('npc_venda.png'),'venda')
            reparo=ui.dialogo(self.imagem('npc_reparo.png'),'reparo')
        self.assertEqual((venda['nome'],venda['preco']),('Espada de Termes',59597))
        self.assertEqual(reparo['custo'],102220)

    def test_doze_vendas_seguidas_releem_o_preco_e_recusam_campo_coberto(self):
        ui=InterfaceNPC();im=self.imagem('npc_venda.png')
        for _ in range(12):
            with patch.object(ui,'ler',side_effect=AssertionError('Detector repetido')):
                self.assertEqual(ui.dialogo(im.copy(),'venda')['preco'],59597)
        q=ui.achar_npc(im,'npc_pergunta_venda');x,y=q['ponto'];im[y+32:y+65]=0
        self.assertIsNone(dialogo(im,x,y,q['escala'],'venda'))

    def test_botoes_errados_ou_score_baixo_exigem_alternativa(self):
        ocr=Mock(return_value=([['Confirmar',.5]],None))
        self.assertIsNone(reconhecer(np.ones((20,50,3),np.uint8),ocr))
        ocr=Mock(return_value=([['Confirmar',.999],['Cancelar',.999]],None))
        self.assertIsNone(reconhecer(np.ones((20,50,3),np.uint8),ocr))
        ui=InterfaceNPC();im=self.imagem('npc_venda.png');q=ui.achar_npc(im,'npc_pergunta_venda')
        with patch('huntingaitan.rotas.texto_npc_rapido.reconhecer',return_value='Sim'):
            self.assertIsNone(dialogo(im,*q['ponto'],q['escala'],'venda'))

    def test_menus_atuais_da_mina_sem_ocr_e_sem_aceitar_opcao_isolada(self):
        ui=InterfaceNPC();ui.nome_npc='Annalynne Klein'
        for nome,opcao in [('npc/mina_compra.png','loja'),('npc/mina_reparo.png','reparar')]:
            im=self.imagem(nome);h,w=im.shape[:2];tela=np.zeros((1080,1920,3),np.uint8)
            tela[1080-h:,(1920-w)//2:(1920+w)//2]=im
            with patch.object(ui,'ler',side_effect=AssertionError('OCR de menu conhecido')):
                self.assertIsNotNone(ui.menu(tela,opcao))
        tela=np.zeros((1080,1920,3),np.uint8);tpl=ui.tpl['npc_menu_compra'];h,w=tpl.shape
        tela[800:800+h,800:800+w]=cv2.cvtColor(tpl,cv2.COLOR_GRAY2BGR)
        self.assertIsNone(ui.menu(tela,'loja',False))

    def test_espera_e_fechamento_sem_painel_nao_leem_a_paisagem(self):
        ui=InterfaceNPC();ui.nome_npc='Annalynne Klein';tela=np.zeros((960,1280,3),np.uint8)
        with patch.object(ui,'ler',side_effect=AssertionError('OCR da paisagem durante abertura')):
            self.assertIsNone(ui.menu(tela,'loja',True))
            self.assertIsNone(ui.fechamento_menu(tela))


if __name__=='__main__':unittest.main()
