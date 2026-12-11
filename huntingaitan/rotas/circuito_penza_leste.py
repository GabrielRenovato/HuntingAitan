"""Cinco Penzas Mutantes próximos de 2723,723, separados do corredor antigo."""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.circuito_termes import CircuitoTermes,distancia_segmento
from huntingaitan.rotas.visitas_circuito import VisitasCircuito


@lru_cache(maxsize=1)
def plano_penza_leste():
    d=json.loads((DADOS/'circuito_termes_penza_leste.json').read_text(encoding='utf-8'))
    ids=[p['id'] for p in d['pontos']]
    if d.get('schema')!=1 or not d.get('fechado') or d.get('registro_mob')!=1377 or len(ids)!=5 or set(ids)!={1,11,14,15,16}:
        raise RuntimeError('Circuito Penza leste inválido')
    if [(t['de'],t['ate']) for t in d['trechos']]!=list(zip(ids,ids[1:]+ids[:1])):raise RuntimeError('Circuito Penza leste sem fechamento')
    return d


@lru_cache(maxsize=1)
def segmentos():
    return tuple((a,b) for t in plano_penza_leste()['trechos'] for a,b in zip(t['caminho'],t['caminho'][1:]))


def dentro_penza_leste(pos,margem=0):
    faixa=plano_penza_leste()['faixa']+margem
    return any(min(a[0],b[0])-faixa<=pos[0]<=max(a[0],b[0])+faixa and min(a[1],b[1])-faixa<=pos[1]<=max(a[1],b[1])+faixa
               and distancia_segmento(pos,a,b)<=faixa for a,b in segmentos())


def conferir_penza_leste(pasta):
    for name,expected in plano_penza_leste()['fontes'].items():
        path=Path(pasta)/name
        if not path.is_file():raise RuntimeError('Arquivo do circuito Penza leste ausente: '+name)
        with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=expected:raise RuntimeError('Dados dos Penzas mudaram; revalide o circuito: '+name)


class CircuitoPenzaLeste(VisitasCircuito,CircuitoTermes):
    contem=staticmethod(dentro_penza_leste)

    def __init__(self,pos):
        if not dentro_penza_leste(pos):raise RuntimeError('Comece perto de 2723, 723 ou de outro trecho dos cinco Penzas leste.')
        self.trechos=plano_penza_leste()['trechos'];self.voltas=0;self.espera_ate=None
        _,_,self.trecho,self.indice=min((math.dist(pos,p),j!=0,i,j) for i,t in enumerate(self.trechos) for j,p in enumerate(t['caminho']))
        self.iniciar_visitas(plano_penza_leste()['pontos']);self.primeira_vazia_continua=True
