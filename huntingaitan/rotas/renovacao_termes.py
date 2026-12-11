"""Contexto de renovação por cliente, preservando o circuito e o setor da saída."""
import json
import math
import os
from pathlib import Path

BASE_MIRZA_CINZAS = (3004.,1154.)
BASE_CINCO_CROSHUS = (2641.,1394.)
PASSAGEM_VERITS=(2821.,854.)

def acesso_retomada(profile,position):
    if profile['patrol_mode'] in ('termes_verit','termes_verit_leste','termes_verit_oeste','termes_verit_misto') and not dentro_circuito(profile['patrol_mode'],position):
        return (PASSAGEM_VERITS,)
    return ()
BASES_CINZAS = {'cinzenta_croshu_trio':BASE_CINCO_CROSHUS,'cinzenta_croshu_perto':BASE_CINCO_CROSHUS,'cinzenta_croshu_sul':BASE_MIRZA_CINZAS,'cinzenta_buto_todos':BASE_CINCO_CROSHUS}
MODOS_CINZAS = frozenset(BASES_CINZAS)
MODOS = frozenset(('termes_penza','termes_penza_leste', 'termes_verit', 'termes_verit_leste', 'termes_verit_oeste','termes_verit_misto')) | MODOS_CINZAS

def base_segura(profile):
    from huntingaitan.rotas.renovacao_giovanni import BASE_SEGURA_TERMES
    mode=profile.get('patrol_mode','termes_penza')
    if mode=='mina_lenfer':
        from huntingaitan.rotas.entrada_mina import SAVE_MINA
        return SAVE_MINA
    if mode=='jardim_aereo':
        from huntingaitan.rotas.entrada_jardim import PORTAL
        return PORTAL
    if mode not in MODOS_CINZAS:return BASE_SEGURA_TERMES
    point=profile.get('giovanni_safe_points',{}).get(mode)
    if not isinstance(point,(list,tuple)) or len(point)!=2 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=9999 for v in point):
        raise ValueError('Configure a base segura X/Y para este circuito da Floresta Cinzenta.')
    return tuple(point)

def caminho_contexto(pid):
    return Path(os.environ.get('AIKA_DATA_DIR', '.')) / 'app_sessions' / ('renovacao_contexto_' + str(pid) + '.json')

def base_retomada(profile):
    """Base válida do perfil ou entrada cadastrada do circuito atual, sem outro cliente."""
    mode=profile['patrol_mode']
    if dentro_circuito(mode,profile['base']):return tuple(profile['base'])
    from huntingaitan.rotas.circuito_termes import plano
    from huntingaitan.rotas.circuito_penza_leste import plano_penza_leste
    from huntingaitan.rotas.circuito_verit import plano_verit
    from huntingaitan.rotas.circuito_verit_leste import plano_leste
    from huntingaitan.rotas.circuito_verit_oeste import plano_oeste
    from huntingaitan.rotas.circuito_verit_misto import plano_misto
    from huntingaitan.rotas.circuito_cinzas import plano_cinzas
    from huntingaitan.rotas.circuito_cinzas_perto import plano_cinzas_perto
    from huntingaitan.rotas.circuito_cinzas_sul import plano_cinzas_sul
    from huntingaitan.rotas.circuito_butos import plano_butos
    carregar={'termes_penza':plano,'termes_penza_leste':plano_penza_leste,
              'termes_verit':plano_verit,'termes_verit_leste':plano_leste,
              'termes_verit_oeste':plano_oeste,'termes_verit_misto':plano_misto,'cinzenta_croshu_trio':plano_cinzas,'cinzenta_croshu_perto':plano_cinzas_perto,
              'cinzenta_croshu_sul':plano_cinzas_sul,'cinzenta_buto_todos':plano_butos}.get(mode)
    if carregar is None:raise RuntimeError('Circuito sem ponto de retomada cadastrado')
    pontos=[tuple(p['pos']) for p in carregar()['pontos'] if dentro_circuito(mode,p['pos'])]
    if not pontos:raise RuntimeError('Circuito sem ponto de retomada válido')
    return min(pontos,key=lambda p:math.dist(p,base_segura(profile)))

def dentro_circuito(mode, position):
    from huntingaitan.rotas.circuito_penza_leste import dentro_penza_leste
    from huntingaitan.rotas.circuito_termes import dentro_regiao
    from huntingaitan.rotas.circuito_verit import dentro_verit
    from huntingaitan.rotas.circuito_verit_leste import dentro_leste
    from huntingaitan.rotas.circuito_verit_oeste import dentro_oeste
    from huntingaitan.rotas.circuito_verit_misto import dentro_misto
    from huntingaitan.rotas.circuito_cinzas import dentro_cinzas
    from huntingaitan.rotas.circuito_cinzas_perto import dentro_cinzas_perto
    from huntingaitan.rotas.circuito_cinzas_sul import dentro_cinzas_sul
    from huntingaitan.rotas.circuito_butos import dentro_butos
    rule = {'termes_penza': dentro_regiao,'termes_penza_leste':dentro_penza_leste, 'termes_verit': dentro_verit, 'termes_verit_leste': dentro_leste,'termes_verit_oeste':dentro_oeste,'termes_verit_misto':dentro_misto,'cinzenta_croshu_trio':dentro_cinzas,'cinzenta_croshu_perto':dentro_cinzas_perto,'cinzenta_croshu_sul':dentro_cinzas_sul,'cinzenta_buto_todos':dentro_butos}.get(mode)
    return bool(rule and len(position) == 2 and all(math.isfinite(v) for v in position) and rule(position))

def registrar_saida(profile, control, position, base, pid):
    if not dentro_circuito(profile['patrol_mode'], position):
        raise RuntimeError('Ponto de retomada fora do circuito selecionado; renovação não iniciada.')
    context = dict(mode=profile['patrol_mode'], hwnd=profile['client_hwnd'], position=list(position), base=list(base))
    control.giovanni_resume_context = context
    path = caminho_contexto(pid)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(context), encoding='utf-8')
    temporary.replace(path)
    return context

def origem_retomada(profile, control, pid):
    context = getattr(control, 'giovanni_resume_context', None)
    path = caminho_contexto(pid)
    if context is None and path.exists():
        context = json.loads(path.read_text(encoding='utf-8'))
    if context and context.get('mode') == profile['patrol_mode'] and context.get('hwnd') == profile['client_hwnd']:
        position = context['position']
    else:
        position = profile['base']
        # Sem contexto após reconectar, a base de outra rota não é destino.
        # Contexto existente incompatível continua sendo recusado; não migra
        # posição entre clientes nem mascara um registro de saída inválido.
        if context is None and not dentro_circuito(profile['patrol_mode'],position):
            position=base_retomada(profile)
    if not dentro_circuito(profile['patrol_mode'], position):
        raise RuntimeError('Setor de retomada não corresponde ao circuito selecionado; caça permanece parada.')
    return tuple(position)
