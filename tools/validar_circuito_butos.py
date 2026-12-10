"""Gera volta dos dez Butos cadastrados e valida retiradas sem controlar o jogo."""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path
from validar_circuito_termes import validar
from huntingaitan.rotas.retirada_cinzas import carregar_grade, caminho_retirada

BASE = (2641, 1394)


def gerar(pasta):
    raiz = Path(pasta)
    bruto = (raiz/'UI/MN.bin').read_bytes()
    nomes = bytes((v-i)%256 for i, v in enumerate(bruto))
    posicoes = (raiz/'UI/MobPos.bin').read_bytes()
    ids = [i for i in range(4096) if nomes[i*128:(i+1)*128].split(b'\0')[0].decode('cp1252') == 'Buto Mutante']
    if len(ids) != 1:
        raise ValueError('Identidade de Buto Mutante ausente ou ambígua')
    id_ = ids[0]
    reg = posicoes[id_*416:(id_+1)*416]
    if struct.unpack_from('<I', reg)[0] != id_:
        raise ValueError('Registro de Buto divergente')
    cadastro = [(i+1, struct.unpack_from('<2i', reg, 16+i*8)) for i in range(50)
                if struct.unpack_from('<2i', reg, 16+i*8) != (0, 0)]
    if not cadastro or any(not (2560 <= p[0] <= 3070 and 1024 <= p[1] <= 1534) for _, p in cadastro):
        raise ValueError('Cadastro fora da Floresta Cinzenta')
    restantes = cadastro[1:]
    ordem = cadastro[:1]
    while restantes:
        proximo = min(restantes, key=lambda v: (math.dist(ordem[-1][1], v[1]), v[0]))
        ordem.append(proximo)
        restantes.remove(proximo)
    # Remove cruzamentos da ordem; a passagem de cada trecho é calculada na grade.
    mudou = True
    while mudou:
        mudou = False
        for i in range(1, len(ordem)-1):
            for j in range(i+1, len(ordem)):
                a, b, c, d = ordem[i-1][1], ordem[i][1], ordem[j][1], ordem[(j+1)%len(ordem)][1]
                if math.dist(a, c)+math.dist(b, d)+.001 < math.dist(a, b)+math.dist(c, d):
                    ordem[i:j+1] = reversed(ordem[i:j+1])
                    mudou = True
    plano = validar(pasta, ordem, 'Buto Mutante', True)
    grade = carregar_grade(pasta, [p for _, p in cadastro]+[BASE])
    retiradas = [dict(de=i, caminho=caminho_retirada(grade, p, BASE)) for i, p in cadastro]
    plano.update(fechado=True, registro_mob=id_, mapa='Floresta Cinzenta', grupo='todos_butos',
                 total_cadastro=len(cadastro), base_segura=BASE, retiradas=retiradas)
    plano['fontes'].update({'UI/MN.bin': hashlib.sha256(bruto).hexdigest(),
                           'UI/MobPos.bin': hashlib.sha256(posicoes).hexdigest()})
    return plano


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game-dir', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args()
    d = gerar(a.game_dir)
    Path(a.out).write_text(json.dumps(d, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(pontos=len(d['pontos']), ordem=[v['id'] for v in d['pontos']],
                         trechos=len(d['trechos']), retiradas=len(d['retiradas']), base=d['base_segura'])))
