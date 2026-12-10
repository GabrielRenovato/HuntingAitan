"""Leitura pontual de bolsas, equipamentos e Pran; não envia comandos ao jogo."""
import argparse
import json
import struct
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from drop_monitor import NativeInventory,ACCOUNTS

# Contratos do cliente HASH_MULTI: 0x4b1ba9 copia 16 registros em +0x81950;
# 0x4b1ccf copia 0xd2 DWORDs (42 registros) em +0x81a90. O getter em
# 0x5b12cc/0x5b12e5 limita os índices a 15/41 e avança 20 bytes por slot.
PRAN_EQUIPMENT_OFFSET=0x81950
PRAN_BAGS_OFFSET=0x81a90


def read_pran(d):
    context=d.u32(d.base+d.cfg('context_rva'))
    blocks={name:d.read(context+offset,count*20) for name,offset,count in
        (('pran_equipped',PRAN_EQUIPMENT_OFFSET,16),('pran_bags',PRAN_BAGS_OFFSET,42))}
    result=dict(pran_name=d.read(context+0x818f8,20).split(b'\0')[0].decode('cp1252',errors='replace'))
    for source,raw in blocks.items():
        items=[]
        for slot in range(len(raw)//20):
            record=raw[slot*20:(slot+1)*20];item_id,base,serial=struct.unpack_from('<HHI',record)
            if not item_id:continue
            if not 0<item_id<31000 or source=='pran_bags' and item_id!=base:
                raise RuntimeError('Registro da Pran não confirmado: '+source+' slot '+str(slot))
            table=d.read(d.base+0x199a290-0x400000+item_id*0x1d0,0x108)
            kind,subtype=struct.unpack_from('<HH',table,0x100)
            # Acessórios são equipamentos unitários; não interpreta refino
            # ou durabilidade como quantidade de uma pilha.
            if kind==0 and subtype in (11,12,13,14):
                items.append(dict(id=item_id,name=table[:64].split(b'\0')[0].decode('cp1252',errors='replace'),quantity=1,type=kind,subtype=subtype,slot=slot,serial=serial))
        result[source]=items
    if (d.u32(d.base+d.cfg('context_rva'))!=context
        or blocks['pran_equipped']!=d.read(context+PRAN_EQUIPMENT_OFFSET,16*20)
        or blocks['pran_bags']!=d.read(context+PRAN_BAGS_OFFSET,42*20)):
        raise RuntimeError('Inventário da Pran mudou durante a leitura; refaça a conferência')
    return result


def read_account(account):
    n=NativeInventory(account)
    try:
        sample=n.read();d=n.reader
        result=dict(account=account,character=ACCOUNTS[account],pid=sample['pid'],bags=[],equipped=[])
        for source,dest in (('items','bags'),('equipped','equipped')):
            for item in sample[source]:
                raw=d.read(d.base+0x199a290-0x400000+item['id']*0x1d0,0x108)
                kind,subtype=struct.unpack_from('<HH',raw,0x100)
                result[dest].append(dict(item,type=kind,subtype=subtype))
        result.update(read_pran(d))
        return result
    except Exception as error:return dict(account=account,character=ACCOUNTS[account],error=str(error))
    finally:n.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    with ThreadPoolExecutor(max_workers=4) as pool:accounts=list(pool.map(read_account,ACCOUNTS))
    report=dict(at=datetime.now(timezone.utc).isoformat(),read_only=True,accounts=accounts)
    target=Path(args.output);target.parent.mkdir(parents=True,exist_ok=True)
    tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(target)
