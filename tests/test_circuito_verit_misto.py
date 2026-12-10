"""Circuito misto, sem tocar nos clientes ou nos perfis reais."""
import copy
import hashlib
import math
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.circuito_verit_misto import plano_misto,dentro_misto,CircuitoVeritMisto,conferir_misto
from huntingaitan.combate.hunt_native import alvo_permitido
from huntingaitan.combate.selecao_regional import troca_direta_ativa
from huntingaitan.rotas.renovacao_termes import registrar_saida,origem_retomada,base_segura,acesso_retomada
from huntingaitan.rotas.recuperacao_morte import destino_retomada,observar_contexto
from huntingaitan.rotas.retirada_cinzas import carregar_grade


class CircuitoMistoTeste(unittest.TestCase):
    def perfil(self):
        return validar(dict(copy.deepcopy(DEFAULT),patrol_mode='termes_verit_misto',
                            client_pid=55,client_hwnd=66,buffs_enabled=False,extra_buffs_enabled=False,
                            renew_giovanni=True))

    def test_vinte_oito_spawns_fechados_dos_dois_tipos(self):
        d=plano_misto();self.assertEqual(len(d['pontos']),28)
        self.assertEqual(sum(p['template_id']==1251 for p in d['pontos']),23)
        self.assertEqual(sum(p['template_id']==1378 for p in d['pontos']),5)
        self.assertEqual({p['slot'] for p in d['pontos'] if p['template_id']==1378},{8,9,10,12,13})
        ids=[p['id'] for p in d['pontos']]
        self.assertEqual(len(set(ids)),28)
        self.assertEqual([(t['de'],t['ate']) for t in d['trechos']],list(zip(ids,ids[1:]+ids[:1])))
        for i,p in enumerate(d['pontos']):
            self.assertLessEqual(math.dist(p['pos'],(2900,727)),60)
            self.assertLessEqual(math.dist(d['trechos'][i]['caminho'][0],p['pos']),1)
            self.assertLessEqual(math.dist(d['trechos'][i]['caminho'][-1],d['pontos'][(i+1)%28]['pos']),1)

    def test_inicio_na_referencia_e_corredor_cacheado(self):
        self.assertIs(plano_misto(),plano_misto());self.assertTrue(dentro_misto((2900,727)))
        CircuitoVeritMisto((2900,727))
        for t in plano_misto()['trechos']:
            self.assertTrue(all(dentro_misto(p) for p in t['caminho']))
        with self.assertRaises(RuntimeError):CircuitoVeritMisto((2749,876))

    def test_dois_tipos_sao_alvos_e_outros_mobs_sao_recusados(self):
        profile=self.perfil()
        for p in plano_misto()['pontos']:
            player=dict(position=p['pos'],height=0)
            mob=dict(id=999,template_id=p['template_id'],name='Verit' if p['template_id']==1251 else 'Verit Mutante',
                     position=p['pos'],height=0,hp=100,hostile=True)
            self.assertTrue(alvo_permitido(mob,player,profile['base'],profile))
            for campo in (dict(template_id=1377),dict(template_id=1250),dict(template_id=None),
                          dict(hp=0),dict(hostile=False),dict(height=10),dict(position=(2800,700))):
                self.assertFalse(alvo_permitido(dict(mob,**campo),player,profile['base'],profile))

    def test_modificar_filtro_no_perfil_nao_libera_outra_especie(self):
        p=self.perfil();p['target']='qualquer';pl=dict(position=(2900,727),height=0)
        mob=dict(position=(2901,728),height=0,hp=100,hostile=True,name='Penza',template_id=1377)
        self.assertFalse(alvo_permitido(mob,pl,p['base'],p))

    def test_circuitos_anteriores_continuam_recusando_verit_normal(self):
        p=validar(dict(patrol_mode='termes_verit_leste'))
        pl=dict(position=(2864,821),height=0)
        mob=dict(position=(2864,821),height=0,hp=100,hostile=True,name='Verit',template_id=1251)
        self.assertFalse(alvo_permitido(mob,pl,p['base'],p))

    def test_duas_voltas_sem_espera_fixa_com_duas_leituras_vazias(self):
        d=plano_misto();c=CircuitoVeritMisto(d['pontos'][0]['pos']);c.inteligente=True;agora=0.
        for _ in range(56):
            pos=c.trechos[c.trecho]['caminho'][-1];agora+=1
            c.observar([],pos,agora);c.observar([],pos,agora+.1)
            self.assertEqual(c.destino(pos,agora+.1)['estado'],'andar')
            if c.voltas==2:break
        self.assertEqual(c.voltas,2)

    def test_alvo_presente_nao_libera_ponto_como_vazio(self):
        c=CircuitoVeritMisto((2900,727));c.inteligente=True;pos=c.trechos[c.trecho]['caminho'][-1]
        anterior=c.trecho;mob=dict(id=1,position=pos)
        c.observar([mob],pos,1.);c.observar([mob],pos,1.1);c.destino(pos,1.1)
        self.assertEqual(c.trecho,anterior)

    def test_renovacao_revivencia_e_skills_preservadas(self):
        p=self.perfil();ctrl=SimpleNamespace();pos=plano_misto()['pontos'][3]['pos']
        self.assertEqual(p['skills'],DEFAULT['skills']);self.assertEqual(p['hp_keys'],DEFAULT['hp_keys'])
        self.assertEqual((p['base'],p['radius'],p['target']),([2900,727],50,'verit'))
        self.assertTrue(p['background_keys']);self.assertTrue(troca_direta_ativa(p['patrol_mode'],True))
        self.assertEqual(base_segura(p),(2682,676));self.assertEqual(acesso_retomada(p,(2681,683)),((2821.,854.),))
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            registrar_saida(p,ctrl,pos,p['base'],55)
            self.assertEqual(origem_retomada(p,SimpleNamespace(),55),tuple(pos))
            observar_contexto(p,ctrl,dict(event='telemetry',position=pos,hp=1))
            self.assertEqual(ctrl.revive_context['modo'],p['patrol_mode'])
        self.assertEqual(destino_retomada(p,pos),tuple(pos))

    def test_hash_alterado_recusa_circuito(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'terreno';p.write_bytes(b'original')
            with patch('huntingaitan.rotas.circuito_verit_misto.plano_misto',return_value=dict(fontes={
                    'terreno':hashlib.sha256(b'original').hexdigest()})):
                conferir_misto(folder);p.write_bytes(b'alterado')
                with self.assertRaises(RuntimeError):conferir_misto(folder)

    def test_motor_inicializa_no_cliente_do_perfil_com_selecao_mista(self):
        import huntingaitan.combate.hunt_native as h
        ctrl=SimpleNamespace(stop=threading.Event(),pause=threading.Event());events=[]
        reader=MagicMock(hwnd=66,pid=55,caminho=Path('cliente/AIKACL.exe'))
        reader.snapshot.return_value=dict(player=dict(name='Teste',position=(2900,727),heading=90,height=0,
            hp=100,hp_max=100,mp=100,mp_max=100),target=None)
        reader.recargas_atalhos.return_value={}
        preflight=MagicMock(hwnd=66,pid=55);preflight.snapshot.return_value=reader.snapshot.return_value
        entry=MagicMock();entry.validar_regras.return_value=[];entry.disponivel.return_value=True
        monitor=MagicMock();task=SimpleNamespace(join=lambda **kw:None,is_alive=lambda:False)
        def start():ctrl.stop.set();return task
        monitor.iniciar.side_effect=start
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda key:False),pydirectinput=MagicMock()),patch.object(h,'DadosInternos',side_effect=[preflight,reader]),patch('huntingaitan.entrada.entrada_motor.EntradaMotor',return_value=entry) as bridge,patch.object(h,'ObservadorAvisos',return_value=monitor),patch.object(h.threading,'Thread',return_value=SimpleNamespace(start=lambda:None)),patch.object(h,'conferir_misto'),patch.object(h.ctypes.windll,'user32',MagicMock()):
            h.main(self.perfil(),events.append,ctrl)
        bridge.assert_called_once_with(66,55);entry.conectar.assert_called_once_with(reader)
        self.assertTrue(any('23 pontos normais e cinco mutantes' in e.get('message','') for e in events))
        entry.finalizar.assert_called_once();reader.close.assert_called_once();preflight.close.assert_called_once()

    def test_caminhos_e_retiradas_respeitam_colisao_e_altura(self):
        pasta=Path('C:/GoLevel/AikaOnline')
        if not (pasta/'Env/AttributeS01.dat').exists():self.skipTest('Arquivos do cliente ausentes')
        conferir_misto(pasta);d=plano_misto()
        grade=carregar_grade(pasta,[p['pos'] for p in d['pontos']]+[d['base_segura'],d['passagem_segura']])
        for t in d['trechos']:
            self.assertTrue(all(grade.passagem(grade.celula(a),grade.celula(b)) for a,b in zip(t['caminho'],t['caminho'][1:])))
        for r in d['retiradas']:
            self.assertLessEqual(math.dist(r['via'][-1],d['passagem_segura']),4)
            self.assertLessEqual(math.dist(r['base'][-1],d['base_segura']),4)
            for caminho in (r['via'],r['base']):
                self.assertTrue(all(grade.linha_livre(grade.celula(a),grade.celula(b)) for a,b in zip(caminho,caminho[1:])))


if __name__=='__main__':unittest.main()
