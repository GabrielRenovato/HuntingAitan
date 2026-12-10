"""Controle local de clientes Aika: python server.py."""
import asyncio
import base64
import json
import math
import socket
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse, HTMLResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
import win32_input as win
import window_capture
import hunting_integration
import desktop_control
import desktop_hunting
from window_registry import WindowRegistry

PERSONAGENS = {
    'erza': {'hwnd': 8586362, 'nome': 'ErzaSama'},
    'swethc': {'hwnd': 525714, 'nome': 'SweThc'},
    'terceira': {'hwnd': 20318418, 'nome': 'Domination'},
    'alfeim': {'hwnd': 0, 'nome': 'Alfeim'},
}
DIRECTIONS = {'n': (0, -1), 'ne': (1, -1), 'e': (1, 0),
              'se': (1, 1), 's': (0, 1), 'sw': (-1, 1),
              'w': (-1, 0), 'nw': (-1, -1), 'center': (0, 0)}
ROOT = Path(__file__).resolve().parent
hunting = hunting_integration.HuntingManager(PERSONAGENS)
windows = WindowRegistry(PERSONAGENS, ROOT / 'hunt_data/remote_windows.json')
capture_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='aika-capture')
video_tasks = {}


def capture_frame(target, width, quality):
    if target == 'desktop':
        return desktop_control.capture_jpeg(width, quality)
    return window_capture.capture_jpeg(target, width, quality)


async def refresh_windows_loop():
    while True:
        busy = {key for key, session in hunting.sessions.items() if session['process'] is not None}
        try:
            await asyncio.to_thread(windows.refresh, busy=busy)
        except (ValueError, OSError, RuntimeError) as exc:
            print('Atualização de janelas:', exc, flush=True)
        await asyncio.sleep(3)


def remote_mouse_button(target, pressed):
    if isinstance(target, tuple) and target[0] == 'hunt':
        if pressed:
            raise ValueError('Pressione o botão pelo painel Hunting validado.')
        desktop_control.set_mouse_button(False)
    elif target == 'desktop':
        desktop_control.set_mouse_button(pressed)
    else:
        win.set_mouse_button(target, pressed)


async def video_frame(hwnd, width, quality):
    loop = asyncio.get_running_loop()
    key = (hwnd, width, quality)
    entry = video_tasks.get(key)
    if entry is None or (entry['task'].done() and loop.time() - entry['finished'] >= 1 / 60):
        entry = {'finished': 0}
        entry['task'] = loop.run_in_executor(capture_executor, capture_frame, hwnd, width, quality)
        entry['task'].add_done_callback(lambda _, item=entry: item.update(finished=loop.time()))
        video_tasks[key] = entry
        for old_key, old in list(video_tasks.items()):
            if old_key != key and old['task'].done() and loop.time() - old['finished'] > 2:
                video_tasks.pop(old_key, None)
    # Celulares/abas simultâneos reutilizam o mesmo quadro em vez de duplicar a captura.
    return await asyncio.shield(entry['task'])


def local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1', 80))
            return sock.getsockname()[0]
    except OSError:
        return '127.0.0.1'


@asynccontextmanager
async def lifespan(app):
    print(f'\nAika Web Control: http://{local_ip()}:7890\nAbra no celular conectado à mesma rede.\n')
    window_task = asyncio.create_task(refresh_windows_loop())
    try:
        yield
    finally:
        window_task.cancel()
        await asyncio.gather(window_task, return_exceptions=True)
        await hunting.close()
        await asyncio.to_thread(window_capture.close_all)


app = FastAPI(lifespan=lifespan)
app.mount('/control-assets', StaticFiles(directory=ROOT / 'static'), name='control-assets')


@app.get('/hunt/{character}', response_class=HTMLResponse)
async def hunting_page(character: str):
    hunting.session(character)
    html = (ROOT / 'static/hunt-desktop.html').read_text(encoding='utf-8')
    return HTMLResponse(html, headers={'Cache-Control': 'no-store'})


@app.get('/api/hunt/{character}/desktop')
async def desktop_hunting_status(character: str):
    if character not in PERSONAGENS:
        raise HTTPException(404)
    try:
        panel = await asyncio.to_thread(desktop_hunting.resolve, character)
        if win.user32.IsIconic(panel['hwnd']):
            await asyncio.to_thread(win.user32.ShowWindow, panel['hwnd'], 4)
        return {'ok': True, 'panel': panel, 'mode': 'desktop_panel'}
    except (ValueError, OSError, RuntimeError) as exc:
        return JSONResponse({'ok': False, 'error': str(exc)}, status_code=409)


@app.get('/hunt-stream/{character}')
async def desktop_hunting_stream(character: str, request: Request):
    if character not in PERSONAGENS:
        raise HTTPException(404)
    try:
        panel = await asyncio.to_thread(desktop_hunting.resolve, character)
    except (ValueError, OSError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    async def current_panel():
        return await asyncio.to_thread(desktop_hunting.valid, panel, character)
    return await stream_response(panel['hwnd'], request, 1280, 88, current_panel)


@app.get('/hunt-assets/{asset:path}')
async def hunting_asset(asset: str):
    allowed = {'renderer.js', 'style.css', 'reacoes.js', 'reacoes.css', 'fluxo.js', 'fluxo.css', 'fluxo-modelo.js', 'validacao.js'}
    path = (hunting_integration.UI / asset).resolve()
    if not path.is_relative_to(hunting_integration.UI.resolve()) or (asset not in allowed and not asset.startswith('assets/')) or not path.is_file():
        raise HTTPException(404)
    if asset == 'renderer.js':
        code = path.read_text(encoding='utf-8')
        code = code.replace('window.hunt.onEvent(e=>{', "window.hunt.onEvent(e=>{if(e.event==='web_state'){if(!profile)return;running=e.running;paused=e.paused;renderClients();$('start').disabled=running;$('running-tools').classList.toggle('hidden',!running);$('pause').textContent=paused?'Retomar':'Pausar';return;}")
        return Response(code, media_type='application/javascript', headers={'Cache-Control': 'no-store'})
    return FileResponse(path)


@app.post('/api/hunt/{character}/{method}')
async def hunting_rpc(character: str, method: str, request: Request):
    origin = request.headers.get('origin')
    if origin and origin not in (f'http://{request.headers.get("host")}', f'https://{request.headers.get("host")}'):
        raise HTTPException(403)
    if character not in PERSONAGENS:
        raise HTTPException(404)
    return JSONResponse({'ok': False, 'error': 'O Bot agora controla o Hunting real do PC. Recarregue a página e abra Bot novamente; sessões web separadas foram desativadas.'}, status_code=409)


@app.get('/')
async def index():
    return FileResponse(ROOT / 'static' / 'index.html', headers={'Cache-Control': 'no-store'})


def number(data, field, default=None, minimum=0, maximum=1):
    value = data.get(field, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f'{field} deve estar entre {minimum} e {maximum}.')
    return value


def dispatch(data):
    action = data.get('action')
    if action in ('hunt_key', 'hunt_text', 'hunt_scroll', 'hunt_right_click'):
        target = desktop_hunting.checked(data)
        if action == 'hunt_key':
            desktop_hunting.key(target, data.get('key'))
        elif action == 'hunt_text':
            desktop_hunting.text(target, data.get('text'))
        else:
            desktop_hunting.position(target, number(data, 'x'), number(data, 'y'))
            if action == 'hunt_right_click':
                desktop_control.click('right')
            else:
                desktop_control.scroll(int(number(data, 'delta', 0, -1200, 1200)))
        return {}
    if action == 'set_auto_windows':
        windows.configure(data.get('enabled'))
        return {'window_sync': windows.status()}
    if action == 'refresh_windows':
        busy = {key for key, session in hunting.sessions.items() if session['process'] is not None}
        windows.refresh(force=True, busy=busy)
        return dispatch({'action': 'get_status'})
    if action == 'get_status':
        sync = windows.status()
        return {'personagens': {key: {**value, 'valid': bool(win.user32.IsWindow(value['hwnd']))}
                                for key, value in PERSONAGENS.items()}, 'window_sync': sync}
    if action == 'detect_windows':
        return {'windows': win.find_aika_windows()}
    personagem = data.get('personagem')
    if personagem == 'desktop':
        if action == 'mouse_move':
            return desktop_control.move_cursor(number(data, 'dx', 0, -1, 1), number(data, 'dy', 0, -1, 1))
        if action == 'click_cursor':
            desktop_control.click(data.get('button', 'left'))
        elif action == 'key':
            desktop_control.key(data.get('key', ''))
        elif action == 'desktop_text':
            desktop_control.text(data.get('text'))
        elif action == 'desktop_scroll':
            desktop_control.scroll(int(number(data, 'delta', 0, -1200, 1200)))
        elif action == 'screenshot':
            return {'image': base64.b64encode(desktop_control.capture_jpeg(1280, 85)).decode('ascii')}
        else:
            raise ValueError('Ação indisponível no modo Desktop.')
        return {}
    if personagem not in PERSONAGENS:
        raise ValueError('Personagem inválido.')
    if action == 'assign_window':
        if hunting.session(personagem)['process'] is not None:
            raise ValueError('Pare o HuntingAitan deste personagem antes de trocar o HWND.')
        hwnd = data.get('hwnd')
        windows.assign(personagem, hwnd)
        return {'hwnd': hwnd}
    hwnd = PERSONAGENS[personagem]['hwnd']
    if action == 'key':
        win.send_key(hwnd, data.get('key', ''))
    elif action == 'click_rel':
        width, height = win.get_client_size(hwnd)
        x, y = number(data, 'x'), number(data, 'y')
        win.send_click(hwnd, min(width - 1, int(x * width)), min(height - 1, int(y * height)), data.get('button', 'left'))
    elif action == 'click_cursor':
        win.click_at_cursor(hwnd, data.get('button', 'left'))
    elif action == 'mouse_move':
        return win.move_cursor(hwnd, number(data, 'dx', 0, -1, 1), number(data, 'dy', 0, -1, 1))
    elif action == 'move_dir':
        direction = data.get('direction')
        if direction not in DIRECTIONS:
            raise ValueError('Direção inválida.')
        offset = number(data, 'offset', 0.25, 0.05, 0.45)
        width, height = win.get_client_size(hwnd)
        dx, dy = DIRECTIONS[direction]
        win.send_click(hwnd, int(width * (0.5 + dx * offset)), int(height * (0.5 + dy * offset)), 'right')
    elif action == 'front':
        win.bring_to_front(hwnd)
    elif action == 'screenshot':
        return {'image': base64.b64encode(window_capture.capture_jpeg(hwnd, 480, 85)).decode('ascii')}
    else:
        raise ValueError('Ação desconhecida.')
    return {}


@app.get('/stream/{personagem}')
async def stream(personagem: str, request: Request, width: int = Query(1280, ge=640, le=1920), quality: int = Query(85, ge=65, le=95)):
    """Fluxo MJPEG contínuo, independente da fila de comandos."""
    if personagem not in PERSONAGENS and personagem != 'desktop':
        raise HTTPException(404, 'Personagem inválido.')
    windows.status()
    hwnd = 'desktop' if personagem == 'desktop' else PERSONAGENS[personagem]['hwnd']
    async def current_character():
        return personagem == 'desktop' or PERSONAGENS[personagem]['hwnd'] == hwnd
    return await stream_response(hwnd, request, width, quality, current_character)


async def stream_response(hwnd, request, width, quality, is_current):
    try:
        if not await is_current():
            raise ValueError('A janela selecionada mudou.')
        first = await video_frame(hwnd, width, quality)
    except (ValueError, OSError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc

    async def frames():
        current = first
        while not await request.is_disconnected():
            if not await is_current():
                break
            started = asyncio.get_running_loop().time()
            jpeg = current
            yield (b'--aika\r\nContent-Type: image/jpeg\r\nContent-Length: '
                   + str(len(jpeg)).encode() + b'\r\n\r\n' + jpeg + b'\r\n')
            try:
                current = await video_frame(hwnd, width, quality)
            except (ValueError, OSError, RuntimeError):
                break
            await asyncio.sleep(max(0, 1 / 60 - (asyncio.get_running_loop().time() - started)))

    return StreamingResponse(frames(), media_type='multipart/x-mixed-replace; boundary=aika',
                             headers={'Cache-Control': 'no-store, no-cache', 'X-Accel-Buffering': 'no'})


action_locks = {}


class MovementSession:
    """Teclas com prazo curto: uma conexão perdida não deixa WASD pressionado."""

    def __init__(self):
        self.held = {}
        self.updated = 0
        self.mouse_hwnd = None
        self.mouse_updated = 0
        self.lock = asyncio.Lock()

    async def update_hunt_pointer(self, data):
        phase = data.get('phase')
        if phase not in ('down', 'move', 'up', 'keep'):
            raise ValueError('Gesto do painel inválido.')
        async with self.lock:
            # Soltar não depende de a janela antiga continuar aberta.
            if phase == 'up':
                if isinstance(self.mouse_hwnd, tuple) and self.mouse_hwnd[0] == 'hunt':
                    await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                    self.mouse_hwnd = None
                return {}
            target = await asyncio.to_thread(desktop_hunting.checked, data)
            identity = ('hunt', target['hwnd'], target['pid'], data['personagem'])
            if phase == 'down':
                if self.mouse_hwnd is not None:
                    await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                    self.mouse_hwnd = None
                await asyncio.to_thread(desktop_hunting.position, target, number(data, 'x'), number(data, 'y'))
                try:
                    await asyncio.to_thread(desktop_control.set_mouse_button, True)
                except OSError:
                    await asyncio.to_thread(desktop_control.set_mouse_button, False)
                    raise
                self.mouse_hwnd = identity
            elif self.mouse_hwnd != identity:
                raise ValueError('Arrastar não foi iniciado neste painel.')
            elif phase == 'move':
                try:
                    await asyncio.to_thread(desktop_hunting.position, target, number(data, 'x'), number(data, 'y'), False)
                except (ValueError, OSError):
                    await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                    self.mouse_hwnd = None
                    raise
            elif win.user32.GetForegroundWindow() != target['hwnd']:
                await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                self.mouse_hwnd = None
                raise ValueError('O painel perdeu o foco; arrastar interrompido.')
            self.mouse_updated = asyncio.get_running_loop().time()
        return {}

    async def update_mouse(self, data):
        character = data.get('personagem')
        pressed = data.get('pressed')
        if (character not in PERSONAGENS and character != 'desktop') or not isinstance(pressed, bool):
            raise ValueError('Estado do botão inválido.')
        hwnd = 'desktop' if character == 'desktop' else PERSONAGENS[character]['hwnd']
        async with self.lock:
            if self.mouse_hwnd is not None and (not pressed or self.mouse_hwnd != hwnd):
                await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                self.mouse_hwnd = None
            if pressed and self.mouse_hwnd is None:
                await asyncio.to_thread(remote_mouse_button, hwnd, True)
                self.mouse_hwnd = hwnd
            self.mouse_updated = asyncio.get_running_loop().time()
        return {}

    def apply(self, hwnd, desired):
        for old_hwnd, keys in list(self.held.items()):
            target = desired if old_hwnd == hwnd else set()
            for key in list(keys - target):
                try:
                    win.set_key_state(old_hwnd, key, False)
                except (ValueError, OSError):
                    if win.user32.IsWindow(old_hwnd):
                        raise
                keys.discard(key)
            if not keys:
                self.held.pop(old_hwnd, None)
        if hwnd is not None:
            keys = self.held.setdefault(hwnd, set())
            for key in sorted(desired - keys):
                win.set_key_state(hwnd, key, True)
                keys.add(key)

    async def update(self, data):
        personagem = data.get('personagem')
        keys = data.get('keys')
        if personagem not in PERSONAGENS or not isinstance(keys, list) or len(keys) > 2 or any(not isinstance(key, str) or key not in ('W', 'A', 'S', 'D') for key in keys):
            raise ValueError('Movimento exige personagem válido e até duas teclas WASD.')
        desired = set(keys)
        if {'W', 'S'} <= desired or {'A', 'D'} <= desired:
            raise ValueError('Direções opostas não podem ser pressionadas juntas.')
        async with self.lock:
            await asyncio.to_thread(self.apply, PERSONAGENS[personagem]['hwnd'], desired)
            self.updated = asyncio.get_running_loop().time()
        return {}

    async def release(self):
        async with self.lock:
            try:
                await asyncio.to_thread(self.apply, None, set())
            finally:
                if self.mouse_hwnd is not None:
                    await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                    self.mouse_hwnd = None

    async def watchdog(self):
        while True:
            await asyncio.sleep(0.2)
            async with self.lock:
                if self.mouse_hwnd is not None and asyncio.get_running_loop().time() - self.mouse_updated > 0.8:
                    try:
                        await asyncio.to_thread(remote_mouse_button, self.mouse_hwnd, False)
                        self.mouse_hwnd = None
                    except (ValueError, OSError):
                        pass
                if self.held and asyncio.get_running_loop().time() - self.updated > 0.8:
                    try:
                        await asyncio.to_thread(self.apply, None, set())
                    except (ValueError, OSError):
                        pass


@app.websocket('/ws')
async def websocket(ws: WebSocket):
    # Evita comandos originados por páginas de outros sites.
    origin = ws.headers.get('origin')
    if origin and origin not in (f'http://{ws.headers.get("host")}', f'https://{ws.headers.get("host")}'):
        await ws.close(code=1008)
        return
    await ws.accept()
    movement = MovementSession()
    watchdog = asyncio.create_task(movement.watchdog())
    try:
        while True:
            data = {}
            try:
                raw = await ws.receive_text()
                if len(raw) > 8192:
                    raise ValueError('Mensagem muito grande.')
                data = json.loads(raw)
                if not isinstance(data, dict):
                    data = {}
                    raise ValueError('Envie um objeto JSON.')
                # A captura tem sua própria fila; não bloqueia os comandos do HUD.
                lock_key = ('capture' if data.get('action') == 'screenshot' else 'input', str(data.get('personagem', 'global')))
                lock = action_locks.setdefault(lock_key, asyncio.Lock())
                async with lock:
                    if data.get('action') == 'hunt_pointer':
                        result = await movement.update_hunt_pointer(data)
                    elif data.get('action') == 'release_inputs':
                        await movement.release()
                        result = {}
                    elif data.get('action') == 'move_keys':
                        result = await movement.update(data)
                    elif data.get('action') == 'mouse_hold':
                        result = await movement.update_mouse(data)
                    else:
                        result = await asyncio.to_thread(dispatch, data)
                response = {'ok': True, 'action': data.get('action'), 'personagem': data.get('personagem'), 'id': data.get('id'), **result}
            except (ValueError, TypeError, OSError, RuntimeError) as exc:
                response = {'ok': False, 'id': data.get('id'), 'action': data.get('action'), 'error': str(exc)}
            await ws.send_json(response)
    except WebSocketDisconnect:
        pass
    finally:
        watchdog.cancel()
        # Solta antes de qualquer await: o ASGI pode cancelar a tarefa ao desconectar.
        if movement.mouse_hwnd is not None:
            try:
                remote_mouse_button(movement.mouse_hwnd, False)
                movement.mouse_hwnd = None
            except (ValueError, OSError):
                pass
        await asyncio.gather(watchdog, return_exceptions=True)
        try:
            await movement.release()
        except (ValueError, OSError):
            pass


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=7890)
