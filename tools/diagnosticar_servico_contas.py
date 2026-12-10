"""Lê saldo/durabilidade das contas envolvidas; não envia comandos."""
import json,sys,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def main():
    from huntingaitan.leitura.clientes import listar_clientes
    from huntingaitan.leitura.janela_cliente import configurar_cliente
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.leitura.inventario import ler_inventario,nome_item,equipamento_reparavel,precisa_reparar
    resultado={}
    for c in listar_clientes():
        if c.get('name') not in ('ErzaSama','Domination') or not c.get('ready'):continue
        d=None;r={};resultado[c['name']]=r
        try:
            configurar_cliente(dict(client_pid=c['pid'],client_hwnd=c['hwnd']));d=DadosInternos()
            inv=ler_inventario(d);r.update(pid=d.pid,hwnd=d.hwnd,player=d.snapshot()['player'],ouro=inv['ouro'],precisa_reparar=precisa_reparar(d,inv),equipamentos=[])
            for origem in ('equipados','itens'):
                for item in inv[origem]:
                    if item['id'] and equipamento_reparavel(d,item):
                        r['equipamentos'].append(dict(item,nome=nome_item(d,item),origem=origem))
        except Exception as e:r.update(erro=str(e),traceback=traceback.format_exc())
        finally:
            if d:d.close()
    (ROOT/'build/diagnostico_servico_contas.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
