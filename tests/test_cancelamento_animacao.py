import unittest
from huntingaitan.combate.cancelamento_animacao import GatilhoAnimacao,Medidor,planos_padrao


class GatilhoTest(unittest.TestCase):
    def test_controle_nunca_cancela_e_sempre_pode_atacar(self):
        g=GatilhoAnimacao((5,6,7,8),{})
        self.assertTrue(g.observar(0.,5))
        self.assertFalse(g.deve_cancelar(5.));self.assertTrue(g.pode_atacar())

    def test_cancela_so_depois_do_atraso_contado_do_inicio_do_golpe(self):
        g=GatilhoAnimacao((5,6,7,8),{8:.3})
        g.observar(1.,8)
        self.assertFalse(g.deve_cancelar(1.29));self.assertTrue(g.deve_cancelar(1.3))

    def test_ataque_espera_o_w_do_golpe_atual(self):
        # Erro da versão anterior: o próximo normal saía antes do W e o W cortava o golpe novo.
        g=GatilhoAnimacao((5,6,7,8),{8:.3})
        g.observar(0.,8);self.assertFalse(g.pode_atacar())
        g.marcar_cancelado();self.assertTrue(g.pode_atacar());self.assertFalse(g.deve_cancelar(1.))

    def test_golpe_sem_atraso_nao_bloqueia_ataque(self):
        g=GatilhoAnimacao((5,6,7,8),{8:.3})
        g.observar(0.,5);self.assertTrue(g.pode_atacar());self.assertFalse(g.deve_cancelar(9.))

    def test_mesma_animacao_nao_reinicia_relogio(self):
        g=GatilhoAnimacao((5,6,7,8),{8:.3})
        g.observar(0.,8);self.assertFalse(g.observar(.2,8))
        self.assertTrue(g.deve_cancelar(.3))

    def test_novo_golpe_rearma_depois_de_cancelar(self):
        g=GatilhoAnimacao((5,6,7,8),{g:.25 for g in (5,6,7,8)})
        g.observar(0.,5);g.marcar_cancelado()
        self.assertFalse(g.observar(.3,4))  # andar não é golpe
        self.assertTrue(g.observar(.35,6));self.assertTrue(g.deve_cancelar(.6))

    def test_atraso_fora_dos_golpes_e_recusado(self):
        with self.assertRaises(ValueError):GatilhoAnimacao((5,6),{9:.1})


class MedidorTest(unittest.TestCase):
    def test_conta_dano_so_no_tempo_valido(self):
        m=Medidor()
        m.amostra(0.,1,1000);m.amostra(1.,1,900);m.pausar()
        m.amostra(5.,1,800)  # retomada: queda durante a pausa não conta
        m.amostra(6.,1,700)
        r=m.resumo();self.assertEqual(r['tempo_s'],2.);self.assertEqual(r['dano'],200);self.assertEqual(r['dano_s'],100.)

    def test_troca_de_alvo_nao_vira_dano(self):
        m=Medidor();m.amostra(0.,1,100);m.amostra(1.,2,5000);m.amostra(2.,2,4000)
        self.assertEqual(m.resumo()['dano'],1000)

    def test_duracao_por_golpe_ignora_intervalo_que_atravessa_pausa(self):
        m=Medidor();m.golpe(0.,5);m.golpe(.6,6);m.pausar();m.golpe(9.,7);m.golpe(9.6,8)
        self.assertEqual(m.resumo()['duracao_golpe_ms'],{'5':600,'7':600})


class PlanosTest(unittest.TestCase):
    def test_controle_entre_cada_candidato(self):
        planos=planos_padrao((5,6,7,8))
        self.assertEqual(planos[0][0],'controle');self.assertEqual(planos[-1][0],'controle')
        for a,b in zip(planos,planos[1:]):self.assertTrue('controle' in (a[0],b[0]))
        self.assertEqual(dict(planos)['final_700'],{8:.7})
        self.assertEqual([m for m,_ in planos if m!='controle'],['final_500','final_600','final_700','final_800'])
        todos=planos_padrao((5,6,7,8),atrasos_final=(),atrasos_todos=(.25,))
        self.assertEqual(dict(todos)['todos_250'],{5:.25,6:.25,7:.25,8:.25})



class CompararTest(unittest.TestCase):
    def test_ganho_contra_media_dos_controles_vizinhos(self):
        import importlib.util,pathlib
        caminho=pathlib.Path(__file__).resolve().parents[1]/'tools/calibrar_cancelamento_animacao.py'
        spec=importlib.util.spec_from_file_location('calibrar_cancelamento_animacao',caminho);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        def b(modo,dano,golpes):return dict(modo=modo,resumo=dict(dano_s=dano,golpes_s=golpes,ws=0,ws_confirmados=0))
        c=mod.comparar([b('controle',1000,1.),b('final_250',1300,1.3),b('controle',1000,1.2)])
        self.assertEqual(len(c),1);self.assertEqual(c[0]['ganho_dano_pct'],30.);self.assertEqual(c[0]['controle_dano_s'],1000.)
        self.assertAlmostEqual(c[0]['ganho_golpes_pct'],18.2)


if __name__=='__main__':unittest.main()
