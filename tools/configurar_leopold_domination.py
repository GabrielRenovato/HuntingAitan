"""Seleciona a volta de Leopold no Domination, preservando os atalhos."""
import copy
import json
import os
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from huntingaitan.configuracao.perfil_hunt import validar

def configurar(caminho):
    caminho=Path(caminho);original=json.loads(caminho.read_text(encoding='utf-8-sig'));p=copy.deepcopy(original)
    p.update(patrol_mode='leopold_ancioes',target='qualquer',base=[679,2677],radius=50,auto_base=False,
             data_source='native',background_keys=True,renew_giovanni=False,mina_repeat=False)
    validar(p)
    campos={'patrol_mode','target','base','radius','auto_base','data_source','background_keys','renew_giovanni','mina_repeat'}
    if any(p.get(k)!=v for k,v in original.items() if k not in campos):raise RuntimeError('Configuração de combate seria alterada')
    copia=caminho.with_name('profile.antes_leopold_'+str(time.time_ns())+'.json')
    copia.write_text(json.dumps(original,ensure_ascii=False,indent=2),encoding='utf-8')
    temporario=caminho.with_suffix('.json.tmp');temporario.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8');temporario.replace(caminho)
    return dict(patrol_mode=p['patrol_mode'],centro=p['base'],backup=str(copia))

if __name__=='__main__':
    print(json.dumps(configurar(Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json')))
