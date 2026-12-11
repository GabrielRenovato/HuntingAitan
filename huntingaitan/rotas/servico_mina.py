"""Danill repara; Annalynne vende, na mesma região segura externa da Mina."""
from huntingaitan.leitura.npc_mina import NPCS
from huntingaitan.rotas.entrada_mina import EntradaMina


def criar_rota(pasta,pos,funcao):
    npc=NPCS[funcao];x,y=npc['posicao']
    return EntradaMina(pasta,pos,destino=npc['posicao'],cadastro=(npc['cadastro'],int(x),int(y)))


def executar(dados,control,emitir,funcao):
    from huntingaitan.rotas.operacoes_npc import reparar_e_vender
    if funcao not in NPCS:raise ValueError('Serviço da Mina desconhecido')
    return reparar_e_vender(dados,control,emitir,npc=dict(NPCS[funcao],funcao=funcao),modo=funcao,todos_drops=False,equipamentos_por_memoria=True)
