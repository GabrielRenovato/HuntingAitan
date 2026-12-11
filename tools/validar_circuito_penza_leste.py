"""Gera circuito dos Penzas perto de 2723/723 sem controlar o cliente."""
import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.validar_circuito_termes import validar
from huntingaitan.rotas.retirada_cinzas import carregar_grade,caminho_retirada

REFERENCIA=(2723,723)
RAIO=60
BASE=(2682,676)


def gerar(pasta):
    pasta=Path(pasta);raw=(pasta/'UI/MN.bin').read_bytes();positions=(pasta/'UI/MobPos.bin').read_bytes()
    if len(raw)!=4096*128 or len(positions)!=4096*416:raise ValueError('Tabelas de nomes/posições em formato desconhecido')
    names=bytes((v-i)%256 for i,v in enumerate(raw))
    ids=[i for i in range(4096) if names[i*128:(i+1)*128].split(b'\0')[0].decode('cp1252')=='Penza Poderosa Mutante']
    if len(ids)!=1:raise ValueError('Identidade de Penza Mutante ausente ou ambígua')
    id_=ids[0];record=positions[id_*416:(id_+1)*416]
    if struct.unpack_from('<I',record)[0]!=id_ or record[4:16].split(b'\0')[0]!=f'MOB{id_:05d}'.encode():raise ValueError('Registro de Penza divergente')
    points=[(i+1,struct.unpack_from('<2i',record,16+i*8)) for i in range(50)]
    nearby=[p for p in points if p[1]!=(0,0) and math.dist(p[1],REFERENCIA)<=RAIO]
    if len(nearby)!=5 or {p[0] for p in nearby}!={1,11,14,15,16}:raise ValueError('O grupo próximo mudou; revalide os cinco spawns')
    order=[]
    while nearby:
        point=min(nearby,key=lambda p:(math.dist(order[-1][1] if order else REFERENCIA,p[1]),p[0]))
        order.append(point);nearby.remove(point)
    changed=True
    while changed:
        changed=False
        for i in range(1,len(order)-1):
            for j in range(i+1,len(order)):
                a,b,c,d=order[i-1][1],order[i][1],order[j][1],order[(j+1)%len(order)][1]
                if math.dist(a,c)+math.dist(b,d)+.001<math.dist(a,b)+math.dist(c,d):
                    order[i:j+1]=reversed(order[i:j+1]);changed=True
    plan=validar(pasta,order,'Penza Poderosa Mutante',fechado=True)
    grade=carregar_grade(pasta,[BASE,*[p[1] for p in order]])
    retreats=[dict(de=i,caminho=caminho_retirada(grade,p,BASE)) for i,p in order]
    plan.update(fechado=True,registro_mob=id_,referencia=REFERENCIA,raio_grupo=RAIO,
                grupo='penzas_leste',mapa='Termes',base_segura=BASE,retiradas=retreats)
    plan['fontes'].update({'UI/MN.bin':hashlib.sha256(raw).hexdigest(),'UI/MobPos.bin':hashlib.sha256(positions).hexdigest()})
    return plan


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game-dir',required=True);p.add_argument('--out',required=True);args=p.parse_args()
    result=gerar(args.game_dir);Path(args.out).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(pontos=result['pontos'],trechos=len(result['trechos']),retiradas=len(result['retiradas']),distancia=round(sum(t['distancia'] for t in result['trechos']),2)),ensure_ascii=False))
