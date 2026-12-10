"""Abre somente o menu do Luis via ponte; não repara nem vende itens."""
import sys,os,json,time,struct
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.leitura.npc_luis import localizar_luis
    from huntingaitan.entrada.ponte_camera import PonteCamera
    from huntingaitan.entrada.entrada_janela import EntradaJanela
    from huntingaitan.visao.captura_isolada import CapturaIsolada
    from huntingaitan.rotas.interface_npc import InterfaceNPC
    import cv2
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
    d=None
    try:
        d=abrir_leitor(p['client_pid']);u=InterfaceNPC()
        with CapturaIsolada(d.hwnd,d.pid) as cap:
            im=cap.capturar()
            if u.menu(im,'reparar'):
                EntradaJanela(d.hwnd,d.pid).tecla_sincrona('esc',time.sleep)
                time.sleep(.5)
            fechado=u.menu(cap.capturar(),'reparar') is None
            npc=localizar_luis(d)
            ponte=PonteCamera(d)
            try:
                # Recupera somente uma ponte de teste nossa que tenha ficado
                # instalada após erro de contexto; nunca altera outro hook.
                if not d.base<=ponte.original<d.base+0x400000:
                    codigo=d.read(ponte.original,8)
                    if codigo[:4]!=bytes.fromhex('55 89 e5 a1'):
                        raise RuntimeError('WndProc anterior não corresponde à ponte de teste conhecida.')
                    bloco=struct.unpack_from('<I',codigo,4)[0]-8
                    estado=d.read(bloco,84)
                    original=struct.unpack_from('<I',estado,0)[0]
                    if struct.unpack_from('<I',estado,56)[0]!=d.hwnd or struct.unpack_from('<I',estado,64)[0]!=1 or not d.base<=original<d.base+0x400000:
                        raise RuntimeError('Ponte anterior não confirmou janela e WndProc original.')
                    ponte.escrever(ponte.d,struct.pack('<I',original))
                    ponte.original=original
                reparar=None
                tentativas=[]
                for tentativa in range(3):
                    resposta=ponte.interagir_luis(npc)
                    tentativas.append(resposta)
                    for _ in range(3):
                        time.sleep(.3);im=cap.capturar();reparar=u.menu(im,'reparar')
                        if reparar:break
                    if reparar:break
            finally:ponte.close()
            cv2.imwrite(str(root/'build/prova_luis.png'),im)
            result=dict(pid=d.pid,npc=npc,tentativas=tentativas,thread=resposta.get('thread'),resultado=resposta.get('resultado'),menu_fechado_antes=fechado,reparar=reparar)
    except Exception as exc:result=dict(erro=str(exc))
    finally:
        if d:d.close()
    (root/'build/prova_luis.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
