"""Captura da area cliente pelo GDI, usada no Wine (Bazzite), onde nao ha WGC.

PrintWindow com PW_RENDERFULLCONTENT pede ao Wine o conteudo da janela mesmo
coberta por outras. Se o driver grafico nao entregar o conteudo (tela preta),
o desvio zero da imagem faz CapturaJanela recusar o quadro e suspender teclas.
"""
import ctypes
import threading
from ctypes import wintypes as w

PW_CLIENTONLY = 1
PW_RENDERFULLCONTENT = 2
SRCCOPY = 0x00CC0020
INTERVALO = .1
TOLERANCIA_UNIFORME = 2.


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', w.DWORD), ('biWidth', w.LONG), ('biHeight', w.LONG), ('biPlanes', w.WORD),
                ('biBitCount', w.WORD), ('biCompression', w.DWORD), ('biSizeImage', w.DWORD),
                ('biXPelsPerMeter', w.LONG), ('biYPelsPerMeter', w.LONG), ('biClrUsed', w.DWORD),
                ('biClrImportant', w.DWORD)]


class CapturaGDI:
    def __init__(self, hwnd, entregar, encerrada):
        self.hwnd = hwnd; self.entregar = entregar; self.encerrada = encerrada
        self.parar = threading.Event(); self.thread = None
        self.u = ctypes.WinDLL('user32', use_last_error=True)
        self.g = ctypes.WinDLL('gdi32', use_last_error=True)
        self.u.GetDC.restype = w.HDC; self.u.GetDC.argtypes = [w.HWND]
        self.u.ReleaseDC.argtypes = [w.HWND, w.HDC]
        self.u.GetClientRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
        self.u.IsWindow.argtypes = [w.HWND]
        self.u.PrintWindow.argtypes = [w.HWND, w.HDC, w.UINT]
        self.g.CreateCompatibleDC.restype = w.HDC; self.g.CreateCompatibleDC.argtypes = [w.HDC]
        self.g.CreateCompatibleBitmap.restype = w.HBITMAP
        self.g.CreateCompatibleBitmap.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int]
        self.g.SelectObject.restype = w.HGDIOBJ; self.g.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
        self.g.BitBlt.argtypes = [w.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                  w.HDC, ctypes.c_int, ctypes.c_int, w.DWORD]
        self.g.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p,
                                     ctypes.POINTER(BITMAPINFOHEADER), w.UINT]
        self.g.DeleteObject.argtypes = [w.HGDIOBJ]; self.g.DeleteDC.argtypes = [w.HDC]

    def quadro(self):
        import numpy as np
        r = w.RECT(); self.u.GetClientRect(self.hwnd, ctypes.byref(r))
        largura, altura = r.right, r.bottom
        if largura <= 0 or altura <= 0:
            return None
        tela = self.u.GetDC(self.hwnd)
        if not tela:
            return None
        memoria = self.g.CreateCompatibleDC(tela)
        bitmap = self.g.CreateCompatibleBitmap(tela, largura, altura)
        antigo = self.g.SelectObject(memoria, bitmap)
        try:
            if not self.u.PrintWindow(self.hwnd, memoria, PW_CLIENTONLY | PW_RENDERFULLCONTENT):
                self.g.BitBlt(memoria, 0, 0, largura, altura, tela, 0, 0, SRCCOPY)
            info = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), largura, -altura, 1, 32, 0, 0, 0, 0, 0, 0)
            pixels = np.empty((altura, largura, 4), np.uint8)
            if self.g.GetDIBits(memoria, bitmap, 0, altura, pixels.ctypes.data, ctypes.byref(info), 0) != altura:
                return None
            return pixels[:, :, :3].copy()
        finally:
            self.g.SelectObject(memoria, antigo); self.g.DeleteObject(bitmap)
            self.g.DeleteDC(memoria); self.u.ReleaseDC(self.hwnd, tela)

    def laco(self):
        import time
        from huntingaitan.visao.captura_janela import desvio
        uniforme_desde = None
        try:
            while not self.parar.is_set():
                if not self.u.IsWindow(self.hwnd):
                    break
                imagem = self.quadro()
                if imagem is not None:
                    # O GDI do Wine devolve quadros de cor unica no primeiro
                    # PrintWindow e nos fades curtos (abrir NPC, trocar mapa).
                    # Segura esses quadros por ate TOLERANCIA_UNIFORME; se a
                    # tela continuar assim, entrega e a captura recusa como antes.
                    agora = time.monotonic()
                    if desvio(imagem) < 1:
                        uniforme_desde = uniforme_desde or agora
                        if agora - uniforme_desde < TOLERANCIA_UNIFORME:
                            self.parar.wait(INTERVALO)
                            continue
                    else:
                        uniforme_desde = None
                    self.entregar(lambda imagem=imagem: imagem)
                self.parar.wait(INTERVALO)
        finally:
            self.encerrada()

    def iniciar(self):
        self.thread = threading.Thread(target=self.laco, name='captura-gdi', daemon=True)
        self.thread.start()

    def stop(self):
        self.parar.set()

    def wait(self):
        if self.thread:
            self.thread.join(2)
