import threading,unittest
from pathlib import Path
from unittest.mock import Mock
import cv2,numpy as np
from huntingaitan.visao.avisos_hunt import DetectorConversa
from huntingaitan.visao.controle_avisos import ObservadorAvisos,INTERVALO_AVISO,INTERVALO_LIVRE

class CadenciaMonitorTeste(unittest.TestCase):
    def monitor(self,resultados):
        d=Mock();d.localizar.side_effect=resultados
        return ObservadorAvisos(threading.Event(),lambda:True,Mock(),detector=d,relogio=lambda:0.)

    def test_inicio_rapido_ate_duas_capturas_limpas(self):
        m=self.monitor([None,None])
        self.assertEqual(m.intervalo(),INTERVALO_AVISO)
        m.observar(None);self.assertEqual(m.intervalo(),INTERVALO_AVISO)
        m.observar(None);self.assertEqual(m.intervalo(),INTERVALO_LIVRE)

    def test_aviso_volta_para_cadencia_rapida_ate_confirmar_fechamento(self):
        m=self.monitor([None,None,dict(tipo='conversa_amigo',ponto=(1,2)),None,None])
        m.observar(None);m.observar(None)
        m.observar(None);self.assertEqual(m.intervalo(),INTERVALO_AVISO)
        m.observar(None);self.assertEqual(m.intervalo(),INTERVALO_AVISO)
        m.observar(None);self.assertEqual(m.intervalo(),INTERVALO_LIVRE)

    def test_falha_de_captura_usa_cadencia_rapida(self):
        m=self.monitor([None,None]);m.observar(None);m.observar(None)
        m.falhou(RuntimeError('captura'));self.assertEqual(m.intervalo(),INTERVALO_AVISO)

class ConversaReduzidaTeste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chat=cv2.imread(str(Path(__file__).parent/'fixtures'/'fixture_conversa_social.png'))

    def tela(self,escala,ox,oy):
        im=cv2.resize(self.chat,None,fx=escala,fy=escala);h,w=im.shape[:2]
        rng=np.random.default_rng(3);tela=rng.integers(0,90,(1080,1920,3),dtype=np.uint8)
        tela[oy:oy+h,ox:ox+w]=im;return tela

    def test_busca_reduzida_igual_a_completa_em_posicoes_e_escalas(self):
        d=DetectorConversa()
        for escala in (.8,.9,1.,1.1,1.25,1.5):
            for ox,oy in ((0,0),(331,211),(1001,577),(37,13)):
                with self.subTest(escala=escala,ox=ox,oy=oy):
                    tela=self.tela(escala,ox,oy)
                    completo=d.localizar_completo(tela)
                    self.assertIsNotNone(completo)
                    self.assertEqual(d.localizar_rapido(tela),completo)

    def test_sem_conversa_nenhuma_das_buscas_acha(self):
        d=DetectorConversa();tela=np.random.default_rng(5).integers(0,255,(960,1280,3),dtype=np.uint8)
        self.assertIsNone(d.localizar_rapido(tela));self.assertIsNone(d.localizar_completo(tela))

    def test_primeira_chamada_janela_aberta_e_periodo_usam_busca_completa(self):
        t=[0.];d=DetectorConversa(relogio=lambda:t[0])
        d.localizar_completo=Mock(return_value=None);d.localizar_rapido=Mock(return_value=None)
        d.localizar(None);self.assertEqual(d.localizar_completo.call_count,1)
        t[0]=1.;d.localizar(None);self.assertEqual(d.localizar_rapido.call_count,1)
        d.localizar_rapido.return_value=(5,5);t[0]=2.;self.assertEqual(d.localizar(None),(5,5))
        t[0]=3.;d.localizar(None);self.assertEqual(d.localizar_completo.call_count,2)
        t[0]=4.;d.localizar(None);self.assertEqual(d.localizar_rapido.call_count,3)
        t[0]=20.;d.localizar(None);self.assertEqual(d.localizar_completo.call_count,3)

if __name__=='__main__':unittest.main()
