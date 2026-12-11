"""O grupo de 2749/876 não invade os sete Verits nem perde a retomada."""
import math
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from huntingaitan.rotas.circuito_verit_oeste import CircuitoVeritOeste, plano_oeste, dentro_oeste
from huntingaitan.rotas.circuito_verit_leste import plano_leste
from huntingaitan.rotas.circuito_verit import plano_verit
from huntingaitan.rotas.renovacao_termes import registrar_saida, origem_retomada, base_segura
from huntingaitan.rotas.renovacao_giovanni import BASE_SEGURA_TERMES
from huntingaitan.rotas.recuperacao_morte import destino_retomada
from huntingaitan.configuracao.perfil_hunt import validar, DEFAULT
from huntingaitan.combate.hunt_native import alvo_permitido
from huntingaitan.combate.selecao_regional import troca_direta_ativa


class CircuitoOesteTeste(unittest.TestCase):
    def perfil(self):
        return validar(dict(patrol_mode='termes_verit_oeste',background_keys=True,
            renew_giovanni=True,client_pid=55,client_hwnd=66,buffs_enabled=False,extra_buffs_enabled=False))

    def test_oito_pontos_sem_sobreposicao_com_os_sete(self):
        d=plano_oeste();ids={p['id'] for p in d['pontos']}
        self.assertEqual(ids,{1,2,3,4,5,18,19,20})
        self.assertTrue(ids.isdisjoint({p['id'] for p in plano_leste()['pontos']}))
        self.assertEqual(set(d['excluidos_leste']),{p['id'] for p in plano_leste()['pontos']})
        self.assertEqual(len(plano_verit()['pontos']),8)
        for p in d['pontos']:self.assertLessEqual(math.dist(p['pos'],(2749,876)),100)
        self.assertEqual(len(d['trechos']),8)
        for i,t in enumerate(d['trechos']):
            self.assertLessEqual(math.dist(t['caminho'][0],d['pontos'][i]['pos']),1)
            self.assertLessEqual(math.dist(t['caminho'][-1],d['pontos'][(i+1)%8]['pos']),1)
            self.assertTrue(all(dentro_oeste(p) for p in t['caminho']))
            self.assertTrue(all(math.dist(a,b)<=math.sqrt(2)+1e-6 for a,b in zip(t['caminho'],t['caminho'][1:])))

    def test_entrada_na_coordenada_enviada_e_em_cada_trecho(self):
        self.assertTrue(dentro_oeste((2749,876)))
        CircuitoVeritOeste((2749,876))
        for t in plano_oeste()['trechos']:
            pos=t['caminho'][len(t['caminho'])//2]
            self.assertEqual(CircuitoVeritOeste(pos).trechos[CircuitoVeritOeste(pos).trecho]['ate'],t['ate'])
        for p in plano_leste()['pontos']:
            self.assertFalse(dentro_oeste(p['pos']))
            with self.assertRaises(RuntimeError):CircuitoVeritOeste(p['pos'])

    def test_duas_voltas_fecham_sem_pular_paradas(self):
        d=plano_oeste();c=CircuitoVeritOeste(d['pontos'][0]['pos']);agora=0
        for _ in range(2):
            for t in d['trechos']:
                pos=t['caminho'][-1]
                self.assertEqual(c.destino(pos,agora)['estado'],'aguardar')
                c.destino(pos,agora+5);agora+=6
        self.assertEqual(c.voltas,2)

    def test_leituras_recentes_permitem_seguir_sem_parada_em_ponto_vazio(self):
        c=CircuitoVeritOeste(plano_oeste()['pontos'][0]['pos']);c.inteligente=True
        fim=c.trechos[0]['caminho'][-1]
        c.observar([],fim,1);c.observar([],fim,1.1)
        self.assertEqual(c.destino(fim,1.1)['estado'],'andar')
        self.assertEqual(c.trecho,1)

    def test_filtro_somente_mutantes_vivos_do_oeste(self):
        perfil=self.perfil()
        for p in plano_oeste()['pontos']:
            player=dict(position=p['pos'],height=0)
            mob=dict(position=p['pos'],height=0,hp=100,hostile=True,name='Verit Mutante')
            self.assertTrue(alvo_permitido(mob,player,perfil['base'],perfil))
            for campos in (dict(name='Verit'),dict(name='Penza Poderosa Mutante'),dict(hp=0),dict(hostile=False)):
                self.assertFalse(alvo_permitido(dict(mob,**campos),player,perfil['base'],perfil))
        for p in plano_leste()['pontos']:
            pl=dict(position=p['pos'],height=0)
            mob=dict(position=p['pos'],height=0,hp=100,hostile=True,name='Verit Mutante')
            self.assertFalse(alvo_permitido(mob,pl,perfil['base'],perfil))

    def test_renovacao_e_revivencia_preservam_rota_e_perfil(self):
        perfil=self.perfil();ctrl=SimpleNamespace();pos=plano_oeste()['pontos'][2]['pos']
        self.assertEqual((perfil['base'],perfil['radius'],perfil['target']),([2749,876],50,'verit'))
        self.assertEqual(perfil['skills'],DEFAULT['skills'])
        self.assertTrue(troca_direta_ativa(perfil['patrol_mode'],True))
        self.assertEqual(base_segura(perfil),BASE_SEGURA_TERMES)
        with tempfile.TemporaryDirectory() as pasta,patch.dict(os.environ,AIKA_DATA_DIR=pasta):
            registrar_saida(perfil,ctrl,pos,perfil['base'],55)
            self.assertEqual(origem_retomada(perfil,SimpleNamespace(),55),tuple(pos))
        self.assertEqual(destino_retomada(perfil,pos),tuple(pos))

    def test_motor_percorre_mata_e_retoma_no_novo_modo(self):
        from tests.test_circuito_verit import CircuitoVeritTeste
        eventos,navs,inputs,hp=CircuitoVeritTeste().motor(modo='termes_verit_oeste')
        self.assertEqual(hp,0)
        self.assertTrue(any('oito pontos' in e.get('message','') for e in eventos))
        self.assertTrue(any(vida==0 for _,_,vida in navs))
        self.assertEqual(sum(k=='tab' for _,k,_ in inputs),1)

    def test_motor_nao_pula_trecho_bloqueado_no_oeste(self):
        from tests.test_circuito_verit import CircuitoVeritTeste
        eventos,navs,inputs,hp=CircuitoVeritTeste().motor(bloqueado=True,modo='termes_verit_oeste')
        self.assertTrue(navs)
        self.assertEqual(len({d for _,d,_ in navs}),1)
        self.assertEqual(inputs,[])
