import unittest
from unittest import mock
import numpy as np
from huntingaitan.rotas.interface_npc import InterfaceNPC

class NadaAbertoTeste(unittest.TestCase):
    def ui(self,linhas):
        u=InterfaceNPC.__new__(InterfaceNPC)
        u.achar=lambda *a,**k:None
        u.ler=mock.Mock(return_value=[dict(nome=n) for n in linhas])
        return u
    def test_uma_leitura_cobre_todas_as_janelas(self):
        tela=np.zeros((10,10,3),np.uint8)
        with mock.patch('huntingaitan.plataforma.rodando_no_wine',return_value=True):
            u=self.ui(['danillsalenko','reparar']);self.assertTrue(u.nada_aberto(tela));self.assertEqual(u.ler.call_count,1)
            self.assertFalse(self.ui(['venderoitem']).nada_aberto(tela))
            self.assertFalse(self.ui(['inventario']).nada_aberto(tela))
            self.assertFalse(self.ui(['reparartodososequipamentos']).nada_aberto(tela))

if __name__=='__main__':unittest.main()
