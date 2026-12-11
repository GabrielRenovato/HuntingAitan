"""Vincula um perfil independente ao personagem conectado, sem iniciar caça."""
import argparse,copy,json,os,re,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from huntingaitan.leitura.clientes import listar_clientes
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar


def main(name):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}',name):raise ValueError('Nome de personagem inválido')
    clients=listar_clientes()
    found=[c for c in clients if c.get('ready') and str(c.get('name','')).casefold()==name.casefold()]
    report=ROOT/'build'/('vinculo_'+name.casefold()+'.json');report.parent.mkdir(exist_ok=True)
    if len(found)!=1:
        result=dict(ok=False,requested=name,clients=clients,error='Personagem não encontrado de forma única entre os clientes conectados')
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=True));return 1
    client=found[0];folder=Path(os.environ['APPDATA'])/('HuntingAitan-'+client['name']);path=folder/'profile.json'
    created=not path.exists()
    if created:
        profile=copy.deepcopy(DEFAULT)
        # Novo personagem recebe seu próprio painel, sem copiar atalhos de
        # outra classe. Nenhum motor é iniciado pela abertura deste perfil.
        profile.update(background_keys=True,buffs_enabled=False,extra_buffs_enabled=False,f3_enabled=False,heal_enabled=False,
                       hp_keys=['','',''],mp_keys=['','',''],base=[round(v) for v in client['position']],buff_keys=['']*5)
        for skill in profile['skills']:skill.update(enabled=False,key='')
    else:profile=json.loads(path.read_text(encoding='utf-8-sig'))
    profile.update(client_pid=client['pid'],client_hwnd=client['hwnd']);profile=validar(profile)
    folder.mkdir(parents=True,exist_ok=True)
    if path.exists():shutil.copy2(path,path.with_name('profile.antes_abertura_'+time.strftime('%Y%m%d_%H%M%S')+'.json'))
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(profile,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
    result=dict(ok=True,name=client['name'],client_pid=client['pid'],client_hwnd=client['hwnd'],profile=str(folder),created=created)
    report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=True));return 0


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--name',required=True);args=p.parse_args();raise SystemExit(main(args.name))
