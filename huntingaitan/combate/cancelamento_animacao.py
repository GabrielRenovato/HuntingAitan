"""Cancelamento do ataque normal guiado pela animação local do personagem.

A queda de HP chega do servidor com 0,3 a 0,7 s de atraso e varia, então não
serve de gatilho. A animação (player+0x1e0) muda no cliente assim que o golpe
começa; o W é enviado um atraso fixo depois desse início, por golpe.

Esta classe só decide. Não envia teclas e não altera nada no cliente.
"""
import statistics


class GatilhoAnimacao:
    def __init__(self,golpes,atrasos):
        # golpes: animações da sequência do ataque normal, em ordem (ex.: 5,6,7,8).
        # atrasos: {animação: segundos após o início do golpe}; golpe ausente não é cancelado.
        self.golpes=tuple(golpes);self.atrasos=dict(atrasos or {})
        desconhecidos=set(self.atrasos)-set(self.golpes)
        if desconhecidos:raise ValueError('Atraso para animação fora dos golpes: '+str(sorted(desconhecidos)))
        self.anim=None;self.inicio=None;self.cancelado=False

    def observar(self,agora,anim):
        """Registra a animação atual; devolve True quando um golpe novo começou."""
        if anim==self.anim:return False
        self.anim=anim;self.inicio=agora;self.cancelado=False
        return anim in self.golpes

    def pendente(self):
        """Há W programado para o golpe atual e ele ainda não foi enviado."""
        return self.anim in self.atrasos and not self.cancelado

    def deve_cancelar(self,agora):
        return self.pendente() and agora-self.inicio>=self.atrasos[self.anim]

    def pode_atacar(self):
        # Enquanto o W do golpe atual não saiu, o próximo ataque espera: assim
        # o W nunca corta o golpe novo, que era o erro da versão anterior.
        return not self.pendente()

    def marcar_cancelado(self):self.cancelado=True


class Medidor:
    """Acumula dano e golpes só no tempo de luta válida (alvo em alcance, sem stun)."""
    def __init__(self):
        self.tempo=0.;self.dano=0;self.golpes=0;self.ws=0;self.ws_confirmados=0
        self.ultimo=None;self.hp=None;self.alvo=None;self.inicios=[]

    def pausar(self):
        # Intervalo que atravessa pausa (stun, troca de alvo) não é duração de golpe.
        self.ultimo=None;self.hp=None
        if self.inicios and self.inicios[-1][0] is not None:self.inicios.append((None,None))

    def amostra(self,agora,alvo_id,hp):
        if self.alvo!=alvo_id or self.hp is None or self.ultimo is None:
            self.alvo=alvo_id;self.hp=hp;self.ultimo=agora;return
        self.tempo+=agora-self.ultimo;self.ultimo=agora
        if hp<self.hp:self.dano+=self.hp-hp
        self.hp=hp

    def golpe(self,agora,anim):self.golpes+=1;self.inicios.append((agora,anim))

    def resumo(self):
        t=self.tempo
        intervalos={}
        for (a,anim),(b,_) in zip(self.inicios,self.inicios[1:]):
            if a is None or b is None:continue
            intervalos.setdefault(anim,[]).append(b-a)
        return dict(tempo_s=round(t,2),dano=self.dano,dano_s=round(self.dano/t,1) if t else None,
                    golpes=self.golpes,golpes_s=round(self.golpes/t,3) if t else None,
                    ws=self.ws,ws_confirmados=self.ws_confirmados,
                    duracao_golpe_ms={str(k):round(statistics.median(v)*1000) for k,v in sorted(intervalos.items())})


# Teste de 07/12: W até ~360 ms depois do início do 4º golpe é ignorado (o
# golpe trava o movimento); o W de 05/12 a ~730 ms andou e liberou o ataque.
def planos_padrao(golpes,atrasos_final=(.5,.6,.7,.8),atrasos_todos=()):
    """Controle entre cada candidato, para reduzir deriva (mob, Pran, lag)."""
    final=golpes[-1];planos=[('controle',{})]
    for d in atrasos_final:planos+=[('final_%d'%round(d*1000),{final:d}),('controle',{})]
    for d in atrasos_todos:planos+=[('todos_%d'%round(d*1000),{g:d for g in golpes}),('controle',{})]
    return planos
