"""Isola a biblioteca nativa de captura para uma queda não encerrar a caça."""
import sys
import os
import time
import uuid
import subprocess
from pathlib import Path
from multiprocessing.connection import Client, Listener

def _worker(connection, hwnd, pid):
    from huntingaitan.visao.captura_janela import CapturaJanela
    try:
        with CapturaJanela(hwnd,pid) as capture:
            connection.send(('ready',))
            while True:
                command=connection.recv()
                if command=='stop':break
                image=capture.capturar()
                connection.send(('frame',image,capture.area))
    except (EOFError,BrokenPipeError):
        pass
    except Exception as error:
        try:connection.send(('error',str(error)))
        except (EOFError,BrokenPipeError,OSError):pass
    finally:connection.close()

def executar_worker(hwnd,pid):
    address=os.environ['AIKA_CAPTURE_PIPE']
    key=bytes.fromhex(os.environ['AIKA_CAPTURE_KEY'])
    with Listener(address,family='AF_PIPE',authkey=key) as listener:
        connection=listener.accept()
        _worker(connection,hwnd,pid)

class _Processo:
    def __init__(self,process):self.native=process;self.pid=process.pid
    @property
    def exitcode(self):return self.native.poll()
    def is_alive(self):return self.native.poll() is None
    def join(self,timeout=None):
        try:self.native.wait(timeout=timeout)
        except subprocess.TimeoutExpired:pass
    def terminate(self):self.native.terminate()

class CapturaIsolada:
    def __init__(self,hwnd,pid):
        self.hwnd=hwnd;self.pid=pid;self.process=None;self.connection=None;self.area=None
    def __enter__(self):
        address=r'\\.\pipe\aika-capture-' + uuid.uuid4().hex
        key=os.urandom(32)
        environment=os.environ.copy()
        environment.update(AIKA_CAPTURE_PIPE=address,AIKA_CAPTURE_KEY=key.hex())
        if getattr(sys,'frozen',False):
            command=[sys.executable,'--capture-worker',str(self.hwnd),str(self.pid)]
        else:
            command=[getattr(sys,'_base_executable',sys.executable),'-m',
                     'huntingaitan.visao.captura_isolada','--worker',str(self.hwnd),str(self.pid)]
        logdir=Path(environment.get('AIKA_DATA_DIR','.'))/'app_sessions'
        logdir.mkdir(parents=True,exist_ok=True)
        with (logdir/('capture_worker_'+str(self.pid)+'.log')).open('ab') as errors:
            process=subprocess.Popen(command,cwd=str(Path(__file__).resolve().parents[2]),env=environment,
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=errors,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),close_fds=True)
        self.process=_Processo(process)
        self.connection=None
        end=time.monotonic()+10
        try:
            while self.process.is_alive() and time.monotonic()<end:
                try:
                    self.connection=Client(address,family='AF_PIPE',authkey=key)
                    break
                except (FileNotFoundError,ConnectionRefusedError,OSError):time.sleep(.1)
            if self.connection is None:
                raise RuntimeError('Worker de captura não conectou. Consulte capture_worker_'+str(self.pid)+'.log')
        except BaseException:
            self.__exit__();raise
        try:
            if not self.connection.poll(10):raise RuntimeError('Captura isolada não iniciou em dez segundos; worker=' + str(self.process.pid) + ', exit=' + str(self.process.exitcode))
            message=self.connection.recv()
            if message[0]!='ready':raise RuntimeError('Captura isolada: '+str(message[1:]))
        except BaseException:
            self.__exit__();raise
        return self
    def capturar(self):
        for attempt in range(2):
            try:
                if not self.process or not self.process.is_alive():raise EOFError('Worker de captura encerrado')
                self.connection.send('frame')
                if not self.connection.poll(7):raise TimeoutError('Captura isolada sem resposta')
                message=self.connection.recv()
                if message[0]=='error':raise RuntimeError(message[1])
                if message[0]!='frame':raise RuntimeError('Resposta inválida da captura isolada')
                self.area=message[2]
                return message[1]
            except (EOFError,BrokenPipeError,OSError,TimeoutError) as error:
                self.__exit__()
                if attempt:raise RuntimeError('Worker de captura falhou após recuperação; ações suspensas.') from error
                self.__enter__()
    def __exit__(self,*args):
        process=self.process;connection=self.connection
        self.process=None;self.connection=None
        try:
            if connection and process and process.is_alive():
                try:connection.send('stop')
                except (EOFError,BrokenPipeError,OSError):pass
            if process:
                process.join(timeout=3)
                if process.is_alive():process.terminate();process.join(timeout=2)
        finally:
            if connection:connection.close()

if __name__=='__main__' and len(sys.argv)==4 and sys.argv[1]=='--worker':
    executar_worker(int(sys.argv[2]),int(sys.argv[3]))
