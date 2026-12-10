import sys
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from drop_monitor import DropStore
from farm_history import FarmHistory


class FarmHistoryTests(unittest.TestCase):
    def test_entradas_por_periodo_excluem_estoque_e_venda_preserva_historico(self):
        with tempfile.TemporaryDirectory() as folder:
            store=DropStore(Path(folder)/'drops.sqlite3')
            epoch=datetime(2026,12,8,18,25,tzinfo=timezone.utc).timestamp()
            at=lambda delta:datetime.fromtimestamp(epoch+delta,timezone.utc).isoformat(timespec='seconds')
            item=dict(id=1,name='Hira -Rango C-',quantity=100)
            store.observe('erza','p1',[item],at(-7200))
            store.observe('erza','p1',[dict(item,quantity=102)],at(-300))
            store.observe('erza','p1',[],at(-200))
            store.observe('alfeim','p2',[],at(-1200))
            store.observe('alfeim','p2',[dict(item,quantity=1)],at(-60))
            state=FarmHistory(store,clock=lambda:epoch).snapshot()
            for period in state['periods'].values():
                self.assertEqual(period['estimated_gold'],3*30875)
                self.assertEqual(period['quantity'],3)
            self.assertEqual(len(state['periods']['2h']['points']),12)
            self.assertEqual(len(state['periods']['24h']['points']),24)
            self.assertTrue(state['periods']['2h']['points'][-1]['partial'])

    def test_limites_cache_e_sem_preco(self):
        with tempfile.TemporaryDirectory() as folder:
            store=DropStore(Path(folder)/'drops.sqlite3');epoch=1796754300
            stamp=[epoch];history=FarmHistory(store,clock=lambda:stamp[0])
            iso=lambda t:datetime.fromtimestamp(t,timezone.utc).isoformat(timespec='seconds')
            with store.db() as db:
                for at,name in [(epoch-90000,'Hira -Rango C-'),(epoch-100,'Desconhecido'),(epoch+100,'Hira -Rango C-')]:
                    db.execute('INSERT INTO events(account,at,item_id,name,quantity) VALUES(?,?,?,?,?)',('erza',iso(at),1,name,2))
            state=history.snapshot();recent=state['periods']['24h']
            self.assertEqual(recent['estimated_gold'],0)
            self.assertEqual(recent['unpriced_quantity'],2)
            self.assertIs(state,history.snapshot())
            stamp[0]+=31
            self.assertIsNot(state,history.snapshot())
