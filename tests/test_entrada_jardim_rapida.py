"""Regressões da entrada: OCR não bloqueia e a carga não exige WGC antigo."""
import os,sys,tempfile,threading,unittest
from pathlib import Path
from contextlib import ExitStack,nullcontext
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
import numpy as np
import cv2
from huntingaitan.rotas.interface_jardim import InterfaceJardim,_MODELOS_APRENDIDOS
from huntingaitan.rotas.operacoes_mina import entrar_jardim
from huntingaitan.rotas.entrada_jardim import PORTAL


class EntradaRapidaTeste(unittest.TestCase):
    def menu_atual(self):
        im=np.zeros((960,1280,3),np.uint8)
        recorte=cv2.imread(str(Path(__file__).parent/'fixtures/jardim_menu_entrar_atual.png'))
        im[745:825,530:750]=recorte
        return im

    def test_menu_real_aberto_avanca_sem_ocr_nem_reabrir_portal(self):
        with patch.dict(_MODELOS_APRENDIDOS,{},clear=True):
            ui=InterfaceJardim();im=self.menu_atual()
            original=ui.achar
            def achar(tela,nome,*a,**kw):
                if nome=='jardim_altar_bin':return dict(ponto=(1127,690),escala=1)
                return original(tela,nome,*a,**kw)
            with patch.object(ui,'achar',side_effect=achar),patch.object(ui,'textos',side_effect=AssertionError('OCR desnecessário')),patch('huntingaitan.rotas.interface_jardim.threading.Thread') as thread:
                acao=ui.entrada_rapida(im)
                self.assertEqual(acao['acao'],'entrar_jardim')
                self.assertLess(abs(acao['ponto'][0]-640),5)
                self.assertLess(abs(acao['ponto'][1]-774),5)
                self.assertEqual(ui.reconfirmar(im,acao)['acao'],'entrar_jardim')
                thread.assert_not_called()

    def test_marcador_nao_impede_ocr_de_procurar_a_proxima_interface(self):
        with patch.dict(_MODELOS_APRENDIDOS,{},clear=True):
            ui=InterfaceJardim();im=np.zeros((960,1280,3),np.uint8)
            with patch.object(ui,'_entrada',return_value=dict(acao='abrir_portal',ponto=(640,400),duplo=True)),patch('huntingaitan.rotas.interface_jardim.threading.Thread') as thread:
                ui.entrada_rapida(im)
                thread.return_value.start.assert_called_once()
                self.assertNotIn('jardim_altar_nome_atual',_MODELOS_APRENDIDOS)
                self.assertNotIn('jardim_altar_nome_texto',_MODELOS_APRENDIDOS)

    def test_rotulo_entrar_sem_cerrar_nao_confirma_menu(self):
        with patch.dict(_MODELOS_APRENDIDOS,{},clear=True):
            ui=InterfaceJardim();im=self.menu_atual();im[795:815,600:680]=0
            self.assertNotEqual(ui._entrada(im,texto=False)['acao'],'entrar_jardim')

    def test_cache_antigo_do_marcador_nao_e_recarregado_como_nome_validado(self):
        with tempfile.TemporaryDirectory() as pasta,patch.dict(os.environ,AIKA_DATA_DIR=pasta),patch.dict(_MODELOS_APRENDIDOS,{},clear=True):
            folder=Path(pasta)/'app_sessions/jardim_modelos';folder.mkdir(parents=True)
            cv2.imwrite(str(folder/'jardim_altar_nome_atual.png'),np.zeros((18,140),np.uint8))
            self.assertNotIn('jardim_altar_nome_atual',InterfaceJardim().tpl)

    def test_ocr_bloqueado_nao_bloqueia_a_thread_de_controle(self):
        iniciou=threading.Event();liberar=threading.Event();im=np.zeros((960,1280,3),np.uint8)
        ui=InterfaceJardim();ui._entrada=Mock(return_value=dict(acao='aguardar_portal'))
        def lento(*a):
            iniciou.set();liberar.wait(3);return dict(acao='entrar_jardim',ponto=(640,700))
        with patch.object(InterfaceJardim,'entrada',side_effect=lento):
            try:
                self.assertEqual(ui.entrada_rapida(im),dict(acao='aguardar_portal'))
                self.assertTrue(iniciou.wait(1))
                self.assertFalse(liberar.is_set())
                # Mais uma leitura continua disponível com o OCR ocupado.
                self.assertEqual(ui.entrada_rapida(im),dict(acao='aguardar_portal'))
            finally:liberar.set();ui._texto_tarefa.join(2)
        # A coordenada da imagem antiga não é aceita como ação atual.
        with patch('huntingaitan.rotas.interface_jardim.threading.Thread'):
            self.assertEqual(ui.entrada_rapida(im),dict(acao='aguardar_portal'))

    def test_modelos_aprendidos_sobrevivem_a_reabertura(self):
        im=np.random.default_rng(12).integers(0,255,(960,1280,3),dtype=np.uint8)
        with tempfile.TemporaryDirectory() as pasta,patch.dict(os.environ,AIKA_DATA_DIR=pasta),patch.dict(_MODELOS_APRENDIDOS,{},clear=True):
            ui=InterfaceJardim();ui.memorizar_modelo(im,'jardim_grupo_atual',(640,300),220)
            esperado=ui.tpl['jardim_grupo_atual'].copy();_MODELOS_APRENDIDOS.clear()
            novo=InterfaceJardim()
            np.testing.assert_array_equal(novo.tpl['jardim_grupo_atual'],esperado)

    def executar_fluxo(self,sem_marcador=False):
        fase=[0];tempo=[0.];eventos=[];selecoes=[]
        c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True,jardim_difficulty='dificil')
        d=SimpleNamespace(hwnd=10,pid=20,u=MagicMock(),cena_validada=lambda:1000,u32=lambda p:2 if fase[0]>=5 else 1)
        d.snapshot=lambda:dict(player=dict(position=(3351,3295) if fase[0]>=5 else PORTAL,hp=100,hp_max=100))
        d.listar_mobs=lambda *a:[]
        def capturar():
            if fase[0]>=5:raise AssertionError('WGC antigo consultado durante carregamento')
            tempo[0]+=.02
            return np.zeros((960,1280,3),np.uint8)
        cap=SimpleNamespace(area=dict(left=0,top=0,width=1280,height=960),capturar=capturar)
        entrada=Mock();entrada.disponivel.return_value=True;entrada._posicionar.return_value=True
        def clicar(*a):fase[0]+=1;return True
        entrada.clique_sincrono.side_effect=clicar
        class UI:
            def entrada_rapida(self,*a):
                if sem_marcador and fase[0]==0:return dict(acao='aguardar_portal')
                estado=['abrir_portal','entrar_jardim','selecionar_dificil','confirmar_calabouco','entrar_grupo_mazmorra'][fase[0]]
                return dict(acao=estado,ponto=(300,300),duplo=fase[0]==0)
            def entrada(self,*a):raise AssertionError('Detector síncrono lento consultado')
            def reconfirmar(self,*a):return self.entrada_rapida()
            def selecao_confirmada(self,*a):selecoes.append(tempo[0]);return True
        ponte=Mock();ponte.interagir.side_effect=lambda *a:fase.__setitem__(0,1)
        ponte.interagir_altar.side_effect=lambda *a:(fase.__setitem__(0,1),dict(resultado=1))[1]
        verificador=Mock();verificador.confirmar.side_effect=AssertionError('OCR na troca de mapa')
        avisos=Mock()
        def localizar(*a):tempo[0]+=2;return None
        avisos.localizar.side_effect=localizar
        def dormir(t):tempo[0]+=t
        with ExitStack() as pilha:
            pilha.enter_context(patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False),pydirectinput=Mock(),mss=Mock()))
            pilha.enter_context(patch('huntingaitan.visao.captura_interface.captura_interface',return_value=nullcontext(cap)))
            pilha.enter_context(patch('huntingaitan.entrada.entrada_janela.EntradaJanela',return_value=entrada))
            pilha.enter_context(patch('huntingaitan.rotas.interface_jardim.InterfaceJardim',UI))
            pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite',return_value=verificador))
            pilha.enter_context(patch('huntingaitan.visao.avisos_hunt.DetectorAvisos',return_value=avisos))
            pilha.enter_context(patch('huntingaitan.rotas.interacao_altar.buscar_altar',return_value=dict(ref=2000,id=2258)))
            pilha.enter_context(patch('huntingaitan.entrada.ponte_camera.PonteCamera',return_value=ponte))
            pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.time.sleep',dormir))
            pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.time.monotonic',lambda:tempo[0]))
            self.assertTrue(entrar_jardim(d,c,eventos.append,limite=10))
        self.assertEqual(fase[0],5);self.assertEqual(len(selecoes),2)
        self.assertLess(tempo[0],5)
        self.assertTrue(any(e.get('state')=='dificil_confirmado' for e in eventos))
        ponte.close.assert_called_once()

    def test_fluxo_completo_nao_espera_ocr_nem_captura_antiga_apos_trocar_mapa(self):
        self.executar_fluxo()

    def test_altar_encoberto_abre_pela_entidade_binaria_e_conclui_entrada(self):
        self.executar_fluxo(sem_marcador=True)


if __name__=='__main__':unittest.main()
