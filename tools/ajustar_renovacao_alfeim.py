"""Configura renovação com o atalho real do pergaminho da cidade no Alfeim."""
import os,sys,json,time,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.leitura.skills_cliente import ler_slots
    from huntingaitan.leitura.recargas_barra import atalhos_slots
    from huntingaitan.entrada.layout_teclado import caractere_do_vk
    from huntingaitan.configuracao.perfil_hunt import validar
    caminho=Path(os.environ['APPDATA'])/'HuntingAitan-alfeim/profile.json'
    p=json.loads(caminho.read_text(encoding='utf-8'));d=None;r={}
    try:
        d=abrir_leitor(p['client_pid'])
        if d.snapshot()['player']['name'].casefold()!='alfeim':raise RuntimeError('Cliente não corresponde ao Alfeim')
        manager=d.u32(d.base+d.cfg('bar_manager_rva'))
        mapping=atalhos_slots(d.read(manager+0x430,468),lambda vk:caractere_do_vk(d.u,d.hwnd,vk))
        slots=ler_slots(d)
        teclas=[key for i,key in mapping.items() if slots[i]&15==6 and (slots[i]>>4)&0x1ffff==15521 and '+' not in key]
        from huntingaitan.leitura.inventario import ler_inventario
        itens=ler_inventario(d,incluir_equipados=False)['itens']
        if itens[20]['id']!=15521 or itens[21]['id']!=4521:
            raise RuntimeError('Mochila 2 deve conter cidade 15521 no slot 1 e retorno 4521 no slot 2. IDs atuais: '+str((itens[20]['id'],itens[21]['id'])))
        tecla=teclas[0] if len(teclas)==1 else ''
        p.update(return_key=tecla,renew_giovanni=True)
        validar(p)
        backup=caminho.with_name('profile.antes_renovacao_'+time.strftime('%Y%m%d_%H%M%S')+'.json')
        shutil.copy2(caminho,backup)
        caminho.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
        r=dict(ok=True,return_key=tecla,renew_giovanni=True,backup=str(backup))
    except Exception as exc:r=dict(ok=False,erro=str(exc))
    finally:
        if d:d.close()
    (root/'build/renovacao_alfeim.json').write_text(json.dumps(r,ensure_ascii=False),encoding='utf-8')
if __name__=='__main__':main()
