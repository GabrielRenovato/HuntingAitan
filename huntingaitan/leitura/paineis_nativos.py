"""Contratos de painéis do cliente multi, independentes de captura de tela."""
import struct

from huntingaitan.leitura.contrato_cliente import HASH_MULTI, com_paineis  # noqa: F401
# controle: painel na cena, recurso do painel, controle na cena, rotina, argumento.
CONTROLES = {
    0x3c18: (0xc9c1c, 0x3c01, 0xd8a50, 'ctl_dificuldade', 0x3c18),
    0x3c19: (0xc9c1c, 0x3c01, 0xd8a54, 'ctl_dificuldade', 0x3c19),
    0x3c04: (0xc9c1c, 0x3c01, 0xc9c34, 'ctl_entrar', 0),
    0x45a9: (0xd8a70, 0x45a1, 0xd8a74, 'ctl_grupo', 0x45a9),
    0x7578: (0xedae0, 0x7579, None, 'ctl_passe', None),
}
# Rotina -> RVA por versao em contrato_cliente.RVAS.
ASSINATURAS = {'ctl_dificuldade': '558bec8b4508', 'ctl_entrar': '558bec83ec1c',
               'ctl_grupo': '558bec83ec1c', 'ctl_passe': '568bf18b8ee0da0e00'}


def _painel(dados, cena, offset, recurso):
    ptr = dados.u32(cena+offset)
    if not ptr:
        return None
    if not 0x10000 <= ptr < 0xffff0000:
        raise RuntimeError('Ponteiro de painel inválido')
    raw = dados.read(ptr, 0x38)
    if struct.unpack_from('<I', raw, 0x34)[0] != recurso:
        raise RuntimeError('Identidade do painel nativo mudou')
    return dict(ptr=ptr, visivel=raw[0x29] == 1)


def controle_visivel(dados, controle, dungeon=5):
    if dungeon not in (4,5):return None
    if not com_paineis(dados):
        return None
    poff, recurso, coff, _, _ = CONTROLES[controle]
    cena = dados.cena_validada()
    painel = _painel(dados, cena, poff, recurso)
    if not painel or not painel['visivel']:
        return None
    botao = _painel(dados, cena, coff, controle) if coff is not None else None
    if coff is not None and (not botao or not botao['visivel']):
        return None
    if controle != 0x7578 and dados.u32(cena+0xd8a44) != dungeon:
        return None  # Dun.bin: primeira Mina=4; Jardim=5. Padrão preservado.
    if dados.cena_validada() != cena or dados.u32(cena+poff) != painel['ptr']:
        raise RuntimeError('Cena mudou durante a leitura do menu')
    return dict(cena=cena, painel=painel['ptr'], botao=botao['ptr'] if botao else 0, controle=controle)


def estado_jardim(dados):
    return estado_dungeon(dados,5)


def estado_mina(dados):
    return estado_dungeon(dados,4)


def estado_dungeon(dados,dungeon):
    if not com_paineis(dados):
        return None
    cena = dados.cena_validada()
    if dungeon not in (4,5) or dados.u32(cena+0xd8a44) != dungeon:
        return None
    grupo = controle_visivel(dados, 0x45a9,dungeon)
    if grupo:
        return dict(fase='grupo', dificuldade=dados.u32(cena+0xd8a48), controle=grupo)
    entrar = controle_visivel(dados, 0x3c04,dungeon)
    if entrar:
        return dict(fase='dificuldade', dificuldade=dados.u32(cena+0xd8a48), controle=entrar)
    return None


def avisos_ausentes(dados):
    """Dispensa buscas visuais redundantes só com ausência atual comprovada."""
    if not com_paineis(dados):return frozenset()
    from huntingaitan.leitura.modal_cte import localizar_cte
    try:
        cena=dados.cena_validada();ausentes=set()
        if controle_visivel(dados,0x7578) is None:ausentes.add('season_pass')
        if localizar_cte(dados) is None:ausentes.add('cte_elter')
        if dados.cena_validada()!=cena:return frozenset()
        return frozenset(ausentes)
    except RuntimeError:
        # Leitura inválida/teleporte não é prova de painel fechado.
        return frozenset()
