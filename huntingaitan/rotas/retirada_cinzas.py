"""Percurso completo até a base; a grade local reconfirma cada trecho enviado."""
import math
import struct
from pathlib import Path

from huntingaitan.rotas.navegacao_grade import Grade


def carregar_grade(pasta, pontos):
    atributos = (Path(pasta) / 'Env/AttributeS01.dat').read_bytes()
    alturas = (Path(pasta) / 'Env/z01.hgt').read_bytes()
    if len(atributos) != 4096*4096*2 or len(alturas) != 4+4096*4096*2 or struct.unpack_from('<I', alturas)[0] != 1:
        raise RuntimeError('Terreno da retirada dos Croshus em formato desconhecido.')
    x0 = max(0, math.floor(min(p[0] for p in pontos))-160)
    y0 = max(0, math.floor(min(p[1] for p in pontos))-160)
    x1 = min(4095, math.ceil(max(p[0] for p in pontos))+160)
    y1 = min(4095, math.ceil(max(p[1] for p in pontos))+160)
    largura = x1-x0+1
    flags = bytearray()
    hs = []
    for y in range(y0, y1+1):
        off = (y*4096+x0)*2
        flags.extend(atributos[off:off+largura*2:2])
        hs.extend(struct.unpack_from('<'+'h'*largura, alturas, off+4))
    return Grade((0,0), (x0,y0), largura, y1-y0+1, bytes(flags), tuple(hs), 1)


def caminho_retirada(grade, inicio, base):
    rota = grade.caminho(inicio, base, alcance=3, max_nos=300000)
    if not rota:
        raise RuntimeError('Sem percurso completo validado até a base dos Croshus; retirada não enviada.')
    # Pontos próximos preservam as curvas do caminho global. O motor continua
    # respeitando o limite de 12 unidades e as colisões carregadas no cliente.
    pontos = []
    anterior = inicio
    ultimo = inicio
    for ponto in rota:
        if not grade.linha_livre(grade.celula(anterior), grade.celula(ponto)):
            pontos.append(tuple(ultimo))
            anterior = ultimo
        if math.dist(anterior, ponto) >= 10:
            pontos.append(tuple(ponto))
            anterior = ponto
        ultimo = ponto
    pontos.append(tuple(rota[-1]))
    return pontos
