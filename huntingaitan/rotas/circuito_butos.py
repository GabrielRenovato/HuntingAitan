"""Circuito fechado das dez posições de Buto Mutante da Floresta Cinzenta."""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.circuito_termes import CircuitoTermes, distancia_segmento
from huntingaitan.rotas.visitas_circuito import VisitasCircuito


@lru_cache(maxsize=1)
def plano_butos():
    d = json.loads((DADOS/'circuito_cinzenta_butos.json').read_text(encoding='utf-8'))
    ids = [v['id'] for v in d['pontos']]
    if d.get('schema') != 1 or not d.get('fechado') or len(ids) != 10 or set(ids) != set(range(1, 11)):
        raise RuntimeError('Cadastro dos dez Butos incompleto ou duplicado')
    if [(t['de'], t['ate']) for t in d['trechos']] != list(zip(ids, ids[1:]+ids[:1])):
        raise RuntimeError('Circuito dos Butos sem fechamento válido')
    return d


@lru_cache(maxsize=1)
def segmentos_butos():
    # Usa as curvas validadas, sem limitar a região às retas entre os spawns.
    return tuple((a, b) for t in plano_butos()['trechos'] for a, b in zip(t['caminho'], t['caminho'][1:]))


def dentro_butos(pos, margem=0):
    faixa = plano_butos()['faixa']+margem
    return any(min(a[0], b[0])-faixa <= pos[0] <= max(a[0], b[0])+faixa
               and min(a[1], b[1])-faixa <= pos[1] <= max(a[1], b[1])+faixa
               and distancia_segmento(pos, a, b) <= faixa for a, b in segmentos_butos())


def conferir_butos(pasta):
    for nome, esperado in plano_butos()['fontes'].items():
        p = Path(pasta)/nome
        if not p.is_file():
            raise RuntimeError('Arquivo dos Butos ausente: '+nome)
        with p.open('rb') as f:
            atual = hashlib.file_digest(f, 'sha256').hexdigest()
        if atual != esperado:
            raise RuntimeError('Os dados dos Butos mudaram; revalide o circuito: '+nome)


class CircuitoButos(VisitasCircuito, CircuitoTermes):
    contem = staticmethod(dentro_butos)

    def __init__(self, pos):
        if not dentro_butos(pos):
            raise RuntimeError('Comece perto de um trecho dos Butos, por exemplo 2715, 1287 na Floresta Cinzenta.')
        self.trechos = plano_butos()['trechos']
        self.voltas = 0
        self.espera_ate = None
        _, _, self.trecho, self.indice = min((math.dist(pos, p), j != 0, i, j)
            for i, t in enumerate(self.trechos) for j, p in enumerate(t['caminho']))
        self.iniciar_visitas(plano_butos()['pontos'])
