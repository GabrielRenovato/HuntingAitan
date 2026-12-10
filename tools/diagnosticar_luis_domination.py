"""Somente leitura: identifica registros do Luis no cliente Domination."""
import sys,os,json,struct,math
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8'))
    d=None;r={}
    try:
        d=abrir_leitor(p['client_pid']);s=d.cena_validada()
        m=d.u32(s+d.layout['entity_manager_offset']);pool=d.u32(m+d.layout['entity_array_offset'])
        count=d.u32(d.base+d.layout['entity_count_rva']);stride=d.layout['entity_stride']
        r=dict(pid=d.pid,sha=d.sha256,count=count,stride=stride,registros=[])
        if not 1<=count<=1024:raise RuntimeError('Contagem inválida')
        for i in range(count):
            ref=pool+i*stride
            try:
                raw=d.read(ref+d.cfg('ent_nome'),128);nome=raw.split(b'\0')[0].decode('cp1252',errors='replace')
                pos=struct.unpack('<3f',d.read(ref+d.cfg('ent_pos'),12))
                if 'luis' in nome.lower() or math.dist(pos[:2],(1892,1066))<8:
                    r['registros'].append(dict(ref=ref,nome=nome,pos=pos,id=d.u32(ref+d.cfg('ent_id'))))
            except RuntimeError:pass
        from huntingaitan.leitura.npc_luis import localizar_luis
        r['npc_confirmado']=localizar_luis(d)
    except Exception as exc:r['erro']=str(exc)
    finally:
        if d:d.close()
    (root/'build/luis_domination.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
