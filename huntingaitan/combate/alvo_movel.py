"""Skill configurada para um alvo que se desloca, independente do autoataque."""
import math


class AlvoMovel:
    def __init__(self):
        self.id=None
        self.pos=None
        self.movendo_ate=0.
        self.tentativa_em=-100.

    def observar(self,alvo,agora):
        if not alvo or not alvo.get('hostile') or alvo.get('hp',0)<=0:
            self.id=None;self.pos=None;self.movendo_ate=0.
            return
        pos=tuple(alvo['position'])
        if alvo['id']!=self.id:
            self.id=alvo['id'];self.pos=pos;self.movendo_ate=0.
            return
        # Acumula deslocamentos pequenos entre quadros; comparar apenas o
        # quadro anterior escondia o movimento em taxas altas de leitura.
        if math.dist(self.pos,pos)>=.12:
            self.pos=pos;self.movendo_ate=agora+.8

    def pronta(self,tecla,alvo,pos,agora,controle,livre_em):
        if (not tecla or not alvo or alvo.get('id')!=self.id or not alvo.get('hostile')
                or alvo.get('hp',0)<=0 or agora>=self.movendo_ate
                or agora-self.tentativa_em<.8 or agora<livre_em
                or math.dist(pos,alvo['position'])>2.4
                or any(controle.get(k) for k in ('casting','stunned','paralyzed','frozen'))):
            return False
        real=(controle.get('recargas_atalhos') or {}).get(tecla)
        return real is None or real.get('ready') is not False

    def tentar(self,agora):
        # Uma recusa também limita a repetição; não envia a cada quadro.
        self.tentativa_em=agora
