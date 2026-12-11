"""Geometria e visibilidade do painel integrado do inventário (recurso 0x7391)."""
import math
import struct


def estado_inventario(dados):
    cena=dados.cena_validada()
    painel=dados.u32(cena+0x3a18)
    if not 0x10000<=painel<0xffff0000:
        raise RuntimeError('Painel interno do inventário indisponível.')
    raw=dados.read(painel,0x6c)
    if struct.unpack_from('<I',raw,0x34)[0]!=0x7391:
        raise RuntimeError('Identidade interna do inventário mudou.')
    aberto=raw[0x29]==1
    resultado=dict(aberto=aberto,painel=painel)
    if aberto:
        x,y,w,h=struct.unpack_from('<4f',raw,0x5c)
        if not all(math.isfinite(v) for v in (x,y,w,h)) or not 150<=w<=1000 or not 100<=h<=1200 or min(x,y)<0 or max(x,y)>10000:
            raise RuntimeError('Geometria interna do inventário inválida.')
        escala=w/310.
        resultado.update(ponto=(round(x+w/2),round(y+14*escala)),escala=escala)
    if dados.cena_validada()!=cena or dados.u32(cena+0x3a18)!=painel:
        raise RuntimeError('Inventário mudou de cena durante a leitura.')
    return resultado
