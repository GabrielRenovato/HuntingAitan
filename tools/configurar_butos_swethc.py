"""Seleciona a rota dos dez Butos no SweThc, mantendo seus atalhos atuais."""
import copy
import json
import os
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from huntingaitan.configuracao.perfil_hunt import validar


if __name__ == '__main__':
    caminho = Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json'
    original = json.loads(caminho.read_text(encoding='utf-8-sig'))
    p = copy.deepcopy(original)
    p.update(patrol_mode='cinzenta_buto_todos', target='buto', base=[2715,1287], radius=50,
             auto_base=False, data_source='native', background_keys=True, renew_giovanni=True, mina_repeat=False)
    p.setdefault('giovanni_safe_points', {}).setdefault('cinzenta_buto_todos', [2641,1394])
    validar(p)
    for campo in ('skills','items','hp_keys','mp_keys','reacoes','buff_keys','heal_key','client_pid','client_hwnd'):
        if p.get(campo) != original.get(campo):
            raise RuntimeError('Configuração existente seria alterada: '+campo)
    copia = caminho.with_name('profile.antes_butos_'+time.strftime('%Y%m%d_%H%M%S')+'.json')
    copia.write_text(json.dumps(original, ensure_ascii=False, indent=2), encoding='utf-8')
    temporario = caminho.with_suffix('.json.tmp')
    temporario.write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8')
    temporario.replace(caminho)
    print(json.dumps(dict(patrol_mode=p['patrol_mode'], backup=str(copia), renovacao=p['renew_giovanni'])))
