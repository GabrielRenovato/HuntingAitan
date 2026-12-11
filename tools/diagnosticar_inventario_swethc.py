"""Diagnóstico de registros de bolsas/equipados; não envia comandos ao jogo."""
import sys,json,struct
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from huntingaitan.leitura.escolha_cliente import abrir_leitor

def main():
    import os
    profile=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
    d=None
    try:
        d=abrir_leitor(profile['client_pid'])
        contexto=d.u32(d.base+d.cfg('context_rva'))
        resultados=[]
        for origem,offset,count in (('equipados',0x80014,6),('bolsas',0x80130,140)):
            raw=d.read(contexto+offset,count*20)
            for slot in range(count):
                item,segundo,serial=struct.unpack_from('<HHI',raw,slot*20)
                if item and item!=segundo:
                    resultados.append(dict(origem=origem,slot=slot,item=item,segundo=segundo,serial=serial,raw=raw[slot*20:(slot+1)*20].hex()))
        result=dict(pid=d.pid,sha256=d.sha256,divergencias=resultados)
    except Exception as exc:result=dict(erro=str(exc))
    finally:
        if d:d.close()
    (root/'build/diagnostico_inventario_swethc.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
