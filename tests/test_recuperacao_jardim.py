import math,unittest,threading
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from tests.test_navegacao_grade import grade
from huntingaitan.rotas.jardim_aereo import JardimAereo
from huntingaitan.rotas.recuperacao_jardim import RecuperacaoJardim
from huntingaitan.rotas.navegador_local import NavegadorLocal
from huntingaitan.rotas.ciclo_jardim import CicloJardim
from huntingaitan.configuracao.perfil_hunt import DEFAULT


def circuito():
    j=JardimAereo.__new__(JardimAereo);pos=(4.5,9.5)
    j.grade_terreno=grade(50,20);j.recuperacao=RecuperacaoJardim(pos)
    j.pontos=[dict(pos=(40.5,9.5),id='antes_shiraz')];j.revisao=0
    j.trechos=[dict(caminho=[])];j.adotar_rota(j.grade_terreno,j.grade_terreno.caminho(pos,(40.5,9.5)),pos)
    return j,pos


class RecuperacaoTeste(unittest.TestCase):
    def test_colisao_na_aproximacao_persiste_em_nova_grade_sem_recalcular_objetivo(self):
        j,pos=circuito();original=j.rota_planejada[:];revisao=j.revisao
        a=j.grade.celula(pos);b=(a[0]+1,a[1]);janela=replace(j.grade,canto=(2,0))
        self.assertTrue(j.registrar_passagem_bloqueada(j.grade,(a,b),pos,0))
        self.assertFalse(j.grade.passagem(a,b));self.assertFalse(j.grade.passagem(b,a))
        self.assertTrue(j.grade.livre(a));self.assertTrue(j.grade.livre(b))
        nova=j.aplicar_grade(janela,pos)
        self.assertFalse(nova.passagem(a,b))
        self.assertEqual(j.rota_planejada,original);self.assertEqual(j.revisao,revisao)
        self.assertIsNone(j.custo_origem)
        rota=nova.caminho(pos,(40.5,9.5))
        self.assertTrue(rota)
        self.assertTrue(all(nova.passagem(nova.celula(x),nova.celula(y)) for x,y in zip(rota,rota[1:])))

    def test_quatro_colisoes_proximas_sem_abate_disparam_recuperacao_do_ciclo(self):
        j,pos=circuito()
        for tempo,desvio in [(0,0),(5,1),(10,2),(16,3)]:
            j.registrar_passagem_bloqueada(j.grade,((4+desvio,9),(5+desvio,9)),pos,tempo)
        self.assertTrue(j.recuperacao.reiniciar)
        # Recomeçar uma entrada não herda colisões transitórias da instância antiga.
        outra=RecuperacaoJardim(pos)
        self.assertFalse(outra.reiniciar);self.assertFalse(outra.passagens)

    def test_bloqueio_sobrevive_ao_cache_de_vinte_segundos_e_troca_de_alvo(self):
        j,pos=circuito();a=j.grade.celula(pos);b=(a[0]+1,a[1])
        j.registrar_passagem_bloqueada(j.grade,(a,b),pos,0)
        nav=NavegadorLocal(leitor=lambda dados,origem:j.aplicar_grade(j.grade_terreno,origem))
        for instante,alvo in [(0,10),(31,20)]:
            resultado=nav.planejar(None,pos,90,(12.5,9.5),('mob',alvo),instante,controle_interno=True)
            self.assertEqual(resultado['estado'],'andando')
            self.assertFalse(nav.grade.passagem(a,b))
            self.assertTrue(all(nav.grade.passagem(nav.grade.celula(x),nav.grade.celula(y)) for x,y in zip(nav.rota,nav.rota[1:])))

    def test_abate_progresso_e_intervalos_distantes_nao_sao_travamento_continuo(self):
        for caso in ['abate','avanco','intervalo']:
            with self.subTest(caso=caso):
                j,pos=circuito()
                for i,t in enumerate([0,5,10]):j.registrar_passagem_bloqueada(j.grade,((4+i,9),(5+i,9)),pos,t)
                if caso=='abate':j.recuperacao.abate_confirmado()
                proxima=(25,9) if caso=='avanco' else pos
                tempo=100 if caso=='intervalo' else 16
                j.registrar_passagem_bloqueada(j.grade,((10,9),(11,9)),proxima,tempo)
                self.assertFalse(j.recuperacao.reiniciar)
                self.assertEqual(len(j.recuperacao.colisoes_locais),1)
                self.assertEqual(len(j.recuperacao.passagens),8)

    def test_mesma_passagem_e_dado_invalido_nao_inventam_novas_colisoes(self):
        j,pos=circuito();g=j.grade
        for t in [0,5,10,20]:j.registrar_passagem_bloqueada(g,((4,9),(5,9)),pos,t)
        self.assertFalse(j.recuperacao.registrar_passagem(g,((4,9),(4,9)),pos,30))
        self.assertFalse(j.recuperacao.registrar_passagem(g,((-1,9),(0,9)),pos,30))
        self.assertEqual(len(j.recuperacao.colisoes_locais),1)
        self.assertFalse(j.recuperacao.reiniciar)

    def test_aresta_do_log_nao_reaparece_apos_janela_local_com_outra_origem(self):
        j,pos=circuito()
        # Mesma região da falha do Domination; índices mudam com a janela.
        global_=replace(grade(50,30),origem=(3460,3270))
        pos=(3482.5,3292.5);a=global_.celula(pos);b=(a[0]+1,a[1]+1)
        j.recuperacao.registrar_passagem(global_,(a,b),pos,0)
        local=replace(grade(35,30),origem=(3470,3270))
        aplicada=j.recuperacao.aplicar(local,pos)
        inicio=local.celula(pos);fim=local.celula(global_.mundo(b))
        self.assertFalse(aplicada.passagem(inicio,fim))
        self.assertTrue(aplicada.livre(inicio))

    def test_duas_falhas_sem_deslocamento_geram_passagens_diferentes(self):
        j,pos=circuito();original=j.rota_planejada[:]
        j.observar_navegacao(pos,0,dict(estado='andando',w=True))
        self.assertTrue(j.observar_navegacao(pos,1,dict(estado='bloqueado',ponto=(12.5,9.5))))
        primeira=j.recuperacao.bloqueios.copy();self.assertTrue(primeira)
        self.assertNotEqual(original,j.rota_planejada)
        alvo=j.grade.proximo(pos,j.rota_planejada,4)
        self.assertTrue(j.observar_navegacao(pos,2,dict(estado='bloqueado',ponto=alvo)))
        self.assertGreater(len(j.recuperacao.bloqueios),len(primeira))
        self.assertTrue(all(tuple(map(math.floor,p)) not in j.recuperacao.bloqueios for p in j.rota_planejada))
        self.assertTrue(j.grade.livre(j.grade.celula(pos)))

    def test_quina_sem_w_recupera_sem_ficar_aguardando_para_sempre(self):
        j,pos=circuito();plano=dict(estado='andando',w=False,giro=None,ponto=(12.5,9.5))
        for t in (0,1,1.49):self.assertFalse(j.observar_navegacao(pos,t,plano))
        self.assertTrue(j.observar_navegacao(pos,1.5,plano))

    def test_pausa_para_luta_nao_conta_no_prazo_da_recuperacao(self):
        j,pos=circuito()
        for t in range(10):j.observar_navegacao(pos,t,dict(estado='aguardar_grade'))
        j.observar_navegacao(pos,100,dict(estado='aguardar_grade'))
        self.assertFalse(j.recuperacao.reiniciar)
        for t in range(101,126):j.observar_navegacao(pos,t,dict(estado='aguardar_grade'))
        self.assertTrue(j.recuperacao.reiniciar)

    def test_bloqueio_persistente_sai_sem_contar_trecho_e_sem_encerrar_ciclo(self):
        c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
        def motor(p,e,c):e(dict(event='jardim_reset'))
        sair=Mock(return_value=True)
        ciclo=CicloJardim(DEFAULT,c,lambda e:None,lambda:dict(position=(3351,3295),hp=1),motor,sair,Mock())
        ciclo.passo();self.assertEqual(ciclo.etapa,'jardim_corrigir_entrada');self.assertEqual(ciclo.trechos,0)
        ciclo.passo();sair.assert_called_once();self.assertEqual(ciclo.etapa,'jardim_retornar');self.assertFalse(c.stop.is_set())

    def test_duas_posicoes_reais_do_log_tem_rota_e_abandonam_celula_que_falhou(self):
        raiz=Path(r'C:\GoLevel\AikaOnline')
        if not raiz.exists():self.skipTest('Arquivos locais do cliente indisponiveis')
        for pos,alvo in [((3511.3,3268.43),(3511.5,3270.5)),((3689.13,3307.15),(3688.5,3303.5))]:
            with self.subTest(pos=pos):
                j=JardimAereo(pos);j.conferir(raiz)
                j.observar_navegacao(pos,0,dict(estado='andando',w=True))
                self.assertTrue(j.observar_navegacao(pos,1,dict(estado='bloqueado',ponto=alvo)))
                self.assertTrue(j.recuperacao.bloqueios)
                self.assertTrue(all(tuple(map(math.floor,p)) not in j.recuperacao.bloqueios for p in j.rota_planejada))
                self.assertTrue(all(j.grade.passagem(j.grade.celula(a),j.grade.celula(b)) for a,b in zip(j.rota_planejada,j.rota_planejada[1:])))

if __name__=='__main__':unittest.main()
