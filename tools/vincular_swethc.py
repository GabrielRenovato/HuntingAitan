"""Vincula o perfil salvo ao SweThc atual sem alterar combate ou rota."""
import json
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from huntingaitan.leitura.clientes import listar_clientes
from huntingaitan.configuracao.perfil_hunt import validar


def main():
    clientes = listar_clientes()
    encontrados = [c for c in clientes if c.get('ready') and (c.get('name') or '').casefold() == 'swethc']
    resultado = dict(encontrados=encontrados, vinculado=False, clientes=clientes)
    if len(encontrados) == 1:
        caminho = Path(os.environ['APPDATA']) / 'HuntingAitan-SweThc/profile.json'
        perfil = json.loads(caminho.read_text(encoding='utf-8-sig'))
        atual = encontrados[0]
        if (perfil.get('client_pid'), perfil.get('client_hwnd')) != (atual['pid'], atual['hwnd']):
            shutil.copy2(caminho, caminho.with_name('profile.antes_abertura_' + time.strftime('%Y%m%d_%H%M%S') + '.json'))
            perfil.update(client_pid=atual['pid'], client_hwnd=atual['hwnd'])
            validar(perfil)
            temporario = caminho.with_suffix('.tmp')
            temporario.write_text(json.dumps(perfil, ensure_ascii=False, indent=2), encoding='utf-8')
            temporario.replace(caminho)
        resultado['vinculado'] = True
    (ROOT / 'build/vinculo_swethc.json').write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(resultado, ensure_ascii=True))
    return 0 if resultado['vinculado'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
