"""Executa a montagem real do ciclo, simulando somente jogo e transporte."""
import copy,sys,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT
from huntingaitan.rotas.ciclo_mina import main


class MontagemCicloMinaTeste(unittest.TestCase):
    def executar(self,operacao):
        c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='teste')
        p=copy.deepcopy(DEFAULT);p.update(patrol_mode='mina_lenfer',mina_repeat=True,background_keys=True,
                                         client_pid=20,client_hwnd=10,minimize_on_start=True,duration_minutes=0)
        eventos=[];pos=(2716,1611) if operacao=='entrar_elite' else (2850,3344)
        d=SimpleNamespace(hwnd=10,pid=20,u=MagicMock(),caminho=Path('cliente/AIKACL.exe'),
                          snapshot=Mock(return_value=dict(player=dict(position=pos,hp=100,hp_max=100))),close=Mock())
        def concluir(dados,control,emitir):
            self.assertIs(dados,d);self.assertIs(control,c);self.assertTrue(control.background_keys)
            control.stop.set();return True
        entrar=Mock(side_effect=concluir);sair=Mock(side_effect=concluir)
        def motor(perfil,emitir,control,**kw):emitir(dict(event='dungeon_complete',abates=dict(malik=dict(id=1))))
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda key:False)),\
             patch('huntingaitan.leitura.dados_internos.DadosInternos',return_value=d),\
             patch('huntingaitan.rotas.operacoes_mina.entrar_elite',entrar),\
             patch('huntingaitan.rotas.operacoes_mina.sair_grupo',sair),\
             patch('huntingaitan.rotas.ciclo_jardim.aguardar_cliente_jardim',return_value=True) as pronto,\
             patch('huntingaitan.combate.hunt_native.main',side_effect=motor),\
             patch('huntingaitan.visao.controle_avisos.preparar_runtime_visual'),\
             patch('huntingaitan.rotas.ciclo_mina.threading.Thread'):
            main(p,eventos.append,c)
        escolhido=entrar if operacao=='entrar_elite' else sair
        escolhido.assert_called_once();(sair if operacao=='entrar_elite' else entrar).assert_not_called()
        self.assertTrue(pronto.called)
        for chamada in pronto.call_args_list:self.assertEqual(chamada.kwargs,dict(nome='Mina'))
        d.u.GetForegroundWindow.assert_not_called();d.u.SetForegroundWindow.assert_not_called();d.u.ShowWindow.assert_not_called()
        self.assertEqual(eventos[-1]['event'],'finished');self.assertTrue(d.close.called)
        self.assertEqual(eventos[-1]['cycles_completed'],0 if operacao=='entrar_elite' else 1)

    def test_main_chega_a_entrada_e_chama_elite_sem_nameerror(self):self.executar('entrar_elite')
    def test_main_apos_malik_chama_saida_no_mesmo_cliente(self):self.executar('sair_grupo')
