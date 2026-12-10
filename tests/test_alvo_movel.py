import unittest
from huntingaitan.combate.alvo_movel import AlvoMovel


class AlvoMovelTeste(unittest.TestCase):
    def alvo(self,nome='Verit Mutante',id_=10,x=1,hp=100):
        return dict(id=id_,name=nome,position=(x,0),hp=hp,hostile=True)

    def movendo(self,nome='Verit Mutante'):
        regra=AlvoMovel();regra.observar(self.alvo(nome),0)
        for i in range(1,6):regra.observar(self.alvo(nome,x=1+i*.03),i*.03)
        return regra,self.alvo(nome,x=1.15)

    def test_movimentos_pequenos_sao_acumulados_para_todos_mutantes(self):
        for nome in ('Verit Mutante','Penza Poderosa Mutante','Buto Mutante','Croshu Mutante das Cinzas','Planta Carnívora Mutante','Cão Mutante Croshu'):
            with self.subTest(nome=nome):
                regra,alvo=self.movendo(nome)
                self.assertTrue(regra.pronta("'",alvo,(0,0),.2,{},0))

    def test_troca_de_alvo_ou_ausencia_nao_herda_movimento(self):
        regra,alvo=self.movendo();regra.observar(self.alvo(id_=20),.2)
        self.assertFalse(regra.pronta('2',self.alvo(id_=20),(0,0),.3,{},0))
        regra.observar(None,.4)
        self.assertFalse(regra.pronta('2',alvo,(0,0),.5,{},0))

    def test_expiracao_morte_distancia_recarga_e_tecla_vazia(self):
        regra,alvo=self.movendo()
        for key,mob,pos,agora,cc,livre in (
            ('',alvo,(0,0),.2,{},0),
            ('2',dict(alvo,hp=0),(0,0),.2,{},0),
            ('2',dict(alvo,hostile=False),(0,0),.2,{},0),
            ('2',alvo,(20,0),.2,{},0),
            ('2',alvo,(0,0),2,{},0),
            ('2',alvo,(0,0),.2,{'recargas_atalhos':{'2':{'ready':False}}},0),
            ('2',alvo,(0,0),.2,{},.5)):
            self.assertFalse(regra.pronta(key,mob,pos,agora,cc,livre))

    def test_controle_e_conjuracao_bloqueiam_sem_depender_do_autoataque(self):
        regra,alvo=self.movendo()
        for estado in ('casting','stunned','paralyzed','frozen'):
            self.assertFalse(regra.pronta('2',alvo,(0,0),.2,{estado:True},0))
        self.assertTrue(regra.pronta('2',alvo,(0,0),.2,{'normal_ready':False},0))

    def test_tentativa_recusada_nao_repete_em_cada_quadro(self):
        regra,alvo=self.movendo();regra.tentar(.2)
        self.assertFalse(regra.pronta('2',alvo,(0,0),.3,{},0))
        regra.observar(dict(alvo,position=(1.4,0)),.9)
        self.assertTrue(regra.pronta('2',dict(alvo,position=(1.4,0)),(0,0),1.01,{},0))
