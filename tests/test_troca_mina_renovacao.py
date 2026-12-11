"""Trocar um circuito com Liola pela Mina não pode impedir o início."""
import copy,unittest
from huntingaitan.configuracao.perfil_hunt import validar


class TrocaMinaTeste(unittest.TestCase):
    def perfil(self):
        return validar(dict(patrol_mode='termes_verit_leste',background_keys=True,client_pid=20,client_hwnd=10,
                            renew_giovanni=True,buffs_enabled=False,extra_buffs_enabled=False))

    def test_mina_agora_preserva_renovacao_sem_mudar_combate_ou_origem(self):
        anterior=self.perfil();antes=copy.deepcopy(anterior)
        pedido=dict(anterior,patrol_mode='mina_lenfer',mina_repeat=True)
        p=validar(pedido)
        self.assertTrue(p['renew_giovanni']);self.assertTrue(p['background_keys']);self.assertTrue(p['mina_repeat'])
        for campo in ['skills','items','reacoes','hp_keys','mp_keys','heal_enabled','heal_key','buff_keys','attack_key','return_key','client_pid','client_hwnd']:
            self.assertEqual(p[campo],anterior[campo],campo)
        self.assertEqual(anterior,antes);self.assertTrue(pedido['renew_giovanni'])

    def test_jardim_e_verit_continuam_com_renovacao(self):
        for mode in ['jardim_aereo','termes_verit_leste','termes_penza','cinzenta_croshu_trio']:
            with self.subTest(mode=mode):self.assertTrue(validar(dict(self.perfil(),patrol_mode=mode))['renew_giovanni'])

    def test_tipo_invalido_ainda_e_rejeitado_e_mina_sem_cliente_nao_e_liberada(self):
        with self.assertRaisesRegex(ValueError,'Giovanni invalida'):validar(dict(self.perfil(),patrol_mode='mina_lenfer',renew_giovanni='sim'))
        with self.assertRaisesRegex(ValueError,'selecione o personagem'):validar(dict(self.perfil(),patrol_mode='mina_lenfer',client_pid=0,client_hwnd=0))
