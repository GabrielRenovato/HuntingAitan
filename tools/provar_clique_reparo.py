"""Abre somente a pergunta de reparo; nunca confirma gasto ou venda."""
import sys,os,json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    import cv2
    from huntingaitan.visao.captura_isolada import CapturaIsolada
    from huntingaitan.rotas.interface_npc import InterfaceNPC
    from huntingaitan.entrada.entrada_janela import EntradaJanela
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
    r={}
    try:
        u=InterfaceNPC();e=EntradaJanela(p['client_hwnd'],p['client_pid'])
        with CapturaIsolada(e.hwnd,e.pid) as c:
            im=c.capturar();ponto=u.menu(im,'reparar');r.update(ponto=ponto,area=c.area)
            if ponto:
                r['entregue']=e.clique_sincrono(c.area['left']+ponto[0],c.area['top']+ponto[1],time.sleep)
                time.sleep(.5);im=c.capturar()
                r['dialogo']=u.dialogo(im,'reparo')
                r['textos']=[t['texto'] for t in u.ler(im)]
            cv2.imwrite(str(root/'build/prova_clique_reparo.png'),im)
    except Exception as exc:r['erro']=str(exc)
    (root/'build/prova_clique_reparo.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
