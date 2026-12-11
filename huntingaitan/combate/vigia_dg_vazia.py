"""Reconhece inatividade contínua na DG usando apenas as leituras já existentes."""
import math


class VigiaDGVazia:
    def __init__(self,prazo=30.,raio=12.,deslocamento=1.5):
        self.prazo,self.raio,self.deslocamento=prazo,raio,deslocamento
        self.suspender()

    def suspender(self):
        self.desde=None;self.origem=None;self.ultima=None

    def observar(self,pos,agora,mobs,alvo=None,*,suspenso=False):
        if suspenso or mobs is None:
            self.suspender();return False
        if self.ultima is not None and (agora<self.ultima or agora-self.ultima>1.5):self.suspender()
        self.ultima=agora
        vivos=[m for m in mobs if m.get('hostile') and m.get('hp',0)>0]
        if alvo and alvo.get('hostile') and alvo.get('hp',0)>0:vivos.append(alvo)
        if any(math.dist(pos,m['position'])<=self.raio for m in vivos):
            self.desde=None;self.origem=tuple(pos);return False
        if self.origem is None or math.dist(pos,self.origem)>=self.deslocamento:
            self.origem=tuple(pos);self.desde=agora;return False
        if self.desde is None:self.desde=agora
        return agora-self.desde>=self.prazo
