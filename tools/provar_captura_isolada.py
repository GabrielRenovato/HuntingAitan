"""Prova somente leitura do ciclo de vida da captura por HWND."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huntingaitan.visao.captura_isolada import CapturaIsolada

def main():
    for index in range(3):
        with CapturaIsolada(20318418,14764) as capture:
            frame=capture.capturar()
            print({'round':index+1,'shape':frame.shape,'worker_alive':capture.process.is_alive()},flush=True)
    print('Parent alive after three capture shutdowns',flush=True)

if __name__=='__main__':
    import threading, keyboard, numpy, cv2
    keyboard.is_pressed('f12')
    worker=threading.Thread(target=main)
    worker.start()
    worker.join(45)
    if worker.is_alive():raise RuntimeError('Captura em thread não concluiu')
