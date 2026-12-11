"""Mede a persistência do menu sem confirmar transações."""
import sys,os,json,time,math
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    import cv2
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.leitura.npc_luis import localizar_luis
    from huntingaitan.entrada.ponte_camera import PonteCamera
    from huntingaitan.visao.captura_isolada import CapturaIsolada
    from huntingaitan.rotas.interface_npc import InterfaceNPC
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
    d=None;ponte=None;r={}
    try:
        d=abrir_leitor(p['client_pid']);u=InterfaceNPC();npc=localizar_luis(d);ponte=PonteCamera(d)
        r['distancia']=math.dist(d.snapshot()['player']['position'],npc['posicao'])
        with CapturaIsolada(d.hwnd,d.pid) as c:
            r['interacao']=ponte.interagir_luis(npc);r['amostras']=[]
            for i in range(14):
                time.sleep(.2);im=c.capturar()
                r['amostras'].append(dict(indice=i,menu=u.menu(im,'reparar',False)))
            cv2.imwrite(str(root/'build/menu_luis_persistencia.png'),im)
    except Exception as exc:r['erro']=str(exc)
    finally:
        if ponte:ponte.close()
        if d:d.close()
    (root/'build/menu_luis_persistencia.json').write_text(json.dumps(r,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':main()
