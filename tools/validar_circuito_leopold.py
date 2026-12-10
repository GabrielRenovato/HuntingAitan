"""Gera giro curto em 679/2677, validando cada célula sem controlar o jogo."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huntingaitan.rotas.retirada_cinzas import carregar_grade
from tools.validar_circuito_termes import validar

CENTRO=(679,2677)
NOMES=('Escravo Hueron','Batedor Hueron','Caçador Hueron','Guarda Hueron')

def gerar(pasta):
    raiz=Path(pasta);grade=carregar_grade(raiz,[CENTRO]);pontos=[]
    for i in range(8):
        a=math.tau*i/8;ideal=(CENTRO[0]+32*math.cos(a),CENTRO[1]+32*math.sin(a));candidatos=[]
        for x in range(round(ideal[0])-6,round(ideal[0])+7):
            for y in range(round(ideal[1])-6,round(ideal[1])+7):
                if grade.livre((x,y)) and 24<=math.dist((x,y),CENTRO)<=40:
                    candidatos.append((math.dist((x,y),ideal)+grade.penalidade_parede((x,y))*.5,(x,y)))
        if not candidatos:raise ValueError('Sem ponto acessível no setor '+str(i+1))
        pontos.append((i+1,min(candidatos)[1]))
    plano=validar(raiz,pontos,'Huerons da Cidade dos Anciões',fechado=True)
    if any(math.dist(p,CENTRO)>50 for t in plano['trechos'] for p in t['caminho']):
        raise ValueError('O desvio do terreno ultrapassou a região de Leopold')
    raw=(raiz/'UI/MN.bin').read_bytes();nomes=bytes((v-i)%256 for i,v in enumerate(raw))
    templates={nomes[i:i+128].split(b'\0')[0].decode('cp1252'):i//128 for i in range(0,len(nomes),128)
               if nomes[i:i+128].split(b'\0')[0].decode('cp1252') in NOMES}
    if set(templates)!=set(NOMES):raise ValueError('Identidades dos quatro Huerons incompletas')
    plano.update(fechado=True,centro=CENTRO,raio_volta=32,raio_regiao=50,mapa='Leopold',grupo='cidade_ancioes',templates=templates)
    plano['fontes']['UI/MN.bin']=hashlib.sha256(raw).hexdigest()
    return plano

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--game-dir',required=True);p.add_argument('--out',required=True);a=p.parse_args()
    plano=gerar(a.game_dir);Path(a.out).write_text(json.dumps(plano,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(pontos=len(plano['pontos']),trechos=len(plano['trechos']),centro=plano['centro'],distancia=round(sum(t['distancia'] for t in plano['trechos']),2),templates=plano['templates'])))
