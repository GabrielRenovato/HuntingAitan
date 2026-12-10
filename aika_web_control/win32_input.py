"""Entrada Win32 por mensagens; não move o cursor nem exige foco."""
import base64
import ctypes
import time
import threading
from ctypes import wintypes as w
from io import BytesIO

user32 = ctypes.windll.user32
ENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
for name, args, result in [
    ('IsWindow', [w.HWND], w.BOOL),
    ('IsIconic', [w.HWND], w.BOOL),
    ('IsWindowVisible', [w.HWND], w.BOOL),
    ('PostMessageW', [w.HWND, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
    ('MapVirtualKeyW', [w.UINT, w.UINT], w.UINT),
    ('GetClientRect', [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL),
    ('ClientToScreen', [w.HWND, ctypes.POINTER(w.POINT)], w.BOOL),
    ('ScreenToClient', [w.HWND, ctypes.POINTER(w.POINT)], w.BOOL),
    ('GetCursorPos', [ctypes.POINTER(w.POINT)], w.BOOL),
    ('SetCursorPos', [ctypes.c_int, ctypes.c_int], w.BOOL),
    ('ShowWindow', [w.HWND, ctypes.c_int], w.BOOL),
    ('SetForegroundWindow', [w.HWND], w.BOOL),
    ('GetForegroundWindow', [], w.HWND),
    ('GetWindowThreadProcessId', [w.HWND, ctypes.POINTER(w.DWORD)], w.DWORD),
    ('AttachThreadInput', [w.DWORD, w.DWORD, w.BOOL], w.BOOL),
    ('BringWindowToTop', [w.HWND], w.BOOL),
    ('GetDC', [w.HWND], w.HDC),
    ('ReleaseDC', [w.HWND, w.HDC], ctypes.c_int),
    ('PrintWindow', [w.HWND, w.HDC, w.UINT], w.BOOL),
    ('GetWindowTextLengthW', [w.HWND], ctypes.c_int),
    ('GetWindowTextW', [w.HWND, w.LPWSTR, ctypes.c_int], ctypes.c_int),
    ('EnumWindows', [ENUMPROC, w.LPARAM], w.BOOL),
]:
    fn = getattr(user32, name)
    fn.argtypes, fn.restype = args, result

# Mantém dimensões e coordenadas em pixels físicos em monitores com escala.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except (AttributeError, OSError):
    user32.SetProcessDPIAware()

KEYS = {'ESC': 0x1B, 'ESCAPE': 0x1B, 'ENTER': 0x0D,
        'SPACE': 0x20, 'ESPAÇO': 0x20}
KEYS.update({f'F{i}': 0x6F + i for i in range(1, 13)})
KEYS.update({chr(i): i for i in range(65, 91)})
KEYS.update({str(i): 0x30 + i for i in range(10)})


def validate_window(hwnd):
    if not isinstance(hwnd, int) or isinstance(hwnd, bool) or hwnd <= 0 or not user32.IsWindow(hwnd):
        raise ValueError('HWND inválido ou janela fechada. Detecte e atribua novamente.')


def _post(hwnd, message, wp, lp):
    if not user32.PostMessageW(hwnd, message, wp, lp):
        raise OSError('PostMessage falhou. Confira as permissões dos dois aplicativos.')


def send_key(hwnd, key):
    set_key_state(hwnd, key, True)
    set_key_state(hwnd, key, False)


def set_key_state(hwnd, key, down):
    """Pressiona ou solta uma tecla; o analógico mantém o estado entre mensagens."""
    validate_window(hwnd)
    vk = KEYS.get(str(key).upper())
    if vk is None:
        raise ValueError('Tecla não suportada.')
    scan = user32.MapVirtualKeyW(vk, 0)
    lp = 1 | (scan << 16)
    if down:
        _post(hwnd, 0x0100, vk, lp)
    else:
        _post(hwnd, 0x0101, vk, lp | (1 << 30) | (1 << 31))


def get_client_size(hwnd):
    validate_window(hwnd)
    rect = w.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise OSError('Não foi possível obter a área cliente.')
    width, height = rect.right - rect.left, rect.bottom - rect.top
    if width <= 0 or height <= 0:
        raise ValueError('Janela sem área cliente disponível.')
    return width, height


def send_click(hwnd, x, y, button='left'):
    width, height = get_client_size(hwnd)
    if button not in ('left', 'right'):
        raise ValueError('Botão inválido.')
    x, y = int(x), int(y)
    if not (0 <= x < width and 0 <= y < height):
        raise ValueError('Cursor fora da área cliente.')
    lp = (y << 16) | (x & 0xFFFF)
    down, up, flag = (0x0201, 0x0202, 1) if button == 'left' else (0x0204, 0x0205, 2)
    _post(hwnd, 0x0200, 0, lp)
    _post(hwnd, down, flag, lp)
    _post(hwnd, up, 0, lp)


def click_at_cursor(hwnd, button='left'):
    validate_window(hwnd)
    if user32.GetForegroundWindow() != hwnd:
        bring_to_front(hwnd)
    point = w.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)) or not user32.ScreenToClient(hwnd, ctypes.byref(point)):
        raise OSError('Não foi possível consultar o cursor.')
    send_click(hwnd, point.x, point.y, button)


_mouse_held = set()


def set_mouse_button(hwnd, pressed):
    """Mantém o botão esquerdo para arrastar, com soltura explícita."""
    width, height = get_client_size(hwnd)
    if pressed and user32.GetForegroundWindow() != hwnd:
        bring_to_front(hwnd)
    point = w.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)) or not user32.ScreenToClient(hwnd, ctypes.byref(point)):
        raise OSError('Não foi possível consultar o cursor.')
    x, y = max(0, min(width - 1, point.x)), max(0, min(height - 1, point.y))
    _post(hwnd, 0x0201 if pressed else 0x0202, 1 if pressed else 0, (y << 16) | (x & 0xFFFF))
    if pressed:
        _mouse_held.add(hwnd)
    else:
        _mouse_held.discard(hwnd)


def move_cursor(hwnd, dx, dy):
    width, height = get_client_size(hwnd)
    if user32.GetForegroundWindow() != hwnd:
        # Só o gesto de mouse solicita foco; visualizar o vídeo não altera janelas.
        bring_to_front(hwnd)
    point = w.POINT()
    if not user32.GetCursorPos(ctypes.byref(point)) or not user32.ScreenToClient(hwnd, ctypes.byref(point)):
        raise OSError('Não foi possível consultar o cursor.')
    x = max(0, min(width - 1, round(point.x + dx * width)))
    y = max(0, min(height - 1, round(point.y + dy * height)))
    point = w.POINT(x, y)
    if not user32.ClientToScreen(hwnd, ctypes.byref(point)) or not user32.SetCursorPos(point.x, point.y):
        raise OSError('O Windows recusou mover o cursor.')
    _post(hwnd, 0x0200, 1 if hwnd in _mouse_held else 0, (y << 16) | (x & 0xFFFF))
    # O jogo pode confinar/recentralizar o cursor; confirma a posição efetiva.
    if user32.GetCursorPos(ctypes.byref(point)) and user32.ScreenToClient(hwnd, ctypes.byref(point)):
        x, y = point.x, point.y
    return {'cursor': {'x': x / width, 'y': y / height}}


def bring_to_front(hwnd):
    validate_window(hwnd)
    foreground = user32.GetForegroundWindow()
    current_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    foreground_thread = user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    attached = False
    try:
        if foreground_thread and foreground_thread != current_thread:
            attached = bool(user32.AttachThreadInput(current_thread, foreground_thread, True))
        user32.ShowWindow(hwnd, 9)
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            user32.AttachThreadInput(current_thread, foreground_thread, False)
    if user32.GetForegroundWindow() != hwnd:
        raise OSError('O Windows não ativou o Aika selecionado. Abra essa janela no PC e tente novamente.')


def find_aika_windows():
    windows = []

    @ENUMPROC
    def callback(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, len(title))
        if 'aikaclient' in title.value.lower():
            windows.append({'hwnd': int(hwnd), 'title': title.value})
        return True

    if not user32.EnumWindows(callback, 0):
        raise OSError('Falha ao enumerar janelas.')
    return windows


def _capture_client(hwnd, width, height):
    """Captura o HWND, sem incluir janelas sobrepostas na região do monitor."""
    from PIL import Image
    gdi = ctypes.windll.gdi32
    signatures = [
        ('CreateCompatibleDC', [w.HDC], w.HDC),
        ('CreateCompatibleBitmap', [w.HDC, ctypes.c_int, ctypes.c_int], w.HBITMAP),
        ('SelectObject', [w.HDC, w.HANDLE], w.HANDLE),
        ('DeleteObject', [w.HANDLE], w.BOOL),
        ('DeleteDC', [w.HDC], w.BOOL),
        ('GetDIBits', [w.HDC, w.HBITMAP, w.UINT, w.UINT, w.LPVOID, w.LPVOID, w.UINT], ctypes.c_int),
    ]
    for name, args, result in signatures:
        fn = getattr(gdi, name)
        fn.argtypes, fn.restype = args, result

    class BitmapHeader(ctypes.Structure):
        _fields_ = [('size', w.DWORD), ('width', w.LONG), ('height', w.LONG),
                    ('planes', w.WORD), ('bits', w.WORD), ('compression', w.DWORD),
                    ('image_size', w.DWORD), ('xppm', w.LONG), ('yppm', w.LONG),
                    ('colors', w.DWORD), ('important', w.DWORD)]

    source = user32.GetDC(hwnd)
    dc = bitmap = previous = None
    try:
        if not source:
            raise OSError('Não foi possível acessar a superfície da janela.')
        dc = gdi.CreateCompatibleDC(source)
        bitmap = gdi.CreateCompatibleBitmap(source, width, height)
        if not dc or not bitmap:
            raise OSError('Não foi possível preparar a captura da janela.')
        previous = gdi.SelectObject(dc, bitmap)
        if not user32.PrintWindow(hwnd, dc, 3):
            raise OSError('O jogo não disponibilizou sua superfície para captura.')
        gdi.SelectObject(dc, previous)
        previous = None
        header = BitmapHeader(ctypes.sizeof(BitmapHeader), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
        pixels = ctypes.create_string_buffer(width * height * 4)
        if gdi.GetDIBits(dc, bitmap, 0, height, pixels, ctypes.byref(header), 0) != height:
            raise OSError('Não foi possível ler os pixels da janela.')
        img = Image.frombytes('RGB', (width, height), pixels.raw, 'raw', 'BGRX')
        if max(channel[1] for channel in img.getextrema()) < 5:
            raise OSError('O jogo retornou uma captura preta.')
        return img
    finally:
        if previous and dc:
            gdi.SelectObject(dc, previous)
        if bitmap:
            gdi.DeleteObject(bitmap)
        if dc:
            gdi.DeleteDC(dc)
        if source:
            user32.ReleaseDC(hwnd, source)


_capture_local = threading.local()
_fast_camera = None


def _fast_grab(origin, width, height):
    """Desktop Duplication; chamado apenas pelo executor exclusivo de captura."""
    global _fast_camera
    import dxcam
    if _fast_camera is None:
        _fast_camera = dxcam.create(output_color='BGRA', processor_backend='numpy', max_buffer_len=2)
    # A câmera padrão é o monitor primário, com origem física (0, 0).
    region = (origin.x, origin.y, origin.x + width, origin.y + height)
    if min(region) < 0 or region[2] > _fast_camera.width or region[3] > _fast_camera.height:
        raise ValueError('Janela fora da saída DirectX primária.')
    frame = _fast_camera.grab(region=region, new_frame_only=False)
    if frame is None:
        raise OSError('Nenhum quadro DirectX disponível.')
    return frame


def _fast_jpeg(hwnd, origin, width, height, max_width, quality):
    import numpy as np
    import simplejpeg
    from PIL import Image, ImageDraw
    frame = _fast_grab(origin, width, height)
    cursor = w.POINT()
    if user32.GetCursorPos(ctypes.byref(cursor)) and user32.ScreenToClient(hwnd, ctypes.byref(cursor)) and 0 <= cursor.x < width and 0 <= cursor.y < height:
        sprite = Image.new('RGBA', (25, 29))
        ImageDraw.Draw(sprite).polygon([(0, 0), (2, 23), (8, 17), (13, 27), (18, 24), (13, 15), (23, 14)], fill='white', outline='black', width=2)
        sx, sy = min(25, width - cursor.x), min(29, height - cursor.y)
        patch = np.asarray(sprite)[:sy, :sx]
        roi = frame[cursor.y:cursor.y + sy, cursor.x:cursor.x + sx]
        mask = patch[:, :, 3] != 0
        roi[mask] = patch[mask]
    colorspace = 'BGRA'
    if width > max_width:
        rgb = Image.fromarray(frame[:, :, :3][:, :, ::-1]).resize((max_width, max(1, round(height * max_width / width))), Image.Resampling.BILINEAR)
        frame = np.asarray(rgb)
        colorspace = 'RGB'
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError('A janela ativa mudou durante a captura.')
    return simplejpeg.encode_jpeg(frame, quality=quality, colorspace=colorspace, colorsubsampling='420', fastdct=True)


def capture_window(hwnd, max_width=480, quality=75, as_bytes=False, fast=False):
    try:
        import mss
        from PIL import Image
        validate_window(hwnd)
        if user32.IsIconic(hwnd):
            # Uma janela minimizada não possui pixels visíveis para o mss.
            bring_to_front(hwnd)
            for _ in range(20):
                time.sleep(0.1)
                try:
                    get_client_size(hwnd)
                    break
                except ValueError:
                    continue
            time.sleep(0.3)
            if user32.IsIconic(hwnd):
                raise RuntimeError('A janela está minimizada e o Windows recusou restaurá-la. Abra a janela do personagem no PC e tente Capturar novamente.')
        width, height = get_client_size(hwnd)
        if user32.GetForegroundWindow() == hwnd:
            # Reutiliza o contexto por thread e evita PrintWindow lento no jogo ativo.
            origin = w.POINT(0, 0)
            if not user32.ClientToScreen(hwnd, ctypes.byref(origin)):
                raise OSError('Falha ao localizar a janela.')
            img = None
            if fast:
                try:
                    jpeg = _fast_jpeg(hwnd, origin, width, height, max_width, quality)
                    return jpeg if as_bytes else base64.b64encode(jpeg).decode('ascii')
                except Exception:
                    pass
            if img is None:
                if not hasattr(_capture_local, 'screen'):
                    _capture_local.screen = mss.mss()
                shot = _capture_local.screen.grab({'left': origin.x, 'top': origin.y, 'width': width, 'height': height})
                img = Image.frombytes('RGB', shot.size, shot.rgb)
            if user32.GetForegroundWindow() != hwnd:
                raise RuntimeError('A janela ativa mudou durante a captura. Tente novamente.')
        else:
            try:
                img = _capture_client(hwnd, width, height)
            except OSError as exc:
                raise RuntimeError('O jogo não permitiu captura em segundo plano. Traga a janela do Aika para frente.') from exc
        # A seta faz parte do mesmo quadro do jogo; a ponta é o hotspot real.
        from PIL import ImageDraw
        cursor = w.POINT()
        if user32.GetCursorPos(ctypes.byref(cursor)) and user32.ScreenToClient(hwnd, ctypes.byref(cursor)) and 0 <= cursor.x < width and 0 <= cursor.y < height:
            x, y = cursor.x, cursor.y
            points = [(x, y), (x + 2, y + 23), (x + 8, y + 17), (x + 13, y + 27), (x + 18, y + 24), (x + 13, y + 15), (x + 23, y + 14)]
            ImageDraw.Draw(img).polygon(points, fill='white', outline='black', width=2)
        target_width = min(width, max_width)
        if target_width != width:
            img = img.resize((target_width, max(1, round(height * target_width / width))), Image.Resampling.LANCZOS)
        try:
            import numpy as np
            import simplejpeg
            jpeg = simplejpeg.encode_jpeg(np.asarray(img), quality=quality, colorspace='RGB', colorsubsampling='420', fastdct=True)
        except ImportError:
            output = BytesIO()
            img.save(output, format='JPEG', quality=quality, subsampling=2)
            jpeg = output.getvalue()
        return jpeg if as_bytes else base64.b64encode(jpeg).decode('ascii')
    except Exception as exc:
        raise RuntimeError(f'Captura indisponível: {exc}') from exc
