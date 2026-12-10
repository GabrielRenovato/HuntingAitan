"""Exporta as texturas locais e o vínculo ID→ícone, sem abrir os jogos."""
import argparse,hashlib,json,struct
from io import BytesIO
from pathlib import Path
from PIL import Image

CLIENT_SHA='e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3'
TABLE_SHA='a3e7dbb313b11823adcb2a57949f8dc35ca40573e872823af23fac02ed13f4ce'
RECORD=0x1d0;COUNT=31000;COLUMNS=24;STRIDE=42;ICON_SIZE=40;PER_ATLAS=576


def texture(data):
    if data[:4]==b'JT20':
        image=Image.open(BytesIO(data[4:])).convert('RGBA')
    elif data[:4] in (b'JT33',b'JT35'):
        width,height=struct.unpack_from('<II',data,4)
        if (width,height)!=(1024,1024):raise ValueError('Dimensões inesperadas da textura')
        if len(data)<12+width*height:raise ValueError('Textura comprimida incompleta')
        fourcc=b'DXT3' if data[:4]==b'JT33' else b'DXT5'
        header=b'DDS '+struct.pack('<7I',124,0x81007,height,width,width*height,0,0)+bytes(44)
        header+=struct.pack('<II4sIIIII',32,4,fourcc,0,0,0,0,0)+struct.pack('<5I',0x1000,0,0,0,0)
        image=Image.open(BytesIO(header+data[12:])).convert('RGBA')
    else:raise ValueError('Formato de textura não reconhecido')
    if image.size!=(1024,1024):raise ValueError('Atlas fora do tamanho validado')
    return image


def export(game,out):
    import numpy as np,pefile
    game=Path(game);out=Path(out)
    executable=(game/'AIKACL-multiinstancia-teste.exe').read_bytes();encrypted=(game/'ItemList12.bin').read_bytes()
    if hashlib.sha256(executable).hexdigest()!=CLIENT_SHA or hashlib.sha256(encrypted).hexdigest()!=TABLE_SHA:
        raise ValueError('Fontes do catálogo mudaram; revalidar os ícones antes de exportar')
    size=COUNT*RECORD
    if len(encrypted)!=size+16 or encrypted[:8]!=b'TK00003I':raise ValueError('Tabela de itens incompleta')
    pe=pefile.PE(data=executable);key=pe.get_data(0x353a90,256).split(b'\0')[0]
    if len(key)!=102:raise ValueError('Carregador do catálogo não corresponde ao validado')
    i=np.arange(size,dtype=np.uint32)
    table=((np.frombuffer(encrypted[12:12+size],dtype=np.uint8).astype(np.int16)-np.frombuffer(key,dtype=np.uint8)[i%len(key)]-(i%256))%256).astype(np.uint8).tobytes()
    if not table[4543*RECORD:4543*RECORD+64].startswith(b'Hira -Rango C-'):raise ValueError('Nomes do catálogo não conferem')
    items={}
    for item_id in range(1,COUNT):
        row=table[item_id*RECORD:(item_id+1)*RECORD];icon=struct.unpack_from('<H',row,0x140)[0]
        if row[0] and 0<icon<12*PER_ATLAS:items[str(item_id)]=icon
    out.mkdir(parents=True,exist_ok=True);sources={}
    for atlas in range(1,13):
        source=game/f'UI/ItemIcons{atlas:02}.jit';data=source.read_bytes()
        texture(data).save(out/f'atlas_{atlas:02}.png',optimize=True)
        sources[source.name]=hashlib.sha256(data).hexdigest()
    manifest=dict(version=1,client_sha=CLIENT_SHA,table_sha=TABLE_SHA,columns=COLUMNS,stride=STRIDE,
                  icon_size=ICON_SIZE,per_atlas=PER_ATLAS,atlas_count=12,items=items,sources=sources)
    (out/'index.json').write_text(json.dumps(manifest,separators=(',',':')),encoding='utf-8')
    return dict(items=len(items),atlases=12,bytes=sum(p.stat().st_size for p in out.iterdir() if p.is_file()))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--game',required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args();print(json.dumps(export(args.game,args.out)))
