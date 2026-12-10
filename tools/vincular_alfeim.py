"""Atualiza só PID/HWND do perfil Alfeim usando nome lido do cliente."""
import sys,os,json,shutil,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
from huntingaitan.leitura.clientes import listar_clientes
from huntingaitan.configuracao.perfil_hunt import validar
clientes=listar_clientes()
encontrados=[c for c in clientes if c.get('ready') and (c.get('name') or '').casefold()=='alfeim']
r=dict(encontrados=encontrados,vinculado=False)
if len(encontrados)==1:
    caminho=Path(os.environ['APPDATA'])/'HuntingAitan-alfeim/profile.json'
    p=json.loads(caminho.read_text(encoding='utf-8'))
    shutil.copy2(caminho,caminho.with_name('profile.antes_abertura_'+time.strftime('%Y%m%d_%H%M%S')+'.json'))
    p.update(client_pid=encontrados[0]['pid'],client_hwnd=encontrados[0]['hwnd'])
    validar(p)
    caminho.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
    r['vinculado']=True
(root/'build/vinculo_alfeim.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(r,ensure_ascii=False))
