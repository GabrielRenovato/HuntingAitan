"""Seleciona só o novo circuito do SweThc, com backup e sem comandar o jogo."""
import json
import os
import shutil
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huntingaitan.configuracao.perfil_hunt import validar


def main():
    path=Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json'
    old=json.loads(path.read_text(encoding='utf-8-sig'))
    changes=dict(patrol_mode='termes_penza_leste',target='penza',base=[2723,723],auto_base=False,
                 radius=50,data_source='native',background_keys=True,renew_giovanni=True,mina_repeat=False)
    updated=dict(old,**changes);validar(updated)
    backup=path.with_name('profile.antes_penza_leste_'+time.strftime('%Y%m%d_%H%M%S')+'.json')
    shutil.copy2(path,backup)
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(updated,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
    print(json.dumps(dict(ok=True,circuito=updated['patrol_mode'],backup=str(backup),alterados=[k for k in changes if old.get(k)!=updated[k]]),ensure_ascii=False))


if __name__=='__main__':main()
