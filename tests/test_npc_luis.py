import struct,unittest
from unittest.mock import Mock,patch
from huntingaitan.leitura.npc_luis import conferir_luis,localizar_luis
from huntingaitan.entrada.ponte_camera import PonteCamera

class LuisTests(unittest.TestCase):
    def test_slot_descartado_com_nome_e_posicao_do_luis_e_ignorado(self):
        for identificador in (0,0xffffffff):
            d=Mock();d.cfg.side_effect={'ent_nome':0x19ac,'ent_pos':0x1c,'ent_id':4}.__getitem__
            d.read.side_effect=[b'Luis Mandez\0',struct.pack('<3f',1892.4,1066.4,31.38)]
            d.u32.return_value=identificador
            self.assertIsNone(conferir_luis(d,1511127692))
    def test_nome_e_local_do_npc_sao_exatos(self):
        d=Mock();d.cfg.side_effect={'ent_nome':0x19ac,'ent_pos':0x1c,'ent_id':4}.__getitem__
        d.read.side_effect=[b'Luis Mandez\0',struct.pack('<3f',1892,1066,0)]
        d.u32.return_value=2034
        self.assertEqual(conferir_luis(d,123456)['id'],2034)
        d.read.side_effect=[b'Lilola Hawn\0']
        self.assertIsNone(conferir_luis(d,123456))

    def test_abertura_usa_identidade_e_operacao_propria(self):
        p=PonteCamera.__new__(PonteCamera);p.dados=Mock(base=0x400000)
        p.dados.read.return_value=bytes.fromhex('558bec83ec28833d');p.pedir=Mock()
        npc={'ref':123456,'id':2034}
        with patch('huntingaitan.leitura.npc_luis.conferir_luis',return_value=npc):p.interagir_luis(npc)
        p.pedir.assert_called_once_with(11,parametro=123456,alvo_id=2034)

    def test_identidade_alterada_nao_envia_interacao(self):
        p=PonteCamera.__new__(PonteCamera);p.dados=Mock();p.pedir=Mock()
        with patch('huntingaitan.leitura.npc_luis.conferir_luis',return_value=None):
            with self.assertRaises(ValueError):p.interagir_luis({'ref':123456,'id':2034})
        p.pedir.assert_not_called()
