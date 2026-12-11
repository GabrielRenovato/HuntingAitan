"""Compara reconhecimento antigo e novo em capturas gravadas, sem tocar no jogo."""
import json,sys,time
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from huntingaitan.rotas.interface_npc import InterfaceNPC
from huntingaitan.rotas.texto_npc_rapido import motor


def main():
    imagens=ROOT/'tests/fixtures';resultado={'origem':'capturas gravadas; não é tempo de transação ao vivo','etapas':{}}
    t=time.perf_counter();ocr=motor();resultado['inicializar_ocr_segundos']=time.perf_counter()-t
    for nome,arquivo,opcao in [('venda','npc_venda.png','venda'),('reparo','npc_reparo.png','reparo'),('menu_venda','npc/mina_compra.png','loja'),('menu_reparo','npc/mina_reparo.png','reparar')]:
        im=cv2.imread(str(imagens/arquivo));h,w=im.shape[:2]
        tela=np.zeros((1080,1920,3),np.uint8);tela[1080-h:,(1920-w)//2:(1920+w)//2]=im
        medidas={}
        for rapido in (False,True):
            ui=InterfaceNPC(ocr=ocr);ui.nome_npc='Annalynne Klein' if nome=='menu_venda' else 'Danill Salenko'
            if not rapido:
                ui.tpl['npc_menu_compra']=None;ui.tpl['npc_menu_reparar_mina']=None
            t=time.perf_counter()
            with patch('huntingaitan.rotas.texto_npc_rapido.dialogo',return_value=None) if not rapido else nullcontext():
                achado=ui.menu(tela,opcao) if nome.startswith('menu_') else ui.dialogo(tela,opcao)
            medidas['rapido' if rapido else 'anterior']=dict(segundos=round(time.perf_counter()-t,4),reconhecido=bool(achado))
            if achado and not nome.startswith('menu_'):
                medidas['rapido' if rapido else 'anterior']['valor']=achado.get('preco',achado.get('custo'))
        resultado['etapas'][nome]=medidas
        print(nome,json.dumps(medidas),flush=True)
    destino=ROOT/'build/latencia_npc_linhas.json';destino.write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
