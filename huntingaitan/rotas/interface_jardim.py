"""Reconhece o Altar da Ascensao e a escolha Dificil/Hard por texto."""
import cv2,numpy as np
import queue,threading,os
from pathlib import Path
from huntingaitan.rotas.interface_mina import InterfaceMina
from huntingaitan.visao.dialogos_evento import normalizar
from huntingaitan.recursos import DADOS
_MODELOS_APRENDIDOS={}

def estado_selecao_aba(confirmada,frames,agora,prazo):
    """Uma primeira leitura positiva ganha a segunda leitura, mesmo tardia."""
    frames=frames+1 if confirmada else 0
    if frames>=2:return 'confirmada',frames
    if confirmada or agora<prazo:return 'aguardar',frames
    return 'repetir',frames


class InterfaceJardim(InterfaceMina):
    def __init__(self,ocr=None):
        super().__init__(ocr)
        self.dificuldade='dificil'
        for n in ('dificil','altar_bin'):
            self.tpl['jardim_'+n]=cv2.imread(str(DADOS/f'tpl_jardim_{n}.png'),0)
            if self.tpl['jardim_'+n] is None:raise RuntimeError('Modelo da entrada do Jardim ausente: '+n)
        for nome in ('titulo','dificil','elite','entrar'):
            self.tpl['jardim_'+nome+'_atual']=cv2.imread(str(DADOS/f'tpl_jardim_{nome}_atual.png'),0)
        for nome in ('entrar_jardim','cerrar'):
            self.tpl['jardim_menu_'+nome]=cv2.imread(str(DADOS/f'tpl_jardim_menu_{nome}.png'),0)
        self._pasta_modelos=Path(os.environ['AIKA_DATA_DIR'])/'app_sessions/jardim_modelos' if os.environ.get('AIKA_DATA_DIR') else None
        nomes=('jardim_grupo_atual','jardim_grupo_entrar_atual','jardim_opcao_entrar_atual')
        if self._pasta_modelos:
            for nome in nomes:
                p=self._pasta_modelos/(nome+'.png')
                if p.is_file():
                    t=cv2.imread(str(p),0)
                    if t is not None and 5<=t.shape[0]<=80 and 20<=t.shape[1]<=300:self.tpl[nome]=t
        self.tpl.update(_MODELOS_APRENDIDOS)
        self._texto_tarefa=None;self._texto_resultados=queue.Queue(maxsize=1)
        self.texto_erro=None

    def entrada_rapida(self,tela,elite_selecionado=False):
        """A interface reage aos modelos enquanto a alternativa de OCR trabalha."""
        self.tpl.update(_MODELOS_APRENDIDOS)
        acao=self._entrada(tela,elite_selecionado,texto=False)
        if 'ponto' not in acao or acao['acao']=='abrir_portal':
            try:
                self.texto_erro=self._texto_resultados.get_nowait()
            except queue.Empty:pass
            else:
                # Resultado antigo nunca vira clique. O OCR só ensina modelos;
                # a ação precisa ser reconhecida de novo na captura atual.
                self.tpl.update(_MODELOS_APRENDIDOS)
                acao=self._entrada(tela,elite_selecionado,texto=False)
            if ('ponto' not in acao or acao['acao']=='abrir_portal') and (self._texto_tarefa is None or not self._texto_tarefa.is_alive()):
                imagem=tela.copy();dificuldade=self.dificuldade
                def reconhecer():
                    try:
                        ui=InterfaceJardim();ui.dificuldade=dificuldade
                        ui.entrada(imagem,elite_selecionado)
                        erro=None
                    except Exception as exc:erro=str(exc)
                    try:self._texto_resultados.put_nowait(erro)
                    except queue.Full:pass
                self._texto_tarefa=threading.Thread(target=reconhecer,daemon=True,name='jardim-ocr')
                self._texto_tarefa.start()
        return self.memorizar_controle(tela,acao)

    def memorizar_modelo(self,tela,nome,ponto,largura=160):
        x,y=ponto;h,w=tela.shape[:2];rx=largura//2
        if x-rx<0 or x+rx>w or y-9<0 or y+9>h:return
        modelo=cv2.cvtColor(tela[y-9:y+9,x-rx:x+rx],cv2.COLOR_BGR2GRAY).copy()
        self.tpl[nome]=modelo;_MODELOS_APRENDIDOS[nome]=modelo
        if self._pasta_modelos and nome in ('jardim_grupo_atual','jardim_grupo_entrar_atual','jardim_opcao_entrar_atual','jardim_altar_nome_atual'):
            try:
                self._pasta_modelos.mkdir(parents=True,exist_ok=True)
                ok,png=cv2.imencode('.png',modelo)
                if ok:
                    temporario=self._pasta_modelos/(nome+'.'+str(threading.get_ident())+'.tmp')
                    temporario.write_bytes(png.tobytes());temporario.replace(self._pasta_modelos/(nome+'.png'))
            except OSError:pass

    def textos_regiao(self,tela,roi):
        x0,y0,x1,y1=map(round,roi);h,w=tela.shape[:2]
        x0,y0=max(0,x0),max(0,y0);x1,y1=min(w,x1),min(h,y1)
        if x1<=x0 or y1<=y0:return []
        textos=[dict(t,ponto=(t['ponto'][0]+x0,t['ponto'][1]+y0)) for t in self.textos(tela[y0:y1,x0:x1])]
        for t in textos:
            if t['nome'] in {'grupodemazmorra','grupodecalabouco','dungeongroup','dungeonparty','partydungeon'}:
                self.memorizar_modelo(tela,'jardim_grupo_atual',t['ponto'],220)
        return textos

    def selecao_confirmada(self,tela,acao):
        """Confere a borda colorida da aba, não apenas o envio do clique."""
        if acao.get('acao')!='selecionar_'+self.dificuldade:return False
        x,y=acao['ponto'];s=getattr(self,'_escala_painel',1.)
        h,w=tela.shape[:2];rx,ry=round(31*s),round(10*s)
        if x-rx<0 or y-ry<0 or x+rx>=w or y+ry>=h:return False
        recorte=tela[y-ry:y+ry,x-rx:x+rx+1].astype(np.int16)
        b,g,r=cv2.split(recorte)
        cor=(b-r>10)&(g-r>10)&(g>65)
        borda=max(1,round(3*s))
        return bool(cor[:borda].mean()>.4 and cor.mean()>.15)

    def reconfirmar(self,tela,acao,selecionado=False):
        # Reconfirma apenas o texto ja reconhecido; evita outro OCR completo
        # entre reconhecer um botao e clicar nele.
        if 'ponto' not in acao:return dict(acao='aguardar_portal')
        x,y=acao['ponto'];cache=getattr(self,'_controle',None)
        if cache is None or cache['acao']!=acao['acao']:return self.entrada_rapida(tela,selecionado)
        h,w=tela.shape[:2];x0,y0=max(0,x-42),max(0,y-15);x1,y1=min(w,x+42),min(h,y+15)
        g=cv2.cvtColor(tela[y0:y1,x0:x1],cv2.COLOR_BGR2GRAY)
        modelo=cache['modelo']
        if g.shape[0]<modelo.shape[0] or g.shape[1]<modelo.shape[1]:return dict(acao='aguardar_portal')
        _,score,_,p=cv2.minMaxLoc(cv2.matchTemplate(g,modelo,cv2.TM_CCOEFF_NORMED))
        if score<.90:return dict(acao='aguardar_portal')
        return dict(acao,ponto=(x0+p[0]+modelo.shape[1]//2,y0+p[1]+modelo.shape[0]//2))

    def textos(self,tela):
        if self.ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            self.ocr=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1,use_cls=False)
        fator=max(1.,min(2.,1600/tela.shape[1]))
        linhas,_=self.ocr(cv2.resize(tela,None,fx=fator,fy=fator))
        resultado=[]
        for caixa,texto,score in linhas or []:
            c=np.asarray(caixa,dtype=float)/fator
            if float(score)>=.8 and c.shape==(4,2) and np.isfinite(c).all():
                resultado.append(dict(nome=normalizar(texto),ponto=tuple(map(lambda v:round(float(v)),c.mean(axis=0)))))
        return resultado

    def entrada(self,tela,elite_selecionado=False):
        acao=self._entrada(tela,elite_selecionado)
        return self.memorizar_controle(tela,acao)

    def memorizar_controle(self,tela,acao):
        if 'ponto' in acao:
            x,y=acao['ponto'];h,w=tela.shape[:2]
            if 36<=x<w-36 and 9<=y<h-9:
                self._controle=dict(acao=acao['acao'],modelo=cv2.cvtColor(tela[y-9:y+9,x-36:x+36],cv2.COLOR_BGR2GRAY).copy())
                if acao['acao']=='entrar_grupo_mazmorra':self.memorizar_modelo(tela,'jardim_grupo_entrar_atual',(x,y),72)
                elif acao['acao']=='entrar_jardim':self.memorizar_modelo(tela,'jardim_opcao_entrar_atual',(x,y),180)
                elif acao['acao']=='abrir_portal' and acao.get('origem')=='texto':self.memorizar_modelo(tela,'jardim_altar_nome_texto',(x,y),140)
        return acao

    @staticmethod
    def _marcador_verde(tela):
        """Localiza o marcador verde do altar quando o template perdeu escala."""
        if tela.ndim!=3:return None
        b,g,r=[tela[...,i].astype(np.int16) for i in range(3)]
        mask=((g>155)&(g>r+35)&(g>b+20)&(r<150)).astype(np.uint8)*255
        n,labels,stats,cent=cv2.connectedComponentsWithStats(mask,8)
        h,w=mask.shape;melhor=None
        for i in range(1,n):
            x,y,ww,hh,area=stats[i]
            if area<12 or area>max(1800,int(w*h*.015)) or y<max(4,int(h*.04)) or y>int(h*.82):continue
            # descarta barras longas e texto; o marcador é compacto.
            if ww>hh*6 or hh>ww*6:continue
            cx,cy=cent[i];dist=((cx-w*.5)**2+(cy-h*.42)**2)**.5
            score=area/(1+dist*.02)
            if melhor is None or score>melhor[0]:melhor=(score,(round(float(cx)),round(float(cy))))
        return melhor[1] if melhor else None

    def grupo_por_texto(self,textos,w,h):
        titulo=next((t for t in textos if t['nome'] in {'grupodemazmorra','grupodecalabouco','dungeongroup','dungeonparty','partydungeon'}),None)
        if titulo:
            x,y=titulo['ponto']
            botao=next((t for t in textos if t['nome'] in {'entrar','enter','ingresar'}
                and abs(t['ponto'][0]-x)<w*.3 and h*.15<t['ponto'][1]-y<h*.65),None)
            return dict(acao='entrar_grupo_mazmorra',ponto=botao['ponto']) if botao else dict(acao='aguardar_mazmorra')
        return None

    def _entrada(self,tela,elite_selecionado=False,texto=True):
        # A assinatura comum permite reaproveitar o controlador de entrada;
        # o booleano significa que a dificuldade desejada ja foi selecionada.
        h,w=tela.shape[:2]
        roi_painel=(w*.12,h*.08,w*.88,h*.85)
        titulo=self.achar(tela,'jardim_titulo_atual',roi=roi_painel,limiar=.94) if self.tpl.get('jardim_titulo_atual') is not None else None
        if not titulo:titulo=self.achar(tela,'titulo_calabouco',roi=roi_painel,limiar=.92)
        textos=[]
        if not titulo:
            grupo=self.achar(tela,'jardim_grupo_atual',roi=roi_painel,limiar=.94) if self.tpl.get('jardim_grupo_atual') is not None else None
            if not grupo:grupo=self.achar(tela,'titulo_mazmorra',roi=roi_painel,limiar=.92)
            if grupo:
                x,y=grupo['ponto'];s=grupo['escala']
                roi_botao=(x-260*s,y+220*s,x+260*s,y+520*s)
                botao=self.achar(tela,'jardim_grupo_entrar_atual',roi_botao,.94) if self.tpl.get('jardim_grupo_entrar_atual') is not None else None
                if not botao:botao=self.achar(tela,'entrar_mazmorra',roi_botao,.89)
                if botao:return dict(acao='entrar_grupo_mazmorra',ponto=botao['ponto'])
                if not texto:return dict(acao='aguardar_mazmorra')
                textos_grupo=self.textos_regiao(tela,(w*.15,h*.1,w*.85,h*.87))
                return self.grupo_por_texto(textos_grupo,w,h) or dict(acao='aguardar_mazmorra')
        if titulo:
            x,y=titulo['ponto'];s=titulo['escala']
            self._escala_painel=s
            roi=(x-330*s,y+12*s,x+330*s,y+610*s)
            modelo='jardim_entrar_atual' if elite_selecionado else 'jardim_'+self.dificuldade+'_atual'
            botao=self.achar(tela,modelo,roi,.94) if self.tpl.get(modelo) is not None else None
            if not botao:botao=self.achar(tela,'entrar' if elite_selecionado else ('elite' if self.dificuldade=='elite' else 'jardim_dificil'),roi,.88)
            if botao:return dict(acao='confirmar_calabouco' if elite_selecionado else 'selecionar_'+self.dificuldade,ponto=botao['ponto'])
            if not texto:return dict(acao='aguardar_calabouco')
            textos=self.textos_regiao(tela,roi)
            candidatos=[t for t in textos if abs(t['ponto'][0]-x)<330*s and 12*s<t['ponto'][1]-y<610*s]
            nomes={'entrar','enter','ingresar','aceptar','confirmar','confirm'} if elite_selecionado else ({'elite'} if self.dificuldade=='elite' else {'dificil','diffcil','difficil','hard'})
            b=next((t for t in candidatos if t['nome'] in nomes),None)
            if b:return dict(acao='confirmar_calabouco' if elite_selecionado else 'selecionar_'+self.dificuldade,ponto=b['ponto'])
            return dict(acao='aguardar_calabouco')
        if self.tpl.get('jardim_opcao_entrar_atual') is not None:
            opcao=self.achar(tela,'jardim_opcao_entrar_atual',(w*.15,h*.4,w*.85,h*.94),.96)
            if opcao:return dict(acao='entrar_jardim',ponto=opcao['ponto'])
        # Menu aberto tem prioridade sobre qualquer marcador do cenário.
        # Exige os dois rótulos e a disposição vertical da captura validada.
        roi_menu=(w*.15,h*.6,w*.85,h*.95)
        entrar=self.achar(tela,'jardim_menu_entrar_jardim',roi_menu,.93,binario='branco') if self.tpl.get('jardim_menu_entrar_jardim') is not None else None
        if entrar:
            fechar=self.achar(tela,'jardim_menu_cerrar',roi_menu,.93,binario='branco') if self.tpl.get('jardim_menu_cerrar') is not None else None
            if fechar and abs(fechar['ponto'][0]-entrar['ponto'][0])<30*entrar['escala'] and 12*entrar['escala']<fechar['ponto'][1]-entrar['ponto'][1]<60*entrar['escala']:
                return dict(acao='entrar_jardim',ponto=entrar['ponto'])
        if not texto:
            # O marcador só é candidato: o controlador ainda confere o altar
            # binariamente antes de enviar a interação. Não aguarda OCR aqui.
            controle=getattr(self,'_controle',None)
            if controle is None or controle['acao']=='abrir_portal':
                if self.tpl.get('jardim_altar_nome_texto') is not None:
                    altar=self.achar(tela,'jardim_altar_nome_texto',limiar=.96)
                    if altar:return dict(acao='abrir_portal',ponto=altar['ponto'],duplo=True)
                altar=self.achar(tela,'jardim_altar_bin',limiar=.72,binario='verde')
                if altar:return dict(acao='abrir_portal',ponto=altar['ponto'],duplo=True)
            return dict(acao='aguardar_portal')
        textos=self.textos_regiao(tela,(w*.15,h*.1,w*.85,h*.87))
        grupo_texto=self.grupo_por_texto(textos,w,h)
        if grupo_texto:return grupo_texto
        # Pode estar em outro idioma ou ter escala sem modelo correspondente.
        titulo_texto=next((t for t in textos if t['nome'] in {'calaboucoinstantaneo','instantdungeon','dungeon','calabozo'}),None)
        if titulo_texto:
            x,y=titulo_texto['ponto']
            nomes={'entrar','enter','ingresar','confirmar','confirm'} if elite_selecionado else ({'elite'} if self.dificuldade=='elite' else {'dificil','diffcil','difficil','hard'})
            b=next((t for t in textos if t['nome'] in nomes and abs(t['ponto'][0]-x)<w*.3 and y<t['ponto'][1]<y+h*.55),None)
            if b:return dict(acao='confirmar_calabouco' if elite_selecionado else 'selecionar_'+self.dificuldade,ponto=b['ponto'])
            return dict(acao='aguardar_calabouco')
        for t in textos:
            n=t['nome']
            if any(v in n for v in ('jardim','aviary','jardinceleste','jardinaereo')) and any(v in n for v in ('entrar','enter','ingresar','entrance')):
                return dict(acao='entrar_jardim',ponto=t['ponto'])
        for t in textos:
            if t['nome'] in {'altardaascensao','altardaascensio','altardeascension','altardelaascension','altarofascension','ascensionaltar'}:
                return dict(acao='abrir_portal',ponto=t['ponto'],duplo=True,origem='texto')
        if getattr(self,'_controle',None) is None:
            # O marcador do altar fica muito menor em notebooks/escala do
            # Windows. Tenta primeiro o modelo específico e, se necessário,
            # o mesmo marcador verde usado pelo portal da Mina.
            altar=self.achar(tela,'jardim_altar_bin',limiar=.72,binario='verde')
            if altar:return dict(acao='abrir_portal',ponto=altar['ponto'],duplo=True)
            portal=self.achar(tela,'portal_bin',limiar=.70,binario='verde')
            if portal:return dict(acao='abrir_portal',ponto=portal['ponto'],duplo=True)
            ponto=self._marcador_verde(tela)
            if ponto:return dict(acao='abrir_portal',ponto=ponto,duplo=True)
        return dict(acao='aguardar_portal')
