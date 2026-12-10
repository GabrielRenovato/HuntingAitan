import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from drop_monitor import DropStore
from farm_history_sync import ReadOnlyStore,HistorySync
from mobile_push import FirebaseHTTP


class HistorySyncTests(unittest.TestCase):
    def test_publica_so_para_dispositivos_pareados_sem_alterar_banco(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);private=root/'private';private.mkdir()
            store=DropStore(root/'hunt_data/drops/drops.sqlite3')
            with sqlite3.connect(private/'mobile.sqlite3') as db:
                db.execute('CREATE TABLE devices(uid TEXT)');db.execute("INSERT INTO devices VALUES('pareado')")
            db.close()
            (private/'firebase.json').write_text(json.dumps(dict(project_id='teste')),encoding='utf-8')
            factory=Mock();sync=HistorySync(root,private,factory)
            result=sync.step();self.assertEqual(result['devices'],1)
            call=factory.return_value.mirror_history.call_args
            self.assertEqual(call.args[0],'pareado');self.assertEqual(call.args[1]['basis'],'observed_inventory_entries')
            factory.assert_called_once();sync.step();factory.assert_called_once()
            with ReadOnlyStore(store.path).db() as db:
                with self.assertRaises(sqlite3.OperationalError):db.execute('DELETE FROM events')

    def test_documento_independente_nao_sobrescreve_estado_alertas_ou_tokens(self):
        cloud=object.__new__(FirebaseHTTP);cloud.project='teste';cloud.session=Mock()
        cloud.mirror_history('pareado',dict(periods={},generated_at='2026-12-08T00:00:00+00:00'))
        call=cloud.session.patch.call_args
        self.assertTrue(call.args[0].endswith('/drop_devices/pareado/state/farm_history'))
        self.assertEqual(set(call.kwargs['json']['fields']),{'history_json','updated_at'})
