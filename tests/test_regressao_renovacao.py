"""Regressões dos perfis reais, sem captura ou comandos no jogo."""
import copy
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from huntingaitan.configuracao.perfil_hunt import DEFAULT, validar
from huntingaitan.rotas.renovacao_termes import dentro_circuito, origem_retomada, registrar_saida
from huntingaitan.rotas.validacao_menu_npc import GuardaMenuNPC, MenuNPCInterrompido
from huntingaitan.rotas.ciclo_giovanni import CicloGiovanni


class RetornoTeste(unittest.TestCase):
    def perfil(self,base):
        return dict(copy.deepcopy(DEFAULT),patrol_mode='termes_verit_leste',base=base,
                    client_pid=123,client_hwnd=456,background_keys=True,renew_giovanni=True,
                    buffs_enabled=False,extra_buffs_enabled=False)

    def test_base_antiga_de_outro_circuito_sem_contexto_tem_destino_valido(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            for base in ([679,2677],[2882,1154]):
                p=self.perfil(base)
                destino=origem_retomada(p,SimpleNamespace(),123)
                self.assertTrue(dentro_circuito(p['patrol_mode'],destino))
                self.assertNotEqual(destino,tuple(base))
                self.assertEqual(p['base'],base)

    def test_contexto_real_tem_prioridade_sobre_base_incompativel(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            p=self.perfil([679,2677])
            registrar_saida(p,SimpleNamespace(),(2889,794),(2682,676),123)
            self.assertEqual(origem_retomada(p,SimpleNamespace(),123),(2889,794))

    def test_entradas_dos_circuitos_pertencem_ao_proprio_modo(self):
        from huntingaitan.rotas.renovacao_termes import MODOS,base_retomada
        for mode in sorted(MODOS):
            with self.subTest(mode=mode):
                p=dict(self.perfil([0,0]),patrol_mode=mode)
                self.assertTrue(dentro_circuito(mode,base_retomada(p)))

    def test_validacao_corrige_somente_base_incompativel_e_preserva_skills(self):
        p=self.perfil([679,2677]);novo=validar(p)
        self.assertTrue(dentro_circuito(p['patrol_mode'],novo['base']))
        self.assertEqual(novo['skills'],p['skills'])
        p['base']=[2889,794]
        self.assertEqual(validar(p)['base'],p['base'])

    def test_destino_invalido_bloqueia_antes_de_comprar_ou_abrir_captura(self):
        from huntingaitan.rotas import ciclo_giovanni as c
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            p=self.perfil([679,2677]);ctrl=SimpleNamespace(giovanni_resume_context={
                'mode':p['patrol_mode'],'hwnd':456,'position':[0,0]})
            cycle=CicloGiovanni(SimpleNamespace(pid=123,hwnd=456),Mock(),ctrl,p,Mock())
            cycle.comprar=Mock();cycle.confirmar_compra_pendente=Mock()
            with patch.object(c,'CapturaJanela') as cap:
                with self.assertRaisesRegex(RuntimeError,'Setor de retomada'):cycle.executar()
                cap.assert_not_called()
            cycle.comprar.assert_not_called()


class CapturaMenuTeste(unittest.TestCase):
    def guarda(self):
        cap=SimpleNamespace(capturar=Mock(side_effect=RuntimeError('sem quadro novo')))
        return GuardaMenuNPC(cap,Mock(),Mock(),Mock(return_value=False),Mock(),Mock(),Mock())

    def test_conferencia_nativa_sem_interrupcao_dispensa_captura(self):
        g=self.guarda()
        self.assertIsNone(g.conferir(visual=False))
        g.captura.capturar.assert_not_called()
        g.fechar_nativo.assert_called_once()

    def test_interrupcao_nativa_preserva_captura_e_bloqueio(self):
        g=self.guarda();g.fechar_nativo.return_value=True
        with self.assertRaisesRegex(RuntimeError,'sem quadro novo'):g.conferir(visual=False)
        g.captura.capturar.assert_called_once()

    def test_menu_invalidado_continua_bloqueado_sem_imagem(self):
        g=self.guarda();g.invalidado=True
        with self.assertRaises(MenuNPCInterrompido):g.conferir(visual=False)
        g.captura.capturar.assert_not_called()

    def test_chamadas_frequentes_nao_adiam_verificacao_visual(self):
        import sys
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            p=dict(copy.deepcopy(DEFAULT),patrol_mode='termes_verit_leste')
            d=Mock(pid=123);d.snapshot.return_value={'player':{
                'position':(3442,688),'hp':100,'hp_max':100}}
            ctrl=SimpleNamespace(stop=Mock(is_set=lambda:False),pause=Mock(is_set=lambda:False))
            cycle=CicloGiovanni(d,Mock(),ctrl,p,Mock());cycle._menu_npc=Mock()
            now=[0.]
            with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)),patch(
                    'huntingaitan.rotas.ciclo_giovanni.time.monotonic',side_effect=lambda:now[0]):
                for t in (0.,.1,.2,.3,.4,.5,.6,1.,1.1):
                    now[0]=t;cycle.verificar()
            self.assertEqual([call.kwargs['visual'] for call in cycle._menu_npc.conferir.call_args_list],
                             [True,False,False,False,False,True,False,True,False])


if __name__=='__main__':unittest.main()
