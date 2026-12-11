"""Retomada de Penza/Verit por cliente, sem enviar comandos ao jogo."""
import copy
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from huntingaitan.rotas.renovacao_termes import registrar_saida, origem_retomada, caminho_contexto
from huntingaitan.rotas.circuito_termes import plano
from huntingaitan.rotas.circuito_verit import plano_verit
from huntingaitan.rotas.circuito_verit_leste import plano_leste
from huntingaitan.rotas.circuito_verit_oeste import plano_oeste
from huntingaitan.rotas.retirada_penza import RetiradaPenza
from huntingaitan.rotas.renovacao_giovanni import BASE_SEGURA_TERMES
from huntingaitan.configuracao.perfil_hunt import DEFAULT, validar
from huntingaitan.rotas.ciclo_giovanni import CicloGiovanni

class RenovacaoTermesTests(unittest.TestCase):
    def perfis(self):
        for mode, route in [('termes_penza',plano()), ('termes_verit',plano_verit()), ('termes_verit_leste',plano_leste()), ('termes_verit_oeste',plano_oeste())]:
            profile = copy.deepcopy(DEFAULT)
            profile.update(patrol_mode=mode, base=route['pontos'][0]['pos'], client_pid=123,client_hwnd=456,
                           background_keys=True,renew_giovanni=True,return_key='f5',buffs_enabled=False,extra_buffs_enabled=False)
            yield profile

    def test_perfis_penza_e_ambos_verit_preservam_modo(self):
        for profile in self.perfis():
            self.assertEqual(validar(profile)['patrol_mode'], profile['patrol_mode'])

    def test_contexto_recuperado_apos_reabrir_por_cliente_e_circuito(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR':folder}):
            for profile in self.perfis():
                control = SimpleNamespace()
                position = profile['base']
                registrar_saida(profile,control,position,position,123)
                self.assertEqual(origem_retomada(profile,SimpleNamespace(),123),tuple(position))
                self.assertFalse(caminho_contexto(999).exists())
                other = dict(profile,client_hwnd=789,base=[0,0])
                with self.assertRaises(RuntimeError):origem_retomada(other,SimpleNamespace(),123)
            changed = dict(profile,patrol_mode='termes_penza',base=[0,0])
            with self.assertRaises(RuntimeError):origem_retomada(changed,SimpleNamespace(),123)

    def test_verit_retira_para_mesma_base_sem_usar_trajeto_penza(self):
        retirada = RetiradaPenza(direta=True)
        retirada.iniciar((2864,821))
        self.assertEqual(retirada.destino((2864,821))['destino'], BASE_SEGURA_TERMES)
        self.assertEqual(retirada.destino(BASE_SEGURA_TERMES)['estado'],'chegou')

    def test_retorno_reentra_no_setor_do_modo_selecionado_sem_esc_no_inventario(self):
        import numpy as np
        from huntingaitan.rotas import ciclo_giovanni as module
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR':folder}):
            for profile in self.perfis():
                dados = MagicMock(pid=123,hwnd=456)
                dados.estados_controle.return_value = {'active_skill_ids':[4960]}
                dados.snapshot.return_value={'player':{'position':(2681.4,683.4)}}
                cycle = CicloGiovanni(dados,MagicMock(),SimpleNamespace(),profile,MagicMock())
                cycle.abrir_mochila_dois=MagicMock(return_value={'aberto':True,'ponto':(182,24),'escala':1})
                cycle.ui = MagicMock()
                cycle.ui.achar.return_value = {'ponto':(182,24),'escala':1}
                for name in ('tecla','esperar','mover_cursor','confirmar_tooltip_retorno','clicar','aguardar_destino','caminhar'):
                    setattr(cycle,name,MagicMock())
                cycle.tela = MagicMock(return_value=np.zeros((480,640,3),dtype=np.uint8))
                with patch.object(module,'conferir_retorno',return_value={'id':4521,'serial':10}), patch.object(module.cv2,'imread',return_value=np.zeros((19,85),dtype=np.uint8)):
                    cycle.usar_retorno()
                cycle.tecla.assert_not_called()
                self.assertEqual(cycle.caminhar.call_args.args, (tuple(profile['base']),))
                self.assertEqual(cycle.caminhar.call_args.kwargs['radius'],8)
                expected=[((2821.,854.),), (tuple(profile['base']),)] if 'verit' in profile['patrol_mode'] else [(tuple(profile['base']),)]
                self.assertEqual([call.args for call in cycle.caminhar.call_args_list],expected)
                self.assertTrue(cycle.caminhar.call_args.kwargs['regiao'](profile['base']))
                self.assertFalse(cycle.caminhar.call_args.kwargs['regiao']((0,0)))
                self.assertEqual(profile['patrol_mode'], cycle.perfil['patrol_mode'])
                self.assertEqual(cycle.clicar.call_args.kwargs, {'button':'right'})

    def test_chegada_a_sete_unidades_libera_caca_sem_insistir_no_ponto(self):
        from huntingaitan.rotas import ciclo_giovanni as module
        cycle = object.__new__(CicloGiovanni)
        cycle.verificar = MagicMock(return_value={'position':(7,0)})
        cycle.motor = MagicMock()
        with patch.object(module,'NavegadorLocal') as nav:
            cycle.caminhar((0,0),radius=8,regiao=lambda pos:pos[0]>=0)
            nav.return_value.planejar.assert_not_called()
        cycle.motor.parar_movimento.assert_called_once()

    def test_proximo_mas_fora_do_circuito_nao_libera_caca(self):
        from huntingaitan.rotas import ciclo_giovanni as module
        cycle = object.__new__(CicloGiovanni)
        cycle.verificar = MagicMock(side_effect=[{'position':(7,0)},{'position':(0,0)}])
        cycle.motor = MagicMock()
        cycle.dados = MagicMock()
        cycle.dados.estados_controle.return_value = {}
        cycle.esperar = MagicMock()
        with patch.object(module,'NavegadorLocal') as nav:
            nav.return_value.planejar.return_value = {'estado':'andando','ponto':(0,0)}
            cycle.caminhar((0,0),radius=8,regiao=lambda pos:pos[0]<2)
            nav.return_value.planejar.assert_called_once()
        cycle.motor.mover_para.assert_called_once()

    def test_desvio_direita_obrigatorio_antes_da_base(self):
        retirada=RetiradaPenza(direta=True,via=((2821,854),))
        retirada.iniciar((2859,810))
        self.assertEqual(retirada.destino((2859,810))['destino'],(2821,854))
        self.assertEqual(retirada.destino((2800,800))['destino'],(2821,854))
        self.assertEqual(retirada.destino((2824,852))['destino'],BASE_SEGURA_TERMES)
        self.assertEqual(retirada.destino(BASE_SEGURA_TERMES)['estado'],'chegou')
