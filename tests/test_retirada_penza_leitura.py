"""Retirada valida Bless/Mass Bless, ausencia inicial e perda posterior."""
import unittest
from huntingaitan.rotas.retirada_penza import RetiradaPenza, EFEITOS_BENCAO

class LeituraRetiradaTests(unittest.TestCase):
    def setUp(self):
        self.agora=0.
        self.monitor=RetiradaPenza(relogio=lambda:self.agora)

    def test_mass_bless_ativo_nao_dispara(self):
        for self.agora in range(100):
            self.assertFalse(self.monitor.observar([207,4960,8185,8645]))

    def test_todos_niveis_bless_sao_reconhecidos(self):
        for effect in EFEITOS_BENCAO:
            self.assertFalse(self.monitor.observar([effect]))
            self.assertEqual(self.monitor.bencao.estado,'presente')

    def test_sem_bencao_no_inicio_dispara_apos_confirmacao(self):
        self.assertFalse(self.monitor.observar([6648,9001]))
        self.agora=1
        self.assertFalse(self.monitor.observar([6648,9001]))
        self.agora=5
        self.assertTrue(self.monitor.observar([6648,9001]))
        self.assertEqual(self.monitor.bencao.estado,'ausente_desde_inicio')

    def test_giovanni_nao_substitui_mass_bless(self):
        for self.agora in range(6):
            result=self.monitor.observar([8500,8501,9607])
        self.assertTrue(result)

    def test_perda_confirmada_preserva_protecao(self):
        self.monitor.observar([4960])
        self.agora=10
        self.assertFalse(self.monitor.observar([]))
        self.agora=10.5
        self.assertFalse(self.monitor.observar([]))
        self.agora=11
        self.assertTrue(self.monitor.observar([]))

    def test_leitura_indisponivel_interrompe_confirmacao(self):
        self.monitor.observar([4960])
        self.agora=10
        self.monitor.observar([])
        self.agora=11
        self.monitor.observar([])
        self.assertFalse(self.monitor.observar(None))
        self.agora=20
        self.assertFalse(self.monitor.observar([]))

    def test_buff_reapareceu_cancela_ausencias(self):
        self.monitor.observar([4960])
        self.agora=10
        self.monitor.observar([])
        self.agora=11
        self.assertFalse(self.monitor.observar([4960]))
        self.assertFalse(self.monitor.observar([]))
