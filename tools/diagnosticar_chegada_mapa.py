"""Sonda somente leitura: identidade, posição e grade dos clientes configurados."""
import json,os,sys,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.rotas.navegacao_grade import ler_grade


def sondar(nome):
    d=None
    try:
        p=json.loads((Path(os.environ['APPDATA'])/('HuntingAitan-'+nome)/'profile.json').read_text(encoding='utf-8'))
        d=DadosInternos(dict(hwnd=p['client_hwnd'],pid=p['client_pid'],caminho='AIKACL-multiinstancia-teste.exe'))
        s=d.snapshot()['player'];g=ler_grade(d,s['position'])
        return dict(perfil=nome,pid=d.pid,personagem=s['name'],position=s['position'],patrol_mode=p['patrol_mode'],mapa=g.mapa,origem_grade=g.origem)
    except Exception as e:return dict(perfil=nome,error=str(e))
    finally:
        if d:d.close()


if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        resultado=list(executor.map(sondar,('Domination','ErzaSama','SweThc','alfeim')))
    Path(sys.argv[1]).write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
