import sys
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from farm_rate import FarmRate
from drop_monitor import DropStore


class FarmRateTests(unittest.TestCase):
    def setUp(self):
        self.time=0.;self.rate=FarmRate(['erza','alfeim'],clock=lambda:self.time)
    def entry(self,quantity=1,name='Hira -Rango C-',id_=4543):return dict(item_id=id_,name=name,quantity=quantity)

    def test_estoque_inicial_nao_gera_renda_e_primeiro_minuto_nao_extrapola(self):
        self.rate.observe('erza',[self.entry(100)])
        self.time=30;self.rate.observe('erza',[self.entry(2)])
        self.assertIsNone(self.rate.snapshot()['gold_per_hour'])
        self.time=600;state=self.rate.snapshot()
        self.assertEqual(state['estimated_gold'],61750);self.assertEqual(state['gold_per_hour'],370500)
        self.assertEqual(state['scope'],'rolling_window');self.assertEqual(state['window_seconds'],600)
        self.time=630;self.assertEqual(self.rate.snapshot()['gold_per_hour'],0)

    def test_conta_que_entrou_depois_tem_amostra_propria_e_um_minuto_de_aquecimento(self):
        self.rate.observe('erza',[]);self.time=1800
        self.rate.observe('alfeim',[self.entry(100)])
        self.rate.observe('alfeim',[self.entry(1)])
        self.rate.observe('erza',[self.entry(2)])
        first=self.rate.snapshot()
        self.assertEqual(first['gold_per_hour'],370500)
        self.assertIsNone(first['per_account']['alfeim']['gold_per_hour'])
        self.assertTrue(first['partial'])
        self.time=1860;state=self.rate.snapshot()
        self.assertEqual(state['per_account']['alfeim']['gold_per_hour'],1852500)
        self.assertEqual(state['gold_per_hour'],2223000)
        self.assertEqual(state['per_account']['alfeim']['elapsed_seconds'],60)

    def test_itens_sem_preco_e_sessao_reiniciada(self):
        self.rate.observe('erza',[]);self.time=3600
        self.rate.observe('erza',[self.entry(5,'Desconhecido',999)])
        self.assertEqual(self.rate.snapshot()['gold_per_hour'],0)
        self.assertEqual(self.rate.snapshot()['unpriced_quantity'],5)
        restarted=FarmRate(['erza'],clock=lambda:self.time)
        self.assertIsNone(restarted.snapshot()['gold_per_hour'])

    def test_venda_e_desequipar_nao_inflam_taxa_mas_outro_item_igual_conta(self):
        with tempfile.TemporaryDirectory() as folder:
            store=DropStore(Path(folder)/'drops.sqlite3');gear=dict(id=1147,name='Silueta-T3 x2',quantity=1)
            def sample(items,equipped):self.rate.observe('erza',store.observe('erza','p1',items,equipped=equipped))
            sample([],[gear]);sample([gear],[]);self.time=3600
            self.assertEqual(self.rate.snapshot()['gold_per_hour'],0)
            sample([dict(gear,quantity=2)],[])
            self.assertEqual(self.rate.snapshot()['gold_per_hour'],455544)
            sample([],[])
            self.assertEqual(self.rate.snapshot()['gold_per_hour'],455544)

    def test_media_por_item_quantidade_preco_e_contribuicao_em_gold(self):
        self.rate.observe('erza',[]);self.time=590
        self.rate.observe('erza',[self.entry(10),self.entry(20,'Kaiji -Rango B-',999)])
        self.time=600;s=self.rate.snapshot();items={i['name']:i for i in s['items']}
        self.assertEqual(items['Hira -Rango C-']['quantity_per_hour'],60)
        self.assertEqual(items['Hira -Rango C-']['gold_per_hour'],1852500)
        self.assertEqual(items['Kaiji -Rango B-']['quantity_per_hour'],120)
        self.assertEqual(items['Kaiji -Rango B-']['gold_per_hour'],1400160)
        self.assertEqual(s['gold_per_hour'],3252660)
        self.assertEqual(s['quantity'],30)

    def test_janela_recente_nao_divide_pelo_tempo_antigo_do_coletor(self):
        self.rate.observe('erza',[]);self.time=100
        self.rate.observe('erza',[self.entry(1000)])
        self.time=3600;self.rate.observe('erza',[self.entry(10)])
        state=self.rate.snapshot()
        self.assertEqual(state['estimated_gold'],308750)
        self.assertEqual(state['gold_per_hour'],1852500)
        self.assertEqual(state['elapsed_seconds'],600)
        self.assertEqual(len(self.rate.entries['erza']),1)
        self.time=4200;state=self.rate.snapshot()
        self.assertEqual(state['estimated_gold'],0);self.assertEqual(state['gold_per_hour'],0)
        self.assertEqual(state['items'],[])

    def test_duas_contas_mesmo_item_somam_taxas_e_quantidades(self):
        self.rate.observe('erza',[]);self.rate.observe('alfeim',[])
        self.time=590;self.rate.observe('erza',[self.entry(2)]);self.rate.observe('alfeim',[self.entry(3)])
        self.time=600;s=self.rate.snapshot()
        self.assertEqual(s['items'][0]['quantity'],5)
        self.assertEqual(s['items'][0]['quantity_per_hour'],30)
        self.assertEqual(s['gold_per_hour'],sum(a['gold_per_hour'] for a in s['per_account'].values()))

    def test_restaurar_de_historico_nao_conta_evento_antigo_ou_do_futuro(self):
        wall=1800000000
        stamp=lambda age:datetime.fromtimestamp(wall-age,timezone.utc).isoformat()
        history=dict(starts={'erza':stamp(10000)},events=[dict(self.entry(2),account='erza',at=stamp(100)),
            dict(self.entry(1000),account='erza',at=stamp(601)),dict(self.entry(9000),account='erza',at=stamp(-10))])
        restored=FarmRate(['erza'],clock=lambda:self.time,history=history,wall_clock=lambda:wall)
        state=restored.snapshot();self.assertEqual(state['estimated_gold'],61750)
        self.assertEqual(state['gold_per_hour'],370500)
        restored.observe('erza',[]);self.assertEqual(restored.snapshot()['estimated_gold'],61750)
        self.time=500;self.assertEqual(restored.snapshot()['gold_per_hour'],0)

    def test_banco_preserva_janela_apos_reabrir_sem_transformar_mochila_em_loot(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'drops.sqlite3';store=DropStore(path)
            before=(datetime.now(timezone.utc)-timedelta(seconds=700)).isoformat(timespec='seconds')
            store.observe('erza','p1',[dict(id=4543,name='Hira -Rango C-',quantity=100)],at=before)
            store.observe('erza','p1',[dict(id=4543,name='Hira -Rango C-',quantity=102)])
            restored=FarmRate(['erza'],history=DropStore(path).farm_history())
            self.assertEqual(restored.snapshot()['gold_per_hour'],370500)
            self.assertEqual(restored.snapshot()['items'][0]['quantity'],2)

    def test_itens_sem_cotacao_tem_quantidade_hora_mas_nao_receita(self):
        self.rate.observe('erza',[]);self.time=590
        self.rate.observe('erza',[self.entry(5,'Desconhecido',999)])
        self.time=600;state=self.rate.snapshot();item=state['items'][0]
        self.assertEqual(item['quantity_per_hour'],30);self.assertIsNone(item['gold_per_hour'])
        self.assertIsNone(item['estimated_gold']);self.assertEqual(state['gold_per_hour'],0)


if __name__=='__main__':unittest.main()
