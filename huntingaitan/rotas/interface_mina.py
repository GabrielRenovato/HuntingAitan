"""Reconhece somente controles conhecidos da saida e entrada da Mina."""
from huntingaitan.recursos import DADOS
from pathlib import Path
import cv2,numpy as np
from huntingaitan.visao.avisos_hunt import melhor

P=DADOS
ESCALAS=(1.,.9,1.1,.8,1.25,1.5)
DIFICULDADES={'normal':'normal','facil':'facil','easy':'facil',
              'dificil':'dificil','hard':'dificil','elite':'elite','infernal':'infernal'}

class InterfaceMina:
    def __init__(self,ocr=None):
        self.ocr=ocr
        self.nome_personagem=''
        nomes=['grupo','sair_grupo','pergunta','confirmar','elite','titulo_calabouco','titulo_mazmorra','entrar','entrar_mazmorra','portal_bin','entrar_mina_bin']
        self.tpl={n:cv2.imread(str(P/f'tpl_mina_{n}.png'),0) for n in nomes}
        if any(t is None for t in self.tpl.values()):raise RuntimeError('Modelos de interface da Mina ausentes.')
        for n in ['confirmar','elite','entrar','entrar_mazmorra']:self.tpl[n]=self.tpl[n][:,15:-15]
        # O fundo e a borda mudam com o realce do botao. Compara a faixa do
        # texto, dentro da janela ja reconhecida, sem depender desse estado.
        self.tpl['entrar_mazmorra']=self.tpl['entrar_mazmorra'][6:21,7:-7]

    def entrada_rapida(self,tela,elite_selecionado=False):
        from huntingaitan.rotas.entrada_mina_visual import ReconhecimentoMina
        if not hasattr(self,'_entrada_alternativa'):self._entrada_alternativa=ReconhecimentoMina(self)
        return self._entrada_alternativa.entrada(tela,elite_selecionado)

    def achar(self,tela,nome,roi=None,limiar=.90,binario=None):
        g=cv2.cvtColor(tela,cv2.COLOR_BGR2GRAY) if tela.ndim==3 else tela
        ox=oy=0
        if roi is not None:
            x0,y0,x1,y1=roi;ox,oy=max(0,int(x0)),max(0,int(y0));g=g[oy:max(0,int(y1)),ox:max(0,int(x1))]
        if g.size==0:return None
        if binario=='verde':
            if tela.ndim!=3:return None
            b,v,r=[tela[...,i].astype(int) for i in range(3)];g=((v>170)&(r<130)&(b<130)).astype(np.uint8)*255
        elif binario=='branco':g=(g>210).astype(np.uint8)*255
        cache=getattr(self,'_modelos_escalados',None)
        if cache is None:self._modelos_escalados=cache={}
        modelo=self.tpl[nome]
        anterior=cache.get(nome)
        if anterior is None or anterior[0] is not modelo:
            anterior=(modelo,{s:cv2.resize(modelo,None,fx=s,fy=s) for s in ESCALAS})
            cache[nome]=anterior
        escalas=sorted(ESCALAS,key=lambda s:s!=getattr(self,'_escala_interface',None))
        for escala in escalas:
            t=anterior[1][escala]
            score,(x,y)=melhor(g,t)
            if score>=limiar:
                self._escala_interface=escala
                return dict(ponto=(ox+x+t.shape[1]//2,oy+y+t.shape[0]//2),xy=(ox+x,oy+y),escala=escala,score=float(score),tamanho=(t.shape[1],t.shape[0]))
        return None

    def saida(self,tela):
        pergunta=self.achar(tela,'pergunta',limiar=.94)
        if pergunta:
            x,y=pergunta['ponto'];s=pergunta['escala']
            confirmar=self.achar(tela,'confirmar',(x-160*s,y+15*s,x+140*s,y+100*s),.88)
            if confirmar:return self.lembrar_saida(tela,dict(acao='confirmar_saida',ponto=confirmar['ponto'],score=confirmar['score']),[pergunta,confirmar])
            return dict(acao='aguardar_confirmacao')
        sair=self.achar(tela,'sair_grupo',limiar=.92)
        if sair:return self.lembrar_saida(tela,dict(acao='sair_grupo',ponto=sair['ponto'],score=sair['score']),[sair])
        grupo=self.achar(tela,'grupo',limiar=.90)
        if grupo:
            x,y=grupo['xy'];s=grupo['escala']
            return self.lembrar_saida(tela,dict(acao='abrir_menu_grupo',ponto=(round(x+60*s),round(y+32*s)),botao='right',score=grupo['score']),[grupo])
        aprendida=self.saida_aprendida(tela)
        # O menu do grupo continua visivel atras da pergunta "Sair do grupo?".
        # Se essa etapa ja foi clicada, o recorte aprendido dela nao pode
        # esconder a etapa seguinte: le a tela de novo para achar o Confirmar.
        ordem={'abrir_menu_grupo':0,'sair_grupo':1,'confirmar_saida':2}
        anterior=getattr(self,'_ultima_saida',None)
        if aprendida and not (anterior in ordem and ordem[aprendida['acao']]<=ordem[anterior] and aprendida['acao']!='confirmar_saida'):return aprendida
        acao=self.saida_texto(tela)
        self.aprender_saida(tela,acao)
        return acao

    # No Wine a fonte do jogo nao bate com os modelos do Windows e cada etapa da
    # saida do grupo virava OCR de tela (7 a 17 s). O recorte do proprio Wine,
    # aprendido quando o OCR acha o controle, reconhece a mesma etapa em ms.
    ORDEM_SAIDA=('confirmar_saida','sair_grupo','abrir_menu_grupo')
    PASTA_SAIDA=None
    def _pasta_saida(self):
        if self.PASTA_SAIDA is not None:return Path(self.PASTA_SAIDA)
        from huntingaitan.recursos import RAIZ
        return RAIZ/'app_sessions'/'tpl_wine'
    def _saidas_aprendidas(self):
        if getattr(self,'_aprendidas',None) is None:
            import json
            self._aprendidas={}
            pasta=self._pasta_saida()
            for acao in self.ORDEM_SAIDA:
                meta=pasta/f'saida_{acao}.json'
                try:
                    m=json.loads(meta.read_text())
                    partes=[cv2.imread(str(pasta/f'saida_{acao}_{i}.png'),0) for i in range(len(m['offsets']))]
                    if all(x is not None for x in partes):self._aprendidas[acao]=dict(m,partes=partes)
                except (OSError,ValueError,KeyError):pass
        return self._aprendidas
    def aprender_saida(self,tela,acao):
        if acao.get('acao') not in self.ORDEM_SAIDA or 'ponto' not in acao:return
        prova=getattr(self,'_saida_confirmada',None)
        if not prova or not prova['provas'] or prova['acao'].get('acao')!=acao['acao']:return
        provas=prova['provas'][:1] if acao['acao']=='abrir_menu_grupo' else prova['provas']
        if any(cv2.cvtColor(pt,cv2.COLOR_BGR2GRAY).std()<12 for _,pt in provas):return
        (x0,y0,_,_),_=provas[0]
        m=dict(origem=(x0,y0),tela=list(tela.shape[:2]),offsets=[(r[0]-x0,r[1]-y0) for r,_ in provas],ponto=(acao['ponto'][0]-x0,acao['ponto'][1]-y0),botao=acao.get('botao','left'))
        partes=[cv2.cvtColor(pt,cv2.COLOR_BGR2GRAY) for _,pt in provas]
        self._saidas_aprendidas()[acao['acao']]=dict(m,partes=partes)
        try:
            import json
            pasta=self._pasta_saida();pasta.mkdir(parents=True,exist_ok=True)
            for i,pt in enumerate(partes):cv2.imwrite(str(pasta/f'saida_{acao["acao"]}_{i}.png'),pt)
            (pasta/f'saida_{acao["acao"]}.json').write_text(json.dumps(m))
        except (OSError,cv2.error):pass
    def saida_aprendida(self,tela):
        aprendidas=self._saidas_aprendidas()
        if not aprendidas:return None
        g=cv2.cvtColor(tela,cv2.COLOR_BGR2GRAY) if tela.ndim==3 else tela
        for acao in self.ORDEM_SAIDA:
            a=aprendidas.get(acao)
            if not a:continue
            primeira=a['partes'][0]
            # So perto de onde o controle apareceu: o nome do personagem tambem
            # aparece sobre a cabeca e no chat.
            if list(g.shape[:2])!=list(a.get('tela',g.shape[:2])):continue
            ox,oy=a.get('origem',(0,0));m=60
            bx,by=max(0,ox-m),max(0,oy-m)
            area=g[by:oy+primeira.shape[0]+m,bx:ox+primeira.shape[1]+m]
            if primeira.shape[0]>area.shape[0] or primeira.shape[1]>area.shape[1]:continue
            score,(x,y)=melhor(area,primeira);x+=bx;y+=by
            if score<.93:continue
            regioes=[(x,y,x+primeira.shape[1],y+primeira.shape[0])];ok=True
            for (dx,dy),parte in zip(a['offsets'][1:],a['partes'][1:]):
                px,py=x+dx,y+dy;h,w=parte.shape
                roi=g[max(0,py-6):py+h+6,max(0,px-6):px+w+6]
                if roi.shape[0]<h or roi.shape[1]<w or melhor(roi,parte)[0]<.93:ok=False;break
                regioes.append((px,py,px+w,py+h))
            if not ok:continue
            r=dict(acao=acao,ponto=(x+a['ponto'][0],y+a['ponto'][1]),score=float(score))
            if a.get('botao','left')!='left':r['botao']=a['botao']
            return self.lembrar_saida(tela,r,regioes)
        return None

    def lembrar_saida(self,tela,acao,regioes):
        h,w=tela.shape[:2];provas=[]
        for r in regioes:
            if isinstance(r,dict):
                x,y=r['xy'];rw,rh=r['tamanho'];r=(x,y,x+rw,y+rh)
            x0,y0,x1,y1=map(round,r);x0=max(0,x0);y0=max(0,y0);x1=min(w,x1);y1=min(h,y1)
            if x1<=x0 or y1<=y0:continue
            patch=tela[y0:y1,x0:x1]
            if patch.std()<3:continue
            provas.append(((x0,y0,x1,y1),patch.copy()))
        if len(provas)!=len(regioes):provas=[]
        self._saida_confirmada=dict(acao=dict(acao),shape=tela.shape,provas=provas)
        return acao

    def registrar_saida_enviada(self,acao):
        self._ultima_saida=acao

    def reconfirmar_saida(self,tela):
        prova=getattr(self,'_saida_confirmada',None)
        # Cabeçalho e menu podem continuar visíveis atrás da etapa seguinte.
        # Somente a pergunta final, que já tem prioridade, permite o atalho.
        if prova and prova['acao']['acao']=='confirmar_saida' and prova['shape']==tela.shape and prova['provas']:
            if all(np.array_equal(tela[y0:y1,x0:x1],antes) for (x0,y0,x1,y1),antes in prova['provas']):
                return dict(prova['acao'])
        # Mudança de texto, posição, resolução ou realce exige reconhecer de novo.
        return self.saida(tela)

    def saida_texto(self,tela,area=None):
        # Fallback para os mesmos controles do cliente em ingles/espanhol.
        # Botoes de confirmacao exigem a pergunta reconhecida por perto.
        from huntingaitan.visao.dialogos_evento import normalizar
        if self.ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            self.ocr=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1,use_cls=False)
        h,w=tela.shape[:2]
        if area is None:
            anterior=getattr(self,'_ultima_saida',None)
            roi=(0,round(h*.35),round(w*.4),round(h*.95)) if anterior=='abrir_menu_grupo' else (round(w*.2),round(h*.1),round(w*.8),round(h*.8)) if anterior=='sair_grupo' else None
            if roi:
                localizado=self.saida_texto(tela,roi)
                if localizado['acao']!='aguardar_saida':return localizado
        x0,y0,x1,y1=area or (0,0,w,h);fator=min(2.,1600/max(y1-y0,x1-x0))
        linhas,_=self.ocr(cv2.resize(tela[y0:y1,x0:x1],None,fx=fator,fy=fator))
        textos=[]
        for caixa,texto,score in linhas or []:
            if float(score)<.85:continue
            c=np.asarray(caixa,dtype=float)/fator
            if c.shape!=(4,2) or not np.isfinite(c).all():continue
            c+=np.asarray((x0,y0))
            textos.append(dict(nome=normalizar(texto),x=float(c[:,0].mean()),y=float(c[:,1].mean()),esquerda=float(c[:,0].min()),baixo=float(c[:,1].max()),altura=float(c[:,1].max()-c[:,1].min()),caixa=(c[:,0].min(),c[:,1].min(),c[:,0].max(),c[:,1].max())))
        sair={'sairdogrupo','leaveparty','leavetheparty','leavegroup','leavethegroup','salirdelgrupo'}
        perguntas=[t for t in textos if t['nome'] in sair]
        for q in perguntas:
            confirmar=[t for t in textos if t['nome'] in ('confirmar','confirm','yes','sim','aceptar') and abs(t['x']-q['x'])<w*.22 and 8<t['y']-q['y']<h*.2]
            if confirmar:
                b=min(confirmar,key=lambda t:abs(t['x']-q['x']))
                return self.lembrar_saida(tela,dict(acao='confirmar_saida',ponto=(round(b['x']),round(b['y']))),[q['caixa'],b['caixa']])
            if q['x']<w*.35 and q['y']>h*.4:return self.lembrar_saida(tela,dict(acao='sair_grupo',ponto=(round(q['x']),round(q['y']))),[q['caixa']])
        # O cabecalho pequeno pode ser lido como "Grupolnfomacadivado".
        # Usa o nome exato do personagem selecionado, junto das barras de
        # HP/MP, em vez de adivinhar o texto ou clicar numa posicao fixa.
        jogador=normalizar(getattr(self,'nome_personagem',''))
        for t in textos:
            if jogador and t['nome']==jogador and t['x']<w*.3 and h*.4<t['y']<h*.8:
                x,y=round(t['x']),round(t['y'])
                recorte=tela[max(0,y-10):min(h,y+35),max(0,x-70):min(w,x+140)]
                if recorte.ndim!=3 or recorte.shape[2]<3:continue
                b,g,r=[recorte[...,i].astype(int) for i in range(3)]
                if np.count_nonzero((r>130)&(g<110)&(b<110))>=20 and np.count_nonzero((b>130)&(g<130)&(r<110))>=20:
                    return self.lembrar_saida(tela,dict(acao='abrir_menu_grupo',ponto=(x,y),botao='right'),[t['caixa'],(max(0,x-70),max(0,y-10),min(w,x+140),min(h,y+35))])
        for t in textos:
            if t['x']<w*.3 and t['y']>h*.4 and any(n in t['nome'] for n in ('partyinformation','groupinformation','informacaodogrupo','grupoinformacao')):
                escala=max(.6,min(2.5,t['altura']/12))
                return self.lembrar_saida(tela,dict(acao='abrir_menu_grupo',ponto=(round(t['esquerda']+60*escala),round(t['baixo']+20*escala)),botao='right'),[t['caixa']])
        return dict(acao='aguardar_saida')

    def entrada(self,tela,elite_selecionado=False):
        grupo=self.achar(tela,'titulo_mazmorra',limiar=.92)
        if grupo:
            x,y=grupo['ponto'];s=grupo['escala']
            botao=self.achar(tela,'entrar_mazmorra',(x-260*s,y+220*s,x+260*s,y+520*s),.89)
            if botao:return dict(acao='entrar_grupo_mazmorra',ponto=botao['ponto'])
            return dict(acao='aguardar_mazmorra')
        titulo=self.achar(tela,'titulo_calabouco',limiar=.92)
        if titulo:
            x,y=titulo['ponto'];s=titulo['escala'];roi=(x-330*s,y+12*s,x+330*s,y+610*s)
            nome='entrar' if elite_selecionado else 'elite';botao=self.achar(tela,nome,roi,.88)
            if botao:return dict(acao='confirmar_calabouco' if elite_selecionado else 'selecionar_elite',ponto=botao['ponto'])
            return dict(acao='aguardar_calabouco')
        menu=self.achar(tela,'entrar_mina_bin',limiar=.88,binario='branco')
        if menu:return dict(acao='entrar_mina_1',ponto=menu['ponto'])
        if not getattr(self,'portal_permitido',True):return dict(acao='aguardar_portal')
        portal=self.achar(tela,'portal_bin',limiar=.83,binario='verde')
        if portal:return dict(acao='abrir_portal',ponto=portal['ponto'],duplo=True)
        return dict(acao='aguardar_portal')

class VerificadorElite:
    def __init__(self,ocr=None,dificuldade='elite',auto_escala=True):
        self.ocr=ocr;self.dificuldade=dificuldade;self.auto_escala=auto_escala;self.diagnostico={}
    def confirmar(self,tela):
        if self.ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            # O HUD fica sempre na horizontal. O classificador de orientacao
            # girava "Hard" em 180 graus na captura real do cliente ingles.
            self.ocr=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1,use_cls=False)
        from huntingaitan.visao.dialogos_evento import normalizar
        h,w=tela.shape[:2]
        areas=[(min(w,480),min(h,480),3.)]
        if self.auto_escala:
            # A primeira leitura preserva o HUD pequeno em qualquer resolucao.
            # A segunda acompanha HUD ampliado; a terceira amplia a busca para
            # um indicador deslocado. Cada recorte e normalizado antes do OCR.
            escala=max(1.,min(3.,h/1080))
            areas.extend([(min(w,round(480*escala)),min(h,round(480*escala)),3/escala),
                          (min(w,max(480,round(w*.4))),min(h,max(480,round(h*.75))),None)])
        vistos=set();self.diagnostico=dict(resolucao=[w,h],automatico=self.auto_escala,tentativas=0,indicador=None,escala_texto=None)
        for largura,altura,fator in areas:
            if (largura,altura) in vistos:continue
            vistos.add((largura,altura));roi=tela[:altura,w-largura:]
            fator=fator or min(3.,1440/max(largura,altura))
            roi=cv2.resize(roi,None,fx=fator,fy=fator,interpolation=cv2.INTER_CUBIC)
            linhas,_=self.ocr(roi);self.diagnostico['tentativas']+=1
            indicadores=[l for l in linhas or [] if normalizar(l[1]) in DIFICULDADES and float(l[2])>=.75]
            if not indicadores:continue
            nomes={DIFICULDADES[normalizar(l[1])] for l in indicadores}
            self.diagnostico.update(indicador='/'.join(sorted(nomes)),texto_indicador=sorted({l[1] for l in indicadores}),recorte=[w-largura,0,w,altura])
            if nomes!={self.dificuldade}:return False
            l=max(indicadores,key=lambda l:float(l[2]));caixa=np.asarray(l[0],dtype=float)
            if caixa.shape==(4,2) and np.isfinite(caixa).all():
                altura_texto=(np.linalg.norm(caixa[3]-caixa[0])+np.linalg.norm(caixa[2]-caixa[1]))/2/fator
                self.diagnostico['escala_texto']=round(float(altura_texto)/12,2)
            self.diagnostico['confianca']=round(float(l[2]),3)
            return True
        return False

    def resumo(self):
        d=self.diagnostico;res='x'.join(map(str,d.get('resolucao',[])))
        return 'esperado '+self.dificuldade+'; indicador '+str(d.get('indicador') or 'ilegivel')+'; tela '+res+'; escala automatica '+('ativa' if self.auto_escala else 'desativada')
