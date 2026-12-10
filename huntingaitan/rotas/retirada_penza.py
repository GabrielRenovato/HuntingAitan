"""Retirada automatica da area Penza ate a base segura de Termes.

Carrega os caminhos pre-computados de retirada_termes_penza.json e fornece
navegacao passo-a-passo do ponto Penza mais proximo ate BASE_SEGURA_TERMES.
A deteccao usa os IDs de efeito nativos da Bendicao (Mass Bless).
"""
import json, math
from functools import lru_cache
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.renovacao_giovanni import BASE_SEGURA_TERMES, RAIO_BASE_SEGURA
from huntingaitan.rotas.estado_bencao import EstadoBencao
import time

# Tabela do cliente validada: Bless niveis 1..15 e Mass Bless nivel 16.
# Os efeitos Giovanni 8500/8501/9607 pertencem a outro buff.
EFEITOS_BENCAO = frozenset(range(4945, 4961))

ARQUIVO = DADOS / 'retirada_termes_penza.json'


@lru_cache(maxsize=1)
def _carregar():
    d = json.loads(ARQUIVO.read_text(encoding='utf-8'))
    if d.get('schema') != 1:
        raise RuntimeError('Schema de retirada Penza invalido.')
    return [t for t in d['trechos'] if t['ate'] == 'base_segura']


class RetiradaPenza:

    def __init__(self, relogio=None, efeitos=None, direta=False, via=(), base_segura=BASE_SEGURA_TERMES, planejador=None):
        self._trechos = _carregar()
        self.base_segura = tuple(base_segura)
        self.direta = direta
        self.via = tuple(tuple(p) for p in via)
        self.via_indice = 0
        self.planejador = planejador
        self.bencao = EstadoBencao(EFEITOS_BENCAO if efeitos is None else efeitos, relogio=relogio or time.monotonic)
        self._ativa = False
        self._caminho = None
        self._indice = 0

    @property
    def ativa(self):
        return self._ativa

    def observar(self, efeitos_ativos):
        """Confirma falta inicial ou expiracao da bencao correta, sem contar falha de leitura."""
        if self._ativa:
            return False
        return self.bencao.observar(efeitos_ativos)

    def iniciar(self, pos):
        if self._ativa:
            return
        if self.direta:
            if self.planejador is not None:
                self.via = tuple(self.planejador(pos, self.base_segura))
                self.via_indice = 0
            self._ativa = True
            return
        melhor = min(self._trechos, key=lambda t: math.dist(pos, t['caminho'][0]))
        self._caminho = melhor['caminho']
        self._indice = min(range(len(self._caminho)),
                           key=lambda i: math.dist(pos, self._caminho[i]))
        self._ativa = True

    def destino(self, pos):
        if not self._ativa:
            return None
        if math.dist(pos, self.base_segura) <= RAIO_BASE_SEGURA:
            return dict(estado='chegou', destino=self.base_segura)
        if self.direta:
            while self.via_indice < len(self.via) and math.dist(pos,self.via[self.via_indice]) <= (3 if self.planejador else 8):
                self.via_indice += 1
            destino = self.via[self.via_indice] if self.via_indice < len(self.via) else self.base_segura
            return dict(estado='andar', destino=destino, chave=('retirada','desvio',self.via_indice))
        rota = self._caminho
        proximo = min(range(max(0, self._indice - 8), len(rota)),
                      key=lambda i: math.dist(pos, rota[i]))
        self._indice = max(self._indice, proximo) if math.dist(pos, rota[proximo]) <= 4 else proximo
        alvo = self._indice
        distancia = 0.
        while alvo + 1 < len(rota) and distancia < 8:
            distancia += math.dist(rota[alvo], rota[alvo + 1])
            alvo += 1
        return dict(estado='andar', destino=tuple(rota[alvo]),
                    chave=('retirada', 'base_segura'))
