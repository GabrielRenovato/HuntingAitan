import json
import sys
import tempfile
import time
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chat_monitor import ChatStore,ChatMonitor,NativeChat,HASH_MULTI,received,group_lines
from drop_monitor import DropStore
from mobile_push import MobileRelay,MobileStore,preferences,matches,message


def line(key,text='oi',sender='Outro',kind=0,color=0xffffffff):
    return dict(key=key,text=text,prefix=(f'[W] {sender}:Domination> ' if kind==1 else sender+'> '),channel_id=kind,color=color)


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.store=ChatStore(self.root/'chat.sqlite3')
    def tearDown(self):self.temp.cleanup()
    def test_filtro_por_canal_cor_remetente_e_direcao(self):
        self.assertEqual(received(line('1'),'Domination')['channel'],'local')
        self.assertEqual(received(line('2',kind=1,color=0xffff99ff),'Domination')['sender'],'Outro')
        self.assertEqual(received(dict(line('1'),prefix='[N] Outro> '),'Domination')['sender'],'Outro')
        for entry in [line('1',sender='Domination'),line('1',kind=2),line('1',color=0xffff99ff),line('1',kind=1,color=0xffffffff),dict(line('1',kind=4,color=0xffffa257),prefix='[S] Outro> '),dict(line('1',kind=1,color=0xffff99ff),prefix='[W] Domination:Outro> '),dict(line('1'),prefix='Aviso do sistema')]:
            self.assertIsNone(received(entry,'Domination'))
    def test_historico_primeira_leitura_e_nova_identidade_nao_notificam(self):
        self.assertFalse(self.store.observe('domination','client',[line('1')]))
        self.assertFalse(self.store.observe('domination','client',[line('1')]))
        self.assertFalse(self.store.observe('domination','other',[line('2')]))
        self.assertEqual(self.store.latest(),0)
    def test_nova_mensagem_mesmo_texto_e_rollover(self):
        self.store.observe('domination','client',[line('1'),line('2')])
        self.assertEqual(len(self.store.observe('domination','client',[line('2'),line('3')])),1)
        other=ChatStore(self.store.path)
        self.assertFalse(other.observe('domination','client',[line('2'),line('3')]))
        self.assertEqual(len(other.observe('domination','client',[line('3'),line('4')])),1)
    def test_sem_sobreposicao_reestabelece_baseline(self):
        self.store.observe('domination','client',[line('1')])
        self.assertFalse(self.store.observe('domination','client',[line('9')]))
        self.assertEqual(len(self.store.observe('domination','client',[line('9'),line('10')])),1)
    def test_lista_inicial_vazia_permite_primeira_mensagem(self):
        self.store.observe('domination','client',[])
        self.assertEqual(len(self.store.observe('domination','client',[line('1')])),1)
    def test_continuacoes_juntam_sem_agrupar_mensagens_diferentes(self):
        groups=group_lines([line('1','primeira '),line('2','continuação',color=0xffffff),line('3','segunda')])
        self.assertEqual([g['text'] for g in groups],['primeira continuação','segunda'])
    def test_eventos_armazenados_sao_so_novos_e_dos_canais_permitidos(self):
        self.store.observe('domination','client',[line('1')])
        new=[line('2',kind=1,color=0xffff99ff),line('3',sender='Domination'),line('4',kind=3,color=0xff99ff99)]
        events=self.store.observe('domination','client',[line('1')]+new)
        self.assertEqual(len(events),1);self.assertEqual(self.store.recent()[0]['channel'],'whisper')
    def test_preferencias_chat_independentes_dos_drops(self):
        event=dict(kind='chat',account='domination',channel='whisper')
        self.assertTrue(matches(event,preferences(dict(enabled=False))))
        for update in [dict(chat_enabled=False),dict(chat_whisper=False),dict(chat_accounts=['erza'])]:self.assertFalse(matches(event,preferences(update)))
        for update in [dict(chat_enabled='sim'),dict(chat_accounts=['other']),dict(chat_local=1)]:
            with self.assertRaises(ValueError):preferences(update)
    def test_payload_tem_canal_tag_e_identidade_separados(self):
        event=dict(kind='chat',id=5,account='domination',channel='whisper',sender='Outro',text='oi')
        payload=message(event,'token')['message'];self.assertNotIn('notification',payload)
        self.assertEqual(payload['data']['event_id'],'chat_5');self.assertEqual(payload['data']['title'],'Sussurro · Domination')
        self.assertEqual(payload['data']['body'],'Outro: oi');self.assertEqual(payload['data']['ring'],'true')
        self.assertEqual(message(dict(event,ring=False),'token')['message']['data']['ring'],'false')
        drop=message(dict(id=5,account='domination',item_id=1,name='enterrada',quantity=1),'token')['message']
        self.assertNotEqual(payload['data']['event_id'],drop['data']['event_id'])
    def test_fila_chat_persiste_sem_duplicar_e_falha_nao_perde_aviso(self):
        drops=DropStore(self.root/'drops.sqlite3');monitor=SimpleNamespace(store=drops,snapshot=lambda:dict(recent=[]))
        chat=SimpleNamespace(store=self.store,snapshot=lambda:dict(accounts={},recent=self.store.recent()))
        cloud=SimpleNamespace(send=Mock(),mirror=Mock(),settings=Mock(return_value=None))
        relay=MobileRelay(monitor,self.root/'private',factory=lambda config:cloud,chat=chat)
        relay.folder.joinpath('firebase.json').write_text(json.dumps(dict(project_id='test')),encoding='utf-8')
        relay.reload();relay.store.register('uid','token-valid-123',dict(chat_app_version=3),0)
        self.store.observe('domination','client',[]);self.store.observe('domination','client',[line('1')])
        cloud.send.side_effect=TimeoutError('rede');relay.step();self.assertEqual(len(relay.store.pending_chat()),0)
        with relay.store.db() as db:
            row=db.execute('SELECT * FROM chat_deliveries').fetchone();self.assertEqual(row['status'],'pending');self.assertEqual(row['attempts'],1)
            db.execute('UPDATE chat_deliveries SET next_at=0')
        cloud.send.side_effect=None;relay.step();relay.step();self.assertEqual(cloud.send.call_count,2)
        restarted=MobileRelay(monitor,relay.folder,factory=lambda config:cloud,chat=chat);restarted.step();self.assertEqual(cloud.send.call_count,2)
    def test_fila_novo_celular_sem_historico(self):
        self.store.observe('domination','client',[]);self.store.observe('domination','client',[line('1')])
        mobile=MobileStore(self.root/'mobile.sqlite3');mobile.initialize_chat(0);mobile.register('uid','token-valid-123',dict(chat_app_version=3),0,self.store.latest())
        mobile.queue_chat(self.store.events_after(0),mobile.devices());self.assertFalse(mobile.pending_chat())
    def test_cliente_antigo_nao_recebe_payload_incompativel(self):
        self.store.observe('domination','client',[]);self.store.observe('domination','client',[line('1')])
        mobile=MobileStore(self.root/'mobile.sqlite3');mobile.initialize_chat(0);mobile.register('uid','token-valid-123',{},0)
        mobile.queue_chat(self.store.events_after(0),mobile.devices());self.assertFalse(mobile.pending_chat())
    def test_layout_relocalizado_le_sussurro_sem_item_vinculado(self):
        base=0x2d0000;scene=0x1000000;listing=0x2000000;item=0x3000000;child=0x4000000;packet=0x5000000
        memory={};put=lambda addr,data:memory.update({addr+i:v for i,v in enumerate(data)})
        put(scene+0x334c,struct.pack('<I',listing));header=bytearray(0x1f4)
        struct.pack_into('<I',header,0,base+0x330c84);struct.pack_into('<I',header,0x1cc,128);struct.pack_into('<h',header,0x1ec,1)
        put(listing,header);put(listing+0x1f4,struct.pack('<I',item));record=bytearray(0x548)
        struct.pack_into('<I',record,0,base+0x32fee8);struct.pack_into('<I',record,0x29c,0xffff99ff)
        prefix=b'[W] Outro:Domination> ';record[0x2b4:0x2b4+len(prefix)]=prefix
        struct.pack_into('<I',record,0x53c,child);struct.pack_into('<I',record,0x544,packet);put(item,record)
        text=b'oi\0'+bytes(253);put(child+0x2b4,text);data=bytearray(20);data[12]=1;put(packet,data)
        def read(addr,size):return bytes(memory[addr+i] for i in range(size))
        d=SimpleNamespace(base=base,sha256=HASH_MULTI,cena_validada=lambda:scene,read=read,u32=lambda addr:struct.unpack('<I',read(addr,4))[0])
        reader=NativeChat.__new__(NativeChat);reader.inventory=SimpleNamespace(read=lambda:dict(identity='client'),reader=d)
        sample=reader.read();self.assertEqual(received(sample['lines'][0],'Domination'),dict(channel='whisper',sender='Outro',text='oi'))
        # +0x544 é opcional: mensagens comuns não incluem link de item.
        put(item+0x544,struct.pack('<I',0))
        sample=reader.read();self.assertEqual(received(sample['lines'][0],'Domination'),dict(channel='whisper',sender='Outro',text='oi'))
        put(listing,struct.pack('<I',123))
        with self.assertRaisesRegex(RuntimeError,'contrato'):reader.read()
    def test_threads_chat_independentes_e_finalizadas(self):
        def factory(account):return SimpleNamespace(read=lambda:dict(identity=account,lines=[]),close=Mock())
        monitor=ChatMonitor(self.store,factory,interval=.01);monitor.start()
        try:
            deadline=time.time()+2
            while time.time()<deadline and any(v['status']!='online' for v in monitor.states.values()):time.sleep(.01)
            self.assertTrue(all(v['status']=='online' for v in monitor.states.values()))
            self.assertEqual(len(monitor.threads),4)
        finally:monitor.close()
        self.assertTrue(all(not t.is_alive() for t in monitor.threads))


if __name__=='__main__':unittest.main()
