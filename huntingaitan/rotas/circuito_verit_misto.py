"""Volta pelos Verits normais e mutantes ao redor de 2900,727."""
import hashlib
import json
import math
from functools import lru_cache
from pathlib import Path
from huntingaitan.recursos import DADOS
from huntingaitan.rotas.circuito_termes import CircuitoTermes,distancia_segmento
from huntingaitan.rotas.visitas_circuito import VisitasCircuito


@lru_cache(maxsize=1)
def plano_misto():
    d=json.loads((DADOS/'circuito_termes_verit_misto.json').read_text(encoding='utf-8'))
    ids=[p['id'] for p in d['pontos']]
    if (d.get('schema')!=1 or not d.get('fechado') or d.get('registros_mob')!=[1251,1378]
            or len(ids)!=28 or len(set(ids))!=28
            or sum(p['template_id']==1251 for p in d['pontos'])!=23
            or sum(p['template_id']==1378 for p in d['pontos'])!=5):
        raise RuntimeError('Circuito Verit misto inválido')
    if [(t['de'],t['ate']) for t in d['trechos']]!=list(zip(ids,ids[1:]+ids[:1])):
        raise RuntimeError('Circuito Verit misto sem fechamento')
    return d


@lru_cache(maxsize=1)
def segmentos_mistos():
    return tuple((a,b) for t in plano_misto()['trechos'] for a,b in zip(t['caminho'],t['caminho'][1:]))


def dentro_misto(pos,margem=0):
    d=plano_misto();faixa=d['faixa']+margem
    if math.dist(pos,d['referencia'])>d['raio_grupo']+faixa:return False
    return any(min(a[0],b[0])-faixa<=pos[0]<=max(a[0],b[0])+faixa
               and min(a[1],b[1])-faixa<=pos[1]<=max(a[1],b[1])+faixa
               and distancia_segmento(pos,a,b)<=faixa for a,b in segmentos_mistos())


def verit_misto(mob):
    # Neste circuito novo a leitura nativa sempre fornece a espécie. O ID
    # de instância e nomes parecidos não autorizam atacar outros monstros.
    return mob.get('template_id') in (1251,1378)


def conferir_misto(pasta):
    for nome,esperado in plano_misto()['fontes'].items():
        p=Path(pasta)/nome
        if not p.is_file():raise RuntimeError('Arquivo do circuito misto ausente: '+nome)
        with p.open('rb') as stream:atual=hashlib.file_digest(stream,'sha256').hexdigest()
        if atual!=esperado:raise RuntimeError('Dados dos Verits mistos mudaram; revalide: '+nome)


class CircuitoVeritMisto(VisitasCircuito,CircuitoTermes):
    contem=staticmethod(dentro_misto)

    def __init__(self,pos):
        if not dentro_misto(pos):raise RuntimeError('Comece perto de 2900,727 ou em um trecho do circuito Verit misto.')
        self.trechos=plano_misto()['trechos'];self.voltas=0;self.espera_ate=None
        _,_,self.trecho,self.indice=min((math.dist(pos,p),j!=0,i,j)
            for i,t in enumerate(self.trechos) for j,p in enumerate(t['caminho']))
        self.iniciar_visitas(plano_misto()['pontos']);self.primeira_vazia_continua=True

    def destino(self,pos,agora):
        # Há spawns separados por menos que o raio de chegada. Reutiliza as
        # duas leituras frescas para avançar pelos pontos vizinhos já limpos,
        # sem introduzir outra pausa a cada cadastro sobreposto.
        for _ in range(len(self.trechos)):
            antes=self.trecho
            resultado=super().destino(pos,agora)
            if resultado['estado']!='aguardar' or self.trecho==antes:return resultado
        return resultado
