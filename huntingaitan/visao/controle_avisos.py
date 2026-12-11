"""Monitor recuperavel; a ausencia de janela precisa de duas capturas validas."""
import threading,time

INTERVALO_AVISO=.2
INTERVALO_LIVRE=1.

def preparar_runtime_visual():
    # Inicializa extensoes nativas antes dos hooks de teclado e das threads
    # de leitura. No binario Windows, a ordem inversa pode bloquear o loader.
    import numpy,cv2

class ObservadorAvisos:
    def __init__(self,fim,ativo,log,bloqueio=None,detector=None,relogio=time.monotonic,janela=None,falha_bloqueia=True,ausentes_nativos=None):
        self.fim=fim;self.ativo=ativo;self.log=log;self.bloqueio=bloqueio or threading.Event()
        self.detector=detector;self.relogio=relogio;self.lock=threading.Lock()
        self.janela=janela;self.area=None
        self.falha_bloqueia=falha_bloqueia
        self.ausentes_nativos=ausentes_nativos
        self.modal_pendente=False
        self.ultimo=None;self.erro=None;self.livres=0;self.log_em=-100.;self.ultima_tela=None

    def preparar(self):
        # O carregador do OpenCV no executavel congelado nao pode disputar
        # sua primeira importacao entre a thread do monitor e a de interface.
        if self.detector is None:
            preparar_runtime_visual()
            from huntingaitan.visao.avisos_hunt import DetectorAvisos
            self.detector=DetectorAvisos()

    def iniciar(self):
        self.preparar()
        tarefa=threading.Thread(target=self.executar,daemon=True)
        tarefa.start()
        return tarefa

    def observar(self,tela):
        ausentes=frozenset()
        if self.ausentes_nativos:
            try:ausentes=frozenset(self.ausentes_nativos()) & {'season_pass','cte_elter'}
            except Exception:pass
        opcoes=dict(ao_bloquear=self.bloqueio.set)
        if ausentes:opcoes['ausentes']=ausentes
        aviso=self.detector.localizar(tela,**opcoes)
        with self.lock:
            self.ultima_tela=tela
            self.erro=None
            self.ultimo=dict(aviso,capturado=self.relogio()) if aviso else None
            if aviso:self.livres=0;self.modal_pendente=True;self.bloqueio.set()
            else:
                self.livres+=1
                if self.livres>=2:self.modal_pendente=False;self.bloqueio.clear()

    def falhou(self,erro):
        with self.lock:
            self.erro=str(erro);self.livres=0
            # Falta de imagem não prova a presença de um modal. O motor
            # binário pode proteger o jogador, mas um aviso já identificado
            # permanece bloqueante até duas capturas confirmarem o fechamento.
            bloqueante=self.falha_bloqueia or self.modal_pendente
            if bloqueante:self.bloqueio.set()
            else:self.bloqueio.clear()
        if self.relogio()-self.log_em>=5:
            self.log('Monitor de janelas: captura indisponivel; entradas suspensas ate reconfirmar.' if bloqueante else 'Monitor de janelas: reconectando captura; proteção e combate binários permanecem ativos.',detail=str(erro))
            self.log_em=self.relogio()

    def atual(self):
        with self.lock:return self.ultimo.copy() if self.ultimo else None

    def confirmar_fechamento_nativo(self,tipo):
        """Descarta só o modal cuja ausência acabou de ser confirmada em memória."""
        with self.lock:
            if not self.ultimo or self.ultimo['tipo']!=tipo:return False
            self.ultimo=None;self.modal_pendente=False;self.livres=2;self.erro=None
            self.bloqueio.clear()
            return True

    def salvar_diagnostico(self,caminho):
        """Grava somente o ultimo quadro do cliente escolhido, quando ha bloqueio."""
        from pathlib import Path
        import cv2
        with self.lock:tela=self.ultima_tela
        if tela is None:return False
        caminho=Path(caminho);caminho.parent.mkdir(parents=True,exist_ok=True)
        ok,imagem=cv2.imencode('.png',tela)
        if not ok:return False
        caminho.write_bytes(imagem.tobytes());return True

    def reconfirmar(self,aviso):
        from huntingaitan.visao.avisos_hunt import reconfirmar_imagem
        with self.lock:
            atual=self.ultimo;imagem=self.ultima_tela;area=self.area
            if not atual or not area or imagem is None or atual['tipo']!=aviso['tipo'] or self.relogio()-atual['capturado']>1:return None
            imagem=imagem.copy()
        return reconfirmar_imagem(aviso,imagem,area)

    def intervalo(self):
        # Cadência curta enquanto há aviso, falha ou fechamento ainda sem as
        # duas capturas limpas; sem aviso, cada quadro custa centenas de ms.
        with self.lock:livre=not self.modal_pendente and self.livres>=2 and self.erro is None
        return INTERVALO_LIVRE if livre else INTERVALO_AVISO

    def executar(self):
        from contextlib import ExitStack
        while not self.fim.is_set():
            try:
                if self.detector is None:self.preparar()
                with ExitStack() as pilha:
                    if self.janela:
                        from huntingaitan.visao.captura_isolada import CapturaIsolada as CapturaJanela
                        cap=pilha.enter_context(CapturaJanela(*self.janela))
                    else:
                        import mss
                        from huntingaitan.visao.captura_aika import CapturaAika
                        sct=pilha.enter_context((getattr(mss,'MSS',None) or mss.mss)())
                        cap=CapturaAika(sct)
                    while not self.fim.wait(self.intervalo()):
                        if not self.ativo():continue
                        try:
                            imagem=cap.capturar()
                            with self.lock:self.area=cap.area
                            self.observar(imagem)
                        except Exception as e:
                            self.falhou(e);break
            except Exception as e:self.falhou(e)
            self.fim.wait(.3)
