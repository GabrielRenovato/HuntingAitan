"""Ativação confirmada de uma janela do jogo, sem juntar filas de entrada."""
import ctypes
import time
from ctypes import wintypes as w
import win32_input as win
from window_registry import window_pid

for name,args in (
    ('ShowWindowAsync',[w.HWND,ctypes.c_int]),
    ('SetWindowPos',[w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,w.UINT]),
):
    fn=getattr(win.user32,name);fn.argtypes=args;fn.restype=w.BOOL


def activate_game(hwnd,pid,*,api=None,pid_for=window_pid,clock=time.monotonic,wait=time.sleep):
    api=api or win.user32
    if not pid or pid_for(hwnd)!=pid:raise ValueError('Esta janela fechou ou mudou. Atualize as janelas do mosaico.')
    if api.IsIconic(hwnd):api.ShowWindowAsync(hwnd,9)
    # HWND_TOP, preservando posição/tamanho; fila assíncrona evita prender o
    # visualizador durante uma transição do cliente. Não usa HWND_TOPMOST.
    api.SetWindowPos(hwnd,0,0,0,0,0,0x4000|0x0040|0x0001|0x0002)
    fim=clock()+.8;tentativas=0
    while True:
        if pid_for(hwnd)!=pid:raise ValueError('A janela selecionada mudou durante a abertura.')
        if api.GetForegroundWindow()==hwnd:return hwnd
        if tentativas<3:api.SetForegroundWindow(hwnd);tentativas+=1
        if clock()>=fim:break
        wait(.05)
    raise OSError('O Windows não ativou a janela selecionada. Abra o mosaico como administrador e tente novamente.')
