"""Adapta a ponte JSON original do HuntingAitan, com processos e perfis separados."""
import asyncio
import copy
import ctypes
import json
import os
import time
from collections import deque
from pathlib import Path

import win32_input as win

ROOT = Path(__file__).resolve().parent
SOURCE = Path(os.environ.get('HUNTING_AITAN_ROOT', str(Path(__file__).resolve().parents[1])))
UI = SOURCE / 'aika_hunt_app'
PYTHON = SOURCE / '.venv/Scripts/python.exe'
DATA = ROOT / 'hunt_data'


class HuntingManager:
    def __init__(self, personagens):
        self.personagens = personagens
        self.sessions = {}
        self.counter = 0
        self.lock = asyncio.Lock()

    def session(self, character):
        if character not in self.personagens:
            raise ValueError('Personagem inválido.')
        return self.sessions.setdefault(character, {'process': None, 'paused': False,
            'events': deque(maxlen=300), 'tasks': [], 'profile': None, 'stopping': False,
            'watcher': None, 'watcher_enabled': False})

    def event(self, character, data):
        self.counter += 1
        self.session(character)['events'].append({'sequence': self.counter, **data})

    def binding(self, character):
        hwnd = self.personagens[character]['hwnd']
        win.validate_window(hwnd)
        pid = ctypes.wintypes.DWORD()
        win.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            raise ValueError('Não foi possível identificar o processo do Aika.')
        return {'client_hwnd': hwnd, 'client_pid': pid.value}

    def environment(self, character):
        folder = DATA / character
        folder.mkdir(parents=True, exist_ok=True)
        binding = self.binding(character)
        return {**os.environ, 'PYTHONUTF8': '1', 'AIKA_DATA_DIR': str(folder),
                'AIKA_CLIENT_PID': str(binding['client_pid']), 'AIKA_CLIENT_HWND': str(binding['client_hwnd'])}

    async def spawn(self, character, *args):
        if not PYTHON.is_file() or not (SOURCE / 'hunt_bridge.py').is_file():
            raise ValueError('Motor HuntingAitan não encontrado. Confira HUNTING_AITAN_ROOT.')
        return await asyncio.create_subprocess_exec(str(PYTHON), str(SOURCE / 'hunt_bridge.py'), *args,
            cwd=str(SOURCE), env=self.environment(character), creationflags=0x08000000,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            limit=4 * 1024 * 1024)

    async def utility(self, character, mode, data=None):
        child = await self.spawn(character, mode)
        try:
            output, error = await asyncio.wait_for(child.communicate(json.dumps(data or {}).encode('utf-8')), 40)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            child.kill()
            await child.wait()
            raise RuntimeError('O HuntingAitan demorou a responder.')
        result = None
        for line in output.decode('utf-8', errors='replace').splitlines():
            try:
                item = json.loads(line)
                if 'ok' in item:
                    result = item
            except json.JSONDecodeError:
                continue
        if child.returncode or not result or not result.get('ok'):
            raise ValueError((result or {}).get('message') or error.decode('utf-8', errors='replace')[-1500:] or 'Falha na ponte HuntingAitan.')
        return result['data']

    async def load(self, character):
        file = DATA / character / 'profile.json'
        if file.is_file():
            profile = json.loads(file.read_text(encoding='utf-8'))
        else:
            profile = await self.utility(character, 'defaults')
            original = self.desktop_profile(character)
            if original is not None:
                profile = original
            profile['minimize_on_start'] = False
        profile.update(self.binding(character))
        return await self.utility(character, 'validate', profile)

    def desktop_profile(self, character):
        """O perfil nominal prevalece sobre a configuração genérica do aplicativo."""
        roaming = Path(os.environ.get('APPDATA', ''))
        name = self.personagens[character].get('nome', '')
        if name and Path(name).name == name:
            named = roaming / ('HuntingAitan-' + name) / 'profile.json'
            if named.is_file():
                # HWND/PID antigos serão atualizados somente após importar os dados.
                candidate = json.loads(named.read_text(encoding='utf-8-sig'))
                if not isinstance(candidate, dict):
                    raise ValueError('Perfil desktop do personagem inválido; arquivo preservado.')
                return candidate
        generic = roaming / 'aika-caca-automatica/profile.json'
        if generic.is_file():
            candidate = json.loads(generic.read_text(encoding='utf-8-sig'))
            if candidate.get('client_hwnd') == self.binding(character)['client_hwnd']:
                return candidate
        return None

    async def save(self, character, profile):
        if not isinstance(profile, dict):
            raise ValueError('Perfil inválido.')
        profile = {**copy.deepcopy(profile), **self.binding(character)}
        profile['minimize_on_start'] = False
        validated = await self.utility(character, 'validate', profile)
        folder = DATA / character
        folder.mkdir(parents=True, exist_ok=True)
        temp = folder / 'profile.tmp'
        temp.write_text(json.dumps(validated, ensure_ascii=False, indent=2), encoding='utf-8')
        temp.replace(folder / 'profile.json')
        return validated

    async def read_output(self, character, process, stderr=False):
        reader = process.stderr if stderr else process.stdout
        while line := await reader.readline():
            text = line.decode('utf-8', errors='replace').strip()
            if not text:
                continue
            try:
                event = json.loads(text) if not stderr else {'event': 'log', 'message': text}
            except json.JSONDecodeError:
                event = {'event': 'log', 'message': text}
            if event.get('event') == 'watcher':
                event['event'] = 'log'
            self.event(character, event)

    async def monitor(self, character, process):
        code = await process.wait()
        session = self.session(character)
        if session['process'] is process:
            session.update(process=None, paused=False, stopping=False)
            self.event(character, {'event': 'exit', 'code': code})
            if session['watcher_enabled']:
                await self.watcher(character, True)

    async def watcher(self, character, enabled):
        session = self.session(character)
        session['watcher_enabled'] = enabled
        child = session['watcher']
        if child and child.returncode is None and (not enabled or session['process']):
            child.stdin.write(b'{"command":"stop"}\n')
            await child.stdin.drain()
            try:
                await asyncio.wait_for(child.wait(), 4)
            except asyncio.TimeoutError:
                child.terminate()
                await child.wait()
            session['watcher'] = None
        if enabled and session['process'] is None and (session['watcher'] is None or session['watcher'].returncode is not None):
            child = await self.spawn(character, 'watch')
            session['watcher'] = child
            session['tasks'].extend([asyncio.create_task(self.read_output(character, child)),
                                     asyncio.create_task(self.read_output(character, child, True))])
        return enabled

    async def start(self, character, profile):
        async with self.lock:
            session = self.session(character)
            if session['process'] is not None:
                raise ValueError('A caça deste personagem já está aberta.')
            validated = await self.save(character, profile)
            for other in self.sessions.values():
                if other['process'] is not None:
                    if other['profile']['client_hwnd'] == validated['client_hwnd']:
                        raise ValueError('Este HWND já está em uso por outra sessão web.')
                    if not validated['background_keys'] or not other['profile']['background_keys']:
                        raise ValueError('Para caçar em vários clientes simultaneamente, ative o modo segundo plano em todos os perfis.')
            monitor_enabled = session['watcher_enabled']
            await self.watcher(character, False)
            process = await self.spawn(character, 'run', str(DATA / character / 'profile.json'))
            session.update(process=process, profile=validated, paused=False, stopping=False)
            session['watcher_enabled'] = monitor_enabled
            session['tasks'].extend([asyncio.create_task(self.read_output(character, process)),
                asyncio.create_task(self.read_output(character, process, True)),
                asyncio.create_task(self.monitor(character, process))])
            return True

    async def command(self, character, command):
        session = self.session(character)
        process = session['process']
        if process is None or process.returncode is not None:
            return False
        process.stdin.write((json.dumps({'command': command}) + '\n').encode())
        await process.stdin.drain()
        session['paused'] = command == 'pause' if command != 'stop' else session['paused']
        if command == 'stop':
            session['stopping'] = True
            session['tasks'].append(asyncio.create_task(self.stop_guard(character, process)))
        return True

    async def stop_guard(self, character, process):
        try:
            await asyncio.wait_for(asyncio.shield(process.wait()), 10)
        except asyncio.TimeoutError:
            if process.returncode is None:
                self.event(character, {'event': 'log', 'message': 'Motor não respondeu à parada em 10 segundos; encerrando somente esta sessão.'})
                process.terminate()
                await process.wait()

    async def rpc(self, character, method, value=None):
        session = self.session(character)
        if method == 'load':
            return await self.load(character)
        if method == 'save':
            return await self.save(character, value)
        if method == 'start':
            return await self.start(character, value)
        if method in ('stop', 'pause', 'resume'):
            return await self.command(character, method)
        if method == 'watcher':
            if not isinstance(value, bool):
                raise ValueError('Estado do monitor inválido.')
            return await self.watcher(character, value)
        if method in ('position', 'barra'):
            return await self.utility(character, method, await self.load(character))
        if method == 'clients':
            clients = await self.utility(character, 'clients')
            return [client for client in clients if client['hwnd'] == self.binding(character)['client_hwnd']]
        if method == 'native':
            folder = Path('C:/GoLevel/AikaOnline/UI')
            path = Path(str((value or {}).get('path', ''))).resolve()
            if not path.is_relative_to(folder.resolve()) or not path.name.upper().startswith('AHI') or path.suffix.lower() != '.bin':
                raise ValueError('Escolha um AHI*.bin da pasta C:/GoLevel/AikaOnline/UI.')
            current = (value or {}).get('profile')
            if not isinstance(current, dict):
                current = await self.load(character)
            current = await self.utility(character, 'validate', {**current, **self.binding(character)})
            return await self.utility(character, 'native', {'path': str(path), 'profile': current})
        if method == 'events':
            cursor = int(value or 0)
            return {'running': session['process'] is not None, 'paused': session['paused'],
                    'stopping': session['stopping'], 'watcher': session['watcher_enabled'], 'events': [e for e in session['events'] if e['sequence'] > cursor]}
        if method == 'info':
            return {'version': json.loads((SOURCE / 'package.json').read_text())['version'], 'packaged': False}
        raise ValueError('Operação HuntingAitan desconhecida.')

    async def close(self):
        for character in self.sessions:
            try:
                await self.watcher(character, False)
                await self.command(character, 'stop')
            except (BrokenPipeError, ConnectionResetError):
                pass
        for session in self.sessions.values():
            if session['process']:
                process = session['process']
                try:
                    await asyncio.wait_for(process.wait(), 10)
                except asyncio.TimeoutError:
                    process.terminate()
                    await process.wait()
