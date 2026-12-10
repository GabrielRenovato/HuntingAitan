"""Diagnóstico somente leitura do chat do cliente já vinculado aos perfis."""
import json,struct,traceback
from pathlib import Path
from drop_monitor import NativeInventory,ACCOUNTS
from mobile_push import PRIVATE

def probe(account):
    n=NativeInventory(account)
    try:
        n.read();d=n.reader;scene=d.cena_validada();result={}
        for key,off in [('main',0x334c),('secondary',0xea984)]:
            ptr=d.u32(scene+off)
            if not ptr:result[key]=None;continue
            count=struct.unpack('<h',d.read(ptr+0x1ec,2))[0];capacity=d.u32(ptr+0x1cc)
            info=dict(base=hex(d.base),expected_list=hex(d.base+0x330c84),pointer=hex(ptr),vtable=hex(d.u32(ptr)),count=count,capacity=capacity,lines=[]);result[key]=info
            if not 0<=count<=500:continue
            entries=struct.unpack('<'+str(count)+'I',d.read(ptr+0x1f4,count*4)) if count else []
            for item in entries:
                if not item:continue
                raw=d.read(item,0x548);vt=struct.unpack_from('<I',raw)[0]
                if vt!=d.base+0x32fee8:continue
                child=struct.unpack_from('<I',raw,0x53c)[0]
                name=raw[0x2b4:0x3b4].split(b'\0')[0].decode('cp1252',errors='replace')
                text=d.read(child+0x2b4,256).split(b'\0')[0].decode('cp1252',errors='replace') if child else ''
                info['lines'].append(dict(pointer=hex(item),prefix=name,text=text,color=hex(struct.unpack_from('<I',raw,0x29c)[0]),metadata=raw[0x538:0x548].hex()))
        return result
    finally:n.close()

if __name__=='__main__':
    results={}
    for account in ACCOUNTS:
        try:results[account]=probe(account)
        except Exception:results[account]={'error':traceback.format_exc()}
    PRIVATE.mkdir(parents=True,exist_ok=True)
    (PRIVATE/'chat_probe.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
