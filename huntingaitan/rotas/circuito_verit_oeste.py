"""Oito Verits próximos de 2749/876, separados do circuito leste."""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.circuito_termes import CircuitoTermes, distancia_segmento
from huntingaitan.rotas.visitas_circuito import VisitasCircuito


@lru_cache(maxsize=1)
def plano_oeste():
    d=json.loads((DADOS/'circuito_termes_verit_oeste.json').read_text(encoding='utf-8'))
    ids=[p['id'] for p in d['pontos']]
    if (d.get('schema')!=1 or not d.get('fechado') or d.get('registro_mob')!=1378
            or len(ids)!=8 or len(set(ids))!=8 or set(ids)&set(d['excluidos_leste'])):
        raise RuntimeError('Circuito oeste inválido ou contendo Verits do leste')
    if [(t['de'],t['ate']) for t in d['trechos']]!=list(zip(ids,ids[1:]+ids[:1])):
        raise RuntimeError('Circuito Verit oeste sem fechamento válido')
    return d


@lru_cache(maxsize=1)
def segmentos_oeste():
    return tuple((a,b) for t in plano_oeste()['trechos'] for a,b in zip(t['caminho'],t['caminho'][1:]))


def dentro_oeste(pos,margem=0):
    faixa=plano_oeste()['faixa']+margem
    return any(min(a[0],b[0])-faixa<=pos[0]<=max(a[0],b[0])+faixa
               and min(a[1],b[1])-faixa<=pos[1]<=max(a[1],b[1])+faixa
               and distancia_segmento(pos,a,b)<=faixa for a,b in segmentos_oeste())


def conferir_oeste(pasta):
    for nome,esperado in plano_oeste()['fontes'].items():
        p=Path(pasta)/nome
        if not p.is_file():raise RuntimeError('Arquivo do circuito oeste ausente: '+nome)
        with p.open('rb') as f:atual=hashlib.file_digest(f,'sha256').hexdigest()
        if atual!=esperado:raise RuntimeError('Dados dos Verits oeste mudaram; revalide: '+nome)


class CircuitoVeritOeste(VisitasCircuito,CircuitoTermes):
    contem=staticmethod(dentro_oeste)

    def __init__(self,pos):
        if not dentro_oeste(pos):raise RuntimeError('Comece perto de 2749, 876 ou de outro trecho dos oito Verits oeste.')
        self.trechos=plano_oeste()['trechos'];self.voltas=0;self.espera_ate=None
        _,_,self.trecho,self.indice=min((math.dist(pos,p),j!=0,i,j)
            for i,t in enumerate(self.trechos) for j,p in enumerate(t['caminho']))
        self.iniciar_visitas(plano_oeste()['pontos'])
        self.primeira_vazia_continua=True
