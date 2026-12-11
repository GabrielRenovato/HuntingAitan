import unittest
from unittest.mock import Mock
from huntingaitan.combate.hunt_native import ProgressoNativo,observador_navegacao
from huntingaitan.rotas.recuperacao_jardim import RecuperacaoJardim

class FluidezJardimTeste(unittest.TestCase):
    def progresso(self):
        return ProgressoNativo(dict(ref=100,id=2076,name='Assassino do Jardim Celeste',hp=7902,position=(3413,3279)),0.)

    def test_aproximacao_nao_recalcula_rota_inteira_da_dg(self):
        circuito=Mock();percurso=Mock()
        self.assertIsNone(observador_navegacao(None,circuito,True,('mob',2076)))
        self.assertIsNone(observador_navegacao(percurso,circuito,True,('recuperar_ataque',2076)))
        self.assertIs(observador_navegacao(None,circuito,True,('circuito',1)),circuito)

    def test_retomada_apos_morte_aceita_observacao_neutra_do_motor(self):
        from huntingaitan.rotas.retomada_morte import RotaRetomada
        rota=RotaRetomada.__new__(RotaRetomada)
        observador=observador_navegacao(rota,None,False,('circuito','retomada',0))
        self.assertIs(observador,rota)
        self.assertFalse(observador.observar_navegacao((2681,683),0.,dict(estado='andando')))

    def test_alvo_distante_parado_no_log_expira_em_8s_sem_falso_abate(self):
        p=self.progresso()
        for t in (0,2.7,5.4):self.assertFalse(p.aproximacao_estagnada(t,11.25))
        self.assertTrue(p.aproximacao_estagnada(8.1,11.25))
        self.assertEqual(p.hp,7902);self.assertEqual(p.leituras_zero,0)

    def test_deslocamento_real_renova_prazo(self):
        p=self.progresso()
        for t,dist in ((0,20),(7,18),(14,16),(21,14)):
            self.assertFalse(p.aproximacao_estagnada(t,dist))

    def test_stun_ou_pausa_explicita_nao_consume_prazo(self):
        p=self.progresso();p.aproximacao_estagnada(0,11.25)
        p.pausar_tempos(30)
        self.assertFalse(p.aproximacao_estagnada(35,11.25))

    def test_chegada_ao_alcance_reinicia_proxima_aproximacao(self):
        p=self.progresso();p.aproximacao_estagnada(0,11)
        self.assertFalse(p.aproximacao_estagnada(7,2.3))
        self.assertFalse(p.aproximacao_estagnada(30,11))

    def test_navegacao_lenta_nao_zera_contador_de_bloqueio(self):
        r=RecuperacaoJardim((3402,3279));c=Mock()
        for t in range(0,30,3):r.observar(c,(3402,3279),t,dict(estado='aguardar_grade'))
        self.assertTrue(r.reiniciar)

if __name__=='__main__':unittest.main()
