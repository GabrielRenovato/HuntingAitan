import unittest

from huntingaitan.combate.hunt_native import NOMES, especie_da_caca
from huntingaitan.combate.limpeza_local import LimpezaLocal
from huntingaitan.configuracao.perfil_hunt import validar
from huntingaitan.rotas.caminhos_alternados import MODOS


def mob(id_, x=1, **kw):
    return dict(id=id_, name='Banzul', template_id=1244, position=(x, 0),
                height=0, hp=100, hostile=True, **kw)


class LimpezaLocalTeste(unittest.TestCase):
    def test_mutante_e_dois_vizinhos_em_todos_os_circuitos_de_campo(self):
        for modo in MODOS | {'buto_trio'}:
            with self.subTest(circuito=modo):
                perfil=validar(dict(patrol_mode=modo, client_pid=20, client_hwnd=10,
                                    buffs_enabled=False, extra_buffs_enabled=False))
                principal=mob(1)
                principal.update(name=NOMES.get(perfil['target'], 'Batedor Hueron'),
                                 template_id=1378 if perfil['target']=='verit' else
                                 1377 if modo=='termes_penza_leste' else
                                 1391 if modo=='leopold_ancioes' else 999)
                lista=[principal, mob(2, 2), mob(3, 3), mob(4, 8)]
                principais={m['id'] for m in lista if especie_da_caca(m, perfil)}
                self.assertEqual(principais, {1})
                limpeza=LimpezaLocal()
                self.assertEqual(limpeza.atualizar_limpeza(lista, (0,0), {'height':0}, 0, principais), 'iniciada')
                self.assertEqual(limpeza.limpeza_ids, {1,2,3})
                # A morte do mutante não abandona os dois que ficaram ao lado.
                limpeza.atualizar_limpeza(lista[1:], (0,0), {'height':0}, 1, set())
                self.assertTrue(limpeza.permite_limpeza(lista[1], (0,0), {'height':0}))
                self.assertTrue(limpeza.permite_limpeza(lista[2], (0,0), {'height':0}))
                self.assertFalse(limpeza.permite_limpeza(lista[3], (0,0), {'height':0}))

    def test_nao_abre_grupo_sem_alvo_da_caca_proximo(self):
        limpeza=LimpezaLocal()
        self.assertIsNone(limpeza.atualizar_limpeza([mob(1), mob(2)], (0,0), {'height':0}, 0, {9}))
        self.assertIsNone(limpeza.limpeza_centro)

    def test_npc_morto_e_outro_andar_nao_entram(self):
        lista=[mob(1), mob(2, 2), mob(3), mob(4), mob(5)]
        lista[2]['hostile']=False
        lista[3]['hp']=0
        lista[4]['height']=4
        limpeza=LimpezaLocal()
        limpeza.atualizar_limpeza(lista, (0,0), {'height':0}, 0, {1})
        self.assertEqual(limpeza.limpeza_ids, {1,2})

    def test_grupo_nao_vira_perseguicao_encadeada(self):
        limpeza=LimpezaLocal()
        lista=[mob(1, 4), mob(2, 5)]
        limpeza.atualizar_limpeza(lista, (0,0), {'height':0}, 0, {1})
        lista[1]['position']=(7,0)
        limpeza.atualizar_limpeza(lista, (3,0), {'height':0}, 1, {1})
        self.assertFalse(limpeza.permite_limpeza(lista[1], (3,0), {'height':0}))
        limpeza.cancelar_limpeza()
        self.assertIsNone(limpeza.limpeza_centro)
        self.assertFalse(limpeza.limpeza_ids)
