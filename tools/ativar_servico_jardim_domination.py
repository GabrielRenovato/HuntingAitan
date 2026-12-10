"""Habilita reparo/venda do Jardim, preservando o restante do perfil."""
import json,os,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from huntingaitan.configuracao.perfil_hunt import validar


def main():
    path=Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json'
    perfil=json.loads(path.read_text(encoding='utf-8-sig'))
    if perfil.get('patrol_mode')!='jardim_aereo':
        raise RuntimeError('O circuito do Domination mudou; perfil preservado.')
    atualizado=dict(perfil,jardim_servico_npc=True);validar(atualizado)
    shutil.copy2(path,path.with_name('profile.antes_servico_jardim_'+time.strftime('%Y%m%d_%H%M%S')+'.json'))
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(atualizado,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
    print(json.dumps(dict(servico_jardim=True,alterados=[k for k in atualizado if atualizado[k]!=perfil.get(k)])))


if __name__=='__main__':main()
