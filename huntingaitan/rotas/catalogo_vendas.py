"""Histórico local de equipamentos efetivamente vendidos, compartilhado entre contas."""
import os,sqlite3
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path


class CatalogoVendas:
    def __init__(self,caminho=None):
        self.caminho=Path(caminho) if caminho else Path(os.environ.get('APPDATA',str(Path.home())))/'aika-caca-automatica'/'catalogo_vendas.sqlite3'
        self.caminho.parent.mkdir(parents=True,exist_ok=True)
        with closing(sqlite3.connect(str(self.caminho),timeout=1)) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE IF NOT EXISTS equipamentos (cliente_sha TEXT NOT NULL, item_id INTEGER NOT NULL, nome TEXT NOT NULL, preco INTEGER NOT NULL, vendas INTEGER NOT NULL, atualizado_em TEXT NOT NULL, PRIMARY KEY(cliente_sha,item_id))')
            db.commit()

    def consultar(self,sha,item_id):
        with closing(sqlite3.connect(str(self.caminho),timeout=1)) as db:
            db.row_factory=sqlite3.Row
            r=db.execute('SELECT nome,preco,vendas,atualizado_em FROM equipamentos WHERE cliente_sha=? AND item_id=?',(sha,item_id)).fetchone()
            return dict(r) if r else None

    def registrar(self,sha,item_id,nome,preco):
        if not sha or type(item_id) is not int or not 0<item_id<31000 or not nome or type(preco) is not int or preco<=0:
            raise ValueError('Venda sem identidade ou preço válido não entra no histórico')
        with closing(sqlite3.connect(str(self.caminho),timeout=1)) as db:
            db.execute('INSERT INTO equipamentos VALUES (?,?,?,?,1,?) ON CONFLICT(cliente_sha,item_id) DO UPDATE SET nome=excluded.nome,preco=excluded.preco,vendas=equipamentos.vendas+1,atualizado_em=excluded.atualizado_em',
                       (sha,item_id,nome,preco,datetime.now(timezone.utc).isoformat(timespec='seconds')))
            db.commit()
