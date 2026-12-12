import tempfile,unittest
import numpy as np,cv2
from huntingaitan.rotas.interface_mina import InterfaceMina

def tela_com(texto_xy,botao_xy=None):
    t=np.full((720,1280,3),30,np.uint8)
    cv2.putText(t,'Sair do grupo',texto_xy,cv2.FONT_HERSHEY_SIMPLEX,.6,(230,230,230),1)
    if botao_xy:cv2.putText(t,'Confirmar',botao_xy,cv2.FONT_HERSHEY_SIMPLEX,.5,(230,230,230),1)
    return t

class SaidaAprendidaTeste(unittest.TestCase):
    def test_ocr_ensina_e_proxima_tela_dispensa_ocr(self):
        pasta=tempfile.mkdtemp()
        ui=InterfaceMina();ui.PASTA_SAIDA=pasta;ui._aprendidas=None
        tela=tela_com((600,300),(600,360))
        acao=ui.lembrar_saida(tela,dict(acao='confirmar_saida',ponto=(640,355)),[(598,285,730,305),(598,345,690,365)])
        ui.aprender_saida(tela,acao)
        ui2=InterfaceMina();ui2.PASTA_SAIDA=pasta;ui2._aprendidas=None
        ui2.saida_texto=lambda *a,**k:self.fail('OCR nao devia rodar')
        r=ui2.saida(tela_com((610,305),(610,365)))
        self.assertEqual(r['acao'],'confirmar_saida');self.assertEqual(r['ponto'],(650,360))

    def test_sem_o_botao_nao_confirma(self):
        pasta=tempfile.mkdtemp()
        ui=InterfaceMina();ui.PASTA_SAIDA=pasta;ui._aprendidas=None
        tela=tela_com((600,300),(600,360))
        ui.aprender_saida(tela,ui.lembrar_saida(tela,dict(acao='confirmar_saida',ponto=(640,355)),[(598,285,730,305),(598,345,690,365)]))
        ui2=InterfaceMina();ui2.PASTA_SAIDA=pasta;ui2._aprendidas=None
        self.assertIsNone(ui2.saida_aprendida(tela_com((600,300))))

    def test_menu_atras_da_pergunta_nao_repete_sair_grupo(self):
        # Wine: o menu "Sair do Grupo" continua aberto atras da pergunta.
        pasta=tempfile.mkdtemp()
        ui=InterfaceMina();ui.PASTA_SAIDA=pasta;ui._aprendidas=None
        tela=tela_com((60,600))
        ui.aprender_saida(tela,ui.lembrar_saida(tela,dict(acao='sair_grupo',ponto=(100,595)),[(58,585,190,605)]))
        ui2=InterfaceMina();ui2.PASTA_SAIDA=pasta;ui2._aprendidas=None
        ui2.saida_texto=lambda *a,**k:dict(acao='confirmar_saida',ponto=(640,355))
        self.assertEqual(ui2.saida(tela)['acao'],'sair_grupo')
        ui2.registrar_saida_enviada('sair_grupo')
        self.assertEqual(ui2.saida(tela)['acao'],'confirmar_saida')

if __name__=='__main__':unittest.main()
