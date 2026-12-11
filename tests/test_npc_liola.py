import struct, unittest
from types import SimpleNamespace
from unittest.mock import Mock
from huntingaitan.leitura.npc_liola import conferir_liola,localizar_liola

class NpcTeste(unittest.TestCase):
    def test_identidade_exata_em_binario_e_posicao(self):
        d=Mock()
        d.cfg.side_effect={'ent_nome':0x19ac,'ent_pos':0x1c,'ent_id':4}.__getitem__
        d.read.side_effect=[b'Lilola Hawn\0',struct.pack('<3f',3439.4,687.4,0)]
        d.u32.return_value=2215
        self.assertEqual(conferir_liola(d,100000)['id'],2215)
        d.read.side_effect=[b'Clair Wright\0']
        self.assertIsNone(conferir_liola(d,100000))

    def test_pool_invalido_nao_e_percorrido(self):
        d=Mock(base=0x400000,layout={'entity_manager_offset':0x94,'entity_array_offset':0x18,'entity_count_rva':123,'entity_stride':0x39bc})
        d.cena_validada.return_value=0x100000
        d.u32.side_effect=[100,200,0xffffffff]
        with self.assertRaisesRegex(RuntimeError,'limites'):
            localizar_liola(d)
        d.read.assert_not_called()

    def test_interacao_usa_rotina_da_cena_e_nao_mensagem_de_mouse(self):
        from unittest.mock import patch
        from huntingaitan.entrada.ponte_camera import PonteCamera
        bridge=object.__new__(PonteCamera)
        bridge.dados=Mock(base=0x400000)
        bridge.dados.read.return_value=bytes.fromhex('558bec83ec28833d')
        bridge.pedir=Mock(return_value={'status':1})
        npc={'ref':123456,'id':2215,'nome':'lilola hawn','posicao':(3439.4,687.4)}
        with patch('huntingaitan.leitura.npc_liola.conferir_liola',return_value=npc):
            bridge.interagir_liola(npc)
        bridge.pedir.assert_called_once_with(9,parametro=123456,alvo_id=2215)

    def test_assinatura_diferente_nao_executa_rotina(self):
        from unittest.mock import patch
        from huntingaitan.entrada.ponte_camera import PonteCamera
        bridge=object.__new__(PonteCamera)
        bridge.dados=Mock(base=0x400000);bridge.dados.read.return_value=b'alterado'
        bridge.pedir=Mock();npc={'ref':123456,'id':2215}
        with patch('huntingaitan.leitura.npc_liola.conferir_liola',return_value=npc):
            with self.assertRaisesRegex(RuntimeError,'Assinatura'):
                bridge.interagir_liola(npc)
        bridge.pedir.assert_not_called()
