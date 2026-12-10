import struct
import unittest
from unittest.mock import MagicMock,patch
from huntingaitan.leitura.modal_cte import localizar_cte
from huntingaitan.entrada.ponte_camera import PonteCamera,montar,CTE_CANCELAR_RVAS


class ModalCTETests(unittest.TestCase):
    def dados(self,tipo=0x6171,visivel=1,indice=0):
        d=MagicMock();d.cena_validada.return_value=0x100000
        d.u32.return_value=0x200000
        raw=bytearray(0xb0)
        struct.pack_into('<I',raw,4,0x100000)
        struct.pack_into('<I',raw,8+indice*4,0x300000)
        struct.pack_into('<I',raw,0xa4+indice*4,tipo)
        d.read.side_effect=lambda a,n:bytes(raw) if a==0x200000 else bytes([visivel])
        return d

    def test_tres_paineis_identificados_sem_texto_imagem(self):
        for i in range(3):
            m=localizar_cte(self.dados(indice=i))
            self.assertEqual(m['indice'],i)
            self.assertEqual(m['cancelar'],(0x467a,0x47aa,0x48f6)[i])

    def test_outro_modal_ou_painel_oculto_nao_e_cte(self):
        self.assertIsNone(localizar_cte(self.dados(tipo=0x6730)))
        self.assertIsNone(localizar_cte(self.dados(visivel=0)))

    def test_troca_de_cena_impede_cancelamento(self):
        d=self.dados();d.cena_validada.side_effect=[0x100000,0x400000]
        with self.assertRaises(RuntimeError):localizar_cte(d)

    def test_cancelamento_exige_desaparecimento_real(self):
        p=PonteCamera.__new__(PonteCamera);p.dados=MagicMock(base=0x400000)
        p.dados.sha256=next(iter(CTE_CANCELAR_RVAS))
        raw=bytearray(0x32);raw[:6]=bytes.fromhex('55 8b ec 83 ec 48')
        for offset,botao in ((0x1f,0x467a),(0x26,0x47aa),(0x2d,0x48f6)):
            raw[offset:offset+5]=bytes([0x3d])+struct.pack('<I',botao)
        p.dados.read.return_value=bytes(raw)
        p.pedir=MagicMock(return_value={'resultado':1})
        modal={'indice':1,'painel':0x300000}
        with patch('huntingaitan.leitura.modal_cte.localizar_cte',side_effect=[modal,None]):
            self.assertTrue(p.cancelar_cte())
        p.pedir.assert_called_once_with(10,parametro=1,alvo_id=0x300000)
        p.dados.read.assert_called_with(0x5b09a0,0x32)
        with patch('huntingaitan.leitura.modal_cte.localizar_cte',return_value=modal):
            with self.assertRaises(RuntimeError):p.cancelar_cte()

    def test_endereco_antigo_ou_assinatura_errada_nao_e_executado(self):
        p=PonteCamera.__new__(PonteCamera);p.dados=MagicMock(base=0x400000)
        p.dados.sha256=next(iter(CTE_CANCELAR_RVAS))
        p.dados.read.return_value=bytes(0x32)
        p.pedir=MagicMock()
        with patch('huntingaitan.leitura.modal_cte.localizar_cte',return_value={'indice':0,'painel':123}):
            with self.assertRaises(RuntimeError):p.cancelar_cte()
        p.pedir.assert_not_called()

    def test_callback_compila_com_cancelamento_restrito(self):
        self.assertTrue(montar(0x10000000,0x10001000,0x400000))
