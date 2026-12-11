"""Habilita só a repetição da Mina do SweThc, com backup do perfil."""
import json,os,shutil,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from huntingaitan.configuracao.perfil_hunt import validar


def main():
    path=Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json'
    perfil=json.loads(path.read_text(encoding='utf-8-sig'))
    if perfil.get('patrol_mode')!='mina_lenfer':raise RuntimeError('O circuito do SweThc mudou; perfil preservado.')
    atualizado=dict(perfil,mina_repeat=True);validar(atualizado)
    shutil.copy2(path,path.with_name('profile.antes_repeticao_mina_'+time.strftime('%Y%m%d_%H%M%S')+'.json'))
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(atualizado,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
    print(json.dumps(dict(repetir_mina=True,alterados=[k for k in atualizado if atualizado[k]!=perfil.get(k)])))


if __name__=='__main__':main()
