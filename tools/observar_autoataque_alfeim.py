"""Observação passiva: janela do Alfeim e somente W/1 em foco. Não envia entrada."""
import ctypes,json,os,queue,sys,threading,time
from pathlib import Path
import cv2

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main():
    from windows_capture import WindowsCapture
    perfil=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-alfeim/profile.json').read_text(encoding='utf-8-sig'))
    hwnd=perfil['client_hwnd'];pid=perfil['client_pid'];u=ctypes.WinDLL('user32',use_last_error=True)
    u.GetForegroundWindow.restype=ctypes.c_void_p
    u.GetWindowThreadProcessId.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)]
    u.GetAsyncKeyState.argtypes=[ctypes.c_int];u.GetAsyncKeyState.restype=ctypes.c_short
    ligado=ctypes.c_ulong();u.GetWindowThreadProcessId(hwnd,ctypes.byref(ligado))
    if ligado.value!=pid:raise RuntimeError('Janela do Alfeim mudou; observação não iniciada')
    pasta=ROOT/'build'/('demonstracao_alfeim_'+time.strftime('%Y%m%d_%H%M%S'));pasta.mkdir()
    (ROOT/'build/ultima_demonstracao_alfeim.txt').write_text(str(pasta),encoding='utf-8')
    inicio=time.perf_counter();fim=threading.Event();frames=queue.Queue(maxsize=3);estado=dict(pid=pid,hwnd=hwnd,inicio=time.time(),frames=0,teclas=0,concluido=False,entrada_enviada=False)
    def binario():
        d=None
        try:
            from huntingaitan.leitura.escolha_cliente import abrir_leitor
            d=abrir_leitor(pid)
            if d.snapshot()['player'].get('name','').casefold()!='alfeim':raise RuntimeError('Leitor não corresponde ao Alfeim')
            estado['leitura_binaria']=True
            with (pasta/'binario.jsonl').open('w',encoding='utf-8',buffering=1) as f:
                while not fim.wait(.01):
                    s=d.snapshot();c=d.estados_controle();p=s['player'];t=s.get('target')
                    f.write(json.dumps(dict(t=time.perf_counter()-inicio,animation=c.get('animation'),casting=c.get('casting'),casting_skill=c.get('casting_skill'),casting_token=c.get('casting_token'),normal_cd=c.get('normal_cooldown'),normal_ready=c.get('normal_ready'),hp=p['hp'],hp_max=p['hp_max'],pos=p['position'],target_id=t['id'] if t else None,target_hp=t['hp'] if t else None),ensure_ascii=False)+'\n')
        except Exception as exc:estado['erro_binario']=str(exc)
        finally:
            if d:d.close()
    def salvar():(pasta/'estado.json').write_text(json.dumps(estado,ensure_ascii=False,indent=2),encoding='utf-8')
    def teclado():
        anterior={};foco_anterior=None
        with (pasta/'teclas.jsonl').open('w',encoding='utf-8',buffering=1) as f:
            while not fim.wait(.002):
                foco=u.GetForegroundWindow()==hwnd;agora=time.perf_counter()-inicio
                if foco!=foco_anterior:
                    f.write(json.dumps(dict(t=agora,event='foco',alfeim=foco))+'\n');foco_anterior=foco;anterior={}
                if not foco:continue
                for nome,vk in (('w',0x57),('1',0x31),('numpad1',0x61)):
                    down=bool(u.GetAsyncKeyState(vk)&0x8000)
                    if nome in anterior and anterior[nome]!=down:
                        f.write(json.dumps(dict(t=agora,event='tecla',key=nome,down=down))+'\n');estado['teclas']+=1
                    anterior[nome]=down
    captura=WindowsCapture(window_hwnd=hwnd,cursor_capture=True,minimum_update_interval=16)
    @captura.event
    def on_frame_arrived(frame,control):
        if fim.is_set():return
        try:frames.put_nowait((time.perf_counter()-inicio,frame.frame_buffer[:,:,:3].copy()))
        except queue.Full:estado['frames_descartados']=estado.get('frames_descartados',0)+1
    @captura.event
    def on_closed():estado['janela_fechada']=True;fim.set()
    controle=None;video=None;tarefa=threading.Thread(target=teclado,daemon=True);tarefa.start()
    leitor=threading.Thread(target=binario,daemon=True);leitor.start();salvar()
    print('OBSERVANDO_ALFEIM '+str(pasta),flush=True)
    try:
        controle=captura.start_free_threaded();proximo_status=0
        with (pasta/'frames.jsonl').open('w',encoding='utf-8',buffering=1) as log:
            while time.perf_counter()-inicio<50 and not fim.is_set():
                if (pasta/'PARAR').exists():break
                try:t,im=frames.get(timeout=.3)
                except queue.Empty:continue
                h,w=im.shape[:2];largura=min(1280,w);altura=round(h*largura/w)//2*2
                if largura!=w:im=cv2.resize(im,(largura,altura),interpolation=cv2.INTER_AREA)
                if video is None:
                    video=cv2.VideoWriter(str(pasta/'demonstracao.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),60,(largura,altura))
                    if not video.isOpened():raise RuntimeError('Não foi possível iniciar a gravação')
                    cv2.imwrite(str(pasta/'inicio.png'),im);estado['resolucao']=[largura,altura]
                video.write(im);log.write(json.dumps(dict(indice=estado['frames'],t=t))+'\n');estado['frames']+=1
                if t>=proximo_status:
                    cv2.imwrite(str(pasta/'atual.png'),im);salvar();proximo_status=t+2
        estado['concluido']=True
    except Exception as exc:estado['erro']=str(exc)
    finally:
        fim.set();tarefa.join(2);leitor.join(3)
        if controle:
            controle.stop();controle.wait()
        if video:video.release()
        estado['duracao_s']=round(time.perf_counter()-inicio,3);salvar()
        print(json.dumps(estado,ensure_ascii=False),flush=True)


if __name__=='__main__':main()
