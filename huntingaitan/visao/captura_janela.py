"""Captura o HWND do cliente por Windows Graphics Capture, mesmo coberto por outra janela."""
import ctypes,threading,time
from ctypes import wintypes as w

# Copiar o quadro custa ~3,7 MB por chegada. Só copia quando há pedido e,
# fora isso, mantém uma cópia recente para o caso de o jogo parar de enviar.
MANTER_COPIA=1.5
ESPERA_QUADRO_NOVO=.5


class CapturaJanela:
    from huntingaitan.visao.captura_aika import CapturaAika
    pixels_fisicos=CapturaAika.pixels_fisicos
    def __init__(self,hwnd,pid):
        self.hwnd=hwnd;self.pid=pid;self.lock=threading.Lock();self.pronta=threading.Event()
        self.novo_quadro=threading.Condition(self.lock);self.pedidos=0;self.copias=0
        self.imagem=None;self.quando=0.;self.fechada=False;self.controle=None
        self.u=ctypes.WinDLL('user32',use_last_error=True)
        self.u.GetClientRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
        self.u.ClientToScreen.argtypes=[w.HWND,ctypes.POINTER(w.POINT)]
        self.u.GetWindowRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
        self.u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
        self.u.IsIconic.argtypes=[w.HWND]

    def validar(self):
        pid=w.DWORD();self.u.GetWindowThreadProcessId(self.hwnd,ctypes.byref(pid))
        if pid.value!=self.pid or self.fechada:raise RuntimeError('Janela de captura fechada ou substituida')
        if self.u.IsIconic(self.hwnd):raise RuntimeError('Restaure o Aika; a captura ao fundo precisa da janela aberta')

    def __enter__(self):
        from huntingaitan.plataforma import rodando_no_wine
        if rodando_no_wine():
            # Wine nao tem Windows Graphics Capture; copia a area cliente pelo GDI.
            from huntingaitan.visao.captura_gdi import CapturaGDI
            self.validar()
            self.controle=CapturaGDI(self.hwnd,lambda copiar:self.quadro_chegou(copiar),self.encerrada)
            self.controle.iniciar()
            return self
        from windows_capture import WindowsCapture
        self.validar()
        self.captura=WindowsCapture(window_hwnd=self.hwnd,cursor_capture=False,minimum_update_interval=100)
        @self.captura.event
        def on_frame_arrived(frame,control):
            self.quadro_chegou(lambda:frame.frame_buffer[:,:,:3].copy())
        @self.captura.event
        def on_closed():
            with self.novo_quadro:
                self.fechada=True;self.novo_quadro.notify_all()
            self.pronta.set()
        self.controle=self.captura.start_free_threaded()
        return self

    def encerrada(self):
        with self.novo_quadro:
            self.fechada=True;self.novo_quadro.notify_all()
        self.pronta.set()

    def quadro_chegou(self,copiar):
        if self.fechada:return
        with self.novo_quadro:
            if self.fechada:return
            agora=time.monotonic()
            if not self.pedidos and self.imagem is not None and agora-self.quando<MANTER_COPIA:return
            self.imagem=copiar();self.quando=agora;self.copias+=1
            self.novo_quadro.notify_all()
        self.pronta.set()

    def quadro_recente(self):
        with self.novo_quadro:
            # Espera o próximo quadro; sem ele, vale a cópia recente como antes.
            alvo=self.copias+1;self.pedidos+=1
            try:self.novo_quadro.wait_for(lambda:self.copias>=alvo or self.fechada,timeout=ESPERA_QUADRO_NOVO)
            finally:self.pedidos-=1
            if self.fechada:raise RuntimeError('Janela de captura fechada ou substituida')
            if self.imagem is None or time.monotonic()-self.quando>3:raise RuntimeError('Imagem do Aika parou de atualizar')
            # O quadro guardado é substituído, nunca alterado; quem chama copia.
            return self.imagem

    def __exit__(self,*args):
        self.fechada=True
        controle=self.controle
        if controle:
            try:
                controle.stop()
                controle.wait()
            finally:self.controle=None

    def capturar(self):
        with self.pixels_fisicos():return self._capturar()

    def _capturar(self):
        self.validar()
        if not self.pronta.wait(5):raise RuntimeError('Captura da janela nao respondeu')
        imagem=self.quadro_recente()
        # WGC devolve a janela toda; os detectores do projeto usam a area cliente.
        r=w.RECT();origem=w.POINT();externa=w.RECT()
        self.u.GetClientRect(self.hwnd,ctypes.byref(r));self.u.ClientToScreen(self.hwnd,ctypes.byref(origem));self.u.GetWindowRect(self.hwnd,ctypes.byref(externa))
        self.area=dict(left=origem.x,top=origem.y,width=r.right,height=r.bottom)
        if imagem.shape[:2]!=(r.bottom,r.right):
            dwm=ctypes.WinDLL('dwmapi');dwm.DwmGetWindowAttribute.argtypes=[w.HWND,w.DWORD,ctypes.c_void_p,w.DWORD]
            dwm.DwmGetWindowAttribute(self.hwnd,9,ctypes.byref(externa),ctypes.sizeof(externa))
            x,y=origem.x-externa.left,origem.y-externa.top
            if min(x,y)<0 or x+r.right>imagem.shape[1] or y+r.bottom>imagem.shape[0]:raise RuntimeError('Area cliente nao corresponde a captura da janela')
            imagem=imagem[y:y+r.bottom,x:x+r.right].copy()
        else:imagem=imagem.copy()
        if imagem.size==0 or desvio(imagem)<1:raise RuntimeError('Captura da janela vazia; teclas suspensas')
        return imagem


def desvio(imagem):
    """Mesmo valor de imagem.std(), num passe só, sem converter a tela para float64."""
    import cv2
    return float(cv2.meanStdDev(imagem.reshape(-1,1))[1][0,0])
