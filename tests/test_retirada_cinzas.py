import unittest
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.rotas.retirada_cinzas import caminho_retirada
from huntingaitan.rotas.retirada_penza import RetiradaPenza


class RetiradaCinzasTests(unittest.TestCase):
    def test_rota_contorna_muro_antes_de_aproximar_base(self):
        w,h=90,90
        flags=bytearray(w*h)
        for y in range(75):
            flags[y*w+45]=1
        grade=Grade((0,0),(0,0),w,h,bytes(flags),(0,)*(w*h),1)
        rota=caminho_retirada(grade,(35,20),(55,20))
        self.assertGreater(max(p[1] for p in rota),75)
        self.assertTrue(all(grade.linha_livre(grade.celula(a),grade.celula(b))
            for a,b in zip([(35,20)]+rota,rota)))
        retirada=RetiradaPenza(direta=True,base_segura=(55,20),
            planejador=lambda pos,base:caminho_retirada(grade,pos,base))
        retirada.iniciar((35,20))
        self.assertNotEqual(retirada.destino((35,20))['destino'],(55,20))
        for ponto in rota:
            retirada.destino(ponto)
        self.assertEqual(retirada.destino((55,20))['estado'],'chegou')

    def test_sem_rota_nao_ativa_retirada_direta(self):
        grade=Grade((0,0),(0,0),3,3,bytes([0,1,0]*3),(0,)*9,1)
        retirada=RetiradaPenza(direta=True,base_segura=(20,1),
            planejador=lambda pos,base:caminho_retirada(grade,pos,base))
        # Base distante evita que a tolerância de chegada cubra o muro.
        with self.assertRaises(RuntimeError):
            retirada.iniciar((0,1))
        self.assertFalse(retirada.ativa)
