"""Chegada pelo mesmo executor da volta da bênção, seguida pela caça."""
import hashlib
import importlib
import math
from functools import lru_cache
from pathlib import Path
from huntingaitan.rotas.recuperacao_morte import PLANOS as PLANOS_CIRCUITOS
from huntingaitan.rotas.retomada_morte import RotaRetomada
from huntingaitan.rotas.navegacao_grade import ler_grade

PLANOS=dict(PLANOS_CIRCUITOS,buto_trio=('circuito_butos','plano_butos'))
# Leitura dos quatro clientes em 08/12: S01 é o arquivo de terreno; o
# identificador da cena de campo é 30005, não o índice 1 do arquivo local.
MAPA_CAMPO=30005


@lru_cache(maxsize=None)
def plano_do_modo(modo):
    modulo,funcao=PLANOS[modo]
    return getattr(importlib.import_module('huntingaitan.rotas.'+modulo),funcao)()


def grupo_mapa(modo):return 'cinzenta' if modo=='buto_trio' else modo.split('_',1)[0]


@lru_cache(maxsize=None)
def setores_mapa(modo):
    # A identidade S01 é compartilhada; confere também os setores cadastrados
    # da família do circuito para distinguir Termes, Cinzas, Ungor e Leopold.
    return frozenset((math.floor(p['pos'][0]/512),math.floor(p['pos'][1]/512))
        for outro in PLANOS if grupo_mapa(outro)==grupo_mapa(modo)
        for p in plano_do_modo(outro)['pontos'])


def no_mapa(modo,pos,mapa):
    return bool(mapa==MAPA_CAMPO and len(pos)==2 and all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in pos)
        and (math.floor(pos[0]/512),math.floor(pos[1]/512)) in setores_mapa(modo))


def regiao_do_modo(modo,pos):
    if modo=='buto_trio':return math.dist(pos,(2711,1292))<=35
    from huntingaitan.combate.hunt_native import REGRAS_AREA
    return REGRAS_AREA[modo](dict(position=pos),dict(position=pos))


def ponto_inicial(perfil,*,control=None,pid=None):
    modo=perfil['patrol_mode'];base=perfil.get('base')
    if pid is not None:
        from types import SimpleNamespace
        from huntingaitan.rotas.renovacao_termes import MODOS,origem_retomada
        if modo in MODOS:return origem_retomada(perfil,control or SimpleNamespace(),pid)
    if not perfil.get('auto_base') and base and regiao_do_modo(modo,base):return tuple(base)
    return tuple(plano_do_modo(modo)['pontos'][0]['pos'])


class RotaChegada(RotaRetomada):
    nome='ponto inicial da caça'
    retomada_apos_morte=False
    chegada_ao_circuito=True

    def __init__(self,pasta,pos,destino,modo,cliente,cena,*,via=()):
        self.modo=modo;self.cliente=cliente;self.cena=cena
        super().__init__(pasta,pos,destino,via=via,regiao=lambda p:regiao_do_modo(modo,p))
        self.cliente=cliente;self.cena=cena

    def chegou(self,pos):return math.dist(pos,self.portal)<=8 and regiao_do_modo(self.modo,pos)

    def validar_cena(self,dados):
        if (dados.pid,dados.hwnd)!=self.cliente or dados.cena_validada()!=self.cena or dados.u32(self.cena+0x38)!=MAPA_CAMPO:
            raise RuntimeError('Cliente ou mapa mudou durante a chegada ao circuito; caminhada interrompida')


def preparar_chegada(perfil,criar_leitor,*,control=None):
    modo=perfil.get('patrol_mode')
    if modo not in PLANOS:return None
    d=criar_leitor()
    try:
        player=d.snapshot()['player'];pos=player['position']
        if player['hp']<=0 or regiao_do_modo(modo,pos):return None
        if perfil.get('client_pid') and (d.pid,d.hwnd)!=(perfil['client_pid'],perfil['client_hwnd']):
            raise RuntimeError('Cliente de chegada não corresponde ao personagem selecionado')
        cena=d.cena_validada();grade=ler_grade(d,pos)
        if not no_mapa(modo,pos,grade.mapa):
            raise RuntimeError(f'Personagem fora do mapa do circuito escolhido; circuito={modo}, posição={pos[0]:.1f},{pos[1]:.1f}, mapa={grade.mapa}. Entre nesse mapa para caminhar ao ponto inicial')
        destino=ponto_inicial(perfil,control=control,pid=d.pid);pasta=d.caminho.parent
        for nome,esperado in plano_do_modo(modo)['fontes'].items():
            with (Path(pasta)/nome).open('rb') as arquivo:
                if hashlib.file_digest(arquivo,'sha256').hexdigest()!=esperado:
                    raise RuntimeError('Terreno do circuito mudou; revalide antes de iniciar a caminhada')
        from huntingaitan.rotas.renovacao_termes import acesso_retomada
        rota=RotaChegada(pasta,pos,destino,modo,(d.pid,d.hwnd),cena,via=acesso_retomada(perfil,pos))
        rota.validar_cena(d)
        return rota
    finally:d.close()


def executar_chegada(perfil,emitir,control,motor,criar_leitor):
    if control.stop.is_set():return False
    rota=preparar_chegada(perfil,criar_leitor,control=control)
    if rota is None:return True
    emitir(dict(event='cycle',state='chegada_circuito',message='Caminhando sem combate até a caça pelo mesmo acesso da renovação da bênção.',destination=rota.portal,patrol_mode=rota.modo,via=getattr(rota,'pontos',())[:-1]))
    def evento(e):
        if e.get('event')!='finished' or e.get('reason')!='entrada_alcancada':emitir(e)
    motor(dict(perfil,duration_minutes=0),evento,control,percurso=rota)
    if control.stop.is_set() or getattr(control,'reason',None)!='entrada_alcancada':return False
    control.reason=None
    emitir(dict(event='cycle',state='chegada_concluida',message='Ponto inicial alcançado; iniciando a caça automaticamente.'))
    return True
