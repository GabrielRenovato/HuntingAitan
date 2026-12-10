"""Mapeia Verits próximos de 2749/876, sem os sete do leste; não controla o jogo."""
import argparse
import json
import math
from pathlib import Path
from mapear_verit_termes import extrair
from validar_circuito_termes import validar

REFERENCIA = (2749, 876)
RAIO_GRUPO = 100


def gerar(pasta):
    cadastro = extrair(pasta)
    arquivo_leste = Path(__file__).resolve().parents[1]/'huntingaitan/dados/circuito_termes_verit_leste.json'
    excluidos = {p['id'] for p in json.loads(arquivo_leste.read_text(encoding='utf-8'))['pontos']}
    restantes = [(p['ponto'], (p['x'], p['y'])) for p in cadastro['pontos']
                 if p['ponto'] not in excluidos and math.dist((p['x'], p['y']), REFERENCIA) <= RAIO_GRUPO]
    if len(restantes) != 8 or len(excluidos) != 7:
        raise ValueError('O cadastro mudou: reconfira o grupo oeste e os sete Verits excluídos')
    ordem = []
    while restantes:
        proximo = min(restantes, key=lambda v: (math.dist(ordem[-1][1] if ordem else REFERENCIA, v[1]), v[0]))
        ordem.append(proximo)
        restantes.remove(proximo)
    mudou = True
    while mudou:
        mudou = False
        for i in range(1, len(ordem)-1):
            for j in range(i+1, len(ordem)):
                a,b,c,d = ordem[i-1][1],ordem[i][1],ordem[j][1],ordem[(j+1)%len(ordem)][1]
                if math.dist(a,c)+math.dist(b,d)+.001 < math.dist(a,b)+math.dist(c,d):
                    ordem[i:j+1] = reversed(ordem[i:j+1])
                    mudou = True
    plano = validar(pasta, ordem, 'Verit Mutante', True)
    plano.update(fechado=True, registro_mob=cadastro['registro'], referencia=REFERENCIA,
                 raio_grupo=RAIO_GRUPO, excluidos_leste=sorted(excluidos), grupo='verits_oeste')
    plano['fontes'].update({n:h for n,h in cadastro['fontes'].items() if n.startswith('UI/')})
    return plano


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args()
    plano=gerar(args.game_dir)
    Path(args.out).write_text(json.dumps(plano,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(pontos=len(plano['pontos']),ordem=[p['id'] for p in plano['pontos']],
                         trechos=len(plano['trechos']),excluidos=plano['excluidos_leste'])))
