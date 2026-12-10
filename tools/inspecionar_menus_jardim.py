"""Observa os painéis candidatos do Domination pela memória, sem enviar comandos."""
import argparse
import json
import os
import struct
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def observar(segundos=5):
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    perfil = json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8-sig'))
    destino = ROOT/'build/inspecao_menus_jardim.json'
    resultado = dict(inicio=time.time(), somente_leitura=True, amostras=[])
    d = None
    try:
        d = abrir_leitor(perfil['client_pid'])
        if d.sha256 != 'e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3':
            raise RuntimeError('Versão diferente da análise estática')
        p = d.snapshot()['player']
        if p['name'] != 'Domination':
            raise RuntimeError('O perfil não aponta para Domination')
        resultado.update(pid=d.pid, hwnd=d.hwnd, posicao=p['position'])
        inicio = time.monotonic()
        while time.monotonic()-inicio < segundos:
            cena = d.cena_validada()
            amostra = dict(t=round(time.monotonic()-inicio, 3), cena=cena, paineis={},
                           dg=d.u32(cena+0xd8a44), dificuldade=d.u32(cena+0xd8a48))
            for nome, off in [('dialogo', 0x69c), ('dg_selecao', 0xe56cc), ('dg_lista', 0xe56d0),
                              ('hellmod', 0xe577c), ('hellmod_lista', 0xe5780),
                              ('indun',0xc9c1c),('indun_entrar',0xc9c34),('indun_dificil',0xd8a50),
                              ('indun_elite',0xd8a54),('grupo',0xd8a70),('grupo_ok',0xd8a74),('passe',0xedae0)]:
                try:
                    ptr = d.u32(cena+off)
                    if not ptr:
                        amostra['paineis'][nome] = None
                        continue
                    raw = d.read(ptr, 0x220)
                    amostra['paineis'][nome] = dict(ptr=ptr, visivel=raw[0x29],
                        recurso=hex(struct.unpack_from('<I', raw, 0x34)[0]),
                        geometria=struct.unpack_from('<4f', raw, 0x5c),
                        indice=struct.unpack_from('<i', raw, 0x1d8)[0],
                        tipo_dialogo=hex(struct.unpack_from('<I', raw, 0x1c0)[0]))
                except RuntimeError as exc:
                    amostra['paineis'][nome] = dict(erro=str(exc))
            resultado['amostras'].append(amostra)
            time.sleep(.2)
    except Exception as exc:
        resultado['erro'] = str(exc)
    finally:
        if d:
            d.close()
        resultado['fim'] = time.time()
        destino.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--segundos', type=float, default=5)
    observar(p.parse_args().segundos)
