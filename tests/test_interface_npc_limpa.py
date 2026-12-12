import unittest
from unittest import mock
import numpy as np
from huntingaitan.rotas.interface_npc import InterfaceNPC

class NadaAbertoTeste(unittest.TestCase):
    def ui(self,linhas):
        u=InterfaceNPC.__new__(InterfaceNPC)
        u.achar=lambda *a,**k:None;u.tpl={};u.PASTA_WINE=__import__('tempfile').mkdtemp()
        u.ler=mock.Mock(return_value=[dict(nome=n) for n in linhas])
        return u
    def test_uma_leitura_cobre_todas_as_janelas(self):
        tela=np.zeros((10,10,3),np.uint8)
        with mock.patch('huntingaitan.plataforma.rodando_no_wine',return_value=True):
            u=self.ui(['danillsalenko','reparar']);self.assertTrue(u.nada_aberto(tela));self.assertEqual(u.ler.call_count,1)
            self.assertFalse(self.ui(['venderoitem']).nada_aberto(tela))
            self.assertFalse(self.ui(['inventario']).nada_aberto(tela))
            self.assertFalse(self.ui(['reparartodososequipamentos']).nada_aberto(tela))

if __name__=='__main__':unittest.main()


class PrecoWineTeste(unittest.TestCase):
    def test_preco_lido_como_preqo_no_wine(self):
        u=InterfaceNPC.__new__(InterfaceNPC);u.ocr=None;u._localizados={};u.tpl={}
        u.achar_npc=lambda *a,**k:dict(ponto=(980,285),escala=1.)
        u.achar=lambda *a,**k:dict(ponto=(920,362))
        linhas=[dict(texto='Varita Allencure',nome='varitaallencure',ponto=(977,302)),
                dict(texto='Preqo : 39,219',nome='preqo39219',ponto=(978,325)),
                dict(texto='Cancelar',nome='cancelar',ponto=(1026,362))]
        with mock.patch('huntingaitan.rotas.texto_npc_rapido.dialogo',return_value=linhas):
            r=u.dialogo(np.zeros((1080,1920,3),np.uint8),'venda')
        self.assertEqual((r['nome'],r['preco']),('Varita Allencure',39219))


class ModeloWineTeste(unittest.TestCase):
    def test_ocr_ensina_recorte_e_proxima_busca_nao_usa_ocr(self):
        import tempfile,cv2
        pasta=tempfile.mkdtemp()
        tela=np.full((400,600,3),20,np.uint8);cv2.putText(tela,'Vender o item?',(200,150),cv2.FONT_HERSHEY_SIMPLEX,.5,(240,240,240),1)
        u=InterfaceNPC();u.PASTA_WINE=pasta
        u.achar_npc_texto=mock.Mock(return_value=dict(ponto=(258,146),xy=(198,137),escala=1.,score=1.,tamanho=(120,18),texto=True))
        with mock.patch('huntingaitan.plataforma.rodando_no_wine',return_value=True):
            self.assertEqual(u.achar_npc(tela,'npc_pergunta_venda')['ponto'],(258,146))
            u2=InterfaceNPC();u2.PASTA_WINE=pasta;u2.achar_npc_texto=mock.Mock(side_effect=AssertionError('OCR'))
            outra=np.full((400,600,3),20,np.uint8);cv2.putText(outra,'Vender o item?',(210,160),cv2.FONT_HERSHEY_SIMPLEX,.5,(240,240,240),1)
            self.assertEqual(u2.achar_npc(outra,'npc_pergunta_venda')['ponto'],(268,156))
