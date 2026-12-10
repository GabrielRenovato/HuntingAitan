"""Tenta somente entrar no Jardim do Domination, sem iniciar caça nem sair da DG."""
import json,math,os,sys,threading,time,traceback
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.rotas.operacoes_mina import entrar_jardim
    from huntingaitan.rotas.jardim_aereo import dentro_jardim
    from huntingaitan.rotas.entrada_jardim import PORTAL
    from huntingaitan.visao.controle_avisos import preparar_runtime_visual
    preparar_runtime_visual()
    os.environ['AIKA_DATA_DIR']=str(ROOT)
    perfil=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8-sig'))
    c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True,jardim_difficulty=perfil['jardim_difficulty'],auto_ui_scale=True)
    r=dict(inicio=time.time(),eventos=[]);d=None
    def salvar():
        p=ROOT/'build/prova_entrada_domination.json';t=p.with_suffix('.tmp');t.write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');t.replace(p)
    def evento(e):r['eventos'].append(dict(t=time.time(),**e));salvar()
    try:
        d=abrir_leitor(perfil['client_pid']);p=d.snapshot()['player']
        if p.get('name')!='Domination':raise RuntimeError('Cliente não corresponde ao Domination')
        r.update(pid=d.pid,hwnd=d.hwnd,posicao_inicial=p['position'],ja_dentro=dentro_jardim(p['position']))
        if r['ja_dentro']:
            r['entrada_nao_enviada']='Cliente já está dentro do Jardim';return
        distancia=math.dist(p['position'],PORTAL)
        if 7<distancia<=15:
            from huntingaitan.rotas.navegacao_grade import ler_grade
            from huntingaitan.entrada.ponte_camera import PonteCamera
            grade=ler_grade(d,p['position']);rota=grade.caminho(p['position'],PORTAL,alcance=4)
            if not rota:raise RuntimeError('Sem passagem local até o altar')
            if any(m.get('hostile') and m.get('hp',0)>0 for m in d.listar_mobs(p['position'],4,p)):
                raise RuntimeError('Hostil próximo; aproximação de teste cancelada')
            ponte=PonteCamera(d)
            try:
                destino=grade.proximo(p['position'],rota,distancia=8)
                ponte.mover(*destino)
                prazo=time.monotonic()+4
                while time.monotonic()<prazo:
                    p=d.snapshot()['player']
                    if math.dist(p['position'],PORTAL)<=6:break
                    if p['hp']<=0:raise RuntimeError('Personagem sem vida durante aproximação')
                    time.sleep(.1)
                ponte.mover(*p['position'])
            finally:ponte.close()
            evento(dict(event='log',message='Aproximação curta do altar pela grade local.',position=p['position']))
        if math.dist(p['position'],PORTAL)>7:raise RuntimeError('Domination fora do alcance do altar; não enviaremos cliques')
        salvar();inicio=time.monotonic()
        r['retorno']=entrar_jardim(d,c,evento,limite=45)
        r['duracao_s']=round(time.monotonic()-inicio,3);p=d.snapshot()['player']
        r.update(posicao_final=p['position'],hp_final=p['hp']/p['hp_max'],dentro_final=dentro_jardim(p['position']))
    except Exception as exc:r['erro']=str(exc);r['traceback']=traceback.format_exc()
    finally:
        if d:d.close()
        r['fim']=time.time();salvar()


if __name__=='__main__':main()
