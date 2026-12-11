"""Diagnóstico somente leitura do reconhecimento do inventário."""
import sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
import cv2
from huntingaitan.visao.captura_isolada import CapturaIsolada
from huntingaitan.rotas.interface_npc import InterfaceNPC
from huntingaitan.recursos import DADOS

def main():
    folder=root/'build/diagnostico_inventario';folder.mkdir(parents=True,exist_ok=True)
    with CapturaIsolada(20318418,14764) as capture:
        image=capture.capturar();cv2.imwrite(str(folder/'domination.png'),image)
    ui=InterfaceNPC();ui.tpl['giovanni_inventario']=cv2.imread(str(DADOS/'tpl_giovanni_inventario.png'),0)
    result={'anchor':str(ui.achar(image,'giovanni_inventario',limiar=.94))}
    result['texts']=[line['texto'] for line in ui.ler(image)]
    (folder/'resultado.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
