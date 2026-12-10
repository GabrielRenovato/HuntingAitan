import copy,math,unittest
from types import SimpleNamespace
from unittest.mock import Mock
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.caminhos_alternados import CaminhosAlternados,MODOS,comprimento,variacao_no_circuito
from huntingaitan.rotas.navegador_local import NavegadorLocal
from huntingaitan.rotas.circuito_termes import CircuitoTermes
from tests.test_navegacao_grade import grade


class CaminhosAlternadosTeste(unittest.TestCase):
    inicio=(2.5,12.5)
    fim=(26.5,12.5)
    chave=('termes_verit_leste',0,1)

    def test_revisitas_alternam_trajeto_normal_e_desvio_sem_trocar_destino(self):
        g=grade(31,25);a=CaminhosAlternados()
        normal=a.caminho(g,self.inicio,self.fim,('termes_verit_leste',0,0))
        self.assertEqual(normal[-1],self.fim);self.assertIsNone(a.via)
        outro=a.caminho(g,self.inicio,self.fim,self.chave)
        self.assertIsNotNone(a.via);self.assertNotEqual(outro,normal)
        depois=g.caminho(a.via,self.fim)
        self.assertLessEqual(comprimento(outro)+comprimento(depois),comprimento(normal)*1.25+2)
        self.assertFalse(set(outro[:-1])&set(depois[1:]))
        for caminho in (outro,depois):
            for p,q in zip(caminho,caminho[1:]):self.assertTrue(g.passagem(g.celula(p),g.celula(q)))

    def test_escolha_fica_estavel_ate_depois_do_combate(self):
        g=grade(31,25);a=CaminhosAlternados()
        a.caminho(g,self.inicio,self.fim,self.chave);via=a.via
        a.caminho(g,(4.5,12.5),self.fim,self.chave)
        self.assertEqual(a.via,via)
        n=NavegadorLocal(lambda d,p:g)
        n.planejar(None,self.inicio,0,self.fim,('circuito',0),0,controle_interno=True,alternativa=self.chave)
        via=n.alternancia.via
        n.planejar(None,(3.5,12.5),0,(5.5,12.5),('mob',42),.1,controle_interno=True)
        n.planejar(None,(4.5,12.5),0,self.fim,('circuito',0),.2,controle_interno=True,alternativa=self.chave)
        self.assertEqual(n.alternancia.via,via)

    def test_desvios_posteriores_podem_usar_outro_lado(self):
        g=grade(31,25);a=CaminhosAlternados()
        a.caminho(g,self.inicio,self.fim,self.chave);primeiro=a.via
        a.caminho(g,self.inicio,self.fim,('termes_verit_leste',0,3))
        self.assertLess((primeiro[1]-12.5)*(a.via[1]-12.5),0)

    def test_corredor_estreito_e_limite_da_caca_preservam_caminho_normal(self):
        g=grade(31,25,[(x,y) for x in range(31) for y in range(25) if y!=12])
        a=CaminhosAlternados();self.assertEqual(a.caminho(g,self.inicio,self.fim,self.chave),g.caminho(self.inicio,self.fim));self.assertIsNone(a.via)
        g=grade(31,25);limite=lambda p:abs(p[1]-12.5)<=2
        a=CaminhosAlternados();a.caminho(g,self.inicio,self.fim,self.chave,limite=limite)
        self.assertIsNone(a.via)

    def test_grade_parcial_nao_cria_passagem_fora_dela(self):
        g=grade(31,25);a=CaminhosAlternados()
        r=a.caminho(g,self.inicio,(60.5,12.5),self.chave,parcial=True)
        self.assertTrue(r);self.assertIsNone(a.via)
        self.assertTrue(all(g.livre(g.celula(p)) for p in r))

    def test_desvio_sem_saida_nao_manda_ir_e_voltar_pelo_mesmo_corredor(self):
        livres={(x,12) for x in range(31)}|{(14,y) for y in range(13,18)}
        g=grade(31,25,[(x,y) for x in range(31) for y in range(25) if (x,y) not in livres])
        a=CaminhosAlternados();r=a.caminho(g,self.inicio,self.fim,self.chave)
        self.assertIsNone(a.via)
        self.assertEqual(r,g.caminho(self.inicio,self.fim))

    def test_bloqueio_novo_abandona_desvio_e_usa_rota_normal(self):
        a=CaminhosAlternados();g=grade(31,25)
        a.caminho(g,self.inicio,self.fim,self.chave)
        bloqueada=g.celula(a.via);g2=grade(31,25,[bloqueada])
        r=a.caminho(g2,self.inicio,self.fim,self.chave)
        self.assertEqual(r,g2.caminho(self.inicio,self.fim));self.assertEqual(a.variante,'normal')

    def test_apos_passar_pelo_desvio_nao_volta_para_tocar_coordenada(self):
        a=CaminhosAlternados();g=grade(31,25)
        a.caminho(g,self.inicio,self.fim,self.chave)
        self.assertTrue(a.concluiu_etapa((20.5,12.5),self.chave))
        r=a.caminho(g,(20.5,12.5),self.fim,self.chave)
        self.assertEqual(r[-1],self.fim)
        self.assertTrue(all(p[0]>=20.5 for p in r))

    def test_waypoint_e_emendado_sem_estado_de_chegada_intermediaria(self):
        g=grade(31,25);ler=Mock(return_value=g);n=NavegadorLocal(ler)
        r=n.planejar(None,self.inicio,None,self.fim,('circuito',0),0,controle_interno=True,parcial=True,alternativa=self.chave)
        self.assertEqual(r['estado'],'andando');via=n.alternancia.via
        r=n.planejar(None,via,None,self.fim,('circuito',0),.2,controle_interno=True,parcial=True,alternativa=self.chave)
        self.assertEqual(r['estado'],'andando');self.assertEqual(n.rota[-1],self.fim)
        ler.assert_called_once()

    def test_nenhum_desvio_abre_passagem_por_desnivel_ou_colisao(self):
        g=grade(31,25,[(15,y) for y in range(25)])
        self.assertIsNone(CaminhosAlternados().caminho(g,self.inicio,self.fim,self.chave))
        alturas=[0 if x<15 else 30 for y in range(25) for x in range(31)]
        g=grade(31,25,alturas=alturas)
        self.assertIsNone(CaminhosAlternados().caminho(g,self.inicio,self.fim,self.chave))

    def test_sem_regiao_circuito_segundo_plano_ou_durante_retorno_nao_alterna(self):
        c=SimpleNamespace(trecho=0,voltas=1,trechos=[dict(caminho=[self.inicio,self.fim])])
        p=dict(alternate_paths=True,background_keys=True,patrol_mode='termes_verit_leste')
        for chave in (('mob',1),('base',0),('retirada',0),('busca',0)):
            self.assertIsNone(variacao_no_circuito(p,c,chave,self.inicio,lambda p:True))
        self.assertIsNone(variacao_no_circuito(p,c,('circuito',0),self.inicio,lambda p:False))
        self.assertIsNone(variacao_no_circuito(p,c,('circuito',0),self.inicio,lambda p:True,percurso=object()))
        for alteracao in (dict(alternate_paths=False),dict(background_keys=False),dict(patrol_mode='jardim_aereo'),dict(patrol_mode='mina_lenfer')):
            self.assertIsNone(variacao_no_circuito(dict(p,**alteracao),c,('circuito',0),self.inicio,lambda p:True))
        for modo in MODOS:
            resultado=variacao_no_circuito(dict(p,patrol_mode=modo),c,('circuito',0),self.inicio,lambda p:True)
            self.assertEqual(resultado,(self.fim,(modo,0,1)))

    def test_opcao_e_validada_sem_alterar_skills(self):
        p=copy.deepcopy(DEFAULT);skills=copy.deepcopy(p['skills'])
        self.assertTrue(validar(p)['alternate_paths'])
        self.assertFalse(validar(dict(p,alternate_paths=False))['alternate_paths'])
        self.assertEqual(validar(p)['skills'],skills)
        with self.assertRaises(ValueError):validar(dict(p,alternate_paths='sim'))


class FluidezCircuitoTeste(unittest.TestCase):
    def circuito(self):
        c=CircuitoTermes.__new__(CircuitoTermes)
        c.trechos=[dict(de=1,ate=2,caminho=[(1.5,10.5),(15.5,10.5)]),
                   dict(de=2,ate=1,caminho=[(15.5,10.5),(25.5,10.5)])]
        c.trecho=c.indice=c.voltas=0;c.espera_ate=None
        return c

    def test_duas_leituras_correndo_emendam_trecho_antes_de_parar(self):
        c=self.circuito();c.observar_area([],(9.5,10.5),0);c.observar_area([],(12.5,10.5),.4)
        r=c.destino((12.5,10.5),.4)
        self.assertEqual(r['estado'],'andar');self.assertEqual(c.trecho,1)

    def test_mob_leitura_antiga_ou_teleporte_nao_libera_ponto(self):
        for caso in ('mob','antiga','teleporte'):
            c=self.circuito();c.observar_area([],(11.5,10.5),0)
            c.observar_area([dict(id=1)] if caso=='mob' else [],(20.5,10.5) if caso=='teleporte' else (14.5,10.5),.4)
            r=c.destino((14.5,10.5),2 if caso=='antiga' else .4)
            self.assertEqual(r['estado'],'aguardar');self.assertEqual(c.trecho,0)


if __name__=='__main__':unittest.main()
