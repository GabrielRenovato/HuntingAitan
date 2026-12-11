"""Venda de drops com identidade/quantidade estáveis e proteção dos itens de uso."""
from huntingaitan.leitura.contrato_cliente import rvas_de
import struct
from huntingaitan.leitura.inventario import registro,nome_item,equipamento_candidato,equipamento_reparavel
from huntingaitan.leitura.skills_cliente import ler_slots
from huntingaitan.rotas.servico_npc import normalizar


def ids_protegidos(dados):
    slots=ler_slots(dados)
    ids={(raw>>4)&0x1ffff for raw in slots if raw&15==6}
    if slots!=ler_slots(dados):raise RuntimeError('Barra mudou durante a proteção dos itens de uso')
    return ids


def candidato(dados,item):
    if not item['id']:return False
    if item['id'] in ids_protegidos(dados):return False
    nome=normalizar(nome_item(dados,item))
    return not any(p in nome for p in ('pergamin','scroll','pocao','pocion','potion','elixir','mochila','backpack'))


def candidato_equipamento(dados,item):
    """Vende armas/armaduras da mochila, inclusive refinadas, a pedido do usuário."""
    return equipamento_reparavel(dados,item) and candidato(dados,item)


def ler_item(dados,slot):
    if not 0<=slot<140:raise ValueError('Slot de venda fora da mochila')
    contexto=dados.u32(dados.base+dados.cfg('context_rva'));endereco=contexto+0x80130+slot*20
    raw=dados.read(endereco,20);item=registro(raw,slot)
    if not item['id']:return dict(item=item,quantidade=0,raw=raw,nome='')
    meta=dados.read(dados.base+rvas_de(dados)['itens']+item['id']*0x1d0,0x144)
    tipo=struct.unpack_from('<H',meta,0x100)[0];limite=struct.unpack_from('<h',meta,0x142)[0]
    quantidade=struct.unpack_from('<h',raw,16)[0] if tipo!=0 and limite>1 else 1
    if not 1<=quantidade<=max(1,limite):raise RuntimeError('Quantidade de venda não confirmada')
    if dados.u32(dados.base+dados.cfg('context_rva'))!=contexto or dados.read(endereco,20)!=raw:
        raise RuntimeError('Item mudou durante a conferência da venda')
    return dict(item=item,quantidade=quantidade,raw=raw,nome=meta[:64].split(b'\0')[0].decode('cp1252',errors='replace'))


def diminuiu(antes,depois):
    if depois['quantidade']==0:return True
    a,b=antes['item'],depois['item']
    return a['id']==b['id'] and a['serial']==b['serial'] and 0<depois['quantidade']<antes['quantidade']
