"""Identidade da entrada da primeira Mina, independente do cursor/câmera."""
import math,struct
from huntingaitan.visao.dialogos_evento import normalizar
from huntingaitan.rotas.entrada_mina import PORTAL

NOMES=frozenset(('entrada1aareadaminalenfer',
    'entrada1areadaminalenfer','entrada1areaminalenfer',
    'entrada1aareaminalenfer','entrance1arealenfermine'))


def conferir_portal(dados,ref):
    nome=dados.read(ref+dados.cfg('ent_nome'),128).split(b'\0')[0].decode('cp1252',errors='replace')
    if normalizar(nome) not in NOMES:return None
    pos=struct.unpack('<3f',dados.read(ref+dados.cfg('ent_pos'),12))
    if not all(math.isfinite(v) for v in pos) or math.dist(pos[:2],PORTAL)>4:return None
    id_=dados.u32(ref+dados.cfg('ent_id'))
    if id_ in (0,0xffffffff):return None
    return dict(ref=ref,id=id_,nome=nome,posicao=pos[:2])


def buscar_portal(dados):
    cena=dados.cena_validada();player=dados.snapshot()['player']
    if player['hp']<=0 or math.dist(player['position'],PORTAL)>8:return None
    gerente=dados.u32(cena+dados.layout['entity_manager_offset'])
    pool=dados.u32(gerente+dados.layout['entity_array_offset'])
    quantidade=dados.u32(dados.base+dados.layout['entity_count_rva']);passo=dados.layout['entity_stride']
    if not 1<=quantidade<=1024 or passo!=0x39bc or not 0x10000<=pool<=0xffff0000-quantidade*passo:
        raise RuntimeError('Lista de entidades da entrada da Mina inválida')
    encontrados=[]
    for i in range(quantidade):
        try:
            portal=conferir_portal(dados,pool+i*passo)
            if portal:encontrados.append(portal)
        except RuntimeError:continue
    if len(encontrados)!=1 or dados.cena_validada()!=cena:return None
    portal=encontrados[0]
    return portal if conferir_portal(dados,portal['ref'])==portal else None
