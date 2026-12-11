"""Modal normal de morte do cliente multi; não aceita ressurreição com item."""
from huntingaitan.leitura.contrato_cliente import com_paineis,rvas_de


def localizar_morte(dados):
    if not com_paineis(dados):
        raise RuntimeError('Ressurreição ainda não mapeada para esta versão do cliente')
    cena=dados.cena_validada()
    player=dados.u32(cena+0x104)
    if not 0x10000<=player<0xffff0000:raise RuntimeError('Personagem indisponível')
    if dados.u32(player+0x498)>0:return None
    painel=dados.u32(cena+0x69c)
    if not 0x10000<=painel<0xffff0000:return None
    if dados.read(painel+0x29,1)!=b'\x01' or dados.u32(painel+0x1c0)!=5:return None
    # A rotina padrão só usa o retorno normal quando estes modos especiais estão desligados.
    r=rvas_de(dados)
    if dados.u32(dados.base+r['reviver_modo1']) or dados.u32(dados.base+r['reviver_modo2']):
        raise RuntimeError('Modo especial de ressurreição; não enviar retorno normal')
    if dados.cena_validada()!=cena or dados.u32(cena+0x104)!=player or dados.u32(cena+0x69c)!=painel:
        raise RuntimeError('Cena mudou durante a leitura do modal de morte')
    return dict(cena=cena,painel=painel,player=player)
