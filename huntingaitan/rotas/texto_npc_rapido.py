"""Reconhece linhas de controles já localizados, sem detectar texto da paisagem."""
from functools import lru_cache
from threading import RLock
import cv2
import numpy as np

LOCK = RLock()


@lru_cache(maxsize=1)
def motor():
    from rapidocr_onnxruntime import RapidOCR
    return RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1, use_cls=False)


def reconhecer(imagem, ocr=None):
    with LOCK:
        resultado, _ = (ocr or motor())(imagem, use_det=False, use_cls=False, use_rec=True)
    if not resultado or len(resultado) != 1 or len(resultado[0]) != 2:
        return None
    texto, score = resultado[0]
    return str(texto) if float(score) >= .93 else None


def faixa(tela, roi, cor, ocr=None):
    from huntingaitan.rotas.servico_npc import normalizar
    h, w = tela.shape[:2]
    x0, y0, x1, y1 = map(round, roi)
    x0,y0,x1,y1=max(0,x0),max(0,y0),min(w,x1),min(h,y1)
    if x1 <= x0 or y1 <= y0:
        return None
    recorte = tela[y0:y1, x0:x1]
    b, g, r = cv2.split(recorte)
    if cor == 'ouro':
        mascara = (r > 165) & (g > 150) & (r.astype(int)-b > 40) & (g.astype(int)-b > 40)
    elif cor == 'verde':
        mascara = (g > 150) & (g.astype(int)-r > 35) & (g.astype(int)-b > 35)
    elif cor == 'claro':
        mascara = np.minimum(np.minimum(b, g), r) > 145
    else:
        mascara = (np.minimum(np.minimum(b, g), r) > 175)
    # Ignora fragmentos de itens atrás da borda: a linha pertence ao centro
    # do controle já localizado, e palavras próximas formam um único bloco.
    agrupada=cv2.dilate(mascara.astype(np.uint8),np.ones((1,9),np.uint8))
    _,rotulos,stats,_=cv2.connectedComponentsWithStats(agrupada)
    candidatos=[(i,s) for i,s in enumerate(stats[1:],1) if s[2]>=12 and 5<=s[3]<=recorte.shape[0]]
    if not candidatos:return None
    indice,bloco=min(candidatos,key=lambda par:abs(par[1][0]+par[1][2]/2-recorte.shape[1]/2))
    mascara &= rotulos==indice
    ys, xs = np.where(mascara)
    if len(xs) < 8:
        return None
    # Uma faixa só pode conter uma linha. Mais de um bloco vertical exige OCR completo.
    linhas = np.where(mascara.any(axis=1))[0]
    if any(np.diff(linhas) > 3):
        return None
    left, top = max(0, int(xs.min()) - 3), max(0, int(ys.min()) - 3)
    right, bottom = min(recorte.shape[1], int(xs.max()) + 4), min(recorte.shape[0], int(ys.max()) + 4)
    texto = reconhecer(recorte[top:bottom, left:right], ocr)
    if texto is None:
        return None
    caixa = (x0 + left, y0 + top, x0 + right, y0 + bottom)
    return dict(texto=texto, nome=normalizar(texto), ponto=(round((caixa[0]+caixa[2])/2), round((caixa[1]+caixa[3])/2)), caixa=caixa)


def dialogo(tela, x, y, escala, tipo, ocr=None):
    linhas = []
    for dx0, dy0, dx1, dy1, cor in (
        (-170, 6, 170, 32, 'ouro'),
        (-170, 32, 170, 65, 'verde' if tipo == 'venda' else 'claro'),
        (-170, 65, 0, 95, 'branco'),
        (0, 65, 170, 95, 'branco'),
    ):
        linha = faixa(tela, (x+dx0*escala, y+dy0*escala, x+dx1*escala, y+dy1*escala), cor, ocr)
        if linha is None:
            return None
        linhas.append(linha)
    if linhas[2]['nome'] not in ('confirmar', 'confimar') or linhas[3]['nome'] not in ('cancelar', 'cancel'):
        return None
    if tipo == 'reparo' and linhas[0]['nome'] not in ('custodereparo', 'costedereparacion', 'repaircost'):
        return None
    return linhas
