import sys,os,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from huntingaitan.visao.captura_isolada import CapturaIsolada
from huntingaitan.rotas.interface_npc import InterfaceNPC
import cv2
if __name__=='__main__':
 p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
 with CapturaIsolada(p['client_hwnd'],p['client_pid']) as c:
  im=c.capturar();cv2.imwrite(str(root/'build/luis_swethc.png'),im)
 u=InterfaceNPC();r={'textos':[t['texto'] for t in u.ler(im)],'reparar':u.menu(im,'reparar'),'loja':u.menu(im,'loja')}
 (root/'build/luis_swethc.json').write_text(json.dumps(r,ensure_ascii=False),encoding='utf-8')
