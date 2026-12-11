"""Alterna trajetos entre pontos sem variar combate, retirada ou renovação."""
import math

MODOS = frozenset(('leopold_ancioes', 'termes_verit', 'termes_verit_leste',
                  'termes_verit_oeste', 'termes_verit_misto', 'termes_penza',
                  'termes_penza_leste', 'cinzenta_buto_todos', 'cinzenta_croshu_trio', 'cinzenta_croshu_perto',
                  'cinzenta_croshu_sul', 'ungor_croshu', 'ungor_plantas'))


def variacao_no_circuito(perfil, circuito, chave, pos, regiao, percurso=None):
    if (not perfil.get('alternate_paths', False) or not perfil.get('background_keys')
            or perfil.get('patrol_mode') not in MODOS or percurso is not None
            or circuito is None or chave[0] != 'circuito' or not regiao(pos)):
        return None
    trecho = circuito.trechos[circuito.trecho]
    return tuple(trecho['caminho'][-1]), (perfil['patrol_mode'], circuito.trecho, circuito.voltas)


def comprimento(rota):
    return sum(math.dist(a, b) for a, b in zip(rota, rota[1:]))


class CaminhosAlternados:
    def __init__(self):
        self.chave = None
        self.mapa = None
        self.via = None
        self.tentado = False
        self.concluido = False
        self.origem = self.fim = None
        self.variante = 'normal'

    def concluiu_etapa(self, pos, chave):
        if self.chave != chave or self.via is None or self.concluido:
            return False
        # Uma luta pode empurrar o jogador para além da passagem escolhida.
        # Não anda para trás só para tocar exatamente no ponto intermediário.
        dx, dy = self.fim[0] - self.origem[0], self.fim[1] - self.origem[1]
        distancia = math.hypot(dx, dy)
        passou = distancia > 0 and ((pos[0] - self.via[0]) * dx + (pos[1] - self.via[1]) * dy) / distancia > 2
        if math.dist(pos, self.via) <= 1.5 or passou:
            self.concluido = True
            return True
        return False

    def caminho(self, grade, inicio, destino, chave, **opcoes):
        mapa = (grade.mapa, grade.origem)
        if chave != self.chave or mapa != self.mapa:
            self.__init__()
            self.chave, self.mapa = chave, mapa
        self.concluiu_etapa(inicio, chave)
        normal = grade.caminho(inicio, destino, **opcoes)
        # A primeira volta serve de referência; revisitas ímpares procuram
        # outra passagem. Uma grade parcial não inventa desvio fora dela.
        if not normal or chave[-1] % 2 == 0 or self.concluido:
            return normal
        if self.via is not None:
            ate_via = grade.caminho(inicio, self.via, alcance=0, limite=opcoes.get('limite'), max_nos=1200)
            depois = grade.caminho(self.via, destino, alcance=opcoes.get('alcance', 0), limite=opcoes.get('limite'), max_nos=1200) if ate_via else None
            if (depois and not set(ate_via[:-1]).intersection(depois[1:])
                    and comprimento(ate_via) + comprimento(depois) <= comprimento(normal) * 1.25 + 2):
                self.variante = 'alternativo'
                return ate_via
            self.concluido = True
            self.variante = 'normal'
            return normal
        if self.tentado or grade.indice(grade.celula(destino)) is None:
            return normal
        self.tentado = True
        tamanho = comprimento(normal)
        dx, dy = destino[0] - inicio[0], destino[1] - inicio[1]
        distancia = math.hypot(dx, dy)
        if tamanho < 8 or distancia < 6:
            return normal
        meio = normal[len(normal) // 2]
        lado = 1 if (chave[-1] // 2 + chave[-2]) % 2 == 0 else -1
        candidato = grade.mundo(grade.celula((meio[0] - dy / distancia * 3.5 * lado,
                                             meio[1] + dx / distancia * 3.5 * lado)))
        limite = opcoes.get('limite')
        if not grade.livre(grade.celula(candidato)):
            return normal
        if limite and not (limite(candidato) if callable(limite) else math.dist(candidato, limite[0]) <= limite[1]):
            return normal
        if min(math.dist(candidato, p) for p in normal) < 2:
            return normal
        ate_via = grade.caminho(inicio, candidato, alcance=0, limite=limite, max_nos=1200)
        if not ate_via:
            return normal
        depois = grade.caminho(candidato, destino, alcance=opcoes.get('alcance', 0), limite=limite, max_nos=1200)
        if (not depois or set(ate_via[:-1]).intersection(depois[1:])
                or comprimento(ate_via) + comprimento(depois) > tamanho * 1.25 + 2):
            return normal
        self.via = candidato
        self.origem, self.fim = tuple(inicio), tuple(destino)
        self.variante = 'alternativo'
        return ate_via
