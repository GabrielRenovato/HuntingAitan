"""Cotação por nome exato; valores desconhecidos nunca viram preço zero."""
import json
import os
import re
import sqlite3
import time
import unicodedata
from contextlib import closing
from functools import lru_cache
from pathlib import Path

CATALOG=Path(__file__).with_name('item_prices.json')
SALES_CATALOG=Path(os.environ.get('APPDATA',str(Path.home())))/'aika-caca-automatica/catalogo_vendas.sqlite3'
CLIENT_SHA='e286c435100b7e03ec326fba6ae4ec94ea4f9ed17c3e473a2c37a2f3651834b3'


def normalize(name):
    value=unicodedata.normalize('NFKD',name.casefold())
    value=''.join(c for c in value if not unicodedata.combining(c))
    return ' '.join(re.findall(r'[a-z0-9]+',value))


@lru_cache(maxsize=1)
def manual_prices():
    catalog=json.loads(CATALOG.read_text(encoding='utf-8'))
    result={}
    for item in catalog['items']:
        price=item['unit_gold']
        if type(price) is not int or price<=0:raise ValueError('Preço unitário inválido')
        for name in [item['name'],*item.get('aliases',[])]:
            key=normalize(name)
            if key in result and result[key]!=price:raise ValueError('Cotação ambígua: '+name)
            result[key]=price
    return result


@lru_cache(maxsize=2)
def sale_prices(path,client_sha,refresh):
    """Só consulta vendas já confirmadas; não cria nem altera o banco do Hunting."""
    path=Path(path)
    if not path.is_file():return {}
    try:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=.25)) as db:
            rows=db.execute('SELECT nome,preco,item_id FROM equipamentos WHERE cliente_sha=? AND vendas>0',
                            (client_sha,)).fetchall()
    except (sqlite3.Error,OSError):return {}
    result={};ambiguous=set()
    for name,price,item_id in rows:
        if not isinstance(name,str) or not name or type(price) is not int or price<=0 or type(item_id) is not int or not 0<item_id<31000:continue
        key=normalize(name)
        if not key:continue
        if key in result and result[key]!=price:ambiguous.add(key)
        result[key]=price
    return {key:price for key,price in result.items() if key not in ambiguous}


def prices():
    result=dict(manual_prices())
    # Uma consulta leve a cada dois segundos, compartilhada com a média/hora.
    # O registro só existe depois de crédito e remoção do item confirmados.
    for key,price in sale_prices(str(SALES_CATALOG),CLIENT_SHA,int(time.monotonic()//2)).items():
        result.setdefault(key,price)
    return result


def value_items(items,totals):
    """Calcula somente a amostra atual; histórico e saldo de gold ficam fora."""
    catalog=prices()
    for t in totals.values():
        t.update(estimated_gold=0,valued_quantity=0,unpriced_quantity=0)
    for item in items:
        price=catalog.get(normalize(item['name']))
        item['unit_gold']=price
        item['estimated_gold']=None if price is None else price*item['quantity']
        total=totals[item['account']]
        if price is None:total['unpriced_quantity']+=item['quantity']
        else:
            total['estimated_gold']+=item['estimated_gold']
            total['valued_quantity']+=item['quantity']
    return dict(basis='current_inventory',currency='gold',
                estimated_gold=sum(t['estimated_gold'] for t in totals.values()),
                valued_quantity=sum(t['valued_quantity'] for t in totals.values()),
                unpriced_quantity=sum(t['unpriced_quantity'] for t in totals.values()))
