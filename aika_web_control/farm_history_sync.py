"""Publica somente o histórico já salvo; não abre jogos nem pede administrador."""
import argparse
import ctypes
import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from farm_history import FarmHistory
from mobile_push import FirebaseHTTP, PRIVATE


class ReadOnlyStore:
    def __init__(self,path):self.path=Path(path).resolve()
    @contextmanager
    def db(self):
        connection=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,timeout=10)
        connection.row_factory=sqlite3.Row
        try:yield connection
        finally:connection.close()


class HistorySync:
    def __init__(self,root,private=PRIVATE,factory=FirebaseHTTP):
        self.private=Path(private);self.factory=factory;self.signature=None;self.cloud=None
        self.history=FarmHistory(ReadOnlyStore(Path(root)/'hunt_data/drops/drops.sqlite3'))
        self.devices=ReadOnlyStore(self.private/'mobile.sqlite3')

    def step(self):
        config=self.private/'firebase.json';signature=config.stat().st_mtime_ns
        if signature!=self.signature:
            self.cloud=self.factory(json.loads(config.read_text(encoding='utf-8')));self.signature=signature
        with self.devices.db() as db:uids=[row['uid'] for row in db.execute('SELECT uid FROM devices')]
        history=self.history.snapshot()
        for uid in uids:self.cloud.mirror_history(uid,history)
        return dict(synced_at=history['generated_at'],devices=len(uids))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--once',action='store_true');args=parser.parse_args()
    # Uma única publicação auxiliar por usuário do Windows.
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_bool,ctypes.c_wchar_p];kernel.CreateMutexW.restype=ctypes.c_void_p
    handle=kernel.CreateMutexW(None,False,'Local\\AikaDropsFarmHistorySync')
    if not handle:raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error()==183:return
    try:
        sync=HistorySync(Path(__file__).resolve().parent)
        while True:
            try:print(json.dumps(sync.step()),flush=True)
            except Exception as error:
                # Não imprime URLs, tokens ou conteúdo das credenciais.
                print(json.dumps(dict(error=type(error).__name__)),flush=True)
                if args.once:raise SystemExit(1)
            if args.once:return
            time.sleep(30)
    finally:
        kernel.CloseHandle.argtypes=[ctypes.c_void_p];kernel.CloseHandle(handle)


if __name__=='__main__':main()
