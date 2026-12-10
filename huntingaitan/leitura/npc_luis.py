"""Localização binária do Luis Mandez na lista de entidades do cliente validado."""
import math
import struct
NOMES=frozenset(('luis mandez',))
POSICAO=(1892.,1066.)

def conferir_luis(dados,ref):
    name=dados.read(ref+dados.cfg('ent_nome'),128).split(b'\0')[0].decode('cp1252',errors='replace').strip().lower()
    if name not in NOMES:return None
    pos=struct.unpack('<3f',dados.read(ref+dados.cfg('ent_pos'),12))
    if not all(math.isfinite(v) for v in pos) or math.dist(pos[:2],POSICAO)>6:return None
    identificador=dados.u32(ref+dados.cfg('ent_id'))
    # O pool mantém nome/posição em slots descartados. Não são entidades
    # interagíveis e não podem tornar ambíguo o NPC que continua ativo.
    if identificador in (0,0xffffffff):return None
    return dict(ref=ref,id=identificador,nome=name,posicao=pos[:2])

def localizar_luis(dados):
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
            npc=conferir_luis(dados,pool+index*stride)
            if npc:found.append(npc)
        except RuntimeError:continue
    if len(found)!=1 or dados.cena_validada()!=scene:
        raise RuntimeError('Luis Mandez não localizado de forma única na lista binária de entidades.')
    npc=found[0]
    if conferir_luis(dados,npc['ref'])!=npc:
        raise RuntimeError('Identidade do Luis Mandez mudou durante a leitura.')
    return npc
