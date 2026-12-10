"""Vínculos por personagem, atualizados sem foco ou captura de tela."""
import ctypes
import json
import os
import subprocess
import threading
import time
from pathlib import Path
from ctypes import wintypes as w

import win32_input as win

PROFILE_NAMES = {'erza': 'ErzaSama', 'swethc': 'SweThc',
                 'terceira': 'Domination', 'alfeim': 'alfeim'}


def identify_clients():
    source = Path(os.environ.get('HUNTING_AITAN_ROOT', str(Path(__file__).resolve().parents[1])))
    result = subprocess.run([str(source / '.venv/Scripts/python.exe'), str(source / 'hunt_bridge.py'), 'clients'],
                            input='{}', capture_output=True, text=True, encoding='utf-8',
                            cwd=source, timeout=12, creationflags=0x08000000)
    for line in reversed(result.stdout.splitlines()):
        try:
            data = json.loads(line)
            if data.get('ok') and isinstance(data.get('data'), list):
                if data['data'] and all(c.get('error') for c in data['data']):
                    raise RuntimeError('Leitura dos personagens indisponível; usando os perfis válidos.')
                return data['data']
        except (ValueError, AttributeError):
            continue
    raise RuntimeError('Não foi possível identificar os personagens nas janelas.')


def window_pid(hwnd):
    if type(hwnd) is not int or hwnd <= 0 or not win.user32.IsWindow(hwnd):
        return 0
    title = ctypes.create_unicode_buffer(256)
    win.user32.GetWindowTextW(hwnd, title, len(title))
    if 'aikaclient' not in title.value.casefold():
        return 0
    pid = w.DWORD()
    win.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


class WindowRegistry:
    def __init__(self, characters, path, identify=identify_clients, pid_for=window_pid, profile_root=None):
        self.characters = characters
        self.path = Path(path)
        self.identify = identify
        self.pid_for = pid_for
        self.profile_root = Path(profile_root or os.environ.get('APPDATA', str(Path.home())))
        self.lock = threading.RLock()
        self.auto = True
        self.bindings = {}
        self.scan_at = -100.
        self.window_set = None
        self.message = 'Identificando personagens…'
        try:
            saved = json.loads(self.path.read_text(encoding='utf-8'))
            self.auto = saved.get('auto', True) is not False
            for key, value in saved.get('bindings', {}).items():
                if key in characters and isinstance(value, dict) and self.valid(value):
                    self.bindings[key] = value
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.apply()

    def valid(self, value):
        return type(value.get('pid')) is int and value['pid'] > 0 and self.pid_for(value.get('hwnd')) == value['pid']

    def apply(self):
        for key, char in self.characters.items():
            binding = self.bindings.get(key, {})
            char['hwnd'] = binding.get('hwnd', 0) if self.valid(binding) else 0

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(dict(auto=self.auto, bindings=self.bindings), ensure_ascii=False), encoding='utf-8')
        temp.replace(self.path)

    def configure(self, enabled):
        if not isinstance(enabled, bool):
            raise ValueError('Atualização automática exige verdadeiro ou falso.')
        with self.lock:
            self.auto = enabled
            self.scan_at = -100.
            self.save()

    def assign(self, key, hwnd):
        pid = self.pid_for(hwnd)
        if not pid:
            raise ValueError('Selecione uma janela AikaClient válida.')
        with self.lock:
            if any(k != key and b.get('hwnd') == hwnd and self.valid(b) for k, b in self.bindings.items()):
                raise ValueError('Essa janela já está vinculada a outro personagem.')
            self.bindings[key] = dict(hwnd=hwnd, pid=pid)
            self.apply()
            self.save()

    def refresh(self, force=False, busy=()):
        if not self.auto and not force:
            return
        now = time.monotonic()
        windows = tuple(sorted((j['hwnd'], self.pid_for(j['hwnd'])) for j in win.find_aika_windows()))
        if not force and windows == self.window_set and now - self.scan_at < 15:
            return
        self.window_set = windows
        self.scan_at = now
        try:
            clients = self.identify()
            candidates = {}
            for key, name in PROFILE_NAMES.items():
                matches = {(c.get('hwnd'), c.get('pid')) for c in clients
                           if c.get('ready') and str(c.get('name', '')).casefold() == name.casefold()
                           and self.valid(c)}
                if len(matches) == 1:
                    hwnd, pid = matches.pop()
                    candidates[key] = dict(hwnd=hwnd, pid=pid)
            message = 'Janelas identificadas pelo nome do personagem.'
        except (OSError, RuntimeError, subprocess.SubprocessError):
            candidates = {}
            for key, name in PROFILE_NAMES.items():
                try:
                    p = json.loads((self.profile_root / ('HuntingAitan-' + name) / 'profile.json').read_text(encoding='utf-8-sig'))
                    candidate = dict(hwnd=p.get('client_hwnd'), pid=p.get('client_pid'))
                    if self.valid(candidate):
                        candidates[key] = candidate
                except (OSError, ValueError, TypeError, AttributeError):
                    continue
            message = 'Usando vínculos válidos dos perfis do Hunting; identificação automática aguarda acesso ao cliente.'
        with self.lock:
            for key in self.characters:
                if key not in busy:
                    self.bindings[key] = candidates.get(key, {})
            self.message = message
            self.apply()
            if force:
                self.save()

    def status(self):
        with self.lock:
            self.apply()
            return dict(auto=self.auto, message=self.message)
