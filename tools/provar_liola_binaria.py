"""Somente leitura: identifica a Liola por entidade no Domination."""
import sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from huntingaitan.leitura.janela_cliente import enumerar_clientes
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.npc_liola import localizar_liola

def main():
    result={}
    reader=None
    try:
        window=next(w for w in enumerar_clientes() if w['hwnd']==20318418 and w['pid']==14764)
        reader=DadosInternos(window)
        result=dict(ok=True,npc=localizar_liola(reader),player=reader.snapshot()['player']['position'])
    except Exception as error:result=dict(ok=False,error=str(error))
    finally:
        if reader:reader.close()
    destination=root/'build/liola_binaria.json';destination.parent.mkdir(exist_ok=True)
    destination.write_text(json.dumps(result),encoding='utf-8')
if __name__=='__main__':main()
