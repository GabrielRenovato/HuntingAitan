"""NPCs de reparo e venda junto ao save externo da Mina."""
import math,struct
from huntingaitan.visao.dialogos_evento import normalizar

NPCS={
    'reparar':dict(nome='Danill Salenko',posicao=(2630.,1797.),cadastro=862),
    'vender':dict(nome='Annalynne Klein',posicao=(2625.,1794.),cadastro=863),
}


def conferir_npc_mina(dados,ref,funcao=None):
    nome=dados.read(ref+dados.cfg('ent_nome'),128).split(b'\0')[0].decode('cp1252',errors='replace')
    candidatos=[(funcao,NPCS[funcao])] if funcao else NPCS.items()
    for papel,npc in candidatos:
        if normalizar(nome)!=normalizar(npc['nome']):continue
        pos=struct.unpack('<3f',dados.read(ref+dados.cfg('ent_pos'),12))
        if not all(math.isfinite(v) for v in pos) or math.dist(pos[:2],npc['posicao'])>4:return None
        id_=dados.u32(ref+dados.cfg('ent_id'))
        if id_ in (0,0xffffffff):return None
        return dict(ref=ref,id=id_,nome=nome,posicao=pos[:2],funcao=papel)
    return None


def localizar_npc_mina(dados,funcao):
    if funcao not in NPCS:raise ValueError('Função de NPC da Mina desconhecida')
    cena=dados.cena_validada();gerente=dados.u32(cena+dados.layout['entity_manager_offset'])
    pool=dados.u32(gerente+dados.layout['entity_array_offset']);n=dados.u32(dados.base+dados.layout['entity_count_rva'])
    passo=dados.layout['entity_stride']
    if not 1<=n<=1024 or passo!=0x39bc or not 0x10000<=pool<=0xffff0000-n*passo:raise RuntimeError('Lista de NPCs da Mina inválida')
    encontrados=[]
    for i in range(n):
        try:
            npc=conferir_npc_mina(dados,pool+i*passo,funcao)
            if npc:encontrados.append(npc)
        except RuntimeError:continue
    if len(encontrados)!=1 or dados.cena_validada()!=cena:raise RuntimeError(NPCS[funcao]['nome']+' não identificado de forma única')
    npc=encontrados[0]
    if conferir_npc_mina(dados,npc['ref'],funcao)!=npc:raise RuntimeError('NPC da Mina mudou durante a leitura')
    return npc
