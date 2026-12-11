"""Executa somente o serviço configurado do SweThc, sem iniciar a caça."""
import sys,os,json,threading
from pathlib import Path
from types import SimpleNamespace
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.rotas.operacoes_npc import reparar_e_vender
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
    d=None;r={}
    journal=root/'build/servico_swethc_real.jsonl'
    with journal.open('w',encoding='utf-8') as f:
        def emitir(e):f.write(json.dumps(e,ensure_ascii=False)+'\n');f.flush()
        try:
            d=abrir_leitor(p['client_pid'])
            c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True,reason='')
            r['ok']=reparar_e_vender(d,c,emitir,limite=180)
            r['motivo']=c.reason
        except Exception as exc:r['erro']=str(exc)
        finally:
            if d:d.close()
    (root/'build/servico_swethc_real.json').write_text(json.dumps(r,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':main()
