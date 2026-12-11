"""Verificações do ciclo sem mover personagens nem gastar ouro real do jogo."""
import copy
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
from huntingaitan.rotas import ciclo_giovanni as c
from huntingaitan.configuracao.perfil_hunt import DEFAULT, validar


class CicloTests(unittest.TestCase):

    def recuperar_com_cenario(self,recusada=False,controle=False,stop=False):
        import sys
        cycle=self.make_cycle()
        cycle.perfil.update(heal_enabled=True,heal_key='f4')
        cycle.verificar=lambda:c.CicloGiovanni.verificar(cycle)
        tempo=[0.]
        cycle.deadline=100
        cycle.dados.snapshot.side_effect=lambda:{'player':{'position':(3442,688),'hp':85 if not recusada and tempo[0]>=1.5 else 40,'hp_max':100}}
        cycle.dados.estados_controle.side_effect=lambda:{'casting':controle and tempo[0]<1}
        cycle.dados.recargas_atalhos.return_value={'f4':{'ready':True,'skill':1088}}
        cycle.motor.keyDown.return_value=not recusada
        envios=[]
        cycle.motor.keyDown.side_effect=lambda key:envios.append(tempo[0]) or not recusada
        def esperar(t):
            tempo[0]+=t
            if stop:cycle.control.stop.set()
        cycle.esperar=esperar
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)),patch.object(c.time,'monotonic',lambda:tempo[0]):
            if recusada:
                self.assertEqual(cycle.verificar()['hp'],40)
                self.assertTrue(any(call.args[0]['state']=='giovanni_cura_fallback' for call in cycle.emitir.call_args_list))
            elif stop:
                with self.assertRaises(InterruptedError):cycle.verificar()
            else:
                self.assertGreaterEqual(cycle.verificar()['hp'],80)
        self.assertFalse(cycle._recuperando_vida)
        cycle.clicar.assert_not_called()
        return cycle,envios

    def test_vida_baixa_cura_e_confirma_hp_antes_de_continuar(self):
        cycle,envios=self.recuperar_com_cenario()
        self.assertTrue(envios)
        cycle.motor.keyUp.assert_called_with('f4')

    def test_base_com_hp_baixo_dispensa_cura_e_libera_area_sem_mobs(self):
        import sys
        cycle=self.make_cycle()
        player={'position':cycle.base_segura,'hp':15,'hp_max':100}
        cycle.dados.snapshot.return_value={'player':player}
        cycle.recuperar_vida=MagicMock()
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)):
            self.assertEqual(c.CicloGiovanni.verificar(cycle),player)
        cycle.verificar.return_value=player
        cycle.dados.listar_mobs.return_value=[]
        cycle.dados.estados_controle.return_value={}
        cycle.aguardar_area_segura()
        cycle.recuperar_vida.assert_not_called()

    def test_base_com_hp_baixo_ataca_mob_sem_enviar_cura(self):
        cycle=self.make_cycle()
        cycle.perfil.update(heal_enabled=True,heal_key='f4',attack_key='1')
        cycle.verificar.return_value={'position':cycle.base_segura,'hp':15,'hp_max':100}
        mob={'id':1,'position':cycle.base_segura,'hp':10,'hostile':True}
        cycle.dados.snapshot.return_value={'target':mob}
        cycle.dados.estados_controle.return_value={}
        cycle.dados.listar_mobs.side_effect=[[mob],[],[],[]]
        cycle.defender_base()
        cycle.motor.keyDown.assert_called_once_with('1')

    def test_cura_recusada_tem_prazo_sem_compra_e_sem_loop_apertado(self):
        cycle,envios=self.recuperar_com_cenario(recusada=True)
        self.assertTrue(all(b-a>=.75-1e-9 for a,b in zip(envios,envios[1:])))

    def test_recuperacao_respeita_conjuracao_e_parada(self):
        _,envios=self.recuperar_com_cenario(controle=True)
        self.assertGreaterEqual(envios[0],1)
        self.recuperar_com_cenario(stop=True)

    def test_inventario_atrasado_abre_uma_vez_e_seleciona_bolsa_dois(self):
        cycle = self.make_cycle()
        cycle.perfil['giovanni_inventory_key'] = 'i'
        cycle.tecla = MagicMock()
        cycle.ui.ler.return_value = []
        anchor = {'aberto':True,'ponto': (775, 324), 'escala': 1}
        with patch.object(c,'estado_inventario',side_effect=[{'aberto':False}]*3+[anchor,anchor]):
            self.assertEqual(cycle.abrir_mochila_dois(), anchor)
        cycle.motor.tecla_sincrona.assert_called_once_with('i',cycle.esperar)
        cycle.ui.achar.assert_not_called()
        cycle.clicar.assert_called_once_with((900,405))

    def test_inventario_aberto_seleciona_bolsa_dois_sem_fechar(self):
        cycle = self.make_cycle()
        cycle.tecla = MagicMock()
        anchor = {'aberto':True,'ponto': (775, 324), 'escala': 1}
        with patch.object(c,'estado_inventario',return_value=anchor):
            cycle.abrir_mochila_dois()
        cycle.tecla.assert_not_called()
        cycle.motor.tecla_sincrona.assert_not_called()
        cycle.clicar.assert_called_once_with((900,405))

    def test_retorno_exige_segundo_slot_da_segunda_mochila(self):
        items = [{'id': 0, 'serial': 0} for _ in range(140)]
        items[20] = {'id': 15521, 'serial': 10}
        items[21] = {'id': 4521, 'serial': 11}
        with patch.object(c, 'ler_inventario', return_value={'itens': items}), patch.object(c, 'nome_item', return_value='Pergamino de retorno'):
            self.assertEqual(c.conferir_retorno(object())['serial'], 11)
            items[21]['id'] = 15521
            with self.assertRaises(RuntimeError):
                c.conferir_retorno(object())

    def test_cidade_confere_id_do_item_e_tecla(self):
        d = MagicMock()
        with patch.object(c, 'atalhos_slots', return_value={0: 'f5'}), patch.object(c, 'ler_slots', return_value=[(15521 << 4) | 6]) as slots:
            c.conferir_cidade(d, 'f5')
            slots.return_value = [(4521 << 4) | 6]
            with self.assertRaises(RuntimeError):
                c.conferir_cidade(d, 'f5')

    def make_cycle(self):
        d = MagicMock(pid=123, hwnd=456)
        ctrl = SimpleNamespace(stop=threading.Event(), pause=threading.Event())
        d.snapshot.return_value = {'player': {'position': [3442,688]}}
        cycle = c.CicloGiovanni(d, MagicMock(), ctrl, {'return_key': 'f5'}, MagicMock())
        cycle.caminhar = MagicMock()
        cycle.tela = MagicMock(return_value=np.zeros((20, 20, 3), dtype=np.uint8))
        cycle.ui = MagicMock()
        cycle.ui.ler.return_value = [{'texto': 'Favor de Giovanni [50000 Oro]', 'nome': 'favordegiovanni50000oro', 'caixa': (1,1,10,10)}]
        cycle.reconfirmar_opcao = MagicMock(return_value=(5,5))
        cycle.clicar = MagicMock()
        cycle.verificar = MagicMock()
        cycle.esperar = MagicMock()
        cycle.abrir_dialogo = MagicMock(side_effect=lambda:(cycle.tela(),cycle.ui.ler(cycle.tela())))
        return cycle

    def test_renasceu_em_termes_usa_base_de_saida_temporaria_e_restauracao_da_base_do_circuito(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            profile=dict(patrol_mode='cinzenta_croshu_trio',base=[2882,1154],giovanni_safe_points={'cinzenta_croshu_trio':[2641,1394]})
            d=MagicMock(pid=123,hwnd=456);d.estados_controle.return_value=dict(active_skill_ids=[])
            cycle=c.CicloGiovanni(d,MagicMock(),SimpleNamespace(),profile,MagicMock(),base_saida=c.BASE_SEGURA_TERMES)
            cycle.verificar=MagicMock(return_value=dict(position=(2681.4,683.4)))
            cycle.confirmar_compra_pendente=MagicMock();cycle.comprar=MagicMock();cycle.usar_retorno=MagicMock()
            bases=[]
            cycle.aguardar_area_segura=lambda:bases.append(cycle.base_segura)
            cycle.usar_pergaminho_cidade=lambda:bases.append(cycle.base_segura)
            with patch.object(c,'CapturaJanela'),patch.object(c,'InterfaceNPC'),patch.object(c,'conferir_retorno'):
                cycle.executar()
            self.assertEqual(bases,[c.BASE_SEGURA_TERMES,c.BASE_SEGURA_TERMES])
            self.assertEqual(cycle.base_segura,(2641,1394));cycle.comprar.assert_called_once();cycle.usar_retorno.assert_called_once()

    def test_base_de_saida_inventada_nao_autoriza_pergaminho(self):
        cycle=self.make_cycle();cycle.base_saida=(2800,800)
        cycle.verificar.return_value=dict(position=(2800,800));cycle.confirmar_compra_pendente=MagicMock();cycle.usar_pergaminho_cidade=MagicMock()
        with patch.object(c,'CapturaJanela'),patch.object(c,'InterfaceNPC'),patch.object(c,'conferir_retorno'):
            with self.assertRaisesRegex(RuntimeError,'Base de saída'):cycle.executar()
        cycle.usar_pergaminho_cidade.assert_not_called()

    def test_uma_compra_exige_debito_exato_e_efeito_novo(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.dados.estados_controle.side_effect = [{'active_skill_ids': []}, {'active_skill_ids': [8501]}]
            with patch.object(c, 'ler_inventario', side_effect=[{'ouro': 100000}, {'ouro': 50000}]):
                cycle.comprar()
            cycle.clicar.assert_called_once_with((5,5))
            journal = json.loads(cycle.journal.read_text())
            self.assertEqual(journal['phase'], 'confirmed')
            self.assertEqual(journal['effect'], 8501)

    def test_compra_pendente_nao_envia_outro_clique(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.journal.write_text('{"phase":"pending"}')
            cycle.dados.estados_controle.return_value = {'active_skill_ids': []}
            with patch.object(c, 'ler_inventario', return_value={'ouro': 100000}):
                with self.assertRaises(RuntimeError):
                    cycle.comprar()
            cycle.clicar.assert_not_called()

    def test_opcao_gratuita_nao_dispara_compra_paga(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.ui.ler.return_value = [{'texto':'Bendicion de Giovanni','nome':'bendiciondegiovanni','caixa':(1,1,5,5)}]
            with self.assertRaises(RuntimeError):
                cycle.comprar()
            cycle.clicar.assert_not_called()

    def test_saldo_insuficiente_nao_clica(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.dados.estados_controle.return_value = {'active_skill_ids': []}
            with patch.object(c, 'ler_inventario', return_value={'ouro':49999}):
                with self.assertRaises(ValueError):
                    cycle.comprar()
            cycle.clicar.assert_not_called()

    def test_opcao_de_outra_quantia_nao_autoriza_compra(self):
        self.assertFalse(c.opcao_favor('Favor de Giovanni [500000 Oro]'))
        self.assertTrue(c.opcao_favor('Favor de Giovanni [50000 Oro]'))

    def test_perfil_exige_rota_foco_e_tecla_corretos(self):
        profile = copy.deepcopy(DEFAULT)
        profile.update(renew_giovanni=True, patrol_mode='termes_penza', background_keys=True, return_key='f5', client_hwnd=525714, client_pid=31100, buffs_enabled=False, extra_buffs_enabled=False)
        self.assertTrue(validar(profile)['renew_giovanni'])
        self.assertTrue(validar({**profile,'return_key':''})['renew_giovanni'])
        for changes in ({'background_keys':False}, {'patrol_mode':'base'}):
            with self.assertRaises(ValueError):
                validar({**profile, **changes})





    def test_duplo_clique_entrega_mensagem_dupla_na_segunda_pressao(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.mover_cursor = MagicMock()
            c.CicloGiovanni.clicar(cycle, (20,30), double=True)
            from unittest.mock import call
            self.assertEqual(cycle.motor.mouseDown.call_args_list,
                             [call(button='left'),call(button='left',duplo=True)])
            self.assertEqual(cycle.motor.mouseUp.call_count, 2)

    def test_retoma_compra_real_mass_bless_sem_novo_clique(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.journal.write_text(json.dumps(dict(phase='pending', hwnd=456,
                gold_before=1926728, effects_before=[6648,8645,9001,9002,9003])))
            cycle.dados.estados_controle.return_value = {'active_skill_ids':[207,269,346,1457,4960,5007,5161,5191,6648,8645,9001,9002,9003]}
            with patch.object(c, 'ler_inventario', return_value={'ouro':1876728}):
                cycle.confirmar_compra_pendente()
            record = json.loads(cycle.journal.read_text())
            self.assertEqual(record['phase'], 'confirmed')
            self.assertEqual(record['effect'], 4960)
            cycle.clicar.assert_not_called()

    def test_compra_pendente_sem_debito_nao_libera_retorno(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.journal.write_text(json.dumps(dict(phase='pending', hwnd=456,
                gold_before=1926728, effects_before=[])))
            cycle.dados.estados_controle.return_value = {'active_skill_ids':[4960]}
            with patch.object(c, 'ler_inventario', return_value={'ouro':1926728}):
                with self.assertRaisesRegex(RuntimeError, 'nenhum novo gasto'):
                    cycle.confirmar_compra_pendente()
            self.assertEqual(json.loads(cycle.journal.read_text())['phase'], 'pending')



    def test_area_segura_aguarda_controle_transitorio_e_confirma_tres_leituras(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.verificar.return_value = {'position':c.BASE_SEGURA_TERMES,'hp':99,'hp_max':100}
            cycle.dados.listar_mobs.return_value = []
            cycle.dados.estados_controle.side_effect = [{'casting':True},{},{},{}]
            cycle.aguardar_area_segura()
            self.assertEqual(cycle.dados.estados_controle.call_count,4)
            cycle.clicar.assert_not_called()

    def test_bloqueio_persistente_informa_motivo_e_nao_usa_pergaminho(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle = self.make_cycle()
            cycle.verificar.return_value = {'position':(2686,678),'hp':99,'hp_max':100}
            cycle.dados.listar_mobs.return_value = [{'position':(2686,680),'hp':100}]
            cycle.defender_base = MagicMock(side_effect=RuntimeError('Inimigos próximos: 1'))
            cycle.dados.estados_controle.return_value = {}
            with patch.object(c.time,'monotonic',side_effect=[0,1,2,3,4,35]):
                with self.assertRaisesRegex(RuntimeError,'Inimigos próximos: 1'):
                    cycle.aguardar_area_segura()
            cycle.defender_base.assert_called_once()
            cycle.clicar.assert_not_called()

    def test_defesa_limpa_area_antes_de_liberar_pergaminho(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.verificar.return_value={'position':c.BASE_SEGURA_TERMES,'hp':100,'hp_max':100}
            cycle.dados.estados_controle.return_value={}
            mob={'id':1,'position':c.BASE_SEGURA_TERMES,'hp':10}
            cycle.dados.listar_mobs.side_effect=[[mob],[],[],[]]
            cycle.defender_base=MagicMock()
            cycle.aguardar_area_segura()
            cycle.defender_base.assert_called_once()
            cycle.clicar.assert_not_called()

    def test_defesa_nao_considera_lista_vazia_uma_morte_confirmada_sem_estabilidade(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.verificar.return_value={'position':c.BASE_SEGURA_TERMES,'hp':100,'hp_max':100}
            cycle.dados.estados_controle.return_value={}
            cycle.dados.listar_mobs.return_value=[]
            cycle.defender_base()
            self.assertEqual(cycle.dados.listar_mobs.call_count,3)
            cycle.clicar.assert_not_called()

    def test_defesa_recusa_perseguir_inimigo_fora_da_base(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.verificar.return_value={'position':(2700,676),'hp':100,'hp_max':100}
            cycle.dados.estados_controle.return_value={}
            cycle.dados.listar_mobs.side_effect=[[{'id':1,'position':(2725,676),'hp':10}],[],[],[]]
            cycle.verificar.side_effect=[{'position':(2700,676),'hp':100,'hp_max':100}]+[{'position':c.BASE_SEGURA_TERMES,'hp':100,'hp_max':100}]*3
            cycle.defender_base()
            cycle.caminhar.assert_called_once_with(c.BASE_SEGURA_TERMES,radius=8)
            cycle.motor.recuperar_alvo.assert_not_called()

    def test_defesa_envia_ataque_somente_apos_confirmar_identidade(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            for correct in (True,False):
                cycle=self.make_cycle()
                cycle.verificar.return_value={'position':c.BASE_SEGURA_TERMES,'hp':100,'hp_max':100}
                cycle.dados.estados_controle.return_value={}
                mob={'id':7,'position':c.BASE_SEGURA_TERMES,'hp':10,'hostile':True,'name':'Verit'}
                cycle.dados.listar_mobs.side_effect=[[mob],[],[],[]]
                cycle.dados.snapshot.return_value={'target':dict(mob,id=7 if correct else 8)}
                cycle.defender_base()
                if correct:
                    cycle.motor.keyDown.assert_called_once_with('1')
                    cycle.motor.keyUp.assert_called_once_with('1')
                else:cycle.motor.keyDown.assert_not_called()

    def test_apos_abate_fora_da_base_retorna_antes_de_liberar_pergaminho(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.verificar.side_effect=[{'position':(2700,676),'hp':100,'hp_max':100}]+[{'position':c.BASE_SEGURA_TERMES,'hp':100,'hp_max':100}]*3
            cycle.dados.estados_controle.return_value={}
            cycle.dados.listar_mobs.return_value=[]
            cycle.defender_base()
            cycle.caminhar.assert_called_once_with(c.BASE_SEGURA_TERMES,radius=8)
            self.assertEqual(cycle.dados.listar_mobs.call_count,3)
            cycle.motor.keyDown.assert_not_called()

    def test_base_aproximada_nao_persegue_mob_fora_da_defesa(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.verificar.return_value={'position':(2689,676),'hp':100,'hp_max':100}
            cycle.dados.estados_controle.return_value={}
            # A 34 do jogador, mas a 41 do centro: já fora da defesa da base.
            cycle.dados.listar_mobs.return_value=[{'id':1,'position':(2723,676),'hp':10}]
            cycle.defender_base()
            cycle.caminhar.assert_not_called()
            cycle.motor.recuperar_alvo.assert_not_called()
            cycle.aguardar_area_segura()
            cycle.motor.keyDown.assert_not_called()

    def test_mob_dentro_da_defesa_continua_bloqueando_pergaminho(self):
        player={'position':(2689,676)}
        mob={'id':1,'position':(2698,676),'hp':10}
        self.assertEqual(c.CicloGiovanni.inimigos_da_base(player,[mob]),[mob])
        player['position']=(2700,676)
        far={'id':2,'position':(2723,676),'hp':10}
        self.assertEqual(c.CicloGiovanni.inimigos_da_base(player,[far]),[far])

    def test_apenas_mobs_muito_proximos_da_posicao_atual_entram_na_defesa(self):
        player={'position':c.BASE_SEGURA_TERMES}
        near={'id':1,'position':(2691,676),'hp':10}
        far={'id':2,'position':(2693,676),'hp':10}
        distant={'id':3,'position':(2710,676),'hp':10}
        self.assertEqual(c.CicloGiovanni.inimigos_da_base(player,[near,far,distant]),[near])

    def test_mob_longe_na_base_nao_recebe_selecao_nem_ataque(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.verificar.return_value={'position':c.BASE_SEGURA_TERMES,'hp':100,'hp_max':100}
            cycle.dados.estados_controle.return_value={}
            cycle.dados.listar_mobs.return_value=[{'id':1,'position':(2710,676),'hp':10}]
            cycle.defender_base()
            cycle.motor.recuperar_alvo.assert_not_called()
            cycle.motor.keyDown.assert_not_called()
            cycle.aguardar_area_segura()

    def test_liola_aceita_aproximacao_e_sinaliza_abertura_antes_do_ocr(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.dados.estados_controle.return_value={'active_skill_ids':[4960]}
            with patch.object(c,'ler_inventario',return_value={'ouro':100000}):
                cycle.comprar()
            cycle.caminhar.assert_called_once_with(c.NPC,radius=5)
            events=[args.args[0]['state'] for args in cycle.emitir.call_args_list]
            self.assertIn('giovanni_abrir_dialogo',events)

    def test_convite_elter_cancela_no_hwnd_e_reconfirma_fechamento(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.captura=MagicMock()
            cycle.captura.area={'left':100,'top':200}
            cycle.detector_elter=MagicMock()
            cycle.detector_elter.localizar.side_effect=[(7,9),(8,9),None,None]
            cycle.fechar_convite_elter()
            cycle.motor.clique_sincrono.assert_called_once_with(108,209,cycle.esperar)
            cycle.clicar.assert_not_called()
            self.assertFalse(cycle._fechando_convite)

    def test_sem_convite_nao_clica_nem_interrompe(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle();cycle.captura=MagicMock();cycle.detector_elter=MagicMock()
            cycle.detector_elter.localizar.return_value=None
            cycle.fechar_convite_elter()
            cycle.motor.clique_sincrono.assert_not_called()

    def test_navegacao_verifica_cte_binario_sem_captura_bloqueante(self):
        cycle=self.make_cycle()
        cycle.captura=MagicMock()
        cycle._navegando=True
        cycle.dados.snapshot.return_value={'player':{'position':(3442,688),'hp':100,'hp_max':100}}
        cycle.fechar_convite_elter=MagicMock()
        import sys
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)):
            c.CicloGiovanni.verificar(cycle)
        cycle.motor.fechar_bloqueadores.assert_called_once()
        cycle.fechar_convite_elter.assert_not_called()
        cycle.captura.capturar.assert_not_called()

    def test_sem_cancelamento_nativo_preserva_verificacao_visual_na_caminhada(self):
        cycle=self.make_cycle();cycle.captura=MagicMock();cycle._navegando=True
        cycle.motor.fechar_cte=None
        cycle.dados.snapshot.return_value={'player':{'position':(3442,688),'hp':100,'hp_max':100}}
        cycle.fechar_convite_elter=MagicMock()
        import sys
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)):
            c.CicloGiovanni.verificar(cycle)
        cycle.fechar_convite_elter.assert_called_once()

    def test_fim_da_caminhada_restaura_verificacao_visual(self):
        cycle=self.make_cycle();cycle.captura=MagicMock();cycle._navegando=False
        cycle.motor.fechar_cte.return_value=False
        cycle.dados.snapshot.return_value={'player':{'position':(3442,688),'hp':100,'hp_max':100}}
        cycle.fechar_convite_elter=MagicMock()
        import sys
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)):
            c.CicloGiovanni.verificar(cycle)
        cycle.fechar_convite_elter.assert_called_once()

    def test_erro_na_caminhada_para_movimento_e_restaura_estado(self):
        cycle=self.make_cycle();cycle._caminhar_continuo=MagicMock(side_effect=RuntimeError('grade indisponivel'))
        with self.assertRaisesRegex(RuntimeError,'grade indisponivel'):
            c.CicloGiovanni.caminhar(cycle,(3442,688))
        cycle.motor.parar_movimento.assert_called_once();self.assertFalse(cycle._navegando)

    def test_frame_sem_aviso_isolado_nao_confirma_fechamento(self):
        cycle=self.make_cycle();cycle.captura=MagicMock()
        cycle.captura.area={'left':0,'top':0}
        cycle.detector_elter=MagicMock()
        cycle.detector_elter.localizar.side_effect=[(8,9),(8,9),None,(8,9),(8,9),(8,9),None,None]
        cycle.fechar_convite_elter()
        self.assertEqual(cycle.motor.clique_sincrono.call_count,2)
        self.assertEqual(cycle._convites_fechados,1)

    def test_convite_persistente_bloqueia_compra(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle();cycle.captura=MagicMock();cycle.detector_elter=MagicMock()
            cycle.detector_elter.localizar.return_value=(8,9)
            with self.assertRaisesRegex(RuntimeError,'continua aberto'):
                cycle.fechar_convite_elter()
            self.assertFalse(cycle._fechando_convite)




    def test_cidade_aciona_item_validado_por_clique_direito_sem_f5(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.aguardar_destino=MagicMock()
            cycle.abrir_mochila_dois=MagicMock(return_value={'ponto':(182,24),'escala':1})
            cycle.mover_cursor=MagicMock()
            cycle.ui.ler.return_value=[{'nome':'returnscrolltown'}]
            cycle.ui.achar.return_value=None
            items=[{'id':0,'serial':0} for _ in range(140)]
            items[20]={'id':15521,'serial':99}
            with patch.object(c,'conferir_cidade'),patch.object(c,'ler_inventario',return_value={'itens':items}),patch.object(c,'estado_inventario',return_value={'aberto':False}):
                cycle.usar_pergaminho_cidade()
            cycle.clicar.assert_called_once_with((68,96),button='right')
            cycle.ui.ler.assert_not_called()
            cycle.motor.keyDown.assert_not_called()
            cycle.aguardar_destino.assert_called_once_with(c.CIDADE)

    def test_cidade_nao_usa_slot_sem_pergaminho_correto(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            items=[{'id':0,'serial':0} for _ in range(140)]
            items[20]={'id':4521,'serial':99}
            with patch.object(c,'conferir_cidade'),patch.object(c,'ler_inventario',return_value={'itens':items}):
                with self.assertRaisesRegex(RuntimeError,'mochila 2, slot 1'):
                    cycle.usar_pergaminho_cidade()
            cycle.clicar.assert_not_called()

    def test_cidade_sem_atalho_usa_somente_item_validado_da_mochila(self):
        cycle=self.make_cycle();cycle.perfil['return_key']=''
        cycle.aguardar_destino=MagicMock()
        cycle.abrir_mochila_dois=MagicMock(return_value=dict(ponto=(182,24),escala=1))
        itens=[dict(id=0,serial=0) for _ in range(140)];itens[20]=dict(id=15521,serial=99)
        with patch.object(c,'conferir_cidade',side_effect=AssertionError('Não deve exigir atalho')),patch.object(c,'ler_inventario',return_value=dict(itens=itens)),patch.object(c,'estado_inventario',return_value=dict(aberto=False)):
            cycle.usar_pergaminho_cidade()
        cycle.clicar.assert_called_once_with((68,96),button='right')
        cycle.aguardar_destino.assert_called_once_with(c.CIDADE)

    def test_abertura_binaria_nao_depende_de_nome_ocr_ou_hover(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.liola_sob_cursor=MagicMock(side_effect=AssertionError('Não deve consultar hover'))
            npc={'ref':12345,'id':123,'nome':'lilola hawn','posicao':(3442,688)}
            with patch('huntingaitan.leitura.npc_liola.localizar_liola',return_value=npc):
                c.CicloGiovanni.abrir_dialogo(cycle)
            cycle.motor.ponte.interagir_liola.assert_called_once_with(npc)
            cycle.clicar.assert_not_called()

    def test_liola_dentro_de_sete_unidades_interage_sem_aproximacao_extra(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.dados.snapshot.return_value={'player':{'position':(3445.5,684.5)}}
            npc={'ref':12345,'id':2215,'nome':'lilola hawn','posicao':(3439.4,687.4)}
            with patch('huntingaitan.leitura.npc_liola.localizar_liola',return_value=npc):
                c.CicloGiovanni.abrir_dialogo(cycle)
            cycle.caminhar.assert_not_called()
            cycle.motor.ponte.interagir_liola.assert_called_once_with(npc)

    def test_ajuste_de_alcance_tem_tempo_limitado(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'AIKA_DATA_DIR': folder}):
            cycle=self.make_cycle()
            cycle.dados.snapshot.return_value={'player':{'position':(3450,684.5)}}
            npc={'ref':12345,'id':2215,'nome':'lilola hawn','posicao':(3439.4,687.4)}
            with patch('huntingaitan.leitura.npc_liola.localizar_liola',return_value=npc):
                c.CicloGiovanni.abrir_dialogo(cycle)
            cycle.caminhar.assert_called_once_with(npc['posicao'],radius=6.5,timeout=12)
