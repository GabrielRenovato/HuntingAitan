"""Enderecos de codigo e dados do AIKACL.exe por versao (SHA-256), como RVA da imagem.

O cliente de 25/11/2026 (28e70cce...) moveu rotinas e globais; offsets de estrutura
(cena, painel, movimento, entidade) continuaram iguais. Cada RVA novo foi achado pela
mesma assinatura de bytes e pelo mesmo uso (globais, offsets e chamadas) da versao
anterior, e os offsets de cena e o vtable do movimento foram conferidos no jogo aberto.
"""

HASH_ORIGINAL = 'a378297211a51bd0032975b2263c78b962a3a734caf5705a80319d129d246a3b'
HASH_MULTI = 'e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3'
HASH_2511 = '28e70ccec05bbb1c9399d5af354ce0d7b19e186b33ed4ae232d28fcdebc4b703'

_ANTIGO = dict(
    camera=0x1b46a0, selecionar=0x109f60, habilidade=0xee0d0, focar=0x107270,
    acao_cena=0x10f720, movimento=0x7d820, vt_movimento=0x32bb34, reviver=0xe60d0,
    reviver_modo1=0x2e267d4, reviver_modo2=0x2e267c4, cena_ativa=0x2b9b148,
    contexto=0x2b9b1e0, itens=0x159a290, cte_cancelar=0,
    # Grade de colisao do mapa (navegacao_grade): origem, ponteiro de alturas, flags.
    grade_origem=0x2e2c3b4, grade_alturas=0x3c5bc8, grade_flags=0x78b2f0,
    # Rotinas dos controles de interface (paineis_nativos.CONTROLES).
    ctl_dificuldade=0x132010, ctl_entrar=0x131e50, ctl_grupo=0xd4c20, ctl_passe=0x14d4c0,
    relogio=0,  # trava de habilidade nao mapeada nesta versao
)

RVAS = {
    HASH_ORIGINAL: _ANTIGO,
    HASH_MULTI: dict(_ANTIGO, cte_cancelar=0x1b09a0),
    HASH_2511: dict(
        camera=0x1b48b0, selecionar=0x10a0c0, habilidade=0xee220, focar=0x1073d0,
        acao_cena=0x10f8a0, movimento=0x7d980, vt_movimento=0x32be74, reviver=0xe6220,
        reviver_modo1=0x2e2b3f4, reviver_modo2=0x2e2b3e4, cena_ativa=0x2b9fdd4,
        contexto=0x2b9fe08, itens=0x159eec0, cte_cancelar=0x1b0bb0,
        grade_origem=0x2e30fd4, grade_alturas=0x3c6bc8, grade_flags=0x78c2f0,
        ctl_dificuldade=0x132160, ctl_entrar=0x131fa0, ctl_grupo=0xd4da0, ctl_passe=0x14d670,
        # Relogio do cliente: [[relogio]+0x84] em ms. A rotina de habilidade (0x4f1de0)
        # recusa o pedido antes de 500 ms desde [cena+0xd8dc0], que o ataque normal
        # automatico (0x555dd0) e cada habilidade (0x4ee6c0) regravam.
        relogio=0x2e2b0bc,
    ),
}

# Paineis de dungeon, CTE e modal de morte foram validados no multi e no de 25/11.
HASHES_PAINEIS = frozenset({HASH_MULTI, HASH_2511})


def rvas(sha256):
    try:
        return RVAS[sha256]
    except KeyError:
        raise RuntimeError('Cliente sem contrato validado') from None


def rvas_de(dados):
    """RVAs do cliente lido; sem hash (leitores simulados nos testes) vale o multi.
    O DadosInternos real sempre tem sha256 e um hash desconhecido e recusado."""
    sha = getattr(dados, 'sha256', None)
    return rvas(sha) if isinstance(sha, str) else RVAS[HASH_MULTI]


def com_paineis(dados):
    return getattr(dados, 'sha256', None) in HASHES_PAINEIS
