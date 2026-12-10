"""Chat recebido, somente leitura e com uma thread independente por personagem."""
import hashlib
import json
import re
import sqlite3
import struct
import threading
from contextlib import contextmanager
from pathlib import Path
from drop_monitor import ACCOUNTS,NativeInventory,now

HASH_MULTI='e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3'


def received(line,player):
    """Canal da linha, cor e prefixo precisam concordar; avisos não têm remetente."""
    prefix=line['prefix'].strip();text=line['text'].strip();kind=line['channel_id'];rgb=line['color']&0xffffff
    if not text or not prefix.endswith('>'):return None
    if kind==0 and rgb==0xffffff:
        match=re.fullmatch(r'(?:\[[^\]]{1,20}\]\s+)?([^:>\[\]]+)>',prefix)
        if not match:return None
        sender=match[1].strip()
        channel='local'
    elif kind==1 and rgb==0xff99ff:
        match=re.fullmatch(r'\[W\]\s+([^:>]+):([^>]+)>',prefix)
        if not match:return None
        sender,recipient=(v.strip() for v in match.groups())
        if recipient.casefold()!=player.casefold():return None
        channel='whisper'
    else:return None
    if sender.casefold()==player.casefold() or not 1<=len(sender)<=64:return None
    return dict(channel=channel,sender=sender,text=text[:2000])


def group_lines(lines):
    """A continuação usa alpha zero; junta apenas trechos da mesma mensagem."""
    groups=[]
    for line in lines:
        key=line['key']
        if groups and line['color']>>24==0 and (line['prefix'],line['channel_id'])==(groups[-1]['prefix'],groups[-1]['channel_id']):
            groups[-1]['text']+=line['text'];groups[-1]['keys'].append(key)
        else:groups.append(dict(line,keys=[key]))
    for g in groups:g['key']=hashlib.sha256(json.dumps(g.pop('keys')).encode()).hexdigest()
    return groups


class NativeChat:
    def __init__(self,account):self.inventory=NativeInventory(account)
    def close(self):self.inventory.close()
    def read(self):
        sample=self.inventory.read();d=self.inventory.reader
        if d.sha256!=HASH_MULTI:raise RuntimeError('Layout de chat não validado para este cliente')
        scene=d.cena_validada();ptr=d.u32(scene+0x334c)
        if not ptr:raise RuntimeError('Chat ainda não carregado')
        # Construtor/recepção 0x4c0ea0..0x4c1361; SListBox::Add 0x66c980.
        header=d.read(ptr,0x1f4);count=struct.unpack_from('<h',header,0x1ec)[0]
        capacity=struct.unpack_from('<I',header,0x1cc)[0]
        if struct.unpack_from('<I',header)[0]!=d.base+0x330c84 or not 0<=count<=capacity<=128 or capacity<1:
            raise RuntimeError('Lista do chat fora do contrato validado')
        raw=d.read(ptr+0x1f4,count*4) if count else b'';lines=[]
        for offset in range(0,len(raw),4):
            item=struct.unpack_from('<I',raw,offset)[0]
            if not item:raise RuntimeError('Linha do chat em atualização')
            record=d.read(item,0x548)
            if struct.unpack_from('<I',record)[0]!=d.base+0x32fee8:continue
            child=struct.unpack_from('<I',record,0x53c)[0]
            # +0x544 é o item vinculado opcional, não o pacote do chat.
            # Sussurros comuns e mensagens sem item têm esse ponteiro zerado.
            linked_item=struct.unpack_from('<I',record,0x544)[0]
            if not child:continue
            linked_raw=d.read(linked_item,20) if linked_item else b''
            prefix=record[0x2b4:0x3b4].split(b'\0')[0].decode('cp1252',errors='strict')
            text_raw=d.read(child+0x2b4,256)
            text=text_raw.split(b'\0')[0].decode('cp1252',errors='strict')
            color=struct.unpack_from('<I',record,0x29c)[0]
            rgb=color&0xffffff
            channel_id=1 if rgb==0xff99ff and prefix.startswith('[W]') else 0 if rgb==0xffffff else -1
            if d.u32(item)!=d.base+0x32fee8 or d.u32(item+0x53c)!=child or d.u32(item+0x544)!=linked_item or d.read(child+0x2b4,256)!=text_raw:
                raise RuntimeError('Chat mudou durante a leitura')
            key=hashlib.sha256(struct.pack('<III',item,child,linked_item)+linked_raw+prefix.encode('utf-8')+text_raw).hexdigest()
            lines.append(dict(key=key,prefix=prefix,text=text,color=color,channel_id=channel_id))
        if d.cena_validada()!=scene or d.u32(scene+0x334c)!=ptr or (count and raw!=d.read(ptr+0x1f4,count*4)) or d.read(ptr+0x1ec,2)!=header[0x1ec:0x1ee]:
            raise RuntimeError('Lista do chat mudou durante a leitura')
        return dict(identity=sample['identity']+':'+str(scene)+':'+str(ptr),lines=group_lines(lines))


class ChatStore:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
            CREATE TABLE IF NOT EXISTS baseline(account TEXT PRIMARY KEY,identity TEXT NOT NULL,keys TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS chat_events(id INTEGER PRIMARY KEY AUTOINCREMENT,account TEXT NOT NULL,
                at TEXT NOT NULL,channel TEXT NOT NULL,sender TEXT NOT NULL,text TEXT NOT NULL);
            ''')
    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row
        try:
            with db:yield db
        finally:db.close()
    def latest(self):
        with self.db() as db:return db.execute('SELECT COALESCE(MAX(id),0) FROM chat_events').fetchone()[0]
    def events_after(self,event_id):
        with self.db() as db:return [dict(r,kind='chat') for r in db.execute('SELECT * FROM chat_events WHERE id>? ORDER BY id LIMIT 200',(event_id,))]
    def recent(self,limit=30):
        with self.db() as db:return [dict(r,kind='chat') for r in db.execute('SELECT * FROM chat_events ORDER BY id DESC LIMIT ?',(limit,))]
    def observe(self,account,identity,lines,at=None):
        keys=[line['key'] for line in lines];added=[]
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE');row=db.execute('SELECT identity,keys FROM baseline WHERE account=?',(account,)).fetchone()
            previous=json.loads(row['keys']) if row and row['identity']==identity else None
            if previous is not None:
                # Preserva histórico após reiniciar o coletor. Se perdeu toda a
                # sobreposição, estabelece referência nova sem disparar mensagens antigas.
                overlap=0
                for size in range(min(len(previous),len(keys)),0,-1):
                    if previous[-size:]==keys[:size]:overlap=size;break
                if overlap or not previous:
                    for line in lines[overlap:]:
                        event=received(line,ACCOUNTS[account])
                        if event:
                            cursor=db.execute('INSERT INTO chat_events(account,at,channel,sender,text) VALUES(?,?,?,?,?)',
                                (account,at or now(),event['channel'],event['sender'],event['text']))
                            added.append(dict(event,id=cursor.lastrowid,kind='chat',account=account))
            db.execute('INSERT OR REPLACE INTO baseline VALUES(?,?,?)',(account,identity,json.dumps(keys)))
        return added


class ChatMonitor:
    def __init__(self,store,factory=NativeChat,interval=1):
        self.store=store;self.factory=factory;self.interval=interval;self.stop=threading.Event();self.threads=[];self.lock=threading.Lock()
        self.states={a:dict(status='connecting',message='Conectando ao chat') for a in ACCOUNTS}
    def start(self):
        for account in ACCOUNTS:
            thread=threading.Thread(target=self.worker,args=(account,),name='chat-'+account,daemon=True);self.threads.append(thread);thread.start()
    def worker(self,account):
        reader=self.factory(account)
        try:
            while not self.stop.is_set():
                try:
                    value=reader.read();self.store.observe(account,value['identity'],value['lines'])
                    with self.lock:self.states[account]=dict(status='online',message='Chat monitorado',last_seen=now())
                except Exception as error:
                    reader.close()
                    with self.lock:self.states[account]=dict(status='offline',message=str(error)[:160])
                self.stop.wait(self.interval)
        finally:reader.close()
    def snapshot(self):
        with self.lock:return dict(accounts={k:dict(v) for k,v in self.states.items()},recent=self.store.recent())
    def close(self):
        self.stop.set()
        for thread in self.threads:thread.join(timeout=3)
