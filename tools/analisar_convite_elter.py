"""Mapeia recursos e referências do convite; análise estática, sem chamadas no jogo."""
import hashlib
import json
import re
import struct
from pathlib import Path

import capstone
import pefile


def main():
    pasta=Path('C:/GoLevel/AikaOnline')
    raw=(pasta/'AIKACL.exe').read_bytes()
    pe=pefile.PE(data=raw)
    base=pe.OPTIONAL_HEADER.ImageBase
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32)
    header=(pasta/'UI/JResource.h').read_text(encoding='cp1252',errors='replace')
    recursos={n:int(v,16) for n,v in re.findall(r'#define\s+(\w+)\s+(0x[0-9A-Fa-f]+)',header)
              if any(t in n for t in ('MSG1_','GUILD_MSGBOX_','ETS_','PIMSG_'))}
    referencias=[]
    for nome,valor in recursos.items():
        inicio=0
        while True:
            off=raw.find(struct.pack('<I',valor),inicio)
            if off<0:break
            inicio=off+1
            va=base+pe.get_rva_from_offset(off)
            if not 0x401000<=va<0x700000:continue
            codigo=list(md.disasm_lite(raw[off-24:off+120],va-24))
            referencias.append(dict(recurso=nome,id=hex(valor),referencia=hex(va),
                codigo=[f'{a:08x} {m} {o}' for a,_,m,o in codigo]))
    destino=Path(__file__).resolve().parents[1]/'build/analise_elter'
    destino.mkdir(parents=True,exist_ok=True)
    rotinas={}
    for nome,va,tamanho in (('criar_convite',0x5ae420,0xa00),('cancelar_convite',0x5b0bb0,0x1e0)):
        rotinas[nome]=dict(va=hex(va),codigo=[f'{a:08x} {m} {o}' for a,_,m,o in md.disasm_lite(pe.get_data(va-base,tamanho),va)])
    resultado=dict(sha256=hashlib.sha256(raw).hexdigest(),recursos=recursos,referencias=referencias,rotinas=rotinas,
        contrato=dict(tipo_cte='0x6171',controlador_cena='0xe84c4',paineis='8+4*i',tipos='0xa4+4*i',visivel='painel+0x29',cancelar=['0x467a','0x47aa','0x48f6'],titulo_strdef12=1973),
        estado='Contrato mapeado no binário; validação em cliente real depende de leitura elevada.')
    (destino/'analise_estatica.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(recursos=len(recursos),referencias=len(referencias),arquivo=str(destino/'analise_estatica.json'))))


if __name__=='__main__':main()
