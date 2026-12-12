"""Busca ativa dos tres Croshus das Cinzas que ficam juntos (pontos 7, 8 e 9)."""
import hashlib,json,math
from functools import lru_cache
from pathlib import Path
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.visitas_circuito import VisitasCircuito
from huntingaitan.rotas.circuito_termes import CircuitoTermes,distancia_segmento

ARQUIVO=DADOS/'circuito_cinzenta_croshu_perto.json'
ORDEM=(7,8,9)

@lru_cache(maxsize=1)
def plano_cinzas_perto():
    d=json.loads(ARQUIVO.read_text(encoding='utf-8'))
    if d.get('schema')!=1 or not d.get('fechado') or tuple(p['id'] for p in d['pontos'])!=ORDEM:raise RuntimeError('Busca dos tres Croshus invalida')
    if [(t['de'],t['ate']) for t in d['trechos']]!=list(zip(ORDEM,ORDEM[1:]+ORDEM[:1])):raise RuntimeError('Busca dos tres Croshus sem fechamento valido')
    return d

@lru_cache(maxsize=1)
def centro_espera():
    """Ponto do percurso mais proximo do centro dos tres spawns. Dele os tres
    ficam a menos de ~32 m, dentro do alcance de selecao (50)."""
    d=plano_cinzas_perto();pts=[p['pos'] for p in d['pontos']]
    c=(sum(p[0] for p in pts)/len(pts),sum(p[1] for p in pts)/len(pts))
    return tuple(min((q for t in d['trechos'] for q in t['caminho']),key=lambda q:math.dist(q,c)))

def dentro_cinzas_perto(pos,margem=0):
    d=plano_cinzas_perto();pontos=[p['pos'] for p in d['pontos']]
    return min(distancia_segmento(pos,a,b) for a,b in zip(pontos,pontos[1:]+pontos[:1]))<=d['faixa']+margem

def conferir_cinzas_perto(pasta):
    for nome,esperado in plano_cinzas_perto()['fontes'].items():
        p=Path(pasta)/nome
        if not p.is_file():raise RuntimeError('Arquivo da busca dos Croshus ausente: '+nome)
        with p.open('rb') as f:atual=hashlib.file_digest(f,'sha256').hexdigest()
        if atual!=esperado:raise RuntimeError('Os dados da Floresta Cinzenta mudaram: '+nome+'. Revalide o percurso.')

class CircuitoCinzasPerto(VisitasCircuito,CircuitoTermes):
    contem=staticmethod(dentro_cinzas_perto)

    def __init__(self,pos):
        if not dentro_cinzas_perto(pos):raise RuntimeError('Comece perto de 2882, 1154 na Floresta Cinzenta para buscar os tres Croshus.')
        self.trechos=plano_cinzas_perto()['trechos'];self.voltas=0;self.espera_ate=None
        _,_,self.trecho,self.indice=min((math.dist(pos,p),j!=0,i,j) for i,t in enumerate(self.trechos) for j,p in enumerate(t['caminho']))
        self.iniciar_visitas(plano_cinzas_perto()['pontos'])

    def destino(self,pos,agora):
        # Sem Croshu vivo na area (duas leituras seguidas), rodar 7-8-9 so gasta
        # tempo: espera no centro, de onde a selecao alcanca os tres spawns.
        vazio=getattr(self,'area_vazia',None)
        if vazio and vazio['n']>=2 and 0<=agora-vazio['em']<=1.5:
            c=centro_espera()
            if math.dist(pos,c)<=2.5:return dict(estado='aguardar',ponto=8,voltas=self.voltas)
            return dict(estado='andar',destino=c,chave=('centro_cinzas_perto',),ponto=8,voltas=self.voltas)
        return super().destino(pos,agora)
