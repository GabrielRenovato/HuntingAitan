"""Fila privada de respostas manuais, uma thread de execução por personagem."""
import json
import queue
import re
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import datetime,timezone
from drop_monitor import ACCOUNTS,now
from native_chat_send import packet,NativeSender


class ReplyService:
    def __init__(self,chat,folder,config,devices,factory=NativeSender):
        self.chat=chat;self.path=folder/'chat_replies.sqlite3';self.config=config;self.devices=devices;self.factory=factory
        self.stop=threading.Event();self.queues={a:queue.Queue(maxsize=20) for a in ACCOUNTS};self.watches={};self.threads=[];self.error=None;self.client=None
        with self.db() as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE IF NOT EXISTS replies(uid TEXT,id TEXT,event_id INTEGER,account TEXT,text TEXT,status TEXT,message TEXT,at TEXT,PRIMARY KEY(uid,id))')
            db.execute("UPDATE replies SET status='uncertain',message='Coletor reiniciado durante o envio; confira o chat antes de repetir.' WHERE status='sending'")

    @contextmanager
    def db(self):
        db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row
        try:
            with db:yield db
        finally:db.close()

    def start(self):
        from google.cloud import firestore
        from google.oauth2 import service_account
        self.client=firestore.Client(project=self.config['project_id'],credentials=service_account.Credentials.from_service_account_file(self.config['credentials']))
        for account in ACCOUNTS:
            t=threading.Thread(target=self.worker,args=(account,),name='chat-reply-'+account,daemon=True);self.threads.append(t);t.start()

    def refresh(self,devices):
        from google.cloud.firestore_v1.base_query import FieldFilter
        for device in devices:
            uid=device['uid']
            if uid not in self.watches:
                query=self.client.collection('drop_devices').document(uid).collection('replies').where(filter=FieldFilter('status','==','pending')).limit(20)
                self.watches[uid]=query.on_snapshot(lambda docs,changes,at,owner=uid:self.receive(owner,docs))
        for uid in list(self.watches):
            if not any(d['uid']==uid for d in devices):self.watches.pop(uid).unsubscribe()

    def receive(self,uid,docs):
        for doc in docs:
            try:
                data=doc.to_dict();job=self.claim(uid,doc.id,data)
                if job:
                    try:self.queues[job['account']].put_nowait((doc.reference,job))
                    except queue.Full:self.finish(doc.reference,job,'error','Muitas respostas aguardando nessa conta')
                else:
                    with self.db() as db:row=db.execute('SELECT status,message FROM replies WHERE uid=? AND id=?',(uid,doc.id)).fetchone()
                    if row and row['status']!='sending':doc.reference.update(dict(row,completed_at=now()))
            except Exception as error:
                self.error=str(error)[:200]
                try:doc.reference.update(dict(status='error',message=str(error)[:200],completed_at=now()))
                except Exception:pass

    def claim(self,uid,id_,data):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',id_):raise ValueError('Resposta inválida')
        device=next((d for d in self.devices() if d['uid']==uid),None)
        if not device:raise ValueError('Celular não pareado')
        with self.db() as db:
            if db.execute('SELECT 1 FROM replies WHERE uid=? AND id=?',(uid,id_)).fetchone():return None
        if set(data)!=set(('reply_to','text','created_at','expires_at','status')) or data['status']!='pending' or type(data['reply_to']) is not int:raise ValueError('Formato de resposta inválido')
        at=data['created_at']
        if not isinstance(at,datetime):raise ValueError('Horário da resposta não confirmado')
        age=(datetime.now(timezone.utc)-at).total_seconds()
        if not -60<=age<=120:raise ValueError('Resposta expirada; envie novamente pelo celular')
        expires=data['expires_at']
        if not isinstance(expires,datetime) or not 0<(expires-datetime.now(timezone.utc)).total_seconds()<=240:
            raise ValueError('Resposta expirada; abra novamente a conversa')
        with self.chat.store.db() as db:row=db.execute('SELECT * FROM chat_events WHERE id=?',(data['reply_to'],)).fetchone()
        if not row or row['id']<=device['chat_since_id']:raise ValueError('Mensagem não pertence ao histórico deste celular')
        event=dict(row)
        if event['account'] not in device['prefs'].get('chat_accounts',list(ACCOUNTS)):raise ValueError('Conta não habilitada neste celular')
        packet(event['account'],event['channel'],event['sender'],data['text'])
        job=dict(uid=uid,id=id_,event_id=event['id'],account=event['account'],channel=event['channel'],recipient=event['sender'],text=data['text'].strip(),expires_at=expires.timestamp())
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM replies WHERE uid=? AND id=?',(uid,id_)).fetchone():return None
            count=db.execute("SELECT COUNT(*) FROM replies WHERE uid=? AND at>?",(uid,datetime.fromtimestamp(time.time()-3600,timezone.utc).isoformat())).fetchone()[0]
            if count>=30:raise ValueError('Limite de 30 respostas por hora; aguarde')
            db.execute('INSERT INTO replies VALUES(?,?,?,?,?,?,?,?)',(uid,id_,event['id'],event['account'],job['text'],'sending','Aguardando a thread do personagem',now()))
        return job

    def finish(self,ref,job,status,message):
        with self.db() as db:db.execute('UPDATE replies SET status=?,message=? WHERE uid=? AND id=?',(status,message,job['uid'],job['id']))
        try:ref.update(dict(status=status,message=message,account=job['account'],channel=job['channel'],recipient=job['recipient'],completed_at=now()))
        except Exception as error:self.error='Resultado salvo no PC; sincronização pendente: '+str(error)[:120]

    def worker(self,account):
        sender=None
        try:
            while not self.stop.is_set():
                try:ref,job=self.queues[account].get(timeout=.5)
                except queue.Empty:continue
                try:
                    if time.time()>=job['expires_at']:raise ValueError('Resposta expirou antes do envio; não foi enviada')
                    if sender is None:sender=self.factory(account)
                    status,message=sender.send(job['channel'],job['recipient'],job['text'])
                except Exception as error:
                    # Qualquer falha depois da chamada pode ser uma entrega sem eco.
                    status,message='uncertain',str(error)[:200]
                    if sender:sender.close();sender=None
                finally:
                    if sender:sender.close();sender=None
                self.finish(ref,job,status,message)
                self.stop.wait(2)
        finally:
            if sender:sender.close()

    def close(self):
        for watch in self.watches.values():watch.unsubscribe()
        self.stop.set()
        for thread in self.threads:thread.join(timeout=12)
        if self.client:self.client.close()
