"""Circuito de Penza em Termes, com caminhos derivados da colisao local."""
from huntingaitan.rotas.base import Rota
from huntingaitan.recursos import DADOS
import hashlib,json,math
from functools import lru_cache
from pathlib import Path

ARQUIVO=DADOS/'circuito_termes_penza.json'

def distancia_segmento(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1];den=dx*dx+dy*dy
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)) if den else 0.
    return math.dist(p,(a[0]+t*dx,a[1]+t*dy))

@lru_cache(maxsize=1)
def plano():
    d=json.loads(ARQUIVO.read_text(encoding='utf-8'))
    if d.get('schema')!=1 or len(d['trechos'])!=2*(len(d['pontos'])-1):raise RuntimeError('Circuito de Termes invalido.')
    return d

def dentro_regiao(pos,margem=0):
    d=plano();pontos=[p['pos'] for p in d['pontos']]
    return min(distancia_segmento(pos,a,b) for a,b in zip(pontos,pontos[1:]))<=d['faixa']+margem

def conferir_arquivos(pasta):
    for nome,esperado in plano()['fontes'].items():
        p=Path(pasta)/nome
        if not p.is_file():raise RuntimeError('Arquivo de terreno ausente: '+nome)
        with p.open('rb') as f:atual=hashlib.file_digest(f,'sha256').hexdigest()
        if atual!=esperado:
            raise RuntimeError('Os dados de terreno mudaram: '+nome+'. Revalide o circuito antes de usar.')

class CircuitoTermes(Rota):
    contem=staticmethod(dentro_regiao)

    def __init__(self,pos):
        if not dentro_regiao(pos):
            raise RuntimeError('Circuito de Termes: comece na faixa dos Penzas, por exemplo perto de 2584, 587 ou 2592, 697.')
        self.trechos=plano()['trechos'];self.voltas=0;self.espera_ate=None
        _,_,self.trecho,self.indice=min((math.dist(pos,p),j!=0,i,j) for i,t in enumerate(self.trechos) for j,p in enumerate(t['caminho']))

    def pausar(self,duracao):
        if self.espera_ate is not None:self.espera_ate+=duracao

    def observar_area(self,mobs,pos,agora):
        anterior=getattr(self,'area_vazia',None)
        # Leituras a cada 400ms podem ficar a mais de dois metros durante
        # corrida normal. Conserva duas observações frescas sem exigir parar.
        recente=bool(anterior and 0<agora-anterior['em']<=.8 and math.dist(pos,anterior['pos'])<=4)
        self.area_vazia=dict(n=(anterior['n']+1 if recente else 1) if not mobs else 0,pos=tuple(pos),em=agora)

    def destino(self,pos,agora):
        t=self.trechos[self.trecho];rota=t['caminho']
        vazio=getattr(self,'area_vazia',None)
        recente=bool(vazio and vazio['n']>=2 and 0<=agora-vazio['em']<=.8 and math.dist(pos,vazio['pos'])<=2)
        if math.dist(pos,rota[-1])<=(3.5 if recente else 2):
            if recente:self.espera_ate=agora
            elif self.espera_ate is None:self.espera_ate=agora+5
            if agora<self.espera_ate:return dict(estado='aguardar',ponto=t['ate'],voltas=self.voltas)
            self.trecho=(self.trecho+1)%len(self.trechos)
            if self.trecho==0:self.voltas+=1
            self.indice=0;self.espera_ate=None;t=self.trechos[self.trecho];rota=t['caminho']
        # A luta pode deslocar o personagem. Reencontra o trecho atual,
        # preservando o sentido e sem reiniciar o circuito no primeiro ponto.
        proximo=min(range(max(0,self.indice-8),len(rota)),key=lambda i:math.dist(pos,rota[i]))
        self.indice=max(self.indice,proximo) if math.dist(pos,rota[proximo])<=4 else proximo
        alvo=self.indice;distancia=0.
        while alvo+1<len(rota) and distancia<8:
            distancia+=math.dist(rota[alvo],rota[alvo+1]);alvo+=1
        return dict(estado='andar',destino=tuple(rota[alvo]),chave=('circuito',self.trecho),ponto=t['ate'],voltas=self.voltas)
