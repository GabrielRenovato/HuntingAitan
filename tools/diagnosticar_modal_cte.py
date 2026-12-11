"""Lê apenas estado dos convites dos clientes, sem fechar ou enviar comandos."""
import sys,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from huntingaitan.leitura.janela_cliente import enumerar_clientes
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.modal_cte import localizar_cte

result=[]
for cliente in enumerar_clientes():
    dados=None
    try:
        dados=DadosInternos(janela=cliente)
        modal=localizar_cte(dados)
        result.append(dict(pid=dados.pid,hwnd=dados.hwnd,nome=dados.snapshot()['player'].get('name'),modal=modal))
    except Exception as exc:result.append(dict(pid=cliente.get('pid'),erro=str(exc)))
    finally:
        if dados:dados.close()
(root/'build/analise_elter/estado_clientes.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
