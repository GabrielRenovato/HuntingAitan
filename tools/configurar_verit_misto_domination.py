"""Seleciona a rota mista do Domination depois de fechar o painel antigo."""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huntingaitan.configuracao.perfil_hunt import validar


def configurar(path):
    path=Path(path);old=json.loads(path.read_text(encoding='utf-8-sig'))
    changes=dict(patrol_mode='termes_verit_misto',target='verit',base=[2900,727],auto_base=False,
                 radius=50,data_source='native',background_keys=True,renew_giovanni=True,mina_repeat=False)
    updated=dict(old,**changes);validar(updated)
    backup=path.with_name('profile.antes_verit_misto_'+str(time.time_ns())+'.json')
    shutil.copy2(path,backup)
    temp=path.with_suffix('.json.tmp');temp.write_text(json.dumps(updated,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
    return dict(ok=True,circuito=updated['patrol_mode'],backup=str(backup),
                alterados=[k for k in changes if old.get(k)!=updated[k]])


if __name__=='__main__':
    print(json.dumps(configurar(Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json'),ensure_ascii=False))
