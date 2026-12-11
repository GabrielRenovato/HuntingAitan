"""Reconhece convites CTE/Elter e a janela Social com conversa aberta."""
from huntingaitan.recursos import DADOS
from pathlib import Path
import time
import cv2,numpy as np
from huntingaitan.visao.aviso_elter import DetectorElter
P=DADOS
ESCALAS=(1.,.8,.9,1.1,1.25,1.5)

def melhor(im,tpl):
    if im.shape[0]<tpl.shape[0] or im.shape[1]<tpl.shape[1]:return -1,(0,0)
    r=cv2.matchTemplate(im,tpl,cv2.TM_CCOEFF_NORMED)
    _,score,_,pos=cv2.minMaxLoc(np.nan_to_num(r,copy=False,nan=-1))
    return score,pos

class DetectorConversa:
    PICOS=12;LIMIAR_REDUZIDO=.5;COMPLETA_CADA=15.
    def __init__(self,relogio=time.monotonic):
        nomes=['titulo','conversa','fechar']
        self.templates=[cv2.imread(str(P/('tpl_social_'+n+'.png')),0) for n in nomes]
        if any(t is None for t in self.templates):raise ValueError('Templates da conversa ausentes')
        self.escalas=[(s,[cv2.GaussianBlur(cv2.resize(t,None,fx=s,fy=s,interpolation=cv2.INTER_LINEAR),(3,3),0) for t in self.templates]) for s in ESCALAS]
        self.titulos_reduzidos=[cv2.resize(t[0],None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA) for _,t in self.escalas]
        self.relogio=relogio;self.completa_em=-float('inf');self.achou=False

    def localizar(self,tela):
        # A busca completa roda na primeira chamada, enquanto há uma janela
        # aberta (confirma o fechamento como antes) e periodicamente.
        agora=self.relogio()
        if self.achou or agora>=self.completa_em:
            self.completa_em=agora+self.COMPLETA_CADA
            ponto=self.localizar_completo(tela)
        else:ponto=self.localizar_rapido(tela)
        self.achou=ponto is not None
        return ponto

    def localizar_completo(self,tela):
        g=cv2.GaussianBlur(cv2.cvtColor(tela,cv2.COLOR_BGR2GRAY),(3,3),0)
        return self._confirmar(g,(melhor(g,titulo) for _,(titulo,_,_) in self.escalas))

    def localizar_rapido(self,tela):
        """Procura o título na tela reduzida e mede em resolução cheia só perto dos picos."""
        g=cv2.GaussianBlur(cv2.cvtColor(tela,cv2.COLOR_BGR2GRAY),(3,3),0)
        reduzida=cv2.resize(g,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)
        titulos=[]
        for (_,(titulo,_,_)),tpl in zip(self.escalas,self.titulos_reduzidos):
            if reduzida.shape[0]<tpl.shape[0] or reduzida.shape[1]<tpl.shape[1]:
                titulos.append(melhor(g,titulo));continue
            r=np.nan_to_num(cv2.matchTemplate(reduzida,tpl,cv2.TM_CCOEFF_NORMED),copy=False,nan=-1)
            achado=(-1,(0,0))
            for _ in range(self.PICOS):
                _,v,_,(cx,cy)=cv2.minMaxLoc(r)
                if v<self.LIMIAR_REDUZIDO:break
                r[max(0,cy-tpl.shape[0]//2):cy+tpl.shape[0]//2+1,max(0,cx-tpl.shape[1]//2):cx+tpl.shape[1]//2+1]=-1
                x0,y0=max(0,cx*2-4),max(0,cy*2-4)
                score,(px,py)=melhor(g[y0:cy*2+titulo.shape[0]+4,x0:cx*2+titulo.shape[1]+4],titulo)
                if score>achado[0]:achado=(score,(x0+px,y0+py))
            titulos.append(achado)
        return self._confirmar(g,titulos)

    def _confirmar(self,g,titulos):
        for (s,(titulo,conversa,fechar)),(score,(x,y)) in zip(self.escalas,titulos):
            if score<.90:continue
            # Confirma a faixa "Janela de Conversa" e o X da mesma janela.
            x1,y1=max(0,x-round(110*s)),max(0,y+round(25*s))
            roi=g[y1:y+round(61*s),x1:x+round(100*s)]
            if melhor(roi,conversa)[0]<.88:continue
            x2,y2=max(0,x+round(170*s)),max(0,y-round(5*s))
            roi=g[y2:y+round(25*s),x2:x+round(210*s)]
            score,(bx,by)=melhor(roi,fechar)
            if score<.90:continue
            return (x2+bx+fechar.shape[1]//2,y2+by+fechar.shape[0]//2)
        return None

class DetectorAvisos:
    def __init__(self):
        from huntingaitan.visao.dialogos_evento import DetectorEventos
        from huntingaitan.visao.season_pass import DetectorSeasonPass
        self.season=DetectorSeasonPass()
        self.elter=DetectorElter();self.conversa=DetectorConversa();self.eventos=DetectorEventos()
    def localizar(self,tela,ao_bloquear=None,ausentes=()):
        ponto=None if 'season_pass' in ausentes else self.season.localizar(tela)
        if ponto:
            if ao_bloquear:ao_bloquear()
            return dict(tipo='season_pass',ponto=ponto)
        ponto=None if 'cte_elter' in ausentes else self.elter.localizar(tela)
        if ponto:
            if ao_bloquear:ao_bloquear()
            return dict(tipo='cte_elter',ponto=ponto)
        evento=self.eventos.localizar(tela,ao_bloquear)
        if evento:return evento
        ponto=self.conversa.localizar(tela)
        if ponto:
            if ao_bloquear:ao_bloquear()
            return dict(tipo='conversa_amigo',ponto=ponto)
        return None

def reconfirmar(aviso):
    # MSS e local a esta thread; nao reutiliza a captura da thread observadora.
    import mss
    from huntingaitan.visao.captura_aika import CapturaAika
    with (getattr(mss,'MSS',None) or mss.mss)() as sct:
        cap=CapturaAika(sct);tela=cap.capturar()
        return reconfirmar_imagem(aviso,tela,cap.area)


def reconfirmar_imagem(aviso,tela,area):
    ponto=None
    if aviso['tipo']=='season_pass':
        from huntingaitan.visao.season_pass import DetectorSeasonPass
        ponto=DetectorSeasonPass().localizar_fechar(tela)
    if aviso['tipo']=='cte_elter' and 'referencia' not in aviso:ponto=DetectorElter().localizar(tela)
    elif aviso['tipo']=='conversa_amigo':ponto=DetectorConversa().localizar(tela)
    elif aviso['tipo'] in ('cte_elter','arena_elter') and 'referencia' in aviso:
        from huntingaitan.visao.dialogos_evento import DetectorEventos
        ponto=DetectorEventos().reconfirmar(tela,aviso)
    if ponto:
        x,y=ponto;return (area['left']+x,area['top']+y)
    return None
