"""Prévias nativas do compositor do Windows, sem capturar ou redimensionar o jogo."""
import ctypes
from ctypes import wintypes as w


class ThumbnailProperties(ctypes.Structure):
    _fields_=[('dwFlags',w.DWORD),('rcDestination',w.RECT),('rcSource',w.RECT),
              ('opacity',w.BYTE),('fVisible',w.BOOL),('fSourceClientAreaOnly',w.BOOL)]


def fit_rect(bounds,size,*,fill=False):
    """Exibe a área cliente inteira: proporcional ou esticada até as bordas."""
    left,top,right,bottom=bounds;width,height=size
    if min(right-left,bottom-top,width,height)<=0:raise ValueError('Área de prévia inválida.')
    if fill:return tuple(bounds)
    scale=min((right-left)/width,(bottom-top)/height)
    target_w,target_h=max(1,round(width*scale)),max(1,round(height*scale))
    x=left+(right-left-target_w)//2;y=top+(bottom-top-target_h)//2
    return x,y,x+target_w,y+target_h


class DwmAPI:
    def __init__(self):
        self.dll=ctypes.WinDLL('dwmapi')
        for name,args in (
            ('DwmIsCompositionEnabled',[ctypes.POINTER(w.BOOL)]),
            ('DwmRegisterThumbnail',[w.HWND,w.HWND,ctypes.POINTER(w.HANDLE)]),
            ('DwmUpdateThumbnailProperties',[w.HANDLE,ctypes.POINTER(ThumbnailProperties)]),
            ('DwmUnregisterThumbnail',[w.HANDLE]),
        ):
            fn=getattr(self.dll,name);fn.argtypes=args;fn.restype=ctypes.c_long
        enabled=w.BOOL()
        self.check(self.dll.DwmIsCompositionEnabled(ctypes.byref(enabled)))
        if not enabled.value:raise RuntimeError('O compositor do Windows está desativado.')

    @staticmethod
    def check(result):
        if result<0:raise OSError('O Windows recusou a prévia (0x%08X).'%(result & 0xffffffff))

    def register(self,destination,source):
        handle=w.HANDLE()
        self.check(self.dll.DwmRegisterThumbnail(destination,source,ctypes.byref(handle)))
        return handle.value

    def update(self,handle,rect,visible=True):
        properties=ThumbnailProperties()
        properties.dwFlags=1|4|8|16
        properties.rcDestination=w.RECT(*rect);properties.opacity=255
        properties.fVisible=visible;properties.fSourceClientAreaOnly=True
        self.check(self.dll.DwmUpdateThumbnailProperties(handle,ctypes.byref(properties)))

    def unregister(self,handle):self.check(self.dll.DwmUnregisterThumbnail(handle))


class Thumbnail:
    def __init__(self,api,destination,source,pid):
        self.api,self.source,self.pid=api,source,pid
        self.handle=api.register(destination,source);self.last=None

    def place(self,rect,visible=True):
        state=tuple(rect),bool(visible)
        if self.handle and state!=self.last:
            self.api.update(self.handle,rect,visible);self.last=state

    def close(self):
        handle,self.handle=self.handle,None
        if handle:self.api.unregister(handle)
