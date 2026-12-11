"""Cronometra a prova real já limitada ao Domination com o Hunting parado."""
import cProfile,json,pstats
from pathlib import Path
from provar_servico_mina import main,ROOT

if __name__=='__main__':
    perfil=cProfile.Profile();perfil.enable()
    try:main()
    finally:
        perfil.disable();perfil.dump_stats(str(ROOT/'build/latencia_servico_mina.prof'))
        stats=pstats.Stats(perfil);linhas=[]
        for (arquivo,linha,nome),(chamadas,total,cpu,acumulado,origens) in stats.stats.items():
            if 'huntingaitan' in arquivo.lower():
                linhas.append(dict(arquivo=Path(arquivo).name,linha=linha,funcao=nome,chamadas=total,proprio=cpu,acumulado=acumulado))
        (ROOT/'build/latencia_servico_mina.json').write_text(json.dumps(sorted(linhas,key=lambda x:x['acumulado'],reverse=True)[:35],ensure_ascii=False,indent=2),encoding='utf-8')
