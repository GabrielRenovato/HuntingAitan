"""Vídeo do monitor principal e entrada explícita no modo Desktop."""
import ctypes
import threading
from ctypes import wintypes as w

import cv2
import numpy as np
import simplejpeg
import win32_input as win

ULONG_PTR = ctypes.c_size_t


class MouseInput(ctypes.Structure):
    _fields_ = [('dx', w.LONG), ('dy', w.LONG), ('mouseData', w.DWORD),
                ('dwFlags', w.DWORD), ('time', w.DWORD), ('dwExtraInfo', ULONG_PTR)]


class KeyboardInput(ctypes.Structure):
    _fields_ = [('wVk', w.WORD), ('wScan', w.WORD), ('dwFlags', w.DWORD),
                ('time', w.DWORD), ('dwExtraInfo', ULONG_PTR)]


class InputUnion(ctypes.Union):
    _fields_ = [('mi', MouseInput), ('ki', KeyboardInput)]


class Input(ctypes.Structure):
    _anonymous_ = ('data',)
    _fields_ = [('type', w.DWORD), ('data', InputUnion)]


win.user32.SendInput.argtypes = [w.UINT, ctypes.POINTER(Input), ctypes.c_int]
win.user32.SendInput.restype = w.UINT
win.user32.GetSystemMetrics.argtypes = [ctypes.c_int]
win.user32.GetSystemMetrics.restype = ctypes.c_int
_local = threading.local()
_input_lock = threading.RLock()
KEYS = {**win.KEYS, 'TAB': 9, 'BACKSPACE': 8, 'DELETE': 46, 'CTRL': 17,
        'ALT': 18, 'SHIFT': 16, 'WIN': 91, 'LEFT': 37, 'UP': 38,
        'RIGHT': 39, 'DOWN': 40, 'HOME': 36, 'END': 35, 'PAGEUP': 33, 'PAGEDOWN': 34}


def send_input(item):
    if win.user32.SendInput(1, ctypes.byref(item), ctypes.sizeof(Input)) != 1:
        raise OSError('O Windows recusou a entrada no Desktop. Confira se o Remote está como administrador.')


def dimensions():
    width, height = win.user32.GetSystemMetrics(0), win.user32.GetSystemMetrics(1)
    if width <= 0 or height <= 0:
        raise RuntimeError('Monitor principal indisponível.')
    return width, height


def cursor():
    p = w.POINT()
    if not win.user32.GetCursorPos(ctypes.byref(p)):
        raise OSError('Cursor do Desktop indisponível.')
    width, height = dimensions()
    return p, width, height


def move_cursor(dx, dy):
    p, width, height = cursor()
    x = max(0, min(width - 1, round(p.x + dx * width)))
    y = max(0, min(height - 1, round(p.y + dy * height)))
    if not win.user32.SetCursorPos(x, y):
        raise OSError('Não foi possível mover o cursor no Desktop.')
    return {'cursor': {'x': x / width, 'y': y / height}}


def set_mouse_button(pressed, button='left'):
    if button not in ('left', 'right'):
        raise ValueError('Botão inválido.')
    flags = (2 if pressed else 4) if button == 'left' else (8 if pressed else 16)
    send_input(Input(type=0, mi=MouseInput(dwFlags=flags)))


def click(button='left'):
    with _input_lock:
        try:
            set_mouse_button(True, button)
        finally:
            set_mouse_button(False, button)


def scroll(delta):
    send_input(Input(type=0, mi=MouseInput(mouseData=delta & 0xffffffff, dwFlags=0x800)))


def key(value):
    parts = str(value).upper().split('+')
    if not 1 <= len(parts) <= 3 or any(p not in KEYS for p in parts):
        raise ValueError('Tecla de Desktop não suportada.')
    if len(parts) > 1 and any(p not in ('CTRL', 'SHIFT', 'ALT', 'WIN') for p in parts[:-1]):
        raise ValueError('Atalho de Desktop inválido.')
    pressed = []
    with _input_lock:
        try:
            for part in parts:
                vk = KEYS[part]
                pressed.append(vk)
                send_input(Input(type=1, ki=KeyboardInput(wVk=vk)))
        finally:
            release_error = None
            for vk in reversed(pressed):
                try:
                    send_input(Input(type=1, ki=KeyboardInput(wVk=vk, dwFlags=2)))
                except OSError as exc:
                    release_error = exc
            if release_error:
                raise release_error


def text(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 2000 or '\x00' in value:
        raise ValueError('Digite de 1 a 2000 caracteres.')
    raw = value.encode('utf-16-le')
    with _input_lock:
        for offset in range(0, len(raw), 2):
            unit = int.from_bytes(raw[offset:offset + 2], 'little')
            try:
                send_input(Input(type=1, ki=KeyboardInput(wScan=unit, dwFlags=4)))
            finally:
                send_input(Input(type=1, ki=KeyboardInput(wScan=unit, dwFlags=6)))


def capture_jpeg(max_width=1280, quality=85):
    import mss
    if not hasattr(_local, 'screen'):
        _local.screen = mss.mss()
    width, height = dimensions()
    pixels = np.array(_local.screen.grab(dict(left=0, top=0, width=width, height=height)))
    p, _, _ = cursor()
    if 0 <= p.x < width and 0 <= p.y < height:
        points = np.array([(p.x, p.y), (p.x + 2, p.y + 21), (p.x + 8, p.y + 15),
                           (p.x + 19, p.y + 15)], dtype=np.int32)
        cv2.fillPoly(pixels, [points], (255, 255, 255, 255))
        cv2.polylines(pixels, [points], True, (0, 0, 0, 255), 1)
    if width > max_width:
        pixels = cv2.resize(pixels, (max_width, max(1, round(height * max_width / width))))
    return simplejpeg.encode_jpeg(pixels, quality=quality, colorspace='BGRA', colorsubsampling='420', fastdct=True)
