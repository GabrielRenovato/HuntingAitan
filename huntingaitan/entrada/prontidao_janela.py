"""Sonda sem ação de jogo para aguardar o fim da transição após renascer."""
import ctypes
from ctypes import wintypes as w


def janela_responde(dados,u=None):
    """Confirma PID/HWND e resposta síncrona a WM_NULL, sem instalar ponte."""
    if u is None:
        u=ctypes.WinDLL('user32',use_last_error=True)
        u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
        u.GetWindowThreadProcessId.restype=w.DWORD
        u.SendMessageTimeoutW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM,w.UINT,w.UINT,ctypes.POINTER(ctypes.c_size_t)]
        u.SendMessageTimeoutW.restype=ctypes.c_ssize_t
    pid=w.DWORD()
    if not u.GetWindowThreadProcessId(dados.hwnd,ctypes.byref(pid)) or pid.value!=dados.pid:
        raise RuntimeError('Janela da recuperação foi encerrada ou substituída')
    resultado=ctypes.c_size_t()
    # WM_NULL só atravessa a WndProc. Resultado zero é normal; o retorno da
    # API, não o LRESULT, distingue resposta de timeout. Não usa teclado/foco.
    respondeu=bool(u.SendMessageTimeoutW(dados.hwnd,0,0,0,0x23,250,ctypes.byref(resultado)))
    if not u.GetWindowThreadProcessId(dados.hwnd,ctypes.byref(pid)) or pid.value!=dados.pid:
        raise RuntimeError('Janela da recuperação foi encerrada ou substituída')
    return respondeu
