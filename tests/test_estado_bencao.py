import unittest
from huntingaitan.rotas.estado_bencao import EstadoBencao


class EstadoBencaoTests(unittest.TestCase):
    def setUp(self):
        self.agora = 0.

    def monitor(self, ids=(123,)):
        return EstadoBencao(ids, relogio=lambda: self.agora)

    def test_ausencia_inicial_confirmada_dispara_sem_presenca_previa(self):
        m = self.monitor()
        self.assertFalse(m.observar([]))
        self.agora = 1
        self.assertFalse(m.observar([]))
        self.agora = 5
        self.assertTrue(m.observar([]))
        self.assertEqual(m.estado, 'ausente_desde_inicio')

    def test_presente_no_inicio_nao_dispara(self):
        m = self.monitor()
        for self.agora in range(20):
            self.assertFalse(m.observar([123, 456]))

    def test_perda_durante_sessao(self):
        m = self.monitor()
        m.observar([123])
        self.agora = 10
        self.assertFalse(m.observar([]))
        self.agora = 10.5
        self.assertFalse(m.observar([]))
        self.agora = 11
        self.assertTrue(m.observar([]))
        self.assertEqual(m.estado, 'expirou')

    def test_ids_nao_identificados_nao_fingem_ausencia(self):
        m = self.monitor(())
        for self.agora in range(100):
            self.assertFalse(m.observar([]))
        self.assertEqual(m.estado, 'identificacao_pendente')

    def test_leitura_indisponivel_cancela_confirmacao(self):
        m = self.monitor()
        m.observar([123])
        self.agora = 10
        m.observar([])
        self.agora = 11
        m.observar([])
        m.observar(None)
        self.agora = 20
        self.assertFalse(m.observar([]))

    def test_reaplicacao_interrompe_ausencia(self):
        m = self.monitor()
        m.observar([123])
        self.agora = 10
        m.observar([])
        self.agora = 11
        m.observar([123])
        self.assertFalse(m.observar([]))
