import sys
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from item_valuation import prices,normalize,sale_prices,CLIENT_SHA


class PriceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        path=Path(self.temp.name)/'ausente.sqlite3'
        self.patch=patch('item_valuation.SALES_CATALOG',path);self.patch.start();self.addCleanup(self.patch.stop)
    def test_precos_unitarios_informados_e_nomes_do_cliente(self):
        expected={'Hira -Rango C-':30875,'Kaiji -Rango C-':7724,'Tela Timo':619,
                  'Polvo de gemas':3663,'Cuero de escamas endurecido':1703,'Alto Baiján':2974,
                  'Cerimita':821,'Fibra de furanos':458,'Cuero de hoja':529,'Pasión':171,
                  'zapatos tijie':14649,'Zapatos Nebula':15606,'Silueta-T3 x2':75924,
                  'Armadura de Marktoon':47073,'Escudo Bellator':15147,'Globo de nebulosa':15606,
                  'Botas Biorencia':14688,'Guanteletes Floga':16830,'La esencia del agua':34,'Ethlon':3400,'Mithril':230,
                  'Cuero grueso y escamoso':708,'Cuero de escamas':164,'Fibra de timo':142,
                  'Cerimite reforzado':2374,'Hoja de cuero grueso':2027,
                  'Hira -Rango B-':46750,'Kaiji -Rango B-':11668,'Globo Bobiano Superior':24735,
                  'Guantes Leila superiores':39678,'Globo Superior de Medellín':45543,
                  'Globo Superior Civilis':27795,'Guanteletes de Estea Superior':47481,
                  'Sombrero Lubra Luna':11594,'Portiagigas x2':42755,'Tapa de zafiro superior':14068,
                  'F-Logia':43792,'Vestido de Eirene':24004,'Varita Allencure':39219,
                  'Espada del Tirpitz':50456,'Agiotita':757,'Calabaza':544,
                  'Botas Lubra Luna':8721,'Personal de Eonia':44659,'Zapatos Balone':9316,
                  'Hoja española':45220,'Guante Lubra Luna':8721,'Casco Arger Sturm':13464,
                  'Lingote de Agiotita':1649,'Timo Scroll':1347}
        for name,value in expected.items():
            with self.subTest(name=name):self.assertEqual(prices()[normalize(name)],value)

    def test_acentos_caixa_e_hifens_sem_corresponder_outro_rank_ou_outro_item(self):
        self.assertEqual(prices()[normalize(' ALTO BAIJAN ')],2974)
        self.assertEqual(prices()[normalize('PASION')],171)
        for name in ('Hira -Rango A-','Kaiji -Rango A-','Cerimite','Hoja de cuero','Escultura de la Pasión','Extracto de Pasión [7 días]'):
            with self.subTest(name=name):self.assertNotIn(normalize(name),prices())


class SalePriceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'catalogo.sqlite3';self.clock=10.
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('CREATE TABLE equipamentos(cliente_sha TEXT,item_id INTEGER,nome TEXT,preco INTEGER,vendas INTEGER)')
            db.commit()
        for target,value in [('item_valuation.SALES_CATALOG',self.path),('item_valuation.time.monotonic',lambda:self.clock)]:
            p=patch(target,value);p.start();self.addCleanup(p.stop)
        sale_prices.cache_clear();self.addCleanup(sale_prices.cache_clear)

    def registrar(self,name='Armadura nova do Jardim',price=43210,*,count=1,sha=CLIENT_SHA,id_=1100):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('INSERT INTO equipamentos VALUES(?,?,?,?,?)',(sha,id_,name,price,count))
            db.commit()

    def test_apenas_vendas_confirmadas_do_cliente_validado_entram(self):
        self.registrar();self.registrar('Outra versao',sha='outro-hash');self.registrar('So abriu pergunta',count=0)
        self.registrar('Preco invalido',price=-1);self.registrar('ID invalido',id_=50000)
        catalog=prices()
        self.assertEqual(catalog[normalize('Armadura nova do Jardim')],43210)
        for name in ('Outra versao','So abriu pergunta','Preco invalido','ID invalido'):
            self.assertNotIn(normalize(name),catalog)

    def test_venda_nova_aparece_sem_reiniciar_aplicativo(self):
        self.assertNotIn(normalize('Armadura nova do Jardim'),prices())
        self.registrar();self.clock+=2.1
        self.assertEqual(prices()[normalize('Armadura nova do Jardim')],43210)

    def test_preco_manual_tem_prioridade_e_dict_nao_vaza_mutacoes(self):
        self.registrar('Hira C',price=1)
        catalog=prices();self.assertEqual(catalog[normalize('Hira C')],30875)
        catalog[normalize('Hira C')]=0
        self.assertEqual(prices()[normalize('Hira C')],30875)

    def test_nome_ambiguo_entre_ids_nao_vira_cotacao(self):
        self.registrar();self.registrar(price=999,id_=1101)
        self.assertNotIn(normalize('Armadura nova do Jardim'),prices())

    def test_banco_ausente_ou_invalido_preserva_precos_manuais(self):
        self.path.write_bytes(b'nao e sqlite')
        self.assertEqual(prices()[normalize('Hira C')],30875)
        self.path.unlink();self.clock+=2.1
        self.assertEqual(prices()[normalize('Hira C')],30875)

    def test_estoque_e_media_por_hora_usam_novo_preco(self):
        from drop_monitor import DropStore
        from farm_rate import FarmRate
        self.registrar();store=DropStore(Path(self.temp.name)/'drops.sqlite3')
        store.observe('domination','cliente',[dict(id=1100,name='Armadura nova do Jardim',quantity=2)])
        self.assertEqual(store.snapshot()['valuation']['estimated_gold'],86420)
        rate=FarmRate(['domination'],clock=lambda:self.clock)
        rate.observe('domination',[]);self.clock+=60
        rate.observe('domination',[dict(item_id=1100,name='Armadura nova do Jardim',quantity=2)])
        self.assertEqual(rate.snapshot()['gold_per_hour'],86420*60)


if __name__=='__main__':unittest.main()
