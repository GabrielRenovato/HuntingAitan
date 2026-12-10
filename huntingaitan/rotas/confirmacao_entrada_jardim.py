"""Transfere a prova de entrada ao motor seguinte do mesmo cliente, uma só vez."""
import math
import time
from huntingaitan.rotas.jardim_aereo import dentro_jardim


def registrar_entrada(dados, control, dificuldade, player, *, origem, relogio=time.monotonic):
    if dificuldade not in ('dificil', 'elite') or not dentro_jardim(player['position']) or player['hp'] <= 0:
        raise ValueError('Entrada do Jardim sem posição/vida válidas')
    cena = dados.cena_validada()
    control.jardim_entrada_confirmada = dict(pid=dados.pid, hwnd=dados.hwnd,
        dificuldade=dificuldade, cena=cena, mapa=dados.u32(cena+0x38),
        em=relogio(), origem=origem)


def consumir_entrada(dados, control, dificuldade, *, relogio=time.monotonic):
    prova = getattr(control, 'jardim_entrada_confirmada', None)
    control.jardim_entrada_confirmada = None
    if not isinstance(prova, dict):
        return False
    if (prova.get('pid'), prova.get('hwnd'), prova.get('dificuldade')) != (dados.pid, dados.hwnd, dificuldade):
        return False
    idade = relogio()-prova['em']
    if not 0 <= idade <= 90:
        return False
    for _ in range(2):
        cena = dados.cena_validada()
        player = dados.snapshot()['player']
        if (cena != prova['cena'] or dados.u32(cena+0x38) != prova['mapa']
                or player['hp'] <= 0 or not dentro_jardim(player['position'])):
            return False
    return True


def transicao_nativa_confirmada(nativa, posicao, posicao_inicial, spawn):
    # O Jardim e o exterior podem compartilhar o ID do mapa. Duas leituras
    # no spawn após confirmar/enviar a entrada nativa não precisam de OCR.
    return bool(nativa and nativa.confirmada and any(v[0] in ('grupo','dificuldade') for v in nativa.enviados)
                and not dentro_jardim(posicao_inicial) and dentro_jardim(posicao)
                and math.dist(posicao, spawn) <= 15)
