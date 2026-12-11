import unittest
from unittest.mock import Mock,patch
from huntingaitan.visao.captura_isolada import CapturaIsolada

class CapturaIsoladaTeste(unittest.TestCase):
    def test_worker_morto_e_reiniciado_sem_encerrar_o_chamador(self):
        capture=CapturaIsolada(10,20)
        old=Mock();old.is_alive.return_value=False
        capture.process=old;capture.connection=Mock()
        new=Mock();new.is_alive.return_value=True
        pipe=Mock();pipe.poll.return_value=True;pipe.recv.return_value=('frame','imagem',{'left':1,'top':2})
        def reopen():capture.process=new;capture.connection=pipe;return capture
        with patch.object(capture,'__enter__',side_effect=reopen) as restart:
            self.assertEqual(capture.capturar(),'imagem')
        restart.assert_called_once()
        old.join.assert_called_once()
        self.assertEqual(capture.area,{'left':1,'top':2})

    def test_worker_preso_e_terminado_sem_espera_infinita(self):
        capture=CapturaIsolada(10,20)
        process=Mock();process.is_alive.return_value=True
        pipe=Mock();capture.process=process;capture.connection=pipe
        capture.__exit__()
        process.terminate.assert_called_once()
        pipe.close.assert_called_once()
        self.assertIsNone(capture.process)
