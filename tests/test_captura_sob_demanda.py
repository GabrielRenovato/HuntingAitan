import threading,time,unittest
from unittest.mock import Mock
import numpy as np
from huntingaitan.visao import captura_janela as cj
from huntingaitan.visao.captura_janela import CapturaJanela

def captura():
    cap=object.__new__(CapturaJanela)
    cap.lock=threading.Lock();cap.pronta=threading.Event();cap.novo_quadro=threading.Condition(cap.lock)
    cap.pedidos=0;cap.copias=0;cap.imagem=None;cap.quando=0.;cap.fechada=False;cap.controle=None
    return cap

class CapturaSobDemandaTeste(unittest.TestCase):
    def test_sem_pedido_copia_so_o_primeiro_quadro_e_a_reserva_periodica(self):
        cap=captura();copiar=Mock(return_value=np.ones((2,2,3),np.uint8))
        for _ in range(20):cap.quadro_chegou(copiar)
        self.assertEqual(copiar.call_count,1);self.assertTrue(cap.pronta.is_set())
        cap.quando-=cj.MANTER_COPIA;cap.quadro_chegou(copiar)
        self.assertEqual(copiar.call_count,2)

    def test_pedido_recebe_quadro_que_chega_depois_dele(self):
        cap=captura();cap.quadro_chegou(lambda:np.zeros((2,2,3),np.uint8))
        novo=np.full((2,2,3),7,np.uint8)
        def chegar():
            while not cap.pedidos:time.sleep(.005)
            cap.quadro_chegou(lambda:novo)
        threading.Thread(target=chegar).start()
        imagem=cap.quadro_recente()
        self.assertTrue((imagem==7).all());self.assertEqual(cap.pedidos,0)

    def test_sem_quadro_novo_usa_copia_recente_como_antes(self):
        cap=captura();cap.quadro_chegou(lambda:np.full((2,2,3),3,np.uint8))
        inicio=time.monotonic();imagem=cap.quadro_recente()
        self.assertTrue((imagem==3).all());self.assertLess(time.monotonic()-inicio,cj.ESPERA_QUADRO_NOVO+.3)

    def test_copia_antiga_demais_continua_sendo_erro(self):
        cap=captura();cap.quadro_chegou(lambda:np.ones((2,2,3),np.uint8));cap.quando-=4
        with self.assertRaisesRegex(RuntimeError,'parou de atualizar'):cap.quadro_recente()

    def test_janela_fechada_durante_espera_gera_erro(self):
        cap=captura();cap.quadro_chegou(lambda:np.ones((2,2,3),np.uint8))
        def fechar():
            while not cap.pedidos:time.sleep(.005)
            with cap.novo_quadro:cap.fechada=True;cap.novo_quadro.notify_all()
        threading.Thread(target=fechar).start()
        with self.assertRaisesRegex(RuntimeError,'fechada'):cap.quadro_recente()

    def test_desvio_igual_ao_std_do_numpy(self):
        rng=np.random.default_rng(1)
        casos=[np.zeros((960,1280,3),np.uint8),np.full((50,60,3),200,np.uint8),rng.integers(0,256,(960,1280,3),dtype=np.uint8),
               rng.integers(100,103,(400,300,3),dtype=np.uint8)]
        quase=np.zeros((960,1280,3),np.uint8);quase[:40,:40]=255;casos.append(quase)
        for im in casos:
            with self.subTest(shape=im.shape):
                self.assertAlmostEqual(cj.desvio(im),float(im.std()),places=6)
                self.assertEqual(cj.desvio(im)<1,bool(im.std()<1))

    def test_quadro_apos_fechar_e_ignorado(self):
        cap=captura();cap.fechada=True;copiar=Mock()
        cap.quadro_chegou(copiar);copiar.assert_not_called()

if __name__=='__main__':unittest.main()
