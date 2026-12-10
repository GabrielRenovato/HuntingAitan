import tempfile,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from huntingaitan.rotas.catalogo_vendas import CatalogoVendas


class CatalogoVendasTeste(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.caminho=Path(self.temp.name)/'catalogo.sqlite3';self.cat=CatalogoVendas(self.caminho)

    def test_persiste_id_e_versao_com_preco_e_quantidade_de_vendas(self):
        self.cat.registrar('sha1',1041,'Espada del Tirpitz',50456)
        self.cat.registrar('sha1',1041,'Espada del Tirpitz',49000)
        c=CatalogoVendas(self.caminho);v=c.consultar('sha1',1041)
        self.assertEqual((v['nome'],v['preco'],v['vendas']),('Espada del Tirpitz',49000,2))
        self.assertIsNone(c.consultar('sha2',1041));self.assertIsNone(c.consultar('sha1',1042))

    def test_quatro_contas_podem_registrar_sem_perder_contagem(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _:self.cat.registrar('sha1',1041,'Espada',50),range(20)))
        self.assertEqual(self.cat.consultar('sha1',1041)['vendas'],20)

    def test_preco_ou_id_invalido_nao_entram_no_historico(self):
        for item,preco in ((0,10),(40000,10),(1041,0),(1041,-1)):
            with self.assertRaises(ValueError):self.cat.registrar('sha1',item,'Espada',preco)
        self.assertIsNone(self.cat.consultar('sha1',1041))


if __name__=='__main__':unittest.main()
