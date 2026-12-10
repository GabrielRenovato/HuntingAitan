"""Windows Graphics Capture por HWND: independente de sobreposição de janelas."""
import ctypes
import threading
import time
from ctypes import wintypes as w

import cv2
import numpy as np
import simplejpeg
from windows_capture import WindowsCapture

import win32_input as win

_sessions = {}
_sessions_lock = threading.Lock()
_dwm = ctypes.windll.dwmapi
_dwm.DwmGetWindowAttribute.argtypes = [w.HWND, w.DWORD, w.LPVOID, w.DWORD]
_dwm.DwmGetWindowAttribute.restype = ctypes.c_long


def crop_client(frame, hwnd):
    """WGC inclui título/bordas; comandos usam somente a área cliente."""
    width, height = win.get_client_size(hwnd)
    origin = w.POINT()
    if not win.user32.ClientToScreen(hwnd, ctypes.byref(origin)):
        raise OSError('Não foi possível localizar a área cliente.')
    bounds = w.RECT()
    if _dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(bounds), ctypes.sizeof(bounds)) != 0:
        raise OSError('Não foi possível obter os limites da janela capturada.')
    bw, bh = bounds.right - bounds.left, bounds.bottom - bounds.top
    if bw <= 0 or bh <= 0:
        raise ValueError('A janela está sem dimensões de captura.')
    fh, fw = frame.shape[:2]
    x = round((origin.x - bounds.left) * fw / bw)
    y = round((origin.y - bounds.top) * fh / bh)
    right = x + round(width * fw / bw)
    bottom = y + round(height * fh / bh)
    if not (0 <= x < right <= fw and 0 <= y < bottom <= fh):
        raise ValueError('A janela mudou de tamanho; aguardando o próximo quadro.')
    return np.ascontiguousarray(frame[y:bottom, x:right])


class WindowSession:
    def __init__(self, hwnd):
        win.validate_window(hwnd)
        self.hwnd = hwnd
        self.lock = threading.Lock()
        self.ready = threading.Event()
        self.frame = None
        self.closed = False
        self.last_used = time.monotonic()
        self.capture = WindowsCapture(window_hwnd=hwnd, cursor_capture=True,
                                      minimum_update_interval=16)

        @self.capture.event
        def on_frame_arrived(frame, control):
            if time.monotonic() - self.last_used > 30:
                control.stop()
                return
            # A memória do callback é emprestada pelo capturador nativo.
            pixels = frame.frame_buffer.copy()
            with self.lock:
                self.frame = pixels
            self.ready.set()

        @self.capture.event
        def on_closed():
            self.closed = True
            self.ready.set()

        self.control = self.capture.start_free_threaded()

    def jpeg(self, max_width, quality):
        self.last_used = time.monotonic()
        if not self.ready.wait(8):
            raise RuntimeError('O Windows ainda não forneceu um quadro desta janela. Se estiver minimizada, restaure-a uma vez; ela pode ficar coberta por outras janelas.')
        with self.lock:
            frame = self.frame
        if frame is None or self.closed:
            raise RuntimeError('A sessão de captura do personagem foi encerrada.')
        frame = crop_client(frame, self.hwnd)
        height, width = frame.shape[:2]
        if width > max_width:
            frame = cv2.resize(frame, (max_width, max(1, round(height * max_width / width))), interpolation=cv2.INTER_LINEAR)
        return simplejpeg.encode_jpeg(frame, quality=quality, colorspace='BGRA',
                                     colorsubsampling='420', fastdct=True)

    def stop(self):
        self.control.stop()


def capture_jpeg(hwnd, max_width=1280, quality=85):
    with _sessions_lock:
        session = _sessions.get(hwnd)
        if session is None or session.closed or session.control.is_finished():
            session = WindowSession(hwnd)
            _sessions[hwnd] = session
        stale = [key for key, value in _sessions.items()
                 if key != hwnd and time.monotonic() - value.last_used > 30]
        old_sessions = [_sessions.pop(key) for key in stale]
    for old in old_sessions:
        old.stop()
    return session.jpeg(max_width, quality)


def close_all():
    with _sessions_lock:
        sessions = list(_sessions.values())
        _sessions.clear()
    for session in sessions:
        session.stop()
