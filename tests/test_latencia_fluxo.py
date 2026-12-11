"""Menos trabalho redundante, preservando identidade, modais e recargas."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import cv2,numpy as np
from pathlib import Path
from huntingaitan.rotas.validacao_menu_npc import GuardaMenuNPC
from huntingaitan.rotas.interface_npc import InterfaceNPC
from huntingaitan.rotas.interface_mina import InterfaceMina,ESCALAS
from huntingaitan.rotas.entrada_mina_nativa import transicao_confirmada
from huntingaitan.combate.hunt_core import CadenciaCombate
from huntingaitan.rotas.navegador_local import NavegadorLocal
from tests.test_navegacao_grade import grade


class LatenciaFluxoTeste(unittest.TestCase):
    def setUp(self):
        # Estes testes descrevem o cliente no Windows; no Wine a leitura por OCR
        # tem alternativas proprias para a fonte diferente.
        wine=patch('huntingaitan.plataforma.rodando_no_wine',return_value=False);wine.start();self.addCleanup(wine.stop)
        super().setUp()

    def guarda(self,sonda):
        detector=Mock();detector.localizar.return_value=None
        g=GuardaMenuNPC(Mock(),Mock(),detector,Mock(),Mock(),Mock(),Mock(),ausentes_nativos=sonda)
        return g,detector

    def test_ausencia_nativa_e_reconsultada_e_nao_exclui_arena_ou_conversa(self):
        sonda=Mock(side_effect=[{'season_pass','cte_elter','arena_elter'},set()])
        g,d=self.guarda(sonda);g.localizar_aviso('frame1');g.localizar_aviso('frame2')
        self.assertEqual(d.localizar.call_args_list[0].kwargs,dict(ausentes={'season_pass','cte_elter'}))
        self.assertEqual(d.localizar.call_args_list[1].kwargs,{})
        self.assertEqual(sonda.call_count,2)

    def test_leitura_nativa_falhou_usa_reconhecimento_completo(self):
        g,d=self.guarda(Mock(side_effect=RuntimeError('cena mudou')))
        g.localizar_aviso('frame');d.localizar.assert_called_once_with('frame')

    def test_tooltip_nao_repete_ocr_mas_novo_frame_sempre_e_lido(self):
        ui=InterfaceNPC.__new__(InterfaceNPC);ui.ler=Mock(return_value=['texto'])
        a=np.zeros((20,30,3),np.uint8);b=a.copy()
        self.assertEqual(ui.ler_tooltip(a,(1,2,10,12)),['texto'])
        ui.ler_tooltip(a,(1,2,10,12));self.assertEqual(ui.ler.call_count,1)
        ui.ler_tooltip(a,(0,0,20,20));self.assertEqual(ui.ler.call_count,2)
        ui.ler_tooltip(b,(1,2,10,12));self.assertEqual(ui.ler.call_count,3)

    def test_menu_npc_reusa_texto_so_enquanto_os_dois_controles_continuam_iguais(self):
        im=cv2.imread(str(Path(__file__).parent/'fixtures/npc/mina_compra.png'))
        tela=np.zeros((960,1280,3),np.uint8);h,w=im.shape[:2];tela[680:680+h,516:516+w]=im
        ui=InterfaceNPC();ui.nome_npc='Annalynne Klein';ui.tpl['npc_menu_compra']=None;p=ui.menu(tela,'loja')
        self.assertIsNotNone(p);self.assertIn('loja',ui._menu_texto)
        with patch.object(ui,'ler',side_effect=AssertionError('OCR repetido para o mesmo menu')):
            self.assertEqual(ui.menu(tela.copy(),'loja'),p)
            self.assertIsNone(ui.menu(np.zeros_like(tela),'loja',False))

    def test_antes_da_interacao_nao_faz_ocr_da_paisagem_sem_controle_conhecido(self):
        ui=InterfaceNPC();ui.nome_npc='Annalynne Klein'
        with patch.object(ui,'ler',side_effect=AssertionError('OCR da paisagem')):
            self.assertIsNone(ui.menu(np.zeros((960,1280,3),np.uint8),'loja','existente'))

    def test_modelo_escalado_reutilizado_e_substituicao_invalida_cache(self):
        ui=InterfaceMina.__new__(InterfaceMina);tpl=np.random.default_rng(5).integers(0,255,(8,35),dtype=np.uint8)
        ui.tpl={'teste':tpl};tela=np.zeros((80,160),np.uint8);tela[20:28,40:75]=tpl
        with patch('huntingaitan.rotas.interface_mina.cv2.resize',wraps=cv2.resize) as resize:
            self.assertIsNotNone(ui.achar(tela,'teste'));self.assertIsNotNone(ui.achar(tela,'teste'))
            self.assertEqual(resize.call_count,len(ESCALAS))
            ui.tpl['teste']=tpl.copy();self.assertIsNotNone(ui.achar(tela,'teste'))
            self.assertEqual(resize.call_count,2*len(ESCALAS))

    def test_skills_recusadas_nao_param_o_ataque_normal_por_quase_um_segundo(self):
        c=CadenciaCombate({'recargas':{'2':10,'3':20,'4':30}})
        for t,k in ((0,'2'),(.121,'3'),(.242,'4')):
            self.assertEqual(c.escolher(t,True,True,1,True),k);c.recusada(k,t)
        self.assertEqual(c.escolher(.363,True,True,1,True),'1')
        self.assertEqual(c.ultimo_envio,{});self.assertEqual(c.pronta_em,{})
        c.recusada('1',1)
        self.assertGreaterEqual(c.normal_em,1.6)

    def test_desvio_nativo_mais_cedo_sem_ignorar_pausa_ou_deslocamento(self):
        n=NavegadorLocal(lambda d,p:grade(20,20));op=dict(controle_interno=True,prazo_sem_avanco=1.2)
        n.planejar(None,(2.5,2.5),90,(15.5,2.5),'dg',0,**op)
        self.assertEqual(n.planejar(None,(2.5,2.5),90,(15.5,2.5),'dg',1.1,**op)['estado'],'andando')
        self.assertIn('passagem_bloqueada',n.planejar(None,(2.5,2.5),90,(15.5,2.5),'dg',1.21,**op))
        n.suspender((2.5,2.5),10)
        self.assertEqual(n.planejar(None,(2.5,2.5),90,(15.5,2.5),'dg',10.9,**op)['estado'],'andando')

    def test_spawn_sem_grupo_ou_dificuldade_nativa_nao_dispensa_ocr(self):
        n=SimpleNamespace(confirmada=True,enviados={('grupo',1,2)})
        self.assertTrue(transicao_confirmada(n,(2850,3344),(2716,1611),(2850,3344)))
        n.enviados={('dificuldade',1,2)}
        self.assertFalse(transicao_confirmada(n,(2850,3344),(2716,1611),(2850,3344)))
        n.enviados={('grupo',1,2)};n.confirmada=False
        self.assertFalse(transicao_confirmada(n,(2850,3344),(2716,1611),(2850,3344)))

    def test_mina_com_mapa_igual_confirma_grupo_e_dois_spawns_sem_ocr(self):
        from contextlib import ExitStack
        from tests.test_mina_segundo_plano import MinaAoFundoTeste
        from huntingaitan.rotas.operacoes_mina import entrar_elite
        with ExitStack() as pilha:
            c,d,e,captura=MinaAoFundoTeste().preparar(pilha,[(2716,1611)]*2+[(2850,3344)]*2)
            d.u32=Mock(return_value=30005)
            n=pilha.enter_context(patch('huntingaitan.rotas.entrada_mina_nativa.EntradaMinaNativa')).return_value
            n.passo.return_value='aguardar';n.confirmada=True;n.enviados={('grupo',100,200)}
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.side_effect=AssertionError('OCR redundante após grupo e spawn confirmados')
            eventos=[];self.assertTrue(entrar_elite(d,c,eventos.append))
            self.assertEqual(n.passo.call_count,2);captura.assert_not_called();v.confirmar.assert_not_called()
            self.assertTrue(any(x.get('origem')=='memoria' for x in eventos))


if __name__=='__main__':unittest.main()
