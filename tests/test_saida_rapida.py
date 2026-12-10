"""Saída rápida: reconfirma controles, não repete clique nem volta de etapa."""
import unittest
from contextlib import ExitStack
from unittest.mock import Mock,patch
import cv2,numpy as np
from huntingaitan.rotas.interface_mina import InterfaceMina
from huntingaitan.rotas.operacoes_mina import sair_grupo
from tests.test_mina_segundo_plano import MinaAoFundoTeste


class SaidaRapidaTeste(unittest.TestCase):
    def test_reconfirmar_os_dois_controles_iguais_nao_repete_ocr(self):
        ui=InterfaceMina.__new__(InterfaceMina)
        tela=np.random.default_rng(1).integers(0,255,(120,180,3),dtype=np.uint8)
        acao=dict(acao='confirmar_saida',ponto=(70,90))
        ui.lembrar_saida(tela,acao,[(20,20,100,40),(50,80,90,100)])
        ui.saida=Mock(side_effect=AssertionError('Reconhecimento duplicado'))
        self.assertEqual(ui.reconfirmar_saida(tela.copy()),acao);ui.saida.assert_not_called()

    def test_titulo_mudou_mesmo_botao_exige_reconhecimento_completo(self):
        ui=InterfaceMina.__new__(InterfaceMina)
        tela=np.random.default_rng(2).integers(0,255,(120,180,3),dtype=np.uint8)
        ui.lembrar_saida(tela,dict(acao='confirmar_saida',ponto=(70,90)),[(20,20,100,40),(50,80,90,100)])
        ui.saida=Mock(return_value=dict(acao='aguardar_saida'))
        nova=tela.copy();nova[20:40,20:100]=0
        self.assertEqual(ui.reconfirmar_saida(nova)['acao'],'aguardar_saida');ui.saida.assert_called_once()

    def test_cabecalho_igual_nao_esconde_menu_que_surgiu_na_segunda_captura(self):
        ui=InterfaceMina.__new__(InterfaceMina)
        tela=np.random.default_rng(3).integers(0,255,(120,180,3),dtype=np.uint8)
        ui.lembrar_saida(tela,dict(acao='abrir_menu_grupo',ponto=(70,90)),[(20,20,100,40)])
        ui.saida=Mock(return_value=dict(acao='sair_grupo',ponto=(80,100)))
        self.assertEqual(ui.reconfirmar_saida(tela.copy())['acao'],'sair_grupo');ui.saida.assert_called_once()
        self.assertFalse(hasattr(ui,'_ultima_saida'))
        ui.registrar_saida_enviada('abrir_menu_grupo');self.assertEqual(ui._ultima_saida,'abrir_menu_grupo')

    def test_regiao_vazia_ou_sem_texto_nao_vira_prova(self):
        ui=InterfaceMina.__new__(InterfaceMina);im=np.zeros((120,180,3),np.uint8)
        ui.lembrar_saida(im,dict(acao='confirmar_saida',ponto=(70,90)),[(20,20,100,40)])
        ui.saida=Mock(return_value=dict(acao='aguardar_saida'))
        self.assertEqual(ui.reconfirmar_saida(im)['acao'],'aguardar_saida');ui.saida.assert_called_once()

    def test_menu_recortado_mantem_coordenada_absoluta_e_alternativa(self):
        ui=InterfaceMina.__new__(InterfaceMina);ui._ultima_saida='abrir_menu_grupo'
        im=np.zeros((960,1280,3),np.uint8)
        caixa=(np.array([[65,550],[175,550],[175,564],[65,564]])-np.array([0,336]))*2
        ui.ocr=Mock(return_value=([[caixa,'Leave Party',.99]],None))
        acao=ui.saida_texto(im)
        self.assertEqual(acao['acao'],'sair_grupo');self.assertEqual(acao['ponto'],(120,557))
        self.assertEqual(ui.ocr.call_count,1);self.assertEqual(ui.ocr.call_args.args[0].shape[:2],(1152,1024))

    def executar(self,acoes,posicoes):
        with ExitStack() as pilha:
            c,d,e,cap=MinaAoFundoTeste().preparar(pilha,posicoes)
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.saida.side_effect=acoes
            tempo=[0.];envios=[]
            def esperar(dt):tempo[0]+=dt
            pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.time.monotonic',lambda:tempo[0]))
            pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.time.sleep',esperar))
            e.clique_sincrono.side_effect=lambda *a,**kw:(envios.append((tempo[0],kw.get('button','left'))),True)[1]
            eventos=[];self.assertTrue(sair_grupo(d,c,eventos.append))
            return envios,eventos

    def test_proxima_etapa_pronta_nao_espera_700_ms(self):
        fases=[dict(acao='abrir_menu_grupo',ponto=(10,20),botao='right'),dict(acao='sair_grupo',ponto=(20,30)),dict(acao='confirmar_saida',ponto=(30,40))]
        envios,eventos=self.executar([a for a in fases for _ in range(2)],[(2850,3344)]*3+[(2627,1792)]*3)
        self.assertEqual([e[1] for e in envios],['right','left','left'])
        self.assertLess(envios[-1][0],.7)
        self.assertEqual(eventos[-1]['state'],'save_confirmado')

    def test_nao_reabre_grupo_apos_confirmar_enquanto_aguarda_teleporte(self):
        confirmar=dict(acao='confirmar_saida',ponto=(30,40));grupo=dict(acao='abrir_menu_grupo',ponto=(10,20),botao='right')
        envios,_=self.executar([confirmar,confirmar,grupo],[(2850,3344)]*2+[(2627,1792)]*3)
        self.assertEqual(len(envios),1);self.assertEqual(envios[0][1],'left')


if __name__=='__main__':unittest.main()
