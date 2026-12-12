"""Volta ao ponto seguro quando outro jogador chega perto (evita PK e perda de itens).

Usa a mesma base segura e o mesmo planejador por colisao da retirada do circuito.
Retoma a caca depois de CALMA segundos sem nenhum jogador no RAIO.
"""
import math
from huntingaitan.rotas.retirada_penza import RetiradaPenza

RAIO=30.
CALMA=30.

class FugaJogadores:
    def __init__(self,base_segura,planejador,raio=RAIO,calma=CALMA):
        self.base_segura=tuple(base_segura);self.planejador=planejador;self.raio=raio;self.calma=calma
        self.ret=None;self.ativa=False;self.livre_desde=None;self.perto=[]

    def observar(self,jogadores,pos,agora):
        """Recebe os jogadores lidos (sem o proprio personagem). Devolve 'iniciar',
        'retomar' ou None."""
        self.perto=[j for j in jogadores if math.dist(j['position'],pos)<=self.raio]
        if not self.ativa:
            if not self.perto:return None
            self.ret=RetiradaPenza(efeitos=frozenset(),direta=True,base_segura=self.base_segura,planejador=self.planejador)
            self.ret.iniciar(pos);self.ativa=True;self.livre_desde=None
            return 'iniciar'
        if self.perto:
            self.livre_desde=None;return None
        if self.livre_desde is None:self.livre_desde=agora
        if agora-self.livre_desde>=self.calma:
            self.ativa=False;self.ret=None;self.livre_desde=None
            return 'retomar'
        return None

    def destino(self,pos):
        return self.ret.destino(pos) if self.ativa and self.ret else None
