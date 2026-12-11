import copy
import math
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT, validar
from huntingaitan.rotas.circuito_butos import CircuitoButos, plano_butos, dentro_butos
from huntingaitan.rotas.renovacao_termes import base_segura, dentro_circuito, registrar_saida, origem_retomada
from huntingaitan.combate.hunt_native import alvo_permitido
from huntingaitan.combate.selecao_regional import troca_direta_ativa


class CircuitoButosTeste(unittest.TestCase):
    def perfil(self):
        return validar(dict(patrol_mode='cinzenta_buto_todos', background_keys=True,
                            renew_giovanni=True, buffs_enabled=False, extra_buffs_enabled=False,
                            client_pid=55, client_hwnd=66))

    def test_cadastro_completo_fechado_e_retirada_de_cada_ponto(self):
        d = plano_butos()
        self.assertEqual({p['id'] for p in d['pontos']}, set(range(1, 11)))
        self.assertEqual(len(d['trechos']), 10)
        self.assertEqual({t['de'] for t in d['retiradas']}, set(range(1, 11)))
        for t in d['retiradas']:
            self.assertLessEqual(math.dist(t['caminho'][-1], d['base_segura']), 4)
        for t in d['trechos']:
            self.assertTrue(all(dentro_butos(p) for p in t['caminho']))

    def test_modo_preserva_skills_e_nao_muda_grupo_antigo(self):
        p = self.perfil()
        self.assertEqual((p['target'], p['radius'], p['base']), ('buto', 50, [2715,1287]))
        self.assertEqual(p['skills'], DEFAULT['skills'])
        self.assertEqual(validar(dict(patrol_mode='buto_trio'))['radius'], 30)
        self.assertTrue(troca_direta_ativa(p['patrol_mode'], True))

    def test_somente_butos_vivos_na_rota(self):
        p = self.perfil()
        for v in plano_butos()['pontos']:
            pl = dict(position=v['pos'], height=0)
            alvo = dict(position=v['pos'], height=0, hostile=True, hp=10, name='Buto Mutante')
            self.assertTrue(alvo_permitido(alvo, pl, p['base'], p))
            self.assertFalse(alvo_permitido(dict(alvo, name='Croshu Mutante das Cinzas'), pl, p['base'], p))
            self.assertFalse(alvo_permitido(dict(alvo, hp=0), pl, p['base'], p))

    def test_contexto_retorna_ao_mesmo_cliente_e_circuito(self):
        p = self.perfil()
        c = SimpleNamespace()
        pos = plano_butos()['pontos'][3]['pos']
        with tempfile.TemporaryDirectory() as pasta, patch.dict('os.environ', AIKA_DATA_DIR=pasta):
            self.assertTrue(dentro_circuito(p['patrol_mode'], pos))
            self.assertEqual(base_segura(p), (2641,1394))
            registrar_saida(p, c, pos, base_segura(p), 55)
            self.assertEqual(origem_retomada(p, c, 55), tuple(pos))
            outro = dict(p, client_hwnd=99)
            self.assertEqual(origem_retomada(outro, c, 55), tuple(p['base']))

    def test_migra_perfil_antigo_sem_apagar_bases_personalizadas(self):
        p = self.perfil()
        p['giovanni_safe_points'] = {'cinzenta_croshu_trio':[2645,1390]}
        migrado = validar(p)
        self.assertEqual(migrado['giovanni_safe_points']['cinzenta_croshu_trio'], [2645,1390])
        self.assertEqual(base_segura(migrado), (2641,1394))
