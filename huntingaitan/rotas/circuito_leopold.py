"""Volta contínua dos Huerons junto à Cidade dos Anciões em Leopold."""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.circuito_termes import CircuitoTermes

@lru_cache(maxsize=1)
def plano_leopold():
    d=json.loads((DADOS/'circuito_leopold_ancioes.json').read_text(encoding='utf-8'))
    ids=[p['id'] for p in d['pontos']]
    if d.get('schema')!=1 or not d.get('fechado') or ids!=list(range(1,9)) or d.get('centro')!=[679,2677]:
        raise RuntimeError('Circuito de Leopold inválido')
    if [(t['de'],t['ate']) for t in d['trechos']]!=list(zip(ids,ids[1:]+ids[:1])):
        raise RuntimeError('Circuito de Leopold sem fechamento')
    return d

def dentro_leopold(pos,margem=0):return math.dist(pos,plano_leopold()['centro'])<=plano_leopold()['raio_regiao']+margem

def hueron_permitido(alvo):return alvo.get('template_id') in plano_leopold()['templates'].values()

def conferir_leopold(pasta):
    for nome,esperado in plano_leopold()['fontes'].items():
        caminho=Path(pasta)/nome
        if not caminho.is_file():raise RuntimeError('Arquivo de Leopold ausente: '+nome)
        with caminho.open('rb') as f:atual=hashlib.file_digest(f,'sha256').hexdigest()
        if atual!=esperado:raise RuntimeError('Dados de Leopold mudaram; revalide o circuito: '+nome)

class CircuitoLeopold(CircuitoTermes):
    contem=staticmethod(dentro_leopold)
    def __init__(self,pos):
        if not dentro_leopold(pos):raise RuntimeError('Comece perto de 679, 2677, na Cidade dos Anciões de Leopold.')
        self.trechos=plano_leopold()['trechos'];self.voltas=0;self.espera_ate=None
        _,_,self.trecho,self.indice=min((math.dist(pos,p),j!=0,i,j) for i,t in enumerate(self.trechos) for j,p in enumerate(t['caminho']))
    def destino(self,pos,agora):
        # O combate decide as paradas. Ponto sem mob não espera cinco segundos.
        self.espera_ate=agora
        return super().destino(pos,agora)
    def abate(self,alvo,pos,agora):
        rota=self.trechos[self.trecho]['caminho']
        self.indice=min(range(len(rota)),key=lambda i:math.dist(pos,rota[i]))
