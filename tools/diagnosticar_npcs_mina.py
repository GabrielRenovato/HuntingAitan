"""Confere os dois NPCs no cliente do Domination sem enviar comandos."""
import argparse,json,os,sys,time,traceback,struct,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def main(aguardar=0):
    from huntingaitan.leitura.dados_internos import DadosInternos
    from huntingaitan.leitura.janela_cliente import configurar_cliente
    from huntingaitan.leitura.npc_mina import localizar_npc_mina
    resultado={};d=None
    try:
        p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8'))
        configurar_cliente(p);d=DadosInternos();fim=time.monotonic()+min(300,max(0,aguardar))
        while True:
            resultado['player']=d.snapshot()['player'];resultado['somente_leitura']=True
            if resultado['player']['name']!='Domination':raise RuntimeError('Cliente diferente do Domination')
            for funcao in ('reparar','vender'):
                try:resultado[funcao]=localizar_npc_mina(d,funcao)
                except RuntimeError as e:resultado[funcao]=dict(erro=str(e))
            cena=d.cena_validada();gerente=d.u32(cena+d.layout['entity_manager_offset'])
            pool=d.u32(gerente+d.layout['entity_array_offset']);n=d.u32(d.base+d.layout['entity_count_rva'])
            proximos=[]
            if 1<=n<=1024:
                for i in range(n):
                    ref=pool+i*d.layout['entity_stride']
                    try:
                        pos=struct.unpack('<3f',d.read(ref+d.cfg('ent_pos'),12))
                        if all(math.isfinite(v) for v in pos) and math.dist(pos[:2],(2628,1795))<12:
                            nome=d.read(ref+d.cfg('ent_nome'),128).split(b'\0')[0].decode('cp1252',errors='replace')
                            proximos.append(dict(ref=ref,id=d.u32(ref+d.cfg('ent_id')),nome=nome,posicao=pos[:2]))
                    except RuntimeError:continue
            resultado['entidades_proximas']=proximos
            if all('ref' in resultado[f] for f in ('reparar','vender')) or time.monotonic()>=fim:break
            resultado['aguardando_saida']=True
            (ROOT/'build/npcs_mina.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
            time.sleep(2)
    except Exception as e:resultado.update(erro=str(e),traceback=traceback.format_exc())
    finally:
        if d:d.close()
        (ROOT/'build/npcs_mina.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--aguardar',type=int,default=0)
    main(parser.parse_args().aguardar)
