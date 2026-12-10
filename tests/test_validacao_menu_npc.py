"""Interrupções concorrentes não autorizam controles ou transações antigos."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from huntingaitan.rotas.validacao_menu_npc import GuardaMenuNPC, MenuNPCInterrompido
from huntingaitan.rotas.interface_npc import InterfaceNPC


class GuardaTeste(unittest.TestCase):
    def cenario(self,tipo='arena_elter',pendente=False,nativo=False):
        estado={'aviso':not nativo,'menu':True,'geracao':0}
        cap=SimpleNamespace(area={'left':100,'top':200},capturar=lambda:dict(estado))
        avisos=SimpleNamespace(localizar=lambda im:dict(tipo=tipo) if im['aviso'] else None)
        ui=SimpleNamespace(fechamento_menu=lambda im:dict(tipo='conversa_npc',ponto=(20,30)) if im['menu'] else None)
        cliques=[]
        def clicar(p):
            cliques.append(p)
            if p==(105,205):estado['aviso']=False
            elif p==(120,230):
                self.assertFalse(estado['aviso'],'Clique no menu sob aviso')
                estado['menu']=False
            else:self.fail('Clique fora de controle reconfirmado')
            return True
        guarda=GuardaMenuNPC(cap,ui,avisos,lambda:False,clicar,lambda:None,Mock(),
                             esperar=lambda t:None,geracao=lambda:estado['geracao'])
        guarda.transacao_enviada=pendente
        if nativo:estado['geracao']+=1
        return guarda,estado,cliques

    def test_arena_cte_e_passe_fecham_ambos_e_invalidam_menu(self):
        for tipo in ('arena_elter','cte_elter','season_pass'):
            with self.subTest(tipo=tipo):
                g,e,cliques=self.cenario(tipo)
                with patch('huntingaitan.rotas.validacao_menu_npc.reconfirmar_imagem',return_value=(105,205)):
                    with self.assertRaises(MenuNPCInterrompido):g.conferir()
                self.assertEqual(cliques,[(105,205),(120,230)])
                self.assertFalse(e['aviso'] or e['menu'])
                # Outra leitura não autoriza reutilizar a opção anterior.
                with self.assertRaises(MenuNPCInterrompido):g.conferir()
                g.reabrir()
                self.assertFalse(g.conferir()['menu'])

    def test_aviso_depois_do_envio_libera_somente_conferencia(self):
        g,e,cliques=self.cenario(pendente=True)
        with patch('huntingaitan.rotas.validacao_menu_npc.reconfirmar_imagem',return_value=(105,205)):
            g.conferir()
        self.assertTrue(g.invalidado)
        self.assertEqual(len(cliques),2)
        g.transacao_enviada=False
        with self.assertRaises(MenuNPCInterrompido):g.conferir()

    def test_fechamento_nativo_entre_duas_leituras_tambem_invalida(self):
        g,e,cliques=self.cenario(nativo=True)
        with self.assertRaises(MenuNPCInterrompido):g.conferir(visual=False)
        self.assertEqual(cliques,[(120,230)])

    def test_aviso_que_nao_fecha_nao_libera_menu_nem_loop_infinito(self):
        g,e,cliques=self.cenario()
        g.clicar=lambda p:True
        with patch('huntingaitan.rotas.validacao_menu_npc.reconfirmar_imagem',return_value=(105,205)):
            with self.assertRaisesRegex(RuntimeError,'Aviso continua aberto'):g.conferir()
        self.assertTrue(e['menu'])
        self.assertEqual(cliques,[])

    def test_segundo_aviso_durante_limpeza_e_cancelado_antes_do_menu(self):
        g,e,cliques=self.cenario(nativo=True)
        capturar=g.captura.capturar
        contador=[0]
        def captura():
            contador[0]+=1
            if contador[0]==2:e['aviso']=True
            return capturar()
        g.captura.capturar=captura
        with patch('huntingaitan.rotas.validacao_menu_npc.reconfirmar_imagem',return_value=(105,205)):
            with self.assertRaises(MenuNPCInterrompido):g.conferir()
        self.assertEqual(cliques,[(105,205),(120,230)])

    def test_parar_durante_limpeza_nao_envia_clique(self):
        g,e,cliques=self.cenario()
        g.verificar=Mock(side_effect=InterruptedError('Parar'))
        with self.assertRaises(InterruptedError):g.conferir()
        self.assertEqual(cliques,[])


class FecharInterfaceTeste(unittest.TestCase):
    def ui(self):
        ui=InterfaceNPC.__new__(InterfaceNPC)
        ui.dialogo=Mock(return_value=None)
        ui.cancelar_venda_pendente=Mock(return_value=None)
        ui.loja=Mock(return_value=None)
        ui.achar_npc=Mock(return_value=None)
        ui.achar=Mock(return_value=None)
        ui.ler=Mock(return_value=[])
        return ui

    def test_nunca_confirma_transacao_para_fechar(self):
        ui=self.ui()
        ui.dialogo.return_value={'confirmar':(1,1),'cancelar':(2,2)}
        self.assertEqual(ui.fechamento_menu(None),{'tipo':'venda','ponto':(2,2)})

    def test_cerrar_isolado_na_paisagem_nao_vira_menu_npc(self):
        import numpy as np
        ui=self.ui();ui.achar.return_value={'ponto':(2,2)}
        ui.ler.return_value=[{'nome':'cerrar','ponto':(2,2)}]
        self.assertIsNone(ui.fechamento_menu(np.zeros((600,800,3),np.uint8)))

    def test_opcao_liola_com_cerrar_permite_fechar_sem_comprar(self):
        import numpy as np
        ui=self.ui();ui.achar.return_value={'ponto':(2,2)}
        ui.ler.return_value=[{'nome':'favordegiovanni50000oro','ponto':(40,50)}]
        self.assertEqual(ui.fechamento_menu(np.zeros((600,800,3),np.uint8)),
                         {'tipo':'conversa_npc','ponto':(2,2)})

    def test_menu_sem_botao_fechar_reconhecido_bloqueia(self):
        import numpy as np
        ui=self.ui();ui.achar_npc.return_value={'ponto':(2,2)}
        with self.assertRaisesRegex(RuntimeError,'sem controle Fechar'):
            ui.fechamento_menu(np.zeros((600,800,3),np.uint8))


class CompraInterrompidaTeste(unittest.TestCase):
    def executar(self,apos_compra=False):
        import json, os, sys, tempfile, threading
        import numpy as np
        from huntingaitan.rotas import ciclo_giovanni as c
        estado={'aviso':False,'menu':False,'ouro':100000,'efeitos':[]}
        d=Mock(pid=123,hwnd=456)
        d.snapshot.return_value={'player':{'position':c.NPC,'hp':100}}
        d.estados_controle.side_effect=lambda:{'active_skill_ids':estado['efeitos']}
        ctrl=SimpleNamespace(stop=threading.Event(),pause=threading.Event())
        motor=Mock();motor.fechar_bloqueadores.return_value=False
        motor.geracao_modal=0
        with tempfile.TemporaryDirectory() as pasta,patch.dict(os.environ,AIKA_DATA_DIR=pasta):
            ciclo=c.CicloGiovanni(d,motor,ctrl,{},Mock())
            ciclo.caminhar=Mock();ciclo.esperar=Mock()
            ciclo.captura=SimpleNamespace(area={'left':100,'top':200},capturar=lambda:dict(estado))
            ciclo.ui=Mock()
            ciclo.ui.fechamento_menu.side_effect=lambda im:dict(tipo='conversa_npc',ponto=(20,30)) if im['menu'] else None
            ciclo.reconfirmar_opcao=Mock(return_value=(70,80))
            def verificar():
                if ciclo._menu_npc is not None and not ciclo._entrada_ativa:ciclo._menu_npc.conferir()
            ciclo.verificar=verificar
            linha={'texto':'Favor de Giovanni [50000 Oro]','caixa':(1,1,10,10)}
            aberturas=[];cliques=[]
            def abrir():
                aberturas.append(True);estado['menu']=True
                if not apos_compra and len(aberturas)==1:estado['aviso']=True
                return np.zeros((20,20,3),np.uint8),[linha]
            ciclo.abrir_dialogo=Mock(side_effect=abrir)
            def fechar(x,y,esperar):
                cliques.append((x,y))
                if (x,y)==(105,205):estado['aviso']=False
                elif (x,y)==(120,230):
                    self.assertFalse(estado['aviso']);estado['menu']=False
                else:self.fail('Controle de fechamento incorreto')
                return True
            motor.clique_sincrono.side_effect=fechar
            def comprar(p):
                self.assertFalse(estado['aviso'])
                self.assertEqual(p,(70,80))
                estado.update(ouro=50000,efeitos=[8501])
                if apos_compra:estado['aviso']=True
            ciclo.clicar=Mock(side_effect=comprar)
            detector=Mock()
            detector.localizar.side_effect=lambda im:dict(tipo='arena_elter') if im['aviso'] else None
            with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)),\
                 patch.object(c,'ler_inventario',side_effect=lambda *a,**k:{'ouro':estado['ouro']}),\
                 patch('huntingaitan.visao.avisos_hunt.DetectorAvisos',return_value=detector),\
                 patch('huntingaitan.rotas.validacao_menu_npc.reconfirmar_imagem',return_value=(105,205)),\
                 patch('huntingaitan.rotas.validacao_menu_npc.time.sleep',lambda t:None):
                ciclo.comprar()
            self.assertEqual(json.loads(ciclo.journal.read_text())['phase'],'confirmed')
            ciclo.clicar.assert_called_once_with((70,80))
            self.assertEqual(len(aberturas),1 if apos_compra else 2)
            self.assertEqual(cliques,[(105,205),(120,230)])
            self.assertIsNone(ciclo._menu_npc)

    def test_aviso_antes_do_clique_reabre_liola_sem_criar_compra_pendente(self):
        self.executar()

    def test_aviso_apos_compra_confirma_saldo_e_buff_sem_recomprar(self):
        self.executar(apos_compra=True)
