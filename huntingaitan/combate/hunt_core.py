"""Logica de combate independente de imagem/OCR."""

import math

def erro_angular(a,b):return (a-b+540)%360-180

class CadenciaCombate:
    """Uma unica agenda de acoes para toda a sessao, sem reset por mob."""
    def __init__(self,config):
        self.intervalo=max(.5,float(config.get('intervalo_skills',.7)))
        self.recargas={str(k):max(self.intervalo,float(v)) for k,v in
                       config.get('recargas',{'2':6,'3':8,'4':10,'5':12,'6':15,'7':20}).items()}
        self.pronta_em={};self.livre_em=0.;self.normal_em=0.;self.ultimo_envio={};self.ultima_tentativa={};self.skills_desde_normal=0;self.ultimo_normal=None

    def escolher(self,agora,alvo_valido,dano_recente,vida,em_alcance=None,recargas_reais=None,iniciar_normal=False,normal_disponivel=True):
        if not alvo_valido or vida<=0 or agora<self.livre_em:return None
        if normal_disponivel and iniciar_normal and em_alcance and agora>=self.normal_em:return '1'
        skills_liberadas=(dano_recente and vida>.12) if em_alcance is None else (dano_recente or em_alcance)
        # Mesmo uma leitura de recarga permanentemente pronta nao pode
        # impedir a retomada do ataque normal. No maximo duas skills por vez.
        if normal_disponivel and em_alcance and agora>=self.normal_em and (self.skills_desde_normal>=2 or (self.ultimo_normal is not None and agora-self.ultimo_normal>=2.5)):return '1'
        if skills_liberadas:
            disponiveis=[]
            for tecla in self.recargas:
                real=(recargas_reais or {}).get(tecla)
                if real is not None:
                    # O cliente e a fonte da recarga; nao esperar o timer configurado.
                    # Se um comando for recusado, nao monopolizar a fila com repeticoes.
                    pronta=real['ready'] and agora-self.ultimo_envio.get(tecla,-float('inf'))>=max(1.,self.intervalo)
                else:pronta=agora>=self.pronta_em.get(tecla,0)
                if pronta and agora-self.ultima_tentativa.get(tecla,-float('inf'))>=max(1.,self.intervalo):disponiveis.append(tecla)
            if disponiveis:return min(disponiveis,key=lambda k:max(self.ultimo_envio.get(k,-float('inf')),self.ultima_tentativa.get(k,-float('inf'))))
        return '1' if normal_disponivel and agora>=self.normal_em else None

    def registrar(self,tecla,agora,intervalo_normal=None,normal_repetido=False):
        if tecla in self.recargas:
            self.skills_desde_normal+=1
            self.ultimo_envio[tecla]=agora
            self.pronta_em[tecla]=agora+self.recargas[tecla]
            self.livre_em=agora+self.intervalo
        elif tecla=='1':
            self.skills_desde_normal=0;self.ultimo_normal=agora
            intervalo=1. if intervalo_normal is None else max(.001 if normal_repetido else .17,float(intervalo_normal))
            self.normal_em=agora+intervalo
            self.livre_em=agora+(min(.12,intervalo) if normal_repetido else .12)
        elif tecla=='8':
            self.livre_em=max(self.livre_em,agora+.5)

    def recusada(self,tecla,agora):
        # Uma tentativa recusada nao conta como habilidade executada nem
        # inicia sua recarga, mas deve ceder a vez as demais skills.
        self.ultima_tentativa[tecla]=agora
        # Sem execução confirmada não há animação a aguardar. Basta uma
        # nova leitura de estado; a mesma tecla continua contida por 1 s.
        self.livre_em=max(self.livre_em,agora+(.3 if tecla=='1' else .12))
        if tecla=='1':self.normal_em=max(self.normal_em,agora+.6)

class VerificadorMovimento:
    def __init__(self,limite=3):self.limite=limite;self.origem=None;self.desde=None;self.ultima_acao=-100.
    def observar(self,pos,agora,deveria_mover):
        if not deveria_mover or pos is None:
            self.origem=None;self.desde=None;return False
        if self.origem is None or math.dist(pos,self.origem)>=1.5:
            self.origem=tuple(pos);self.desde=agora;return False
        if agora-self.desde>=self.limite and agora-self.ultima_acao>=self.limite:
            self.ultima_acao=agora;self.desde=agora;return True
        return False


class AgendaBuffs:
    def __init__(self,inicio,teclas,periodo=540,intervalo=2,ativo=True,periodos=None):
        self.teclas=list(teclas);self.periodo=periodo;self.intervalo=intervalo;self.ativo=ativo
        self.periodos={k:(periodos or {}).get(k,periodo) for k in self.teclas}
        self.vencimentos={k:inicio for k in self.teclas};self.indice=None;self.proxima_acao=0;self.pendentes=[]
        self.adiados=set()
    @property
    def vencimento(self):return min(self.vencimentos.values(),default=float('inf'))
    @property
    def em_andamento(self):return self.indice is not None
    def proximo(self,agora,seguro,tipos=None,recargas=None):
        if not self.ativo or not seguro:return None
        if not self.pendentes:
            if agora<self.vencimento:return None
            # Agrupa os slots da mesma sequencia de renovacao. Cada slot
            # conserva seu vencimento; a exclusividade cobre os intervalos.
            limite=agora+self.intervalo*max(0,len(self.teclas)-1)+1
            self.pendentes=sorted((i for i,k in enumerate(self.teclas) if self.vencimentos[k]<=limite and (tipos or {}).get(k)!=0
                and (k not in self.adiados or self.vencimentos[k]<=agora)),key=lambda i:self.vencimentos[self.teclas[i]])
            if not self.pendentes:return None
        # Recarga não é uma conjuração em andamento. Retira esse slot da
        # sequência exclusiva para os outros buffs e o combate prosseguirem.
        for i in tuple(self.pendentes):
            k=self.teclas[i]
            if (tipos or {}).get(k)==0 or (recargas or {}).get(k,{}).get('ready') is False:
                self.vencimentos[k]=max(self.vencimentos[k],agora+(30 if (tipos or {}).get(k)==0 else 1))
                self.adiados.add(k);self.pendentes.remove(i)
        self.indice=self.pendentes[0] if self.pendentes else None
        if self.indice is None:return None
        if agora<self.proxima_acao or agora<self.vencimentos[self.teclas[self.indice]]:return None
        return self.teclas[self.indice]
    def confirmar(self,agora):
        self.adiados.discard(self.teclas[self.indice])
        self.vencimentos[self.teclas[self.indice]]=agora+self.periodos[self.teclas[self.indice]]
        self.proxima_acao=agora+self.intervalo
        self.pendentes.remove(self.indice)
        self.indice=self.pendentes[0] if self.pendentes else None

    def adiar(self,agora,segundos):
        if self.indice is None:return
        self.adiados.add(self.teclas[self.indice])
        self.vencimentos[self.teclas[self.indice]]=agora+max(.2,segundos)
        self.proxima_acao=max(self.proxima_acao,agora+.2)
        self.pendentes.remove(self.indice)
        self.indice=self.pendentes[0] if self.pendentes else None


def executar_buff(atalho,pressionar,liberar,esperar,permitido):
    if '+' not in atalho:
        if not permitido() or pressionar(atalho) is False:return False
        try:
            esperar(.06)
            return permitido()
        finally:liberar(atalho)
    modificador,tecla=atalho.split('+')
    if not permitido():return False
    if pressionar(modificador) is False:return False
    try:
        esperar(.025)
        if not permitido():return False
        if pressionar(tecla) is False:return False
        try:esperar(.06)
        finally:liberar(tecla)
        return permitido()
    finally:liberar(modificador)
