"""Limpeza local compartilhada, ancorada no grupo junto ao alvo da caça."""
import math


class LimpezaLocal:
    def __init__(self):
        self.limpeza_centro=None;self.limpeza_ids=set();self.vazio_desde=None;self.sem_passagem_desde=None;self.limpeza_repetir_em=0.
        self.limpeza_iniciada_em=None

    def perto(self,mob,pos,player,centro=None):
        return bool(mob and mob.get('hostile') and mob.get('hp',0)>0 and
            abs(mob['height']-player['height'])<=3 and math.dist(pos,mob['position'])<=5 and
            (centro is None or math.dist(centro,mob['position'])<=5))

    def atualizar_limpeza(self,lista,pos,player,agora,principais=None):
        proximos=[m for m in lista if self.perto(m,pos,player,self.limpeza_centro)]
        grupo_misto=principais is None or (any(m['id'] in principais for m in proximos) and any(m['id'] not in principais for m in proximos))
        if self.limpeza_centro is None and len(proximos)>=2 and grupo_misto and agora>=self.limpeza_repetir_em:
            self.limpeza_centro=tuple(pos);self.vazio_desde=None;self.limpeza_iniciada_em=agora
            self.limpeza_ids={m['id'] for m in proximos};return 'iniciada'
        if self.limpeza_centro is not None:
            if self.limpeza_iniciada_em is None:self.limpeza_iniciada_em=agora
            if agora-self.limpeza_iniciada_em>=30:
                self.limpeza_centro=None;self.limpeza_ids.clear();self.sem_passagem_desde=None
                self.limpeza_iniciada_em=None;self.limpeza_repetir_em=agora+60
                return 'expirada por tempo; retomando circuito'
            self.limpeza_ids={m['id'] for m in proximos}
            if proximos:self.vazio_desde=None
            elif self.vazio_desde is None:self.vazio_desde=agora
            elif agora-self.vazio_desde>=.4:
                self.limpeza_centro=None;self.sem_passagem_desde=None;return 'concluida'
        return None

    def permite_limpeza(self,mob,pos,player):
        return self.limpeza_centro is not None and mob is not None and mob['id'] in self.limpeza_ids and self.perto(mob,pos,player,self.limpeza_centro)

    def aguardar_limpeza(self,agora,acessiveis):
        if self.limpeza_centro is None or acessiveis:self.sem_passagem_desde=None;return False
        if self.sem_passagem_desde is None:self.sem_passagem_desde=agora
        if agora-self.sem_passagem_desde<2:return True
        # Um mob atras de uma parede nao pode prender a rota indefinidamente.
        self.limpeza_centro=None;self.limpeza_ids.clear();self.limpeza_repetir_em=agora+10
        self.sem_passagem_desde=None;return False


    def cancelar_limpeza(self):
        self.limpeza_centro=None;self.limpeza_ids.clear();self.vazio_desde=None;self.sem_passagem_desde=None;self.limpeza_iniciada_em=None
