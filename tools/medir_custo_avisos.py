"""Compara custo visual completo e com ausência nativa simulada numa imagem salva."""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
from huntingaitan.visao.avisos_hunt import DetectorAvisos

def medir(caminho,repeticoes=3):
    if not 1<=repeticoes<=10:raise ValueError('Use de uma a dez repetições')
    tela=cv2.imread(str(caminho))
    if tela is None:raise ValueError('Imagem não encontrada')
    d=DetectorAvisos();r=dict(imagem=str(caminho),resolucao=[tela.shape[1],tela.shape[0]],repeticoes=repeticoes,
        nota='A ausência dos painéis é simulada só neste benchmark. No jogo exige confirmação em memória a cada quadro.')
    for nome,ausentes in [('completo',()),('ausencia_nativa',('season_pass','cte_elter'))]:
        tempos=[]
        for _ in range(repeticoes):
            inicio=time.process_time();aviso=d.localizar(tela,ausentes=ausentes);tempos.append((time.process_time()-inicio)*1000)
            if aviso:raise ValueError('Use uma imagem de referência sem avisos; esta contém um modal reconhecido')
        r[nome+'_cpu_ms']=round(statistics.median(tempos),2)
    r['reducao_percentual']=round(100*(1-r['ausencia_nativa_cpu_ms']/r['completo_cpu_ms']),1)
    return r

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--imagem',required=True);p.add_argument('--repeticoes',type=int,default=3);p.add_argument('--out');a=p.parse_args()
    r=medir(a.imagem,a.repeticoes);texto=json.dumps(r,ensure_ascii=False,indent=2)
    if a.out:Path(a.out).write_text(texto+'\n',encoding='utf-8')
    print(texto)
