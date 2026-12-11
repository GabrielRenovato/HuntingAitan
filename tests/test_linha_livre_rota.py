import unittest
from types import SimpleNamespace
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.combate.hunt_native import alvo_com_linha_livre


def grade(bloqueadas):
    largura=altura=40
    flags=bytes(1 if (x,y) in bloqueadas else 0 for y in range(altura) for x in range(largura))
    return Grade((0,0),(0,0),largura,altura,flags,(0,)*(largura*altura),1)


class LinhaLivreRotaTeste(unittest.TestCase):
    def test_pedra_entre_personagem_e_mob_nao_impede_o_alvo(self):
        pedra={(x,y) for x in range(15,20) for y in range(17,24)}
        nav=SimpleNamespace(grade=grade(pedra))
        self.assertTrue(alvo_com_linha_livre(dict(position=(30.5,20.5)),(5.5,20.5),nav))

    def test_parede_que_exige_volta_longa_continua_bloqueando(self):
        parede={(20,y) for y in range(0,39)}
        nav=SimpleNamespace(grade=grade(parede))
        self.assertFalse(alvo_com_linha_livre(dict(position=(25.5,5.5)),(15.5,5.5),nav))


if __name__=='__main__':unittest.main()
