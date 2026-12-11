"""Localização binária da Liola na lista de entidades do cliente validado."""
import math
import struct
NOMES=frozenset(('lilola hawn','liola hawn'))
POSICAO=(3442.,688.)

def conferir_liola(dados,ref):
    name=dados.read(ref+dados.cfg('ent_nome'),128).split(b'\0')[0].decode('cp1252',errors='replace').strip().lower()
    if name not in NOMES:return None
    pos=struct.unpack('<3f',dados.read(ref+dados.cfg('ent_pos'),12))
    if not all(math.isfinite(v) for v in pos) or math.dist(pos[:2],POSICAO)>6:return None
    return dict(ref=ref,id=dados.u32(ref+dados.cfg('ent_id')),nome=name,posicao=pos[:2])

def localizar_liola(dados):
    scene=dados.cena_validada()
    manager=dados.u32(scene+dados.layout['entity_manager_offset'])
    pool=dados.u32(manager+dados.layout['entity_array_offset'])
    count=dados.u32(dados.base+dados.layout['entity_count_rva'])
    stride=dados.layout['entity_stride']
    if not 1<=count<=1024 or stride!=0x39bc or not 0x10000<=pool<=0xffff0000-count*stride:
        raise RuntimeError('Lista binária de NPCs fora dos limites validados.')
    found=[]
    for index in range(count):
        try:
            npc=conferir_liola(dados,pool+index*stride)
            if npc:found.append(npc)
        except RuntimeError:continue
    if len(found)!=1 or dados.cena_validada()!=scene:
        raise RuntimeError('Liola não localizada de forma única na lista binária de entidades.')
    npc=found[0]
    if conferir_liola(dados,npc['ref'])!=npc:
        raise RuntimeError('Identidade da Liola mudou durante a leitura.')
    return npc
