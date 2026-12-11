"""Ponte JSON local entre o painel Electron e o motor de caca."""
import sys,json,threading,traceback,time,os
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8',line_buffering=True)
sys.stderr.reconfigure(encoding='utf-8')

DIARIO=None
LOCK=threading.Lock()
def emitir(d):
    with LOCK:
        if DIARIO:
            DIARIO.write(json.dumps(dict(t=time.time(),**d),ensure_ascii=False)+'\n');DIARIO.flush()
        print(json.dumps(d,ensure_ascii=False),flush=True)

def main():
    from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar,importar_nativo
    modo=sys.argv[1]
    if modo=='selftest-capture-isolated':
        from huntingaitan.visao.captura_isolada import CapturaIsolada
        result={}
        def capture_probe():
            try:
                with CapturaIsolada(int(os.environ['AIKA_CLIENT_HWND']),int(os.environ['AIKA_CLIENT_PID'])) as capture:
                    result['shape']=list(capture.capturar().shape)
            except Exception as error:result['error']=str(error)
        task=threading.Thread(target=capture_probe)
        task.start();task.join(25)
        emitir(dict(ok=not task.is_alive() and 'error' not in result,data=result))
        return
    if modo=='watch':
        from huntingaitan.visao.vigiar_janelas import main as vigiar
        vigiar(emitir,sys.stdin);return
    if modo!='run':
        d=json.loads(sys.stdin.read() or '{}')
        if modo=='defaults':r=DEFAULT
        elif modo=='clients':
            from huntingaitan.leitura.clientes import listar_clientes
            r=listar_clientes()
        elif modo=='selftest-monitor':
            # Executado em processo novo para detectar a disputa de imports
            # que bloqueava a entrada/saida no executavel congelado.
            from huntingaitan.visao.controle_avisos import ObservadorAvisos
            fim=threading.Event()
            monitor=ObservadorAvisos(fim,lambda:False,lambda *a,**k:None)
            tarefa=monitor.iniciar()
            try:
                import keyboard
                keyboard.is_pressed('f12')
                from huntingaitan.rotas.interface_mina import InterfaceMina
                InterfaceMina()
            finally:fim.set();tarefa.join(timeout=3)
            if tarefa.is_alive():raise RuntimeError('Monitor nao encerrou apos preparar a interface')
            r=dict(monitor=True,interface=True)
        elif modo=='selftest':
            import keyboard,pydirectinput,mss,huntingaitan.combate.hunt_native
            from windows_capture import WindowsCapture
            from huntingaitan.entrada.ponte_camera import montar
            if len(montar(0x10000000,0x10010000,0x400000))<100:raise RuntimeError('Montador da ponte interna indisponivel')
            from huntingaitan.entrada.entrada_janela import EntradaJanela
            from huntingaitan.visao.captura_janela import CapturaJanela
            from huntingaitan.visao.avisos_hunt import DetectorAvisos
            DetectorAvisos()
            from huntingaitan.visao.dialogos_evento import DetectorEventos,tipo_convite
            detector=DetectorEventos();detector.preparar_ocr()
            import cv2,numpy as np
            teste=np.zeros((160,430,3),np.uint8)
            cv2.putText(teste,'Arena Elter',(15,50),cv2.FONT_HERSHEY_SIMPLEX,.9,(255,255,255),2)
            cv2.putText(teste,'Tempo restante: 111 seg',(15,105),cv2.FONT_HERSHEY_SIMPLEX,.7,(255,255,255),2)
            linhas,_=detector.ocr(teste)
            if tipo_convite([(l[1],float(l[2])) for l in linhas or []])!='arena_elter':raise RuntimeError('OCR empacotado nao reconheceu a amostra de teste')
            from huntingaitan.rotas.circuito_termes import plano,dentro_regiao
            if len(plano()['trechos'])!=2*(len(plano()['pontos'])-1) or not dentro_regiao((2585,654)):raise RuntimeError('Circuito nao incluido no motor')
            from huntingaitan.rotas.circuito_verit import plano_verit,dentro_verit
            if len(plano_verit()['trechos'])!=8 or not dentro_verit((2748,833)):raise RuntimeError('Circuito Verit nao incluido no motor')
            from huntingaitan.rotas.circuito_plantas import plano_plantas,dentro_plantas
            if len(plano_plantas()['trechos'])!=4 or not dentro_plantas((2440,1360)):raise RuntimeError('Circuito das Plantas nao incluido no motor')
            from huntingaitan.rotas.circuito_croshu import plano_croshu,dentro_croshu
            if len(plano_croshu()['trechos'])!=3 or not dentro_croshu((1895,1155)):raise RuntimeError('Circuito de Croshu nao incluido no motor')
            from huntingaitan.rotas.circuito_cinzas import plano_cinzas,dentro_cinzas
            if len(plano_cinzas()['trechos'])!=5 or not dentro_cinzas((2882,1154)) or not dentro_cinzas((2697,1106)):raise RuntimeError('Busca dos cinco Croshus nao incluida no motor')
            from huntingaitan.rotas.circuito_cinzas_perto import plano_cinzas_perto,dentro_cinzas_perto
            if len(plano_cinzas_perto()['trechos'])!=3 or not dentro_cinzas_perto((2882,1154)) or dentro_cinzas_perto((2697,1106)):raise RuntimeError('Busca dos tres Croshus nao incluida no motor')
            from huntingaitan.rotas.circuito_cinzas_sul import plano_cinzas_sul,dentro_cinzas_sul
            if len(plano_cinzas_sul()['trechos'])!=6 or not dentro_cinzas_sul((2955,1311)):raise RuntimeError('Circuito sul dos seis Croshus nao incluido no motor')
            from huntingaitan.rotas.mina_lenfer import plano_mina,dentro_mina
            if not plano_mina()['trechos'] or not dentro_mina((2850,3344)):raise RuntimeError('Rota da Mina nao incluida no motor')
            from huntingaitan.rotas.interface_mina import InterfaceMina
            from huntingaitan.rotas.ciclo_mina import CicloMina
            InterfaceMina()
            from huntingaitan.rotas.geometria_entrada import plano_geometria
            if not plano_geometria()['objetos']:raise RuntimeError('Geometria externa nao incluida no motor')
            from huntingaitan.rotas.jardim_aereo import plano_jardim,dentro_jardim
            if not plano_jardim()['trechos'] or not dentro_jardim((3351,3295)):raise RuntimeError('Rota do Jardim nao incluida no motor')
            r=dict(backend=True,templates=True,ocr=True,circuito=True,mina=True)
        elif modo=='validate':r=validar(d)
        elif modo=='position':
            from huntingaitan.leitura.janela_cliente import configurar_cliente
            configurar_cliente(validar(d))
            from huntingaitan.leitura.dados_internos import DadosInternos
            leitor=DadosInternos()
            try:
                snap=leitor.snapshot();p=snap['player'];r=dict(position=p['position'],player=p['name'],client_pid=leitor.pid,client_hwnd=leitor.hwnd,hp=p['hp']/p['hp_max'],mp=p['mp']/p['mp_max'] if p['mp_max'] else None,source='native',target=snap['target']['name'] if snap['target'] else None)
            finally:leitor.close()
        elif modo=='barra':
            from huntingaitan.leitura.janela_cliente import configurar_cliente
            configurar_cliente(validar(d))
            from huntingaitan.leitura.dados_internos import DadosInternos
            from huntingaitan.leitura.skills_cliente import descrever_barra,barra_para_painel
            leitor=DadosInternos()
            try:r=dict(slots=barra_para_painel(descrever_barra(leitor)),client_pid=leitor.pid,client_hwnd=leitor.hwnd)
            finally:leitor.close()
        elif modo=='native':r=importar_nativo(d['path'],d.get('profile'))
        else:raise ValueError('Comando desconhecido')
        emitir(dict(ok=True,data=r));return
    global DIARIO
    pasta=Path(os.environ.get('AIKA_DATA_DIR',str(Path(__file__).resolve().parent)))/'app_sessions';pasta.mkdir(exist_ok=True)
    DIARIO=(pasta/('run_'+time.strftime('%Y%m%d_%H%M%S')+'.jsonl')).open('w',encoding='utf-8')
    perfil=validar(json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')))
    from huntingaitan.leitura.janela_cliente import configurar_cliente
    configurar_cliente(perfil)
    emitir(dict(event='status',state='initializing',message='Inicializando motor '+perfil['data_source'],source=perfil['data_source']))
    emitir(dict(event='status',state='initializing',message='Preparando reconhecimento antes dos controles de teclado.'))
    from huntingaitan.visao.controle_avisos import preparar_runtime_visual
    preparar_runtime_visual()
    control=type('Control',(),{'stop':threading.Event(),'pause':threading.Event()})()
    def comandos():
        try:
            for linha in sys.stdin:
                d=json.loads(linha)
                if d.get('command')=='stop':control.user_stop_requested=True;control.reason='botao_parar';control.stop.set()
                elif d.get('command')=='pause':control.pause.set();emitir(dict(event='status',state='paused',message='Pausado pelo painel.'))
                elif d.get('command')=='resume':control.pause.clear()
        finally:
            control.user_stop_requested=True
            if not control.stop.is_set():control.reason='canal_do_painel_fechado'
            emitir(dict(event='log',message='Canal de controle encerrado.',reason=getattr(control,'reason','desconhecido')))
            control.stop.set()
    threading.Thread(target=comandos,daemon=True).start()
    if perfil['data_source']=='native':
        if perfil['patrol_mode']=='mina_lenfer' and (perfil['mina_repeat'] or perfil.get('mina_servico_npc',True)):
            from huntingaitan.rotas.ciclo_mina import main as executar
        elif perfil['patrol_mode']=='jardim_aereo':
            from huntingaitan.rotas.ciclo_jardim import main as executar
        else:
            from huntingaitan.combate.hunt_native import main as executar
        def emitir_motor(evento):
            from huntingaitan.rotas.recuperacao_morte import observar_contexto
            observar_contexto(perfil,control,evento)
            if perfil.get('auto_revive') and perfil.get('background_keys') and evento.get('event')=='finished' and evento.get('reason')=='personagem_sem_vida':
                emitir(dict(event='cycle',state='reviver_aguardar',message='Morte detectada; iniciando recuperação no mesmo cliente.'))
                return
            if perfil.get('renew_giovanni') and evento.get('event')=='finished' and evento.get('reason')=='retirada_buff':
                emitir(dict(event='cycle',state='giovanni_inicio',message='Área segura alcançada; iniciando renovação de 50.000.'))
            else:emitir(evento)
        def renovar_em_thread():
            from huntingaitan.rotas.ciclo_giovanni import executar_ciclo
            resultado={}
            def renovar():
                try:resultado['ok']=executar_ciclo(perfil,control,emitir)
                except Exception as erro:resultado['erro']=erro
            tarefa=threading.Thread(target=renovar,name='giovanni-'+str(perfil['client_pid']),daemon=False)
            tarefa.start()
            while tarefa.is_alive():tarefa.join(.1)
            if 'erro' in resultado:raise resultado['erro']
            return resultado.get('ok',False)
        def rodada():
            while not control.stop.is_set():
                control.reason=None
                if perfil.get('renew_giovanni') and perfil['patrol_mode'] not in ('jardim_aereo','mina_lenfer'):
                    import math
                    from huntingaitan.leitura.dados_internos import DadosInternos
                    from huntingaitan.rotas.renovacao_giovanni import EFEITOS,RAIO_BASE_SEGURA,zona_cidade
                    from huntingaitan.rotas.renovacao_termes import base_segura
                    leitor=DadosInternos()
                    try:
                        atual=leitor.snapshot()['player'];efeitos=leitor.estados_controle()['active_skill_ids']
                        iniciar_ciclo=atual['hp']>0 and (zona_cidade(atual['position']) or (math.dist(atual['position'],base_segura(perfil))<=RAIO_BASE_SEGURA and not EFEITOS.intersection(efeitos)))
                    finally:leitor.close()
                    if iniciar_ciclo:
                        if not renovar_em_thread() or control.stop.is_set():break
                executar(perfil,emitir_motor,control)
                if not perfil.get('renew_giovanni') or getattr(control,'reason',None)!='retirada_buff':break
                if not renovar_em_thread() or control.stop.is_set():break
                emitir(dict(event='status',state='initializing',message='Bênção e retorno confirmados; reiniciando a caça neste cliente.'))
        from huntingaitan.rotas.recuperacao_morte import executar_recuperavel
        if os.environ.pop('AIKA_RESUME_REVIVE','')=='1':
            from huntingaitan.rotas.recuperacao_morte import recuperar_em_thread
            if not recuperar_em_thread(perfil,control,emitir,retomar_vivo=True):
                return
        executar_recuperavel(perfil,control,emitir,rodada)

    else:
        raise RuntimeError('Esta distribuicao oferece apenas o motor por dados internos.')

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--capture-worker':
        from huntingaitan.visao.captura_isolada import executar_worker
        executar_worker(int(sys.argv[2]),int(sys.argv[3]))
        sys.exit(0)
    import multiprocessing
    multiprocessing.freeze_support()
    try:main()
    except Exception as e:
        emitir(dict(event='error',ok=False,message=str(e)))
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
