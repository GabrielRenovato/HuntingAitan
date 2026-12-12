import unittest
from huntingaitan.combate.fuga_jogadores import FugaJogadores

BASE=(2800.,1100.)
def planejador(pos,base):return [((pos[0]+base[0])/2,(pos[1]+base[1])/2)]

class FugaJogadoresTeste(unittest.TestCase):
    def test_jogador_perto_inicia_volta_ao_ponto_seguro(self):
        f=FugaJogadores(BASE,planejador)
        self.assertIsNone(f.observar([dict(id=5,name='longe',position=(2950,1150))],(2900,1150),0))
        self.assertEqual(f.observar([dict(id=5,name='pk',position=(2910,1150))],(2900,1150),1),'iniciar')
        passo=f.destino((2900,1150));self.assertEqual(passo['estado'],'andar')
        self.assertEqual(f.destino(BASE)['estado'],'chegou')

    def test_retoma_so_depois_de_30s_sem_ninguem_perto(self):
        f=FugaJogadores(BASE,planejador)
        f.observar([dict(id=5,name='pk',position=BASE)],BASE,0)
        self.assertIsNone(f.observar([],BASE,10))
        self.assertIsNone(f.observar([dict(id=5,name='pk',position=BASE)],BASE,20))
        self.assertIsNone(f.observar([],BASE,21))
        self.assertIsNone(f.observar([],BASE,50))
        self.assertEqual(f.observar([],BASE,51.1),'retomar');self.assertFalse(f.ativa)

if __name__=='__main__':unittest.main()
