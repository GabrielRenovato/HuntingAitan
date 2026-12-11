import struct,unittest
from unittest.mock import MagicMock
from huntingaitan.leitura.estado_inventario import estado_inventario

class EstadoInventarioTests(unittest.TestCase):
    def dados(self,aberto=True,id_=0x7391):
        d=MagicMock();d.cena_validada.return_value=0x100000;d.u32.return_value=0x200000
        raw=bytearray(0x6c);raw[0x29]=int(aberto)
        struct.pack_into('<I',raw,0x34,id_)
        struct.pack_into('<4f',raw,0x5c,620,310,310,274)
        d.read.return_value=bytes(raw)
        return d
    def test_painel_aberto_fornece_posicao_sem_captura(self):
        s=estado_inventario(self.dados())
        self.assertTrue(s['aberto']);self.assertEqual(s['ponto'],(775,324))
        self.assertEqual(s['escala'],1)
    def test_painel_fechado_nao_usa_geometria_antiga(self):
        s=estado_inventario(self.dados(False))
        self.assertFalse(s['aberto']);self.assertNotIn('ponto',s)
    def test_outro_painel_nao_autoriza_clique(self):
        with self.assertRaises(RuntimeError):estado_inventario(self.dados(id_=0x2301))
