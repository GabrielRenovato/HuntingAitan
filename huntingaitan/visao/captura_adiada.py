"""Só inicia a captura quando uma etapa realmente precisa de imagem."""
class CapturaAdiada:
    def __init__(self, contexto):self.contexto=contexto;self.cap=None
    def __enter__(self):return self
    @property
    def area(self):return self.cap.area if self.cap is not None else None
    def capturar(self):
        if self.cap is None:self.cap=self.contexto.__enter__()
        return self.cap.capturar()
    def __exit__(self,*exc):
        if self.cap is not None:return self.contexto.__exit__(*exc)
