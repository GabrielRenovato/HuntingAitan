import unittest
from types import SimpleNamespace
from huntingaitan.rotas.retomada_morte import RotaRetomada


class RetomadaTests(unittest.TestCase):
    def make(self,via=()):return RotaRetomada('.',(2.5,2.5),(30.5,2.5),via=via)

    def test_conserva_acessos_e_destino_sem_planejador_global_alternativo(self):
        r=self.make(via=((2.5,20.5),))
        self.assertEqual(r.pontos,((2.5,20.5),(30.5,2.5)))
        self.assertTrue(r.caminhada_giovanni)
        self.assertFalse(hasattr(r,'grade'))

    def test_troca_de_cliente_ou_cena_interrompe_retorno(self):
        r=self.make();d=SimpleNamespace(pid=1,hwnd=2,cena_validada=lambda:900,u32=lambda _:30005)
        r.vincular(d);r.validar_cena(d);d.pid=3
        with self.assertRaisesRegex(RuntimeError,'Cliente ou mapa mudou'):r.validar_cena(d)

    def test_chegada_aceita_aproximacao_sem_exigir_coordenada_exata(self):
        self.assertTrue(self.make().chegou((23.5,2.5)))
        self.assertFalse(self.make().chegou((20,2.5)))

    def test_ignora_hostis_no_trajeto_inclusive_os_que_estao_encostados(self):
        r=self.make();mob=dict(id=1,hostile=True,hp=100,position=(2.6,2.5))
        self.assertTrue(r.sem_combate)
        self.assertFalse(r.permite_combate(1,(2.5,2.5),mob))
        self.assertEqual(r.filtrar_mobs([mob],(2.5,2.5)),[])
