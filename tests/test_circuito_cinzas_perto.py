import copy,math,unittest
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.combate.hunt_native import alvo_permitido
from huntingaitan.rotas.circuito_cinzas import plano_cinzas
from huntingaitan.rotas.circuito_cinzas_perto import CircuitoCinzasPerto,dentro_cinzas_perto,plano_cinzas_perto
from huntingaitan.rotas.recuperacao_morte import destino_retomada
from huntingaitan.rotas.renovacao_termes import dentro_circuito


class CircuitoCinzasPertoTest(unittest.TestCase):
    def test_modo_fixa_base_e_alvo_sem_mudar_o_resto(self):
        original=copy.deepcopy(DEFAULT)
        p=validar(dict(original,patrol_mode='cinzenta_croshu_perto',base=[1,2],auto_base=True,radius=10,target='qualquer'))
        self.assertEqual((p['base'],p['radius'],p['target'],p['auto_base'],p['data_source']),([2882,1154],50,'croshu',False,'native'))
        self.assertEqual(original,DEFAULT)

    def test_so_os_tres_croshus_juntos_entram(self):
        p=validar(dict(patrol_mode='cinzenta_croshu_perto'))
        def mob(pos,nome='Croshu Mutante das Cinzas'):return dict(position=pos,height=0,hp=100,hostile=True,name=nome)
        for pos in ((2885,1196),(2881,1156),(2905,1143)):
            self.assertTrue(alvo_permitido(mob(pos),dict(position=pos,height=0),p['base'],p))
        for pos in ((2725,1102),(2686,1089)):
            self.assertFalse(alvo_permitido(mob(pos),dict(position=pos,height=0),p['base'],p))
        self.assertFalse(alvo_permitido(mob((2881,1156),'Cão Mutante Croshu'),dict(position=(2881,1156),height=0),p['base'],p))

    def test_croshu_abaixo_do_tronco_continua_alvo(self):
        p=validar(dict(patrol_mode='cinzenta_croshu_perto'))
        mob=dict(position=(2890,1200),height=-1.,hp=100,hostile=True,name='Croshu Mutante das Cinzas')
        self.assertTrue(alvo_permitido(mob,dict(position=(2884.5,1177.7),height=4.3),p['base'],p))
        self.assertFalse(alvo_permitido(mob,dict(position=(2884.5,1177.7),height=9.),p['base'],p))

    def test_trechos_vem_do_circuito_de_cinco_e_fecham_a_volta(self):
        d=plano_cinzas_perto();cinco={(t['de'],t['ate']):t['caminho'] for t in plano_cinzas()['trechos']}
        self.assertEqual([(t['de'],t['ate']) for t in d['trechos']],[(7,8),(8,9),(9,7)])
        self.assertEqual(d['trechos'][0]['caminho'],cinco[(7,8)]);self.assertEqual(d['trechos'][1]['caminho'],cinco[(8,9)])
        volta=d['trechos'][2]['caminho']
        self.assertEqual(volta[0],cinco[(8,9)][-1]);self.assertEqual(volta[-1],cinco[(7,8)][0])
        self.assertTrue(all(max(abs(a[0]-b[0]),abs(a[1]-b[1]))<=1 for a,b in zip(volta,volta[1:])))
        self.assertEqual(d['fontes'],plano_cinzas()['fontes'])

    def test_circuito_visita_os_tres_e_repete(self):
        c=CircuitoCinzasPerto((2882,1154));visitados=[]
        for i in range(3):
            t=c.trechos[c.trecho];fim=t['caminho'][-1];visitados.append(t['ate'])
            self.assertEqual(c.destino(fim,i*6)['estado'],'aguardar');c.destino(fim,i*6+5.1)
        self.assertEqual(set(visitados),{7,8,9});self.assertEqual(c.voltas,1)

    def test_sem_croshu_vivo_espera_no_centro_em_vez_de_rodar(self):
        from huntingaitan.rotas.circuito_cinzas_perto import centro_espera
        c=CircuitoCinzasPerto((2882,1154));pos=(2903,1145)
        c.observar_area([],pos,10.);c.observar_area([],pos,10.4)
        passo=c.destino(pos,10.5)
        self.assertEqual(passo['estado'],'andar');self.assertEqual(passo['destino'],centro_espera())
        centro=centro_espera();c.observar_area([],centro,11.);c.observar_area([],centro,11.4)
        self.assertEqual(c.destino(centro,11.5)['estado'],'aguardar')
        # Croshu reapareceu: volta ao circuito normal.
        c.observar_area([dict(id=1,position=(2885,1196))],centro,12.)
        self.assertNotEqual(c.destino(centro,12.1).get('chave'),('centro_cinzas_perto',))

    def test_retomada_e_renovacao_conhecem_o_modo(self):
        self.assertTrue(dentro_circuito('cinzenta_croshu_perto',(2882,1154)))
        self.assertFalse(dentro_circuito('cinzenta_croshu_perto',(2697,1106)))
        self.assertIn(destino_retomada(dict(patrol_mode='cinzenta_croshu_perto'),(2900,1150)),[(2885,1196),(2881,1156),(2905,1143)])
        with self.assertRaises(RuntimeError):CircuitoCinzasPerto((2697,1106))


if __name__=='__main__':unittest.main()


class TroncoCinzentaTest(unittest.TestCase):
    def test_tronco_bloqueado_na_grade_e_fora_da_rota(self):
        from huntingaitan.rotas.navegacao_grade import OBSTACULOS,aplicar_obstaculos
        from huntingaitan.rotas.circuito_cinzas_perto import centro_espera
        ob=OBSTACULOS[(2560,768)]
        for t in plano_cinzas_perto()['trechos']:
            self.assertFalse([q for q in t['caminho'] if (math.floor(q[0]),math.floor(q[1])) in ob])
        self.assertNotIn(tuple(map(math.floor,centro_espera())),ob)
        flags=aplicar_obstaculos((2560,768),(300,380),40,40,bytearray(1600))
        self.assertTrue(flags[(1168-768-380)*40+(2887-2560-300)]&1)
        self.assertFalse(flags[(1162-768-380)*40+(2879-2560-300)]&1)
