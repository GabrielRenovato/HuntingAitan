import copy
import json
import math
import tempfile
import unittest
from pathlib import Path
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.circuito_leopold import plano_leopold,CircuitoLeopold,dentro_leopold
from huntingaitan.rotas.recuperacao_morte import destino_retomada
from huntingaitan.combate.hunt_native import alvo_permitido
from huntingaitan.combate.selecao_regional import troca_direta_ativa
from tools.configurar_leopold_domination import configurar

class LeopoldTeste(unittest.TestCase):
    def perfil(self):return validar(dict(patrol_mode='leopold_ancioes',client_pid=10,client_hwnd=20,buffs_enabled=False,extra_buffs_enabled=False))
    def test_oito_trechos_fecham_volta_e_permanecem_na_regiao(self):
        d=plano_leopold();self.assertEqual(len(d['pontos']),8);self.assertEqual(len(d['trechos']),8)
        self.assertEqual(d['trechos'][-1]['ate'],d['trechos'][0]['de'])
        self.assertTrue(all(dentro_leopold(p) for t in d['trechos'] for p in t['caminho']))
        percurso=[p for t in d['trechos'] for p in t['caminho']];angulo=0
        for a,b in zip(percurso,percurso[1:]+percurso[:1]):
            x=math.atan2(a[1]-2677,a[0]-679);y=math.atan2(b[1]-2677,b[0]-679);angulo+=(y-x+math.pi)%math.tau-math.pi
        self.assertAlmostEqual(angulo,math.tau,places=4)
    def test_circuito_avanca_no_ponto_sem_esperar_respawn(self):
        d=plano_leopold();c=CircuitoLeopold(d['pontos'][0]['pos']);c.trecho=0;c.indice=0
        fim=c.trechos[0]['caminho'][-1];passo=c.destino(fim,0)
        self.assertEqual(passo['estado'],'andar');self.assertEqual(c.trecho,1)
    def test_exclui_alvo_longe_nao_hostil_morto_e_outra_especie(self):
        p=self.perfil();pl=dict(position=[679,2677],height=0)
        alvo=dict(position=[696,2663],height=0,hostile=True,hp=10,name='Batedor Hueron',template_id=1391)
        self.assertTrue(alvo_permitido(alvo,pl,p['base'],p))
        for mudanca in [dict(position=[780,2677]),dict(hostile=False),dict(hp=0),dict(template_id=1842),dict(height=20)]:
            self.assertFalse(alvo_permitido(dict(alvo,**mudanca),pl,p['base'],p))
    def test_perfil_preserva_skills_e_nao_renova_em_outro_mapa(self):
        p=self.perfil();self.assertEqual(p['skills'],DEFAULT['skills']);self.assertEqual(p['base'],[679,2677])
        self.assertFalse(p['renew_giovanni']);self.assertTrue(p['background_keys']);self.assertTrue(troca_direta_ativa(p['patrol_mode'],True))
    def test_fora_de_leopold_recusa_inicio_e_retorna_ao_mesmo_circuito(self):
        with self.assertRaises(RuntimeError):CircuitoLeopold((2749,876))
        self.assertIn(list(destino_retomada(self.perfil(),(679,2677))),[p['pos'] for p in plano_leopold()['pontos']])
    def test_configuracao_cria_backup_sem_modificar_combate(self):
        p=self.perfil();p['patrol_mode']='base';p['config_futura']={'preservar':True}
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/'profile.json';f.write_text(json.dumps(p),encoding='utf-8');r=configurar(f);novo=json.loads(f.read_text())
            self.assertEqual(json.loads(Path(r['backup']).read_text()),p)
            for campo in ['skills','items','hp_keys','mp_keys','reacoes','buff_keys','client_pid','client_hwnd','config_futura']:
                self.assertEqual(novo[campo],p[campo])

if __name__=='__main__':unittest.main()
