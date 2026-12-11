import unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
from huntingaitan.configuracao.perfil_hunt import validar
from huntingaitan.rotas.interface_jardim import InterfaceJardim
from huntingaitan.rotas.operacoes_mina import entrar_jardim


class JardimEliteTests(unittest.TestCase):
    def test_perfil_antigo_mantem_dificil_e_aceita_elite(self):
        self.assertEqual(validar({})['jardim_difficulty'],'dificil')
        self.assertEqual(validar({'jardim_difficulty':'elite'})['jardim_difficulty'],'elite')
        with self.assertRaises(ValueError):validar({'jardim_difficulty':'normal'})

    def test_reentrada_repassa_dificuldade_escolhida(self):
        for dificuldade in ('elite','dificil'):
            with patch('huntingaitan.rotas.operacoes_mina.entrar_dungeon',return_value=True) as entrar:
                self.assertTrue(entrar_jardim(object(),SimpleNamespace(jardim_difficulty=dificuldade),lambda e:None))
                self.assertEqual(entrar.call_args.kwargs['dificuldade'],dificuldade)
                self.assertEqual(entrar.call_args.kwargs['spawn'],(3351,3295))

    def test_menu_elite_nao_seleciona_dificil(self):
        ui=InterfaceJardim();ui.dificuldade='elite'
        pedidos=[]
        def achar(tela,nome,*a,**kw):
            pedidos.append(nome)
            if nome=='titulo_calabouco':return {'ponto':(500,100),'escala':1}
            if nome=='elite':return {'ponto':(500,300)}
            return None
        ui.achar=achar
        acao=ui.entrada(np.zeros((768,1024,3),np.uint8))
        self.assertEqual(acao['acao'],'selecionar_elite')
        self.assertNotIn('jardim_dificil',pedidos)
