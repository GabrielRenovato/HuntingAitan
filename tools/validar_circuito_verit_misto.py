"""Circuito misto em 2900,727, gerado apenas pelos arquivos do cliente."""
import argparse
import json
import math
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from mapear_verit_termes import extrair
from validar_circuito_verit import normais
from validar_circuito_termes import validar
from huntingaitan.rotas.retirada_cinzas import carregar_grade,caminho_retirada

REFERENCIA=(2900,727)
RAIO=60
BASE=(2682,676)
PASSAGEM=(2821,854)


def gerar(pasta):
    dados=extrair(pasta)
    pontos=[dict(id=137800+p['slot'],pos=(p['x'],p['y']),template_id=1378,slot=p['slot'])
            for p in dados['pontos'] if math.dist((p['x'],p['y']),REFERENCIA)<=RAIO]
    pontos += [dict(id=125100+p['slot'],pos=tuple(p['pos']),template_id=1251,slot=p['slot'])
               for p in normais(pasta) if p['registro']==1251 and math.dist(p['pos'],REFERENCIA)<=RAIO]
    if dados['registro']!=1378 or len(pontos)!=28 or sum(p['template_id']==1378 for p in pontos)!=5:
        raise ValueError('O cadastro mudou: reconfira os 23 Verits normais e cinco mutantes próximos')
    ordem=[]
    while pontos:
        proximo=min(pontos,key=lambda p:(math.dist(ordem[-1]['pos'] if ordem else REFERENCIA,p['pos']),p['id']))
        ordem.append(proximo);pontos.remove(proximo)
    mudou=True
    while mudou:
        mudou=False
        for i in range(1,len(ordem)-1):
            for j in range(i+1,len(ordem)):
                a,b,c,d=ordem[i-1]['pos'],ordem[i]['pos'],ordem[j]['pos'],ordem[(j+1)%len(ordem)]['pos']
                if math.dist(a,c)+math.dist(b,d)+.001<math.dist(a,b)+math.dist(c,d):
                    ordem[i:j+1]=reversed(ordem[i:j+1]);mudou=True
    plano=validar(pasta,[(p['id'],p['pos']) for p in ordem],'Verit normal e Verit Mutante',True)
    plano['pontos']=ordem
    grade=carregar_grade(pasta,[BASE,PASSAGEM,*[p['pos'] for p in ordem]])
    retiradas=[dict(de=p['id'],via=caminho_retirada(grade,p['pos'],PASSAGEM),
                    base=caminho_retirada(grade,PASSAGEM,BASE)) for p in ordem]
    plano.update(fechado=True,registros_mob=[1251,1378],referencia=REFERENCIA,raio_grupo=RAIO,
                 grupo='verits_mistos',mapa='Termes',base_segura=BASE,passagem_segura=PASSAGEM,retiradas=retiradas)
    plano['fontes'].update({n:h for n,h in dados['fontes'].items() if n.startswith('UI/')})
    return plano


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir',required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args();plano=gerar(args.game_dir)
    Path(args.out).write_text(json.dumps(plano,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(pontos=len(plano['pontos']),mutantes=5,normais=23,
                         distancia=round(sum(t['distancia'] for t in plano['trechos']),2),
                         retiradas=len(plano['retiradas']))))
