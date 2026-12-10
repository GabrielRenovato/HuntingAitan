"""Pareamento, regras de raros e entrega persistente via Firebase HTTP v1."""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import quote
from drop_monitor import ACCOUNTS,now

PRIVATE=Path(os.environ.get('AIKA_DROPS_PRIVATE_DIR',str(Path(os.environ.get('LOCALAPPDATA',str(Path.home()))) / 'AikaDrops/private')))
PACKAGE='com.huntingaitan.drops'
DEFAULT_PREFS=dict(enabled=True,keywords=['enterrada'],item_ids=[],accounts=list(ACCOUNTS),
                   chat_enabled=True,chat_local=True,chat_whisper=True,chat_ring=True,chat_app_version=0,chat_accounts=list(ACCOUNTS))


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(text)).casefold() if not unicodedata.combining(c)).strip()


def preferences(value):
    if not isinstance(value,dict):raise ValueError('Lista de alertas inválida')
    enabled=value.get('enabled',True)
    if not isinstance(enabled,bool):raise ValueError('Estado de alertas inválido')
    result=dict(enabled=enabled)
    for key,default in [('keywords',['enterrada']),('item_ids',[]),('accounts',list(ACCOUNTS))]:
        seq=value.get(key,default)
        if not isinstance(seq,list) or len(seq)>50:raise ValueError('Lista de alertas muito longa')
        if key=='keywords':
            if any(not isinstance(s,str) or not 1<=len(s.strip())<=100 for s in seq):raise ValueError('Nome de raro inválido')
            seq=list(dict.fromkeys(s.strip() for s in seq))
        elif key=='item_ids':
            if any(type(i) is not int or not 1<=i<31000 for i in seq):raise ValueError('ID de item inválido')
            seq=list(dict.fromkeys(seq))
        elif any(a not in ACCOUNTS for a in seq):raise ValueError('Personagem desconhecido')
        result[key]=seq
    for key in ('chat_enabled','chat_local','chat_whisper','chat_ring'):
        result[key]=value.get(key,True)
        if type(result[key]) is not bool:raise ValueError('Estado de alerta de chat inválido')
    seq=value.get('chat_accounts',list(ACCOUNTS))
    if not isinstance(seq,list) or len(seq)>4 or any(a not in ACCOUNTS for a in seq):raise ValueError('Contas do chat inválidas')
    result['chat_accounts']=list(dict.fromkeys(seq))
    version=value.get('chat_app_version',0)
    if type(version) is not int or not 0<=version<=10000:raise ValueError('Versão de aplicativo inválida')
    result['chat_app_version']=version
    return result


def matches(event,prefs):
    if event.get('kind')=='chat':
        return bool(prefs.get('chat_enabled',True) and event['account'] in prefs.get('chat_accounts',list(ACCOUNTS))
                    and event.get('channel') in ('local','whisper') and prefs.get('chat_'+event['channel'],True))
    return bool(prefs['enabled'] and event['account'] in prefs['accounts'] and
                (event['item_id'] in prefs['item_ids'] or any(normalize(k) in normalize(event['name']) for k in prefs['keywords'])))


def message(event,token):
    if event.get('kind')=='chat':
        event_id='chat_'+str(event['id']);channel='Sussurro' if event['channel']=='whisper' else 'Chat próximo'
        # Som controlado pelo app também em segundo plano; a notificação comum
        # com payload notification não executaria nosso temporizador no Android.
        return dict(message=dict(token=token,
            data=dict(event_id=event_id,account=event['account'],account_name=ACCOUNTS[event['account']],kind='chat',
                      channel=event['channel'],sender=event['sender'],text=event['text'],title=channel+' · '+ACCOUNTS[event['account']],
                      body=event['sender']+': '+event['text'],at=event.get('at',now()),ring='true' if event.get('ring',True) else 'false'),
            android=dict(priority='HIGH',ttl='3600s')))
    event_id=str(event['id'])
    return dict(message=dict(token=token,
        notification=dict(title='Drop raro · '+ACCOUNTS[event['account']],body=event['name']+' ×'+str(event['quantity'])),
        data={k:str(v) for k,v in dict(event_id=event_id,account=event['account'],account_name=ACCOUNTS[event['account']],
                item_id=event['item_id'],name=event['name'],quantity=event['quantity']).items()},
        android=dict(priority='HIGH',ttl='86400s',notification=dict(channel_id='rare_drops',tag='drop_'+event_id,default_sound=True))))


class MobileStore:
    def __init__(self,path):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.db() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.executescript('''
            CREATE TABLE IF NOT EXISTS devices(uid TEXT PRIMARY KEY,token TEXT NOT NULL,prefs TEXT NOT NULL,since_id INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS cursor(id INTEGER PRIMARY KEY CHECK(id=1),event_id INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS deliveries(event_id INTEGER NOT NULL,uid TEXT NOT NULL,payload TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0,
              PRIMARY KEY(event_id,uid));
            CREATE TABLE IF NOT EXISTS chat_cursor(id INTEGER PRIMARY KEY CHECK(id=1),event_id INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS chat_deliveries(event_id INTEGER NOT NULL,uid TEXT NOT NULL,payload TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'pending',attempts INTEGER NOT NULL DEFAULT 0,next_at REAL NOT NULL DEFAULT 0,
              PRIMARY KEY(event_id,uid));
            ''')
            if 'chat_since_id' not in {r[1] for r in db.execute('PRAGMA table_info(devices)')}:
                db.execute('ALTER TABLE devices ADD COLUMN chat_since_id INTEGER NOT NULL DEFAULT 0')

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row
        try:
            with db:yield db
        finally:db.close()

    def initialize(self,event_id):
        with self.db() as db:db.execute('INSERT OR IGNORE INTO cursor VALUES(1,?)',(event_id,))

    def cursor(self):
        with self.db() as db:return db.execute('SELECT event_id FROM cursor WHERE id=1').fetchone()[0]

    def register(self,uid,token,prefs,event_id,chat_event_id=0):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',uid):raise ValueError('Identidade do celular inválida')
        if not isinstance(token,str) or not 10<=len(token)<=4096 or any(c.isspace() for c in token):raise ValueError('Token de notificações inválido')
        prefs=preferences(prefs)
        with self.db() as db:
            if db.execute('SELECT COUNT(*) FROM devices').fetchone()[0]>=3 and not db.execute('SELECT 1 FROM devices WHERE uid=?',(uid,)).fetchone():
                raise ValueError('Limite de três celulares para preservar o uso gratuito padrão')
            db.execute('''INSERT INTO devices(uid,token,prefs,since_id,chat_since_id) VALUES(?,?,?,?,?)
                       ON CONFLICT(uid) DO UPDATE SET token=excluded.token,prefs=excluded.prefs''',
                       (uid,token,json.dumps(prefs),event_id,chat_event_id))

    def devices(self):
        with self.db() as db:return [dict(r,prefs=json.loads(r['prefs'])) for r in db.execute('SELECT * FROM devices')]

    def queue(self,events,devices):
        if not events:return
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            for event in events:
                for d in devices:
                    if event['id']>d['since_id'] and matches(event,d['prefs']):
                        db.execute('INSERT OR IGNORE INTO deliveries(event_id,uid,payload) VALUES(?,?,?)',
                                   (event['id'],d['uid'],json.dumps(event)))
            db.execute('UPDATE cursor SET event_id=MAX(event_id,?) WHERE id=1',(max(e['id'] for e in events),))

    def pending(self,clock=time.time):
        with self.db() as db:return [dict(r) for r in db.execute("SELECT * FROM deliveries WHERE status='pending' AND next_at<=? ORDER BY event_id LIMIT 20",(clock(),))]

    def completed(self,event_id,uid):
        with self.db() as db:db.execute("UPDATE deliveries SET status='sent' WHERE event_id=? AND uid=?",(event_id,uid))

    def failed(self,event_id,uid,attempts,clock=time.time):
        with self.db() as db:db.execute('UPDATE deliveries SET attempts=?,next_at=? WHERE event_id=? AND uid=?',
                                      (attempts+1,clock()+min(3600,10*2**min(attempts,8)),event_id,uid))

    def initialize_chat(self,event_id):
        with self.db() as db:db.execute('INSERT OR IGNORE INTO chat_cursor VALUES(1,?)',(event_id,))

    def chat_cursor(self):
        with self.db() as db:return db.execute('SELECT event_id FROM chat_cursor WHERE id=1').fetchone()[0]

    def queue_chat(self,events,devices):
        if not events:return
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            for event in events:
                for d in devices:
                    if d['prefs'].get('chat_app_version',0)>=3 and event['id']>d['chat_since_id'] and matches(event,d['prefs']):
                        db.execute('INSERT OR IGNORE INTO chat_deliveries(event_id,uid,payload) VALUES(?,?,?)',
                                   (event['id'],d['uid'],json.dumps(event)))
            db.execute('UPDATE chat_cursor SET event_id=MAX(event_id,?) WHERE id=1',(max(e['id'] for e in events),))

    def pending_chat(self):
        with self.db() as db:return [dict(r) for r in db.execute("SELECT * FROM chat_deliveries WHERE status='pending' AND next_at<=? ORDER BY event_id LIMIT 20",(time.time(),))]

    def chat_result(self,event_id,uid,attempts=None):
        with self.db() as db:
            if attempts is None:db.execute("UPDATE chat_deliveries SET status='sent' WHERE event_id=? AND uid=?",(event_id,uid))
            else:db.execute('UPDATE chat_deliveries SET attempts=?,next_at=? WHERE event_id=? AND uid=?',
                            (attempts+1,time.time()+min(3600,10*2**min(attempts,8)),event_id,uid))


def write_firebase_config(app_config,service,folder=PRIVATE):
    project=app_config.get('project_info',{})
    if service.get('type')!='service_account' or service.get('project_id')!=project.get('project_id'):
        raise ValueError('A chave privada e o aplicativo precisam pertencer ao mesmo projeto Firebase')
    clients=[c for c in app_config.get('client',[]) if c.get('client_info',{}).get('android_client_info',{}).get('package_name')==PACKAGE]
    if len(clients)!=1:raise ValueError('Cadastre o app Android com o pacote '+PACKAGE)
    c=clients[0]
    config=dict(project_id=project['project_id'],sender_id=project['project_number'],
                app_id=c['client_info']['mobilesdk_app_id'],api_key=c['api_key'][0]['current_key'])
    if not all(isinstance(v,str) and v for v in config.values()):raise ValueError('Configuração Firebase incompleta')
    from google.oauth2 import service_account
    service_account.Credentials.from_service_account_info(service)
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    key=folder/'service-account.json'
    temp=key.with_suffix('.tmp');temp.write_text(json.dumps(service),encoding='utf-8');temp.replace(key)
    config['credentials']=str(key)
    target=folder/'firebase.json';temp=target.with_suffix('.tmp');temp.write_text(json.dumps(config),encoding='utf-8');temp.replace(target)
    return config


class FirebaseHTTP:
    def __init__(self,config):
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        self.config=config;self.project=config['project_id']
        creds=service_account.Credentials.from_service_account_file(config['credentials'],scopes=[
            'https://www.googleapis.com/auth/firebase.messaging','https://www.googleapis.com/auth/datastore'])
        self.session=AuthorizedSession(creds)

    def verify(self,token):
        from google.oauth2 import id_token
        from google.auth.transport.requests import Request
        import requests
        class ShortRequest(Request):
            def __call__(self,*args,**kwargs):
                kwargs['timeout']=8
                return super().__call__(*args,**kwargs)
        # O Windows pode divergir alguns segundos do relógio dos emissores.
        claims=id_token.verify_firebase_token(token,ShortRequest(session=requests.Session()),audience=self.project,clock_skew_in_seconds=60)
        if claims.get('iss')!='https://securetoken.google.com/'+self.project:raise ValueError('Projeto do celular não corresponde ao coletor')
        return claims['sub']

    def doc_url(self,uid,path):
        return 'https://firestore.googleapis.com/v1/projects/'+quote(self.project,safe='')+'/databases/(default)/documents/drop_devices/'+quote(uid,safe='')+'/'+path

    def settings(self,uid):
        response=self.session.get(self.doc_url(uid,'settings/main'),timeout=8)
        if response.status_code==404:return None
        response.raise_for_status()
        return {k:decode_value(v) for k,v in response.json().get('fields',{}).items()}

    def mirror(self,uid,snapshot):
        snapshot=dict(snapshot,recent=snapshot['recent'][:80])
        raw=json.dumps(snapshot,ensure_ascii=False,separators=(',',':'))
        if len(raw.encode())>900000:raise ValueError('Histórico muito grande para sincronizar em um documento')
        response=self.session.patch(self.doc_url(uid,'state/current'),json={'fields':{'snapshot_json':{'stringValue':raw},'updated_at':{'timestampValue':now()}}},timeout=8)
        response.raise_for_status()

    def send(self,event,token):
        response=self.session.post('https://fcm.googleapis.com/v1/projects/'+quote(self.project,safe='')+'/messages:send',json=message(event,token),timeout=8)
        response.raise_for_status()

    def mirror_history(self,uid,history):
        # Documento separado: o coletor anterior pode continuar publicando current.
        raw=json.dumps(history,ensure_ascii=False,separators=(',',':'))
        if len(raw.encode())>100000:raise ValueError('Histórico agregado muito grande')
        response=self.session.patch(self.doc_url(uid,'state/farm_history'),json={'fields':{
            'history_json':{'stringValue':raw},'updated_at':{'timestampValue':now()}}},timeout=8)
        response.raise_for_status()


def decode_value(v):
    if 'arrayValue' in v:return [decode_value(i) for i in v['arrayValue'].get('values',[])]
    if 'integerValue' in v:return int(v['integerValue'])
    if 'booleanValue' in v:return bool(v['booleanValue'])
    return v.get('stringValue')


class MobileRelay:
    def __init__(self,monitor,folder=PRIVATE,factory=FirebaseHTTP,chat=None):
        self.monitor=monitor;self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        self.store=MobileStore(self.folder/'mobile.sqlite3');self.store.initialize(self.latest())
        self.chat=chat
        if chat:self.store.initialize_chat(chat.store.latest())
        self.factory=factory;self.cloud=None;self.config=None;self.signature=None
        self.stop=threading.Event();self.thread=None;self.last_error='Firebase ainda não configurado';self.synced_at=None
        self.pair_lock=threading.Lock();self.attempts={};self.sync_em=0.;self.settings_em=0.
        self.replies=None

    def latest(self):
        with self.monitor.store.db() as db:return db.execute('SELECT COALESCE(MAX(id),0) FROM events').fetchone()[0]

    def reload(self):
        p=self.folder/'firebase.json'
        if p.exists() and p.stat().st_mtime_ns!=self.signature:
            config=json.loads(p.read_text(encoding='utf-8'))
            self.cloud=self.factory(config);self.config=config;self.signature=p.stat().st_mtime_ns
            self.last_error=None;self.sync_em=0.;self.settings_em=0.

    def pairing(self,force=False):
        with self.pair_lock:
            p=self.folder/'pairing.json'
            try:code=json.loads(p.read_text(encoding='utf-8'))
            except (OSError,ValueError):code={}
            if force or code.get('expires_at',0)<=time.time():
                code=dict(code=f'{secrets.randbelow(100000000):08d}',expires_at=time.time()+600)
                temp=p.with_suffix('.tmp');temp.write_text(json.dumps(code),encoding='utf-8');temp.replace(p)
            return code

    def check_code(self,code,address):
        now_=time.time()
        with self.pair_lock:
            attempts=[t for t in self.attempts.get(address,[]) if now_-t<60]
            if len(attempts)>=5:raise ValueError('Muitas tentativas. Aguarde um minuto.')
            attempts.append(now_);self.attempts[address]=attempts
            if len(self.attempts)>256:self.attempts={address:attempts}
            try:p=json.loads((self.folder/'pairing.json').read_text(encoding='utf-8'))
            except (OSError,ValueError):raise ValueError('Gere um código no painel /mobile do PC')
            if p.get('expires_at',0)<=now_ or not isinstance(code,str) or not hmac.compare_digest(p.get('code',''),code):
                raise ValueError('Código inválido ou expirado. Gere outro no PC.')

    def public_config(self):
        self.reload()
        if not self.config:raise ValueError('Configure o Firebase no painel /mobile do PC antes de vincular notificações')
        return {k:self.config[k] for k in ('project_id','app_id','api_key','sender_id')}

    def register(self,body,address):
        self.check_code(body.get('code'),address);self.public_config()
        token=body.get('id_token')
        if not isinstance(token,str) or not 10<len(token)<10000:raise ValueError('Identidade do celular não confirmada')
        try:uid=self.cloud.verify(token)
        except Exception:raise ValueError('Não foi possível validar a identidade do celular no Firebase')
        self.store.register(uid,body.get('fcm_token'),body.get('preferences',DEFAULT_PREFS),self.latest(),self.chat.store.latest() if self.chat else 0)
        self.sync_em=0.;self.settings_em=time.monotonic()+30
        return dict(paired=True,uid=uid)

    def start(self):
        self.thread=threading.Thread(target=self.worker,name='drops-cloud',daemon=True);self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread:self.thread.join(timeout=10)
        if self.replies:self.replies.close()

    def worker(self):
        while not self.stop.is_set():
            try:self.step()
            except Exception as error:self.last_error=str(error)[:300]
            self.stop.wait(1)

    def step(self):
        self.reload()
        if self.cloud is None:return
        clock=time.monotonic();devices=self.store.devices()
        if self.chat and isinstance(self.cloud,FirebaseHTTP):
            if self.replies is None:
                from chat_replies import ReplyService
                replies=ReplyService(self.chat,self.folder,self.config,self.store.devices)
                try:replies.start()
                except Exception:
                    replies.close();raise
                self.replies=replies
            self.replies.refresh(devices)
        if clock>=self.settings_em:
            self.settings_em=clock+60
            for d in devices:
                value=self.cloud.settings(d['uid'])
                if value:
                    self.store.register(d['uid'],value.get('fcm_token') or d['token'],dict(d['prefs'],**value),self.latest())
            devices=self.store.devices()
        with self.monitor.store.db() as db:
            events=[dict(r) for r in db.execute('SELECT * FROM events WHERE id>? ORDER BY id LIMIT 500',(self.store.cursor(),))]
        self.store.queue(events,devices)
        if self.chat:self.store.queue_chat(self.chat.store.events_after(self.store.chat_cursor()),devices)
        by_uid={d['uid']:d for d in devices}
        delivery_error=None
        for pending in self.store.pending():
            d=by_uid.get(pending['uid']);event=json.loads(pending['payload'])
            if d is None or not matches(event,d['prefs']):
                self.store.completed(pending['event_id'],pending['uid']);continue
            try:
                self.cloud.send(event,d['token']);self.store.completed(pending['event_id'],pending['uid'])
            except Exception as error:
                self.store.failed(pending['event_id'],pending['uid'],pending['attempts']);delivery_error=str(error)[:300]
        if self.chat:
            for pending in self.store.pending_chat():
                d=by_uid.get(pending['uid']);event=json.loads(pending['payload'])
                if d is None or not matches(event,d['prefs']):self.store.chat_result(event['id'],pending['uid']);continue
                try:
                    self.cloud.send(dict(event,ring=d['prefs'].get('chat_ring',True)),d['token']);self.store.chat_result(event['id'],d['uid'])
                except Exception as error:
                    self.store.chat_result(event['id'],d['uid'],pending['attempts']);delivery_error=str(error)[:300]
        if clock>=self.sync_em:
            self.sync_em=clock+15
            snapshot=self.monitor.snapshot()
            for d in devices:
                state=dict(snapshot)
                if self.chat:
                    chat_state=self.chat.snapshot();chat_state['recent']=[e for e in chat_state['recent'] if e['id']>d['chat_since_id'] and matches(e,d['prefs'])]
                    state['chat']=chat_state
                    state['chat']['can_reply']=self.replies is not None
                self.cloud.mirror(d['uid'],state)
            self.synced_at=now()
        if devices:self.last_error=delivery_error

    def status(self):
        result=dict(configured=self.config is not None,devices=len(self.store.devices()),last_error=self.last_error,synced_at=self.synced_at)
        if self.chat:
            with self.chat.lock:result['chat']={a:dict(v) for a,v in self.chat.states.items()}
        if self.replies:result['replies']=dict(enabled=True,error=self.replies.error)
        return result
