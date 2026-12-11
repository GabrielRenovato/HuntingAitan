"""Exercita serviço real até a confirmação; bloqueia todo gasto e venda."""
import sys,os,json,time,threading
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))

def main():
    from huntingaitan.leitura.escolha_cliente import abrir_leitor
    from huntingaitan.leitura.npc_luis import localizar_luis
    from huntingaitan.entrada.ponte_camera import PonteCamera
    from huntingaitan.entrada.entrada_janela import EntradaJanela
    from huntingaitan.visao.captura_isolada import CapturaIsolada
    from huntingaitan.rotas.interface_npc import InterfaceNPC
    from huntingaitan.rotas.operacoes_npc import reparar_e_vender
    p=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-SweThc/profile.json').read_text(encoding='utf-8'))
    d=None;eventos=[];r={};permitido=None
    try:
        d=abrir_leitor(p['client_pid']);u=InterfaceNPC()
        with CapturaIsolada(d.hwnd,d.pid) as c:
            im=c.capturar();ponto=u.menu(im,'reparar',False)
            for _ in range(8):
                if ponto:break
                time.sleep(.15);im=c.capturar();ponto=u.menu(im,'reparar',False)
            if ponto is None:
                ponte=PonteCamera(d)
                try:ponte.interagir_luis(localizar_luis(d))
                finally:ponte.close()
                for _ in range(12):
                    time.sleep(.15);im=c.capturar();ponto=u.menu(im,'reparar',False)
                    if ponto:break
            if ponto is None:
                import cv2
                cv2.imwrite(str(root/'build/prova_servico_ausente.png'),im)
                raise RuntimeError('Menu não disponível para prova sem transação')
            permitido=(c.area['left']+ponto[0],c.area['top']+ponto[1])
        original=EntradaJanela.clique_sincrono
        usados=[]
        def clique(e,x,y,esperar,button='left'):
            if not usados and button=='left' and (x,y)==permitido:
                usados.append((x,y));r['clique_menu']=True
                return original(e,x,y,esperar,button=button)
            r['confirmacao_bloqueada']=(x,y,button)
            return False
        controle=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True,reason='')
        with patch.object(EntradaJanela,'clique_sincrono',clique),patch.object(EntradaJanela,'tecla_sincrona',return_value=False):
            r['retorno']=reparar_e_vender(d,controle,eventos.append,limite=90)
        r['eventos']=eventos
    except Exception as exc:r['erro']=str(exc)
    finally:
        if d:d.close()
    (root/'build/prova_servico_sem_transacao.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
