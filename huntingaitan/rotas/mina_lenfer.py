"""Percurso unico da primeira Mina, com combate e conclusao por abates confirmados."""
from huntingaitan.rotas.base import Rota
from huntingaitan.recursos import DADOS
import copy,hashlib,heapq,json,math,struct,unicodedata
from functools import lru_cache
from pathlib import Path
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.rotas.circuito_termes import distancia_segmento
MAPA_MINA=30005

@lru_cache(maxsize=1)
def plano_mina():return json.loads((DADOS/'mina_lenfer_rota.json').read_text(encoding='utf-8'))

def dentro_mina(pos,margem=0):
    x0,y0,x1,y1=plano_mina()['limites']
    return x0-margem<=pos[0]<x1+margem and y0-margem<=pos[1]<y1+margem

def normalizar(nome):return ''.join(c for c in unicodedata.normalize('NFKD',nome.lower()) if 'a'<=c<='z')

class MinaLenfer(Rota):
    chefe='malik'
    def obter_plano(self):return plano_mina()
    contem=staticmethod(dentro_mina)

    def eh_chefe(self,nome):return normalizar(nome).startswith(self.chefe)

    def __init__(self,pos):
        d=self.obter_plano()
        if not self.contem(pos):raise RuntimeError('Entre na area da DG selecionada antes de iniciar o percurso.')
        self.inicio=tuple(pos);self.trechos=copy.deepcopy(d['trechos']);self.pontos=d['pontos'];self.trecho=0;self.indice=0;self.voltas=0
        self.espera_ate=None;self.abates={};self.grade=None;self.custo_origem=None;self.custos={};self.concluida=False
        self.revisao=0;self.antecipacao=8.;self.replanejado_em=None
        self.rota_planejada=self.trechos[0]['caminho'];self.indice=min(range(len(self.rota_planejada)),key=lambda i:math.dist(pos,self.rota_planejada[i]))
        from huntingaitan.rotas.recuperacao_jardim import RecuperacaoJardim
        self.recuperacao=RecuperacaoJardim(pos)

    def aplicar_grade(self,grade,pos):
        return self.recuperacao.aplicar(grade,pos)

    def adotar_rota(self,grade,rota,pos):
        self.grade=grade;self.rota_planejada=rota;self.trechos[0]['caminho']=rota
        self.indice=0;self.antecipacao=2.5;self.replanejado_em=tuple(pos);self.revisao+=1
        self.custo_origem=None

    def observar_navegacao(self,pos,agora,plano):
        return self.recuperacao.observar(self,pos,agora,plano)

    def registrar_passagem_bloqueada(self,grade,passagem,pos,agora):
        if not self.recuperacao.registrar_passagem(grade,passagem,pos,agora):return False
        self.grade=self.recuperacao.aplicar(self.grade,pos);self.custo_origem=None
        return True

    def conferir(self,pasta):
        for nome,sha in plano_mina()['fontes'].items():
            f=Path(pasta)/nome
            if not f.is_file():raise RuntimeError('Arquivo da Mina ausente: '+nome)
            with f.open('rb') as stream:atual=hashlib.file_digest(stream,'sha256').hexdigest()
            if atual!=sha:raise RuntimeError('Dados da Mina mudaram; revalide a rota: '+nome)
        a=(Path(pasta)/'Env/z011113.att').read_bytes();h=(Path(pasta)/'Env/z011113.hgt').read_bytes()
        self.grade_terreno=Grade(tuple(plano_mina()['origem']),(0,0),256,256,a[::2],struct.unpack('<65536h',h),1)
        self.grade=self.aplicar_grade(self.grade_terreno,self.inicio)
        rota=self.grade.caminho(self.inicio,self.pontos[-1]['pos'],max_nos=65536)
        if not rota:raise RuntimeError('Sem passagem estatica da posicao atual ate a sala final da Mina.')
        self.trechos=[dict(ate=self.pontos[-1]['id'],caminho=rota)];self.rota_planejada=rota;self.indice=0

    def filtrar_mobs(self,mobs,pos,raio,defendendo=False):
        if not mobs:return []
        if self.grade is None:raise RuntimeError('Grade da Mina ainda nao conferida.')
        # Segue o corredor em vez de interromper a marcha para perseguir
        # mobs distantes. Malik conserva o alcance configurado.
        chefe_presente=any(self.eh_chefe(m['name']) for m in mobs)
        raio=min(raio,12 if defendendo else 50 if chefe_presente else 12)
        origem=self.grade.celula(pos);chave=(origem,raio)
        if chave!=self.custo_origem:
            custos={origem:0.};fila=[(0.,origem)];vistos=set()
            while fila:
                custo,c=heapq.heappop(fila)
                if c in vistos:continue
                vistos.add(c)
                for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    n=c[0]+dx,c[1]+dy;novo=custo+math.hypot(dx,dy)
                    if novo>raio or n in vistos or not self.grade.passagem(c,n):continue
                    if novo<custos.get(n,float('inf')):custos[n]=novo;heapq.heappush(fila,(novo,n))
            self.custos=custos;self.custo_origem=chave
        validos=[]
        for m in mobs:
            malik=self.eh_chefe(m['name'])
            # O objetivo e chegar ao chefe. Evita abandonar a rota para limpar
            # salas laterais; Malik tem prioridade quando for reconhecido.
            distancia_rota=min((distancia_segmento(m['position'],a,b) for a,b in zip(self.rota_planejada,self.rota_planejada[1:])),default=math.dist(m['position'],self.rota_planejada[0]))
            if not defendendo and not malik and distancia_rota>12:continue
            c=self.grade.celula(m['position'])
            custo=min((self.custos.get((c[0]+dx,c[1]+dy),float('inf')) for dx in range(-2,3) for dy in range(-2,3) if dx*dx+dy*dy<=4),default=float('inf'))
            if custo<=min(raio,50 if malik else 12):validos.append(m)
        chefes=[m for m in validos if self.eh_chefe(m['name'])]
        return validos if defendendo else chefes or validos

    def combate_ativo(self):self.espera_ate=None

    def replanejar_passagem(self,pos):
        if self.grade is None or self.replanejado_em is not None and math.dist(pos,self.replanejado_em)<.6:return False
        rota=self.grade.caminho(pos,self.pontos[-1]['pos'],max_nos=self.grade.largura*self.grade.altura)
        if not rota:return False
        self.rota_planejada=rota;self.trechos[0]['caminho']=rota;self.indice=0
        self.antecipacao=2.5;self.replanejado_em=tuple(pos);self.revisao+=1
        return True

    def registrar_abate(self,id_,nome,pos,agora):
        if self.eh_chefe(nome) and self.contem(pos):
            self.abates[self.chefe]=dict(id=id_,nome=nome,pos=pos,tempo=agora)
            self.espera_ate=None
            return self.chefe
        return None

    def pausar(self,duracao):
        if self.espera_ate is not None:self.espera_ate+=duracao

    def destino(self,pos,agora):
        if self.recuperacao.recuo is not None:
            if math.dist(pos,self.recuperacao.recuo)>1:
                return dict(estado='andar',destino=self.recuperacao.recuo,chave=('circuito','recuo_mina',self.revisao),ponto='recuo_mina',voltas=0)
            self.recuperacao.recuo=None
            grade=self.aplicar_grade(self.grade_terreno,pos)
            rota=grade.caminho(pos,self.pontos[-1]['pos'],max_nos=grade.largura*grade.altura)
            if rota:self.adotar_rota(grade,rota,pos)
            else:self.recuperacao.reiniciar=True;return dict(estado='aguardar',ponto='reavaliar_mina',voltas=0)
        if self.concluida:return dict(estado='concluido',ponto=self.pontos[-1]['id'],voltas=0,abates=self.abates)
        t=self.trechos[self.trecho];p=self.pontos[self.trecho];rota=t['caminho']
        if self.chefe in self.abates or math.dist(pos,p['pos'])<=3:
            if p['chefe'] and p['chefe'] not in self.abates:
                return dict(estado='aguardar_chefe',ponto=p['id'],voltas=0,chefe=p['chefe'])
            if self.espera_ate is None:self.espera_ate=agora+p['espera']
            if agora<self.espera_ate:return dict(estado='aguardar',ponto=p['id'],voltas=0)
            if self.trecho==len(self.trechos)-1:
                if self.chefe not in self.abates:return dict(estado='aguardar_confirmacao',ponto=p['id'],voltas=0)
                self.concluida=True
                return dict(estado='concluido',ponto=p['id'],voltas=0,abates=self.abates)
            self.trecho+=1;self.indice=0;self.espera_ate=None
            t=self.trechos[self.trecho];p=self.pontos[self.trecho];rota=t['caminho']
        proximo=min(range(max(0,self.indice-8),len(rota)),key=lambda i:math.dist(pos,rota[i]))
        self.indice=max(self.indice,proximo) if math.dist(pos,rota[proximo])<=4 else proximo
        alvo=self.indice;dist=0.
        if self.replanejado_em is not None and math.dist(pos,self.replanejado_em)>4:self.antecipacao=8.
        while alvo+1<len(rota) and dist<self.antecipacao:dist+=math.dist(rota[alvo],rota[alvo+1]);alvo+=1
        return dict(estado='andar',destino=tuple(rota[alvo]),chave=('circuito',self.trecho,self.revisao),ponto=p['id'],voltas=0)
