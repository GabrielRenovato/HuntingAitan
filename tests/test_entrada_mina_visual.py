import threading,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import cv2,numpy as np
from huntingaitan.rotas.entrada_mina_visual import ReconhecimentoMina


class EntradaMinaVisualTeste(unittest.TestCase):
    def preparar(self,rotulos):
        tela=np.zeros((960,1280,3),np.uint8);linhas=[]
        for texto,x,y,verde in rotulos:
            # O OCR é simulado; a reconfirmação compara pixels reais distintos.
            cor=(0,255,0) if verde else (240,240,240)
            cv2.putText(tela,texto,(x,y+15),cv2.FONT_HERSHEY_SIMPLEX,.45,cor,1)
            caixa=np.array([[x,y],[x+240,y],[x+240,y+20],[x,y+20]])*1.25
            linhas.append((caixa,texto,.99))
        ui=SimpleNamespace(ocr=Mock(return_value=(linhas,None)),entrada=Mock(return_value=dict(acao='aguardar_portal')))
        return tela,ui,ReconhecimentoMina(ui)

    def test_portal_mina_em_tres_idiomas_e_reconfirmacao(self):
        for nome in ("Entrada 1ª Área da Mina L'enfer","Entrada 1 Area Mina L'Enfer","Entrance 1 Area L'Enfer Mine"):
            tela,ui,r=self.preparar([(nome,420,300,True)])
            resultado=r.texto(tela)
            self.assertIsNotNone(resultado,nome)
            self.assertEqual(r.reconfirmar(tela,resultado)['acao'],'abrir_portal')
            self.assertIsNone(r.reconfirmar(np.zeros_like(tela),resultado))
            self.assertIsNone(r.reconfirmar(tela[:800],resultado))

    def test_menu_exige_mina_e_botao_fechar_proximo(self):
        tela,ui,r=self.preparar([("Entrar Mina L'Enfer",420,600,False),('Cerrar',420,640,False)])
        self.assertEqual(r.texto(tela)['acao']['acao'],'entrar_mina_1')
        ui.ocr.return_value=(ui.ocr.return_value[0][:1],None)
        self.assertIsNone(r.texto(tela))

    def test_menu_real_entrar_mina_1_e_cerrar(self):
        tela,ui,r=self.preparar([('Entrar Mina 1',520,760,False),('Cerrar',520,795,False)])
        self.assertEqual(r.texto(tela)['acao']['acao'],'entrar_mina_1')
        for nome in ('Entrar Mina 2','Entrar Mina 1'):
            tela,ui,r=self.preparar([(nome,520,760,False)])
            self.assertIsNone(r.texto(tela))

    def test_menu_da_mina_na_faixa_inferior_nao_e_descartado_como_hud(self):
        tela,ui,r=self.preparar([('Entrar Mina 1',570,835,False),('Cerrar',610,866,False)])
        self.assertEqual(r.texto(tela)['acao']['acao'],'entrar_mina_1')

    def test_apos_interacao_nativa_le_somente_menu_antes_da_busca_completa(self):
        tela,ui,r=self.preparar([]);ui.portal_interagido=True
        linhas=[]
        # ROI de 256,576 a 1024,902, ampliada 2x.
        for texto,x,y in [('Entrar Mina 1',570,835),('Cerrar',610,866)]:
            caixa=(np.array([[x,y],[x+100,y],[x+100,y+15],[x,y+15]])-np.array([256,576]))*2
            cv2.putText(tela,texto,(x,y+12),cv2.FONT_HERSHEY_SIMPLEX,.45,(240,240,240),1)
            linhas.append((caixa,texto,.99))
        ui.ocr.return_value=(linhas,None)
        self.assertEqual(r.texto(tela)['acao']['acao'],'entrar_mina_1')
        self.assertEqual(ui.ocr.call_count,1)
        self.assertLess(ui.ocr.call_args.args[0].shape[0],960)

    def test_menu_do_ocr_tem_prioridade_sobre_modelo_do_portal_e_continua_atualizando(self):
        tela,ui,r=self.preparar([('Entrar Mina 1',520,760,False),('Cerrar',520,795,False)])
        r.atual=r.texto(tela)
        ui.entrada.return_value=dict(acao='abrir_portal',ponto=(300,300),duplo=True)
        worker=Mock();worker.is_alive.return_value=False
        with patch('huntingaitan.rotas.entrada_mina_visual.threading.Thread',return_value=worker):
            self.assertEqual(r.entrada(tela)['acao'],'entrar_mina_1')
            worker.start.assert_called_once()

    def test_bloqueio_do_portal_vale_para_template_cache_e_ocr(self):
        tela,ui,r=self.preparar([('Entrada Mina LEnfer',420,300,True)])
        r.atual=r.texto(tela);ui.portal_permitido=False
        ui.entrada.return_value=dict(acao='abrir_portal',ponto=(300,300),duplo=True)
        self.assertIsNone(r.texto(tela))
        with patch('huntingaitan.rotas.entrada_mina_visual.threading.Thread'):
            self.assertNotIn('ponto',r.entrada(tela))
        from huntingaitan.rotas.interface_mina import InterfaceMina
        interface=InterfaceMina();interface.portal_permitido=False
        with patch.object(interface,'achar',side_effect=lambda tela,nome,*a,**kw:dict(ponto=(10,20)) if nome=='portal_bin' else None) as achar:
            self.assertNotIn('ponto',interface.entrada(tela))
            self.assertFalse(any(c.args[1]=='portal_bin' for c in achar.call_args_list))

    def test_painel_e_grupo_em_espanhol_ingles(self):
        for titulo,botao,elite,acao in [('Calabozo','Elite',False,'selecionar_elite'),('Instant Dungeon','Enter',True,'confirmar_calabouco'),('Grupo de Mazmorra','Entrar',True,'entrar_grupo_mazmorra')]:
            tela,ui,r=self.preparar([(titulo,420,180,False),(botao,420,500,False)])
            resultado=r.texto(tela,elite)
            self.assertEqual(resultado['acao']['acao'],acao)
            self.assertEqual(len(resultado['provas']),2)
            tela[180:204,410:670]=0
            self.assertIsNone(r.reconfirmar(tela,resultado))

    def test_nao_clica_chat_npc_outro_portal_ou_enter_solitario(self):
        for rotulos in [[('Entrada Mina LEnfer',420,860,True)],[('Entrada Mina LEnfer',420,300,False)],[('Entrada 2 Area Mina LEnfer',420,300,True)],[('Entrada Jardim',420,300,True)],[('Enter',420,500,False)],[('Guarda Sigmund',420,300,True)]]:
            tela,ui,r=self.preparar(rotulos);self.assertIsNone(r.texto(tela))

    def test_ocr_real_recupera_legenda_do_jogo_em_escalas_sem_template(self):
        from huntingaitan.rotas.interface_mina import InterfaceMina
        ui=InterfaceMina();r=ReconhecimentoMina(ui)
        for escala in (.65,1.28):
            mascara=cv2.resize(ui.tpl['portal_bin'],None,fx=escala,fy=escala)
            tela=np.zeros((960,1280,3),np.uint8);h,w=mascara.shape
            tela[380:380+h,450:450+w,1]=mascara
            self.assertEqual(ui.entrada(tela)['acao'],'aguardar_portal')
            resultado=r.texto(tela)
            self.assertIsNotNone(resultado)
            self.assertEqual(r.reconfirmar(tela,resultado)['acao'],'abrir_portal')

    def test_painel_aberto_tem_prioridade_sobre_portal(self):
        tela,ui,r=self.preparar([('Calabozo',420,180,False),('Entrada Mina LEnfer',420,600,True)])
        self.assertIsNone(r.texto(tela))

    def test_ocr_em_thread_unica_e_resultado_velho_nao_vira_clique(self):
        tela,ui,r=self.preparar([('Entrada Mina LEnfer',420,300,True)])
        iniciou=threading.Event();liberar=threading.Event();ocr=ui.ocr
        def ler(imagem):iniciou.set();liberar.wait(2);return ocr(imagem)
        ui.ocr=Mock(side_effect=ler)
        try:
            with patch('huntingaitan.rotas.entrada_mina_visual.time.monotonic',return_value=1.):
                self.assertNotIn('ponto',r.entrada(tela));self.assertTrue(iniciou.wait(1))
                for _ in range(3):self.assertNotIn('ponto',r.entrada(tela))
                self.assertEqual(ui.ocr.call_count,1)
                liberar.set();r.worker.join(2)
                self.assertNotIn('ponto',r.entrada(np.zeros_like(tela)))
                self.assertEqual(r.entrada(tela)['acao'],'abrir_portal')
                self.assertNotIn('ponto',r.entrada(tela,True))
        finally:liberar.set();r.worker.join(2)
