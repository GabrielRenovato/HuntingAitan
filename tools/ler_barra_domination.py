"""Lê barra e atalhos atuais do Domination sem enviar comandos."""
import sys,os,json
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.leitura.skills_cliente import descrever_barra,barra_para_painel
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8'))
    d=None;r={}
    try:
        d=abrir_leitor(p['client_pid'])
        r=dict(pid=d.pid,personagem=d.snapshot()['player']['name'],atalhos=d.recargas_atalhos(),slots=barra_para_painel(descrever_barra(d)))
        from huntingaitan.leitura.recargas_barra import atalhos_slots
        from huntingaitan.entrada.layout_teclado import caractere_do_vk
        from huntingaitan.leitura.inventario import nome_item
        from huntingaitan.leitura.skills_cliente import ler_slots
        manager=d.u32(d.base+d.cfg('bar_manager_rva'))
        mapping=atalhos_slots(d.read(manager+0x430,468),lambda vk:caractere_do_vk(d.u,d.hwnd,vk))
        slots=ler_slots(d)
        r['itens']={tecla:dict(id=(slots[i]>>4)&0x1ffff,nome=nome_item(d,dict(id=(slots[i]>>4)&0x1ffff))) for i,tecla in mapping.items() if slots[i]&15==6}
    except Exception as exc:r['erro']=str(exc)
    finally:
        if d:d.close()
    (root/'build/barra_domination_atual.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
