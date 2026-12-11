"""Estado do convite CTE no controlador nativo, sem captura ou OCR."""
import struct

TIPO_CTE = 0x6171
CONTROLADOR_OFFSET = 0xe84c4
CANCELAR_IDS = (0x467a,0x47aa,0x48f6)


def localizar_cte(dados):
    cena = dados.cena_validada()
    controlador = dados.u32(cena+CONTROLADOR_OFFSET)
    if not controlador:
        return None
    if not 0x10000<=controlador<0xffff0000:
        raise RuntimeError('Controlador de convites inválido.')
    raw = dados.read(controlador,0xb0)
    if struct.unpack_from('<I',raw,4)[0]!=cena:
        raise RuntimeError('Controlador de convites pertence a outra cena.')
    encontrados=[]
    for indice in range(3):
        tipo = struct.unpack_from('<I',raw,0xa4+indice*4)[0]
        painel = struct.unpack_from('<I',raw,8+indice*4)[0]
        if tipo!=TIPO_CTE or not painel:
            continue
        if not 0x10000<=painel<0xffff0000:
            raise RuntimeError('Painel CTE inválido.')
        if dados.read(painel+0x29,1)==b'\x01':
            encontrados.append(dict(cena=cena,controlador=controlador,painel=painel,indice=indice,cancelar=CANCELAR_IDS[indice]))
    if dados.cena_validada()!=cena or dados.u32(cena+CONTROLADOR_OFFSET)!=controlador:
        raise RuntimeError('Cena mudou durante a leitura do convite CTE.')
    if len(encontrados)>1:
        raise RuntimeError('Mais de um convite CTE visível; identidade ambígua.')
    return encontrados[0] if encontrados else None
