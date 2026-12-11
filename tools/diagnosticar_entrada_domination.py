"""Captura e interpreta o painel de entrada sem clicar."""
import os,sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
def main():
    import cv2
    from huntingaitan.visao.captura_isolada import CapturaIsolada
    from huntingaitan.rotas.interface_jardim import InterfaceJardim
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8'))
    r={}
    try:
        with CapturaIsolada(p['client_hwnd'],p['client_pid']) as c:im=c.capturar()
        cv2.imwrite(str(root/'build/entrada_domination.png'),im)
        ui=InterfaceJardim();ui.dificuldade=p['jardim_difficulty'];acao=ui.entrada(im,False)
        r=dict(acao=acao,escala=getattr(ui,'_escala_painel',None),confirmada=ui.selecao_confirmada(im,acao) if 'ponto' in acao else None)
    except Exception as exc:r['erro']=str(exc)
    (root/'build/entrada_domination.json').write_text(json.dumps(r,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
