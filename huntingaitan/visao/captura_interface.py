"""Captura de etapas de interface, isolada na janela escolhida ao fundo."""
from contextlib import contextmanager

@contextmanager
def captura_interface(dados,segundo_plano,mss,normal,isolada=False):
    if segundo_plano:
        if isolada:
            from huntingaitan.visao.captura_isolada import CapturaIsolada as CapturaJanela
        else:
            from huntingaitan.visao.captura_janela import CapturaJanela
        with CapturaJanela(dados.hwnd,dados.pid) as cap:yield cap
    else:
        with (getattr(mss,'MSS',None) or mss.mss)() as sct:yield normal(sct)
