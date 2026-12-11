"""Conferencias transacionais do Favor de Giovanni, independentes da interface."""
import math,re,unicodedata

NPC=(3442.,688.)
CIDADE=(3399.,564.)
TERMES=(2681.,683.)
BASE_SEGURA_TERMES=(2682.,676.)
RAIO_BASE_SEGURA=4.
CUSTO=50000
# Compra real na Lilola: -50.000 e novo pacote de buffs com Mass Bless 4960.
# Mantém os IDs Giovanni para clientes que entregam a outra variante.
EFEITOS=frozenset((8500,8501,9607)) | frozenset(range(4945,4961))

def zona_cidade(pos):return math.dist(pos,CIDADE)<260

def opcao_favor(texto):
    # OCR confunde apenas zeros do preco com a letra O. Mantem nome, moeda,
    # cinco algarismos e todos os outros numeros estritamente conferidos.
    nome=re.sub('[^a-z0-9]','',texto.lower())
    return bool(re.fullmatch(r'favordegiovanni5[0o]{4}oro',nome))

def opcao_gratuita(texto):
    texto=''.join(c for c in unicodedata.normalize('NFKD',texto.lower()) if not unicodedata.combining(c))
    return re.sub('[^a-z0-9]','',texto)=='bendiciondegiovanni'

def pode_usar_cidade(player,mobs,controle,vida_minima=.8):
    if mobs is None or any(math.dist(player['position'],m['position'])<35 for m in mobs if m['hp']>0):return False
    if player['hp']<=0 or player['hp']/player['hp_max']<vida_minima:return False
    return not any(controle.get(k) for k in ('casting','stunned','paralyzed','frozen'))


class RetiradaGiovanni:
    """Decide a retirada a partir de leituras visuais válidas da barra de buffs."""

    def __init__(self):
        self._viu_bencao = False
        self._ausencias = 0
        self._pergaminho_reservado = False

    def observar_bencao(self, visivel):
        """Recebe True, False ou None para uma captura inconclusiva."""
        if self._pergaminho_reservado:
            return False
        if visivel is True:
            self._viu_bencao = True
            self._ausencias = 0
        elif visivel is False and self._viu_bencao:
            self._ausencias += 1
        else:
            self._ausencias = 0
        return self._ausencias >= 3

    def autorizar_pergaminho(self, player, mobs, controle, *,
                             em_termes, em_foco, caca_parada, em_combate, f5_confirmado):
        """Reserva um único uso, que só pode ocorrer na interface em foco."""
        if self._pergaminho_reservado or self._ausencias < 3:
            return False
        if not (em_termes and em_foco and caca_parada and f5_confirmado):
            return False
        if em_combate is not False:
            return False
        distancia = math.dist(player['position'], BASE_SEGURA_TERMES)
        if not math.isfinite(distancia) or distancia > RAIO_BASE_SEGURA:
            return False
        if not pode_usar_cidade(player, mobs, controle):
            return False
        self._pergaminho_reservado = True
        return True

class CompraGiovanni:
    def __init__(self,ouro,efeitos,custo=CUSTO):
        if custo not in (0,CUSTO):raise ValueError('Custo nao permitido para renovacao')
        if ouro<custo:raise ValueError('Saldo insuficiente para Favor de Giovanni')
        if EFEITOS.intersection(efeitos):raise ValueError('Bencao de Giovanni ja ativa; nao repetir compra no teste')
        self.ouro=ouro;self.efeitos=set(efeitos);self.custo=custo

    def conferir(self,ouro,efeitos):
        novos=EFEITOS.intersection(set(efeitos)-self.efeitos)
        if ouro==self.ouro-self.custo and len(novos)==1:return next(iter(novos))
        return None
