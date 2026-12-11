import struct,unittest
from types import SimpleNamespace
from huntingaitan.leitura.contrato_cliente import RVAS,HASH_2511,HASH_MULTI,HASH_ORIGINAL,rvas,rvas_de,com_paineis
from huntingaitan.entrada.ponte_camera import montar,HASHES,CTE_CANCELAR_RVAS


class ContratoClienteTeste(unittest.TestCase):
    def test_todas_as_versoes_tem_as_mesmas_chaves(self):
        chaves=set(RVAS[HASH_MULTI])
        for sha,r in RVAS.items():self.assertEqual(set(r),chaves,sha)

    def test_cliente_2511_tem_ponte_paineis_e_cte(self):
        self.assertIn(HASH_2511,HASHES)
        self.assertEqual(CTE_CANCELAR_RVAS[HASH_2511],0x1b0bb0)
        self.assertTrue(com_paineis(SimpleNamespace(sha256=HASH_2511)))
        self.assertFalse(com_paineis(SimpleNamespace(sha256=HASH_ORIGINAL)))

    def test_hash_desconhecido_e_recusado(self):
        with self.assertRaisesRegex(RuntimeError,'contrato'):rvas('0'*64)
        with self.assertRaisesRegex(RuntimeError,'contrato'):rvas_de(SimpleNamespace(sha256='0'*64))

    def test_ponte_2511_chama_somente_enderecos_novos(self):
        base=0x400000;novo=montar(0x20000000,0x21000000,base,rvas=RVAS[HASH_2511])
        antigo=montar(0x20000000,0x21000000,base,rvas=RVAS[HASH_MULTI])
        for chave in ('camera','selecionar','habilidade','focar','acao_cena','movimento','vt_movimento','reviver','cena_ativa','contexto','cte_cancelar'):
            self.assertIn(struct.pack('<I',base+RVAS[HASH_2511][chave]),novo,chave)
            self.assertNotIn(struct.pack('<I',base+RVAS[HASH_MULTI][chave]),novo,chave)
            self.assertIn(struct.pack('<I',base+RVAS[HASH_MULTI][chave]),antigo,chave)
        for chave in ('ctl_dificuldade','ctl_entrar','ctl_grupo','ctl_passe','reviver_modo1','reviver_modo2'):
            self.assertIn(struct.pack('<I',base+RVAS[HASH_2511][chave]),novo,chave)


if __name__=='__main__':unittest.main()
