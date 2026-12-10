import unittest
from huntingaitan.rotas.renovacao_giovanni import (
    CompraGiovanni, RetiradaGiovanni, pode_usar_cidade, opcao_favor, opcao_gratuita,
)

class RenovacaoTeste(unittest.TestCase):
    def test_retirada_exige_presenca_previa_e_ausencias_consecutivas(self):
        retirada = RetiradaGiovanni()
        self.assertFalse(any(retirada.observar_bencao(False) for _ in range(4)))
        retirada.observar_bencao(True)
        self.assertFalse(retirada.observar_bencao(False))
        self.assertFalse(retirada.observar_bencao(None))
        self.assertFalse(retirada.observar_bencao(False))
        self.assertFalse(retirada.observar_bencao(False))
        self.assertTrue(retirada.observar_bencao(False))
        self.assertFalse(retirada.observar_bencao(True))

    def test_pergaminho_so_uma_vez_na_base_confirmada_e_fora_de_combate(self):
        retirada = RetiradaGiovanni()
        for leitura in (True, False, False, False):
            retirada.observar_bencao(leitura)
        player = dict(position=(2682, 676), hp=100, hp_max=100)
        estado = dict(em_termes=True, em_foco=True, caca_parada=True,
                      em_combate=False, f5_confirmado=True)
        for chave, invalido in dict(em_termes=False, em_foco=False, caca_parada=False,
                                     em_combate=None, f5_confirmado=False).items():
            with self.subTest(chave=chave):
                self.assertFalse(retirada.autorizar_pergaminho(player, [], {}, **(estado | {chave: invalido})))
        self.assertFalse(retirada.autorizar_pergaminho(player | {'position': (2577, 675)}, [], {}, **estado))
        self.assertFalse(retirada.autorizar_pergaminho(player, None, {}, **estado))
        self.assertTrue(retirada.autorizar_pergaminho(player, [], {}, **estado))
        self.assertFalse(retirada.autorizar_pergaminho(player, [], {}, **estado))

    def test_gratuita_nao_confunde_com_favor_pago_e_exige_saldo_preservado(self):
        self.assertTrue(opcao_gratuita('Bendición de Giovanni'))
        self.assertFalse(opcao_gratuita('Favor de Giovanni [50000 Oro]'))
        self.assertFalse(opcao_gratuita('Bendicion de Giovanni [50000 Oro]'))
        c=CompraGiovanni(100000,[],custo=0)
        self.assertEqual(c.conferir(100000,[8500]),8500)
        self.assertIsNone(c.conferir(50000,[8500]))
    def test_nome_e_preco_aceitam_so_confusao_ocr_entre_zero_e_o(self):
        for texto in ('Favor de Giovanni [50000 Oro]','Favor de Giovanni [500o0 Oro]'):
            self.assertTrue(opcao_favor(texto))
        for texto in ('Favor de Giovanni [50050 Oro]','Favor de Giovanni [5000 Oro]',
                      'Favor de Giovanni [500000 Oro]','Bendicion de Giovanni [50000 Oro]'):
            self.assertFalse(opcao_favor(texto))
    def test_compra_exige_saldo_e_efeito_novo(self):
        c=CompraGiovanni(100000,[9001])
        self.assertIsNone(c.conferir(100000,[9001,8500]))
        self.assertIsNone(c.conferir(50000,[9001]))
        self.assertIsNone(c.conferir(50000,[8500,8501]))
        self.assertEqual(c.conferir(50000,[9001,9607]),9607)

    def test_nao_compra_de_novo_ou_sem_saldo(self):
        for ouro,efeitos in ((49999,[]),(100000,[8500])):
            with self.assertRaises(ValueError):CompraGiovanni(ouro,efeitos)

    def test_pergaminho_exige_leitura_sem_mobs_e_controle_livre(self):
        p=dict(position=(100,100),hp=100,hp_max=100)
        self.assertTrue(pode_usar_cidade(p,[],{}))
        self.assertFalse(pode_usar_cidade(p,None,{}))
        self.assertFalse(pode_usar_cidade(p,[dict(position=(110,100),hp=1)],{}))
        for k in ('casting','stunned','paralyzed','frozen'):
            self.assertFalse(pode_usar_cidade(p,[],{k:True}))
