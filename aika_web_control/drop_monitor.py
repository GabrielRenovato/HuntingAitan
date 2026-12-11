"""Leitura de entradas no inventário, com uma thread independente por conta."""
import json
import os
import sqlite3
import struct
import sys
import threading
import time
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from item_valuation import value_items,CLIENT_SHA

def _contrato():
    if str(SOURCE) not in sys.path:sys.path.insert(0,str(SOURCE))


def _hashes_validos():
    _contrato()
    from huntingaitan.leitura.contrato_cliente import HASH_MULTI as multi,HASH_2511
    return frozenset({multi,HASH_2511})


def _tabela_itens(sha):
    _contrato()
    from huntingaitan.leitura.contrato_cliente import rvas
    return rvas(sha)['itens']
from farm_rate import FarmRate
from farm_history import FarmHistory

ROOT=Path(__file__).resolve().parent
SOURCE=Path(os.environ.get('HUNTING_AITAN_ROOT',str(Path(__file__).resolve().parents[1])))
def load_accounts(raw=None):
    """Personagens monitorados. AIKA_DROPS_ACCOUNTS='salamito=Salamito,outra=Outra' troca a lista padrão."""
    raw=os.environ.get('AIKA_DROPS_ACCOUNTS','') if raw is None else raw
    pairs=[p.split('=',1) for p in raw.split(',') if p.strip()]
    if not pairs:return {'domination':'Domination','swethc':'SweThc','erza':'ErzaSama','alfeim':'alfeim'}
    if len(pairs)>4 or any(len(p)!=2 or not p[0].strip().isidentifier() or not p[1].strip() for p in pairs):
        raise ValueError('AIKA_DROPS_ACCOUNTS inválido; use id=Nome separados por vírgula (até 4)')
    return {k.strip().lower():v.strip() for k,v in pairs}


ACCOUNTS=load_accounts()
HASH_MULTI=CLIENT_SHA
EQUIPMENT_OFFSET=0x80014
EQUIPMENT_SLOTS=14


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def summarize_wallet(accounts):
    """Soma o saldo uma vez por personagem; não mistura cotação nem histórico."""
    known={};stale=[]
    for account in ACCOUNTS:
        state=accounts.get(account,{})
        gold=state.get('gold')
        if type(gold) is int and 0<=gold<=10**15:
            if state.get('status')=='online':known[account]=gold
            else:stale.append(account)
    return dict(gold=sum(known.values()) if known else None,
                known_accounts=len(known),total_accounts=len(ACCOUNTS),
                missing_accounts=[a for a in ACCOUNTS if a not in known],stale_accounts=stale)


def open_character_reader(account,windows,factory):
    """Reconecta por nome no mapa validado, sem escrever perfis dos Huntings."""
    matches=[];seen=set()
    for window in windows:
        key=(window['pid'],window['hwnd'])
        if key in seen:continue
        seen.add(key);reader=None
        try:
            reader=factory(window)
            if (reader.sha256 in _hashes_validos() and
                    reader.snapshot()['player'].get('name','').casefold()==ACCOUNTS[account].casefold()):
                matches.append(reader);reader=None
        except (RuntimeError,OSError,ValueError):pass
        finally:
            if reader is not None:reader.close()
    if len(matches)==1:return matches[0]
    for reader in matches:reader.close()
    if matches:raise RuntimeError('Mais de um cliente identificado como '+ACCOUNTS[account]+'; aguardando identificação única')
    raise RuntimeError('Aguardando '+ACCOUNTS[account]+' entrar no mapa do jogo')


class DropStore:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
                CREATE TABLE IF NOT EXISTS farm_observation_starts (
                    account TEXT PRIMARY KEY, at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS baselines (
                    account TEXT PRIMARY KEY, identity TEXT NOT NULL, items TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, account TEXT NOT NULL,
                    at TEXT NOT NULL, item_id INTEGER NOT NULL, name TEXT NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity>0));
                CREATE INDEX IF NOT EXISTS events_account ON events(account,id);
                CREATE INDEX IF NOT EXISTS events_at ON events(at,id);
                CREATE TABLE IF NOT EXISTS inventory_snapshots (
                    account TEXT PRIMARY KEY, identity TEXT NOT NULL,
                    items TEXT NOT NULL, at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS ownership_baselines (
                    account TEXT PRIMARY KEY, identity TEXT NOT NULL, items TEXT NOT NULL);
            ''')
            db.execute('INSERT OR IGNORE INTO farm_observation_starts(account,at) SELECT account,MIN(at) FROM events GROUP BY account')

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        try:
            with db:yield db
        finally:db.close()

    def observe(self,account,identity,items,at=None,*,equipped=None):
        """A bolsa alimenta a tela; bolsa + equipados definem entradas novas."""
        counts=Counter()
        names={}
        for item in items:
            if item['id']<=0 or item['quantity']<1:
                raise ValueError('Item recebido com quantidade inválida')
            counts[item['id']]+=item['quantity'];names[item['id']]=item['name']
        identity=str(identity);at=at or now()
        owned=counts.copy()
        if equipped is not None:
            for item in equipped:
                if item['id']<=0 or item['quantity']<1:raise ValueError('Equipamento recebido com quantidade inválida')
                owned[item['id']]+=item['quantity']
        added=[]
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('INSERT OR IGNORE INTO farm_observation_starts(account,at) VALUES(?,?)',(account,at))
            row=db.execute('SELECT identity,items FROM baselines WHERE account=?',(account,)).fetchone()
            old={int(k):v for k,v in json.loads(row['items']).items()} if row and row['identity']==identity else None
            prior_owned=old
            if equipped is not None:
                row=db.execute('SELECT identity,items FROM ownership_baselines WHERE account=?',(account,)).fetchone()
                prior_owned={int(k):v for k,v in json.loads(row['items']).items()} if row and row['identity']==identity else None
                if prior_owned is None or dict(owned)!=prior_owned:
                    db.execute('INSERT OR REPLACE INTO ownership_baselines(account,identity,items) VALUES(?,?,?)',
                               (account,identity,json.dumps(dict(owned))))
            if old is not None and prior_owned is not None:
                for item_id,quantity in counts.items():
                    delta=min(quantity,owned[item_id]-prior_owned.get(item_id,0))
                    if delta>0:
                        db.execute('INSERT INTO events(account,at,item_id,name,quantity) VALUES(?,?,?,?,?)',
                                   (account,at,item_id,names[item_id],delta))
                        added.append(dict(item_id=item_id,name=names[item_id],quantity=delta))
            if old is None or dict(counts)!=old:
                db.execute('INSERT OR REPLACE INTO baselines(account,identity,items) VALUES(?,?,?)',
                           (account,identity,json.dumps(dict(counts))))
            inventory=json.dumps([dict(item_id=k,name=names[k],quantity=q) for k,q in sorted(counts.items())],ensure_ascii=False)
            current=db.execute('SELECT identity,items FROM inventory_snapshots WHERE account=?',(account,)).fetchone()
            if not current or current['identity']!=identity or current['items']!=inventory:
                db.execute('INSERT OR REPLACE INTO inventory_snapshots(account,identity,items,at) VALUES(?,?,?,?)',
                           (account,identity,inventory,at))
        return added

    def snapshot(self):
        with self.db() as db:
            recent=[dict(r) for r in db.execute('SELECT * FROM events ORDER BY id DESC LIMIT 200')]
            inventories=list(db.execute('SELECT account,items,at FROM inventory_snapshots ORDER BY account'))
            received_totals={r['account']:dict(r) for r in db.execute('''SELECT account,SUM(quantity) AS quantity,
                COUNT(*) AS entries,COUNT(DISTINCT item_id) AS types,MIN(at) AS first_at
                FROM events GROUP BY account''')}
        items=[];totals={}
        for row in inventories:
            current=json.loads(row['items'])
            items.extend(dict(i,account=row['account'],last_at=row['at']) for i in current)
            totals[row['account']]=dict(account=row['account'],quantity=sum(i['quantity'] for i in current),
                                       types=len(current),inventory_changed_at=row['at'])
        items.sort(key=lambda i:(-i['quantity'],i['name'],i['account']))
        valuation=value_items(items,totals)
        return dict(inventory_mode='current',items=items,recent=recent,totals=totals,
                    valuation=valuation,received_totals=received_totals)

    def export(self):
        with self.db() as db:
            return [dict(r) for r in db.execute('SELECT * FROM events ORDER BY id')]


    def farm_history(self,seconds=600):
        from datetime import timedelta
        cutoff=(datetime.now(timezone.utc)-timedelta(seconds=seconds)).isoformat(timespec='seconds')
        with self.db() as db:
            starts={r['account']:r['at'] for r in db.execute('SELECT account,at FROM farm_observation_starts')}
            events=[dict(r) for r in db.execute('SELECT account,at,item_id,name,quantity FROM events WHERE at>? ORDER BY at,id',(cutoff,))]
        return dict(starts=starts,events=events)


def decode_inventory(raw,metadata,*,equipped=False):
    """0x429f94 lê int16 em +0x10; tipo 0 usa a união de refino, não pilhas."""
    slots=EQUIPMENT_SLOTS if equipped else 140
    if len(raw)!=slots*20:raise RuntimeError('Inventário incompleto')
    items=[]
    for slot in range(slots):
        record=raw[slot*20:(slot+1)*20]
        item_id,base=struct.unpack_from('<HH',record)
        if not item_id:continue
        if (item_id!=base and not equipped) or not 0<item_id<31000:
            raise RuntimeError('Inventário mudando durante a leitura')
        meta=metadata(item_id)
        quantity=1
        # Itens com prazo ([3 dias], [30 dias]) guardam um horario de 32 bits em +0x10;
        # a palavra alta preenchida identifica esse caso, que conta como uma unidade.
        if meta['type']!=0 and meta['stack_limit']>1 and not struct.unpack_from('<H',record,0x12)[0]:
            quantity=struct.unpack_from('<h',record,0x10)[0]
            if not 1<=quantity<=meta['stack_limit']:
                raise RuntimeError('Quantidade da pilha não confirmada')
        items.append(dict(id=item_id,name=meta['name'],quantity=quantity))
    return items


class NativeInventory:
    """Somente ReadProcessMemory; não instala ponte nem envia comandos."""
    def __init__(self,account):
        if str(SOURCE) not in sys.path:sys.path.insert(0,str(SOURCE))
        self.account=account;self.reader=None;self.binding=None;self.cache={};self.discovery_after=0.

    def close(self):
        if self.reader:self.reader.close()
        self.reader=None;self.binding=None;self.cache={}

    def read(self):
        from huntingaitan.leitura.dados_internos import DadosInternos
        from huntingaitan.leitura.janela_cliente import enumerar_clientes
        if self.reader is None:
            if time.monotonic()<self.discovery_after:raise RuntimeError('Aguardando '+ACCOUNTS[self.account]+' entrar no mapa do jogo')
            self.discovery_after=time.monotonic()+2.
            self.reader=open_character_reader(self.account,enumerar_clientes(),DadosInternos)
            self.binding=(self.reader.pid,self.reader.hwnd)
        binding=self.binding
        d=self.reader
        if d.sha256 not in _hashes_validos():raise RuntimeError('Leitura de equipamentos não validada para este cliente')
        player=d.snapshot()['player']
        if player.get('name','').casefold()!=ACCOUNTS[self.account].casefold():
            raise RuntimeError('Personagem em carregamento ou diferente do perfil selecionado')
        context=d.u32(d.base+d.cfg('context_rva'))
        raw=d.read(context+0x80130,140*20)
        equipped_raw=d.read(context+EQUIPMENT_OFFSET,EQUIPMENT_SLOTS*20)
        bags=d.read(context+0x80c20,7*20)
        active={i for i in range(7) if struct.unpack_from('<H',bags,i*20)[0]}
        if not active or any(struct.unpack_from('<H',raw,i*20)[0] and i//20 not in active for i in range(140)):
            raise RuntimeError('Mochilas ainda não carregadas; aguardando leitura estável')
        gold=struct.unpack('<Q',d.read(context+0x80cb0,8))[0]
        if not context or gold>10**15:raise RuntimeError('Inventário ainda não carregado')
        if (d.u32(d.base+d.cfg('context_rva'))!=context or raw!=d.read(context+0x80130,140*20)
                or equipped_raw!=d.read(context+EQUIPMENT_OFFSET,EQUIPMENT_SLOTS*20)):
            raise RuntimeError('Inventário mudando; aguardando próxima leitura')
        def metadata(item_id):
            if item_id not in self.cache:
                table=d.read(d.base+_tabela_itens(d.sha256)+item_id*0x1d0,0x148)
                self.cache[item_id]=dict(name=table[:64].split(b'\0')[0].decode('cp1252',errors='replace') or ('Item '+str(item_id)),
                    type=struct.unpack_from('<H',table,0x100)[0],stack_limit=struct.unpack_from('<h',table,0x142)[0])
            return self.cache[item_id]
        items=decode_inventory(raw,metadata)
        equipped=decode_inventory(equipped_raw,metadata,equipped=True)
        # A segunda comparação inclui o tempo das consultas de nomes.
        if (d.u32(d.base+d.cfg('context_rva'))!=context or raw!=d.read(context+0x80130,140*20)
                or equipped_raw!=d.read(context+EQUIPMENT_OFFSET,EQUIPMENT_SLOTS*20)):
            raise RuntimeError('Inventário mudou durante a identificação dos itens')
        return dict(identity=f'{binding[0]}:{binding[1]}:{context}',items=items,equipped=equipped,gold=gold,pid=binding[0])


class DropMonitor:
    def __init__(self,store,factory=NativeInventory,interval=1.0):
        self.store=store;self.factory=factory;self.interval=interval
        self.stop=threading.Event();self.lock=threading.Lock();self.threads=[]
        self.rate=FarmRate(ACCOUNTS,history=store.farm_history())
        self.history=FarmHistory(store)
        self.states={a:dict(name=n,status='connecting',message='Conectando ao inventário',last_seen=None)
                     for a,n in ACCOUNTS.items()}

    def start(self):
        for account in ACCOUNTS:
            thread=threading.Thread(target=self.worker,args=(account,),name='drops-'+account,daemon=True)
            self.threads.append(thread);thread.start()

    def worker(self,account):
        reader=self.factory(account)
        try:
            while not self.stop.is_set():
                try:
                    sample=reader.read()
                    added=self.store.observe(account,sample['identity'],sample['items'],equipped=sample['equipped'])
                    self.rate.observe(account,added)
                    with self.lock:self.states[account].update(status='online',message='Monitorando',last_seen=now(),gold=sample['gold'],pid=sample['pid'])
                except Exception as error:
                    reader.close()
                    with self.lock:self.states[account].update(status='offline',message=str(error))
                self.stop.wait(self.interval)
        finally:reader.close()

    def snapshot(self):
        result=self.store.snapshot()
        with self.lock:result['accounts']={a:dict(v) for a,v in self.states.items()}
        result['wallet']=summarize_wallet(result['accounts'])
        result['farm_rate']=self.rate.snapshot()
        result['farm_history']=self.history.snapshot()
        for state in result['accounts'].values():
            if state.get('status')!='online' and 'gold' in state:
                state['last_known_gold']=state.pop('gold')
        result['server_time']=now()
        return result

    def close(self):
        self.stop.set()
        for thread in self.threads:thread.join(timeout=3)
