"""Destino de retorno executado pela mesma caminhada da renovação da bênção."""
import math
import time
from huntingaitan.rotas.base import Rota


class RotaRetomada(Rota):
    nome='Retomada após reviver'
    retomada_apos_morte=True
    sem_combate=True
    caminhada_giovanni=True

    def __init__(self,pasta,pos,destino,*,via=(),regiao=None,relogio=time.monotonic):
        self.portal=tuple(destino);self.pontos=tuple(map(tuple,via))+(self.portal,)
        self.pos_inicial=tuple(pos);self.regiao=regiao;self.cliente=None;self.cena=None;self.mapa=None
        self.trecho=0;self.voltas=0

    def vincular(self,dados):
        self.cliente=(dados.pid,dados.hwnd);self.cena=dados.cena_validada();self.mapa=dados.u32(self.cena+0x38)

    def validar_cena(self,dados):
        if self.cliente is not None and ((dados.pid,dados.hwnd)!=self.cliente or dados.cena_validada()!=self.cena or dados.u32(self.cena+0x38)!=self.mapa):
            raise RuntimeError('Cliente ou mapa mudou durante o retorno à caça; caminhada interrompida')

    def chegou(self,pos):return math.dist(pos,self.portal)<=8 and (self.regiao is None or self.regiao(pos))
    def permite_combate(self,id_,pos,alvo=None):return False
    def filtrar_mobs(self,mobs,pos,*args,**kwargs):return []
