import math
import os
import sys
import threading
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
from huntingaitan.rotas.circuito_penza_leste import CircuitoPenzaLeste,plano_penza_leste,dentro_penza_leste,conferir_penza_leste
from huntingaitan.rotas.circuito_termes import plano
from huntingaitan.rotas.renovacao_termes import registrar_saida,origem_retomada,base_segura
from huntingaitan.rotas.recuperacao_morte import destino_retomada,observar_contexto
from huntingaitan.rotas.retirada_cinzas import carregar_grade
from huntingaitan.configuracao.perfil_hunt import validar,DEFAULT
from huntingaitan.combate.hunt_native import alvo_permitido
from huntingaitan.combate.selecao_regional import troca_direta_ativa


class PenzaLesteTests(unittest.TestCase):
    def perfil(self):return validar(dict(patrol_mode='termes_penza_leste',renew_giovanni=True,client_pid=55,client_hwnd=66,buffs_enabled=False,extra_buffs_enabled=False))

    def test_cinco_spawns_proximos_sem_os_seis_do_corredor_antigo(self):
        d=plano_penza_leste();self.assertEqual(d['registro_mob'],1377)
        self.assertEqual({p['id'] for p in d['pontos']},{1,11,14,15,16})
        self.assertTrue({p['id'] for p in d['pontos']}.isdisjoint(p['id'] for p in plano()['pontos']))
        for p in d['pontos']:self.assertLessEqual(math.dist(p['pos'],(2723,723)),60)
        self.assertEqual(len(d['trechos']),5)
        for i,t in enumerate(d['trechos']):
            self.assertLess(math.dist(t['caminho'][0],d['pontos'][i]['pos']),1)
            self.assertLess(math.dist(t['caminho'][-1],d['pontos'][(i+1)%5]['pos']),1)
            self.assertTrue(all(dentro_penza_leste(p) for p in t['caminho']))
            self.assertTrue(all(math.dist(a,b)<=math.sqrt(2)+1e-6 for a,b in zip(t['caminho'],t['caminho'][1:])))

    def test_aceita_inicio_na_coordenada_e_rejeita_circuito_antigo(self):
        self.assertTrue(dentro_penza_leste((2723,723)));CircuitoPenzaLeste((2723,723))
        for p in plano()['pontos']:
            self.assertFalse(dentro_penza_leste(p['pos']))
            with self.assertRaises(RuntimeError):CircuitoPenzaLeste(p['pos'])

    def test_duas_voltas_com_leituras_vazias_sem_espera_fixa(self):
        d=plano_penza_leste();c=CircuitoPenzaLeste(d['pontos'][0]['pos']);c.inteligente=True;t=1.
        for _ in range(2):
            for leg in d['trechos']:
                pos=leg['caminho'][-1];c.observar([],pos,t);c.observar([],pos,t+.1)
                self.assertEqual(c.destino(pos,t+.1)['estado'],'andar');t+=1
        self.assertEqual(c.voltas,2)

    def test_filtra_comuns_mortos_outro_template_e_outro_corredor(self):
        profile=self.perfil()
        for p in plano_penza_leste()['pontos']:
            player=dict(position=p['pos'],height=0)
            mob=dict(position=p['pos'],height=0,hp=100,hostile=True,name='Penza Poderosa Mutante',template_id=1377)
            self.assertTrue(alvo_permitido(mob,player,profile['base'],profile))
            for change in (dict(name='Penza Forte',template_id=1247),dict(template_id=1250),dict(name='Verit Mutante'),dict(hp=0),dict(hostile=False),dict(height=10)):
                self.assertFalse(alvo_permitido(dict(mob,**change),player,profile['base'],profile))
        pos=plano()['pontos'][0]['pos'];mob.update(position=pos)
        self.assertFalse(alvo_permitido(mob,dict(position=pos,height=0),profile['base'],profile))

    def test_perfil_threads_renovacao_e_contexto_de_morte_do_novo_circuito(self):
        profile=self.perfil();self.assertTrue(profile['background_keys']);self.assertEqual(profile['target'],'penza')
        self.assertEqual(profile['base'],[2723,723]);self.assertEqual(profile['skills'],DEFAULT['skills'])
        self.assertTrue(troca_direta_ativa(profile['patrol_mode'],True));self.assertEqual(base_segura(profile),(2682,676))
        pos=plano_penza_leste()['pontos'][2]['pos'];ctrl=SimpleNamespace()
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            registrar_saida(profile,ctrl,pos,profile['base'],55)
            self.assertEqual(origem_retomada(profile,SimpleNamespace(),55),tuple(pos))
            observar_contexto(profile,ctrl,dict(event='telemetry',position=pos,hp=1))
            self.assertEqual(ctrl.revive_context['modo'],'termes_penza_leste')
            self.assertEqual(ctrl.revive_context['pos'],pos)
        self.assertEqual(destino_retomada(profile,pos),tuple(pos))

    def test_arquivos_alterados_recusam_rota(self):
        import hashlib
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'terreno';p.write_bytes(b'original')
            with patch('huntingaitan.rotas.circuito_penza_leste.plano_penza_leste',return_value=dict(fontes={'terreno':hashlib.sha256(b'original').hexdigest()})):
                conferir_penza_leste(folder);p.write_bytes(b'alterado')
                with self.assertRaises(RuntimeError):conferir_penza_leste(folder)

    def test_motor_carrega_novo_circuito_e_conecta_so_cliente_do_perfil(self):
        import huntingaitan.combate.hunt_native as h
        profile=self.perfil();ctrl=SimpleNamespace(stop=threading.Event(),pause=threading.Event());events=[]
        reader=MagicMock(hwnd=66,pid=55,caminho=Path('cliente/AIKACL.exe'))
        reader.snapshot.return_value=dict(player=dict(name='Teste',position=(2723,723),heading=90,height=0,hp=100,hp_max=100,mp=100,mp_max=100),target=None)
        reader.recargas_atalhos.return_value={}
        preflight=MagicMock(hwnd=66,pid=55);preflight.snapshot.return_value=reader.snapshot.return_value
        entry=MagicMock();entry.validar_regras.return_value=[];entry.disponivel.return_value=True
        monitor=MagicMock();task=SimpleNamespace(join=lambda **kw:None,is_alive=lambda:False)
        def start():ctrl.stop.set();return task
        monitor.iniciar.side_effect=start
        thread=SimpleNamespace(start=lambda:None)
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda key:False),pydirectinput=MagicMock()),patch.object(h,'DadosInternos',side_effect=[preflight,reader]),patch('huntingaitan.entrada.entrada_motor.EntradaMotor',return_value=entry) as bridge,patch.object(h,'ObservadorAvisos',return_value=monitor),patch.object(h.threading,'Thread',return_value=thread),patch.object(h,'conferir_penza_leste'),patch('huntingaitan.rotas.retirada_cinzas.carregar_grade',return_value=MagicMock()),patch.object(h.ctypes.windll,'user32',MagicMock()):
            h.main(profile,events.append,ctrl)
        bridge.assert_called_once_with(66,55);entry.conectar.assert_called_once_with(reader)
        self.assertTrue(any('cinco mutantes perto de 2723,723' in e.get('message','') for e in events))
        entry.finalizar.assert_called_once();reader.close.assert_called_once();preflight.close.assert_called_once()

    def test_todos_trechos_e_retiradas_respeitam_terreno_real(self):
        pasta=Path('C:/GoLevel/AikaOnline')
        if not (pasta/'Env/AttributeS01.dat').exists():self.skipTest('Arquivos locais do cliente não disponíveis')
        conferir_penza_leste(pasta);d=plano_penza_leste();g=carregar_grade(pasta,[p['pos'] for p in d['pontos']]+[d['base_segura']])
        for t in d['trechos']:
            self.assertTrue(all(g.passagem(g.celula(a),g.celula(b)) for a,b in zip(t['caminho'],t['caminho'][1:])))
        for retreat in d['retiradas']:
            self.assertLessEqual(math.dist(retreat['caminho'][-1],d['base_segura']),4)
            self.assertTrue(all(g.linha_livre(g.celula(a),g.celula(b)) for a,b in zip(retreat['caminho'],retreat['caminho'][1:])))
