import threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
import cv2
from huntingaitan.rotas.ciclo_jardim import renovar_apos_carregamento
from huntingaitan.rotas.interface_jardim import InterfaceJardim,estado_selecao_aba

class TransicoesJardimTeste(unittest.TestCase):
    def test_painel_real_atual_reconhece_selecao_e_entrada_sem_ocr(self):
        import numpy as np
        painel=cv2.imread(str(Path(__file__).parent/'fixtures/jardim_painel_atual.png'))
        tela=np.zeros((960,1280,3),dtype=np.uint8)
        h,w=painel.shape[:2];tela[296:296+h,391:391+w]=painel
        ui=InterfaceJardim(ocr=Mock(side_effect=AssertionError('OCR desnecessário')))
        acao=ui.entrada(tela,False)
        self.assertEqual(acao['acao'],'selecionar_dificil')
        self.assertTrue(ui.selecao_confirmada(tela,acao))
        self.assertEqual(ui.entrada(tela,True)['acao'],'confirmar_calabouco')

    def test_ocr_lento_nao_descarta_primeira_confirmacao_positiva(self):
        estado,frames=estado_selecao_aba(True,0,6.,4.)
        self.assertEqual(estado,'aguardar')
        self.assertEqual(estado_selecao_aba(True,frames,8.,4.)[0],'confirmada')

    def test_selecao_ausente_expira_sem_avancar(self):
        self.assertEqual(estado_selecao_aba(False,1,6.,4.),('repetir',0))
    def test_renovacao_aguarda_carregamento_e_fecha_leitor_antes_da_ponte(self):
        controle=SimpleNamespace(stop=threading.Event());leitor=Mock();ordem=[]
        leitor.close.side_effect=lambda:ordem.append('fechar')
        executar=Mock(side_effect=lambda *a:ordem.append('renovar') or True)
        with patch('huntingaitan.rotas.ciclo_jardim.aguardar_cliente_jardim',side_effect=lambda *a:ordem.append('aguardar') or True):
            self.assertTrue(renovar_apos_carregamento({},controle,Mock(),lambda:leitor,executar))
        self.assertEqual(ordem,['aguardar','fechar','renovar'])

    def test_carregamento_nao_confirmado_nao_instala_ponte(self):
        controle=SimpleNamespace(stop=threading.Event());leitor=Mock();executar=Mock()
        with patch('huntingaitan.rotas.ciclo_jardim.aguardar_cliente_jardim',return_value=False):
            self.assertFalse(renovar_apos_carregamento({},controle,Mock(),lambda:leitor,executar))
        executar.assert_not_called();leitor.close.assert_called_once()

    def test_clique_sem_realce_nao_confirma_dificuldade(self):
        ui=InterfaceJardim();imagem=cv2.imread(str(Path(__file__).parent/'fixtures/jardim_painel_entrada.png'))
        self.assertFalse(ui.selecao_confirmada(imagem,dict(acao='selecionar_dificil',ponto=(106,180))))

    def test_realce_da_aba_desejada_confirma_em_outra_escala(self):
        original=cv2.imread(str(Path(__file__).parent/'fixtures/jardim_painel_entrada.png'))
        for dificuldade,x in [('dificil',106),('elite',170)]:
            imagem=original.copy();esquerda=x-31
            imagem[170:173,esquerda:esquerda+63]=original[170:173,11:74]
            imagem[187:190,esquerda:esquerda+63]=original[187:190,11:74]
            for escala in (1.,.8,1.25):
                ui=InterfaceJardim();ui.dificuldade=dificuldade;ui._escala_painel=escala
                tela=cv2.resize(imagem,None,fx=escala,fy=escala)
                self.assertTrue(ui.selecao_confirmada(tela,dict(acao='selecionar_'+dificuldade,ponto=(round(x*escala),round(180*escala)))),(dificuldade,escala))

if __name__=='__main__':unittest.main()
