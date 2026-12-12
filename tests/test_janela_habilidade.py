import struct,unittest
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.contrato_cliente import HASH_2511,HASH_MULTI
from tests.test_entrada_motor import PonteFake,DadosFake
from tests.test_segundo_plano import User32
from huntingaitan.entrada.entrada_motor import EntradaMotor

BASE=0x400000;CENA=0x10000000;RELOGIO=0x20000000

def leitor(sha,agora,ultimo):
    d=DadosInternos.__new__(DadosInternos);d.base=BASE;d.sha256=sha;d.layout=dict(active_scene_rva=0x2b9fdd4)
    mem={BASE+0x2b9fdd4:CENA,BASE+0x2e2b0bc:RELOGIO,RELOGIO+0x84:agora,CENA+0xd8dc0:ultimo}
    d.read=lambda a,n:struct.pack('<I',mem[a])
    return d

class JanelaDoCliente(unittest.TestCase):
    def test_trava_de_500ms_apos_ultimo_golpe(self):
        self.assertAlmostEqual(leitor(HASH_2511,10_200,10_000).espera_habilidade(),.3)
        self.assertEqual(leitor(HASH_2511,10_500,10_000).espera_habilidade(),0.)
        self.assertEqual(leitor(HASH_2511,12_000,10_000).espera_habilidade(),0.)
    def test_versao_sem_relogio_ou_valor_incoerente_nao_bloqueia(self):
        self.assertIsNone(leitor(HASH_MULTI,10_200,10_000).espera_habilidade())
        self.assertIsNone(leitor(HASH_2511,10_000,10_200).espera_habilidade())

class EntradaEsperaJanela(unittest.TestCase):
    def criar(self):
        u=User32();d=DadosFake();e=EntradaMotor(10,20,u);e.conectar(d,PonteFake);return e,d,u
    def test_trava_fechada_nao_envia_nem_conta_recusa(self):
        e,d,u=self.criar();d.espera_habilidade=lambda:.2
        self.assertFalse(e.keyDown('f4'));self.assertFalse(e.ponte.acoes)
        self.assertEqual(e.ultima_resposta['motivo'],'janela_do_cliente');self.assertEqual(e.ultima_resposta['espera'],.2)
        d.espera_habilidade=lambda:0.
        self.assertTrue(e.keyDown('f4'));self.assertEqual(e.ponte.acoes,[('skill',1088)])
    def test_trava_que_nunca_abre_nao_trava_a_caca(self):
        from unittest import mock
        e,d,u=self.criar();d.espera_habilidade=lambda:.2;t=[100.]
        with mock.patch('time.monotonic',lambda:t[0]):
            self.assertFalse(e.keyDown('f4'));t[0]=101.9;self.assertFalse(e.keyDown('f4'))
            t[0]=102.1;self.assertTrue(e.keyDown('f4'))
        self.assertEqual(e.ponte.acoes,[('skill',1088)])

if __name__=='__main__':unittest.main()
