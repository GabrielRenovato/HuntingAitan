"""Controla o painel real do PC; não inicia motores nem copia perfis."""
import ctypes
import os
from pathlib import Path
from ctypes import wintypes as w

import win32_input as win
import desktop_control as desktop

NAMES = {'erza': 'ErzaSama', 'swethc': 'SweThc', 'terceira': 'Domination', 'alfeim': 'alfeim'}
SOURCE = Path(os.environ.get('HUNTING_AITAN_ROOT', str(Path(__file__).resolve().parents[1])))
EXECUTABLES = {str(SOURCE / 'node_modules/electron/dist/electron.exe').casefold(),
               str(SOURCE / 'dist/win-unpacked/HuntingAitan.exe').casefold()}
kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel.OpenProcess.restype = w.HANDLE
kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
kernel.QueryFullProcessImageNameW.restype = w.BOOL
kernel.CloseHandle.argtypes = [w.HANDLE]


def identity(hwnd):
    if not win.user32.IsWindow(hwnd):
        return None
    title = ctypes.create_unicode_buffer(256)
    win.user32.GetWindowTextW(hwnd, title, len(title))
    pid = w.DWORD()
    win.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return None
    try:
        path = ctypes.create_unicode_buffer(32768)
        size = w.DWORD(len(path))
        if not kernel.QueryFullProcessImageNameW(handle, 0, path, ctypes.byref(size)):
            return None
        if str(Path(path.value)).casefold() not in EXECUTABLES:
            return None
        return dict(hwnd=int(hwnd), pid=pid.value, title=title.value)
    finally:
        kernel.CloseHandle(handle)


def resolve(character):
    if character not in NAMES:
        raise ValueError('Personagem inválido.')
    matches = []

    @win.ENUMPROC
    def collect(hwnd, _):
        title = ctypes.create_unicode_buffer(256)
        win.user32.GetWindowTextW(hwnd, title, len(title))
        if title.value.casefold() == NAMES[character].casefold():
            found = identity(hwnd)
            if found:
                matches.append(found)
        return True

    if not win.user32.EnumWindows(collect, 0):
        raise OSError('Não foi possível procurar o painel Hunting do PC.')
    if len(matches) != 1:
        if matches:
            raise RuntimeError('Há mais de um Hunting deste personagem aberto no PC. Mantenha apenas o painel desejado.')
        raise RuntimeError('Abra o Hunting de ' + NAMES[character] + ' no PC para controlar a mesma sessão pelo celular.')
    return matches[0]


def valid(target, character):
    actual = identity(target['hwnd'])
    return bool(actual and actual['pid'] == target['pid'] and actual['title'].casefold() == NAMES[character].casefold())


def checked(data):
    character = data.get('personagem')
    if character not in NAMES:
        raise ValueError('Personagem inválido.')
    target = dict(hwnd=data.get('panel_hwnd'), pid=data.get('panel_pid'))
    if type(target['hwnd']) is not int or type(target['pid']) is not int or not valid(target, character):
        raise ValueError('O painel do PC mudou. Aguarde a reconexão antes de tocar novamente.')
    return target


def activate(target):
    if win.user32.GetForegroundWindow() != target['hwnd']:
        win.bring_to_front(target['hwnd'])


def position(target, x, y, focus=True):
    if focus:
        activate(target)
    elif win.user32.GetForegroundWindow() != target['hwnd']:
        raise ValueError('O painel perdeu o foco; arrastar interrompido.')
    width, height = win.get_client_size(target['hwnd'])
    point = w.POINT(min(width - 1, int(x * width)), min(height - 1, int(y * height)))
    if not win.user32.ClientToScreen(target['hwnd'], ctypes.byref(point)):
        raise OSError('Não foi possível localizar o painel do PC.')
    if not win.user32.SetCursorPos(point.x, point.y):
        raise OSError('Não foi possível posicionar o cursor no painel.')
    if win.user32.GetForegroundWindow() != target['hwnd']:
        raise ValueError('O painel perdeu o foco; comando cancelado.')


def key(target, value):
    if value not in ('ENTER', 'TAB', 'ESC', 'BACKSPACE', 'DELETE', 'CTRL+A', 'LEFT', 'RIGHT', 'UP', 'DOWN'):
        raise ValueError('Tecla indisponível no painel Hunting.')
    activate(target)
    desktop.key(value)


def text(target, value):
    activate(target)
    desktop.text(value)
