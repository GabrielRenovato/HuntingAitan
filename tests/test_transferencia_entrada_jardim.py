import copy
import unittest
from types import SimpleNamespace
from huntingaitan.rotas.confirmacao_entrada_jardim import registrar_entrada, consumir_entrada, transicao_nativa_confirmada


class TransferenciaTeste(unittest.TestCase):
    def setUp(self):
        self.player=dict(position=(3351.4,3295.4),hp=100)
        self.c=SimpleNamespace()
        self.d=SimpleNamespace(pid=20,hwnd=30,cena_validada=lambda:1000,u32=lambda a:1,
                               snapshot=lambda:dict(player=self.player))
        registrar_entrada(self.d,self.c,'dificil',self.player,origem='nativa',relogio=lambda:10)

    def test_transfere_confirmacao_uma_vez_sem_imagem(self):
        self.assertTrue(consumir_entrada(self.d,self.c,'dificil',relogio=lambda:11))
        self.assertFalse(consumir_entrada(self.d,self.c,'dificil',relogio=lambda:12))

    def test_recusa_outro_cliente_dificuldade_cena_mapa_expiracao_e_saida(self):
        original=copy.deepcopy(self.c.jardim_entrada_confirmada)
        for campo,valor in [('pid',99),('hwnd',99),('dificuldade','elite'),('cena',99),('mapa',99),('em',-100)]:
            with self.subTest(campo=campo):
                self.c.jardim_entrada_confirmada=dict(original,**{campo:valor})
                self.assertFalse(consumir_entrada(self.d,self.c,'dificil',relogio=lambda:11))
        self.c.jardim_entrada_confirmada=original
        self.player['position']=(1837,1092)
        self.assertFalse(consumir_entrada(self.d,self.c,'dificil',relogio=lambda:11))

    def test_nao_exige_troca_do_id_de_mapa_para_transicao_nativa(self):
        n=SimpleNamespace(confirmada=True,enviados={('dificuldade',1000,9000),('grupo',1000,9100)})
        self.assertTrue(transicao_nativa_confirmada(n,(3351,3295),(1837,1092),(3351,3295)))
        self.assertFalse(transicao_nativa_confirmada(n,(3351,3295),(3351,3295),(3351,3295)))
        self.assertFalse(transicao_nativa_confirmada(n,(3500,3200),(1837,1092),(3351,3295)))
        n.confirmada=False
        self.assertFalse(transicao_nativa_confirmada(n,(3351,3295),(1837,1092),(3351,3295)))

    def test_sem_prova_preserva_conferencia_inicial(self):
        self.c.jardim_entrada_confirmada=None
        self.assertFalse(consumir_entrada(self.d,self.c,'dificil'))
