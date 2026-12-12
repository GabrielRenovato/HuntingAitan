"""Reconhecimento dos controles conhecidos do Luis Mandez e do inventario."""
import re,cv2,numpy as np
from pathlib import Path
from huntingaitan.rotas.interface_mina import InterfaceMina
from huntingaitan.rotas.servico_npc import normalizar,inteiro_moeda,nome_corresponde
from huntingaitan.recursos import DADOS

# Texto de cada modelo de NPC, para a alternativa por OCR no Wine.
TEXTO_MODELO={'npc_pergunta_reparo':'reparartodososequipamentos','npc_pergunta_venda':'venderoitem',
              'npc_inventario':'inventario','npc_inventario_atual':'inventario',
              'npc_comercio':'comercio','npc_comercio_atual':'comercio'}

OCR_TELA_VALIDO=3.

class InterfaceNPC(InterfaceMina):
    def __init__(self,ocr=None):
        super().__init__(ocr)
        self._localizados={};self._npc_roi=None
        for n in ('reparar_todo','pergunta_reparo','pergunta_venda','inventario','comercio','tienda','classe','nome'):
            self.tpl['npc_'+n]=cv2.imread(str(DADOS/f'tpl_npc_{n}.png'),0)
            if self.tpl['npc_'+n] is None:raise RuntimeError('Modelo do NPC ausente: '+n)
        self.menu_atual={n:cv2.imread(str(DADOS/f'tpl_npc_menu_{n}_atual.png'),0) for n in ('reparar','tienda')}
        for nome in ('compra','reparar_mina'):
            self.tpl['npc_menu_'+nome]=cv2.imread(str(DADOS/f'tpl_npc_menu_{nome}.png'),0)
        self.confirmar_atual=cv2.imread(str(DADOS/'tpl_npc_confirmar_atual.png'),0)
        self.tpl['npc_dialogo_atual']=cv2.imread(str(DADOS/'tpl_npc_dialogo_atual.png'),0)
        self.tpl['npc_menu_cerrar']=cv2.imread(str(DADOS/'tpl_jardim_menu_cerrar.png'),0)
        for nome in ('inventario','comercio'):
            self.tpl['npc_'+nome+'_atual']=cv2.imread(str(DADOS/f'tpl_npc_{nome}_atual.png'),0)

    def achar_npc(self,tela,nome,limiar=.90):
        anterior=self._localizados.get(nome)
        if anterior:
            x,y=anterior['xy'];w,h=anterior['tamanho']
            atual=self.achar(tela,nome,(x-12,y-12,x+w+12,y+h+12),limiar)
            if atual:
                self._localizados[nome]=atual;return atual
        atual=self.achar(tela,nome,limiar=limiar)
        if not atual and nome in TEXTO_MODELO:
            from huntingaitan.plataforma import rodando_no_wine
            if rodando_no_wine():
                # A fonte do jogo no Wine nao bate com os modelos do Windows e cada
                # busca virava OCR da tela inteira (4 a 16 s). O recorte do proprio
                # Wine, aprendido na primeira leitura por OCR, acha o texto em ms.
                if self._modelo_wine(nome) is not None:atual=self.achar(tela,nome+'_wine',limiar=.93)
                if not atual:
                    atual=self.achar_npc_texto(tela,nome,anterior)
                    if atual:self._aprender_wine(nome,tela,atual)
        if atual:self._localizados[nome]=atual
        return atual

    PASTA_WINE=None
    def _pasta_wine(self):
        if self.PASTA_WINE is not None:return Path(self.PASTA_WINE)
        from huntingaitan.recursos import RAIZ
        return RAIZ/'app_sessions'/'tpl_wine'
    def _modelo_wine(self,nome):
        chave=nome+'_wine'
        if chave not in self.tpl:
            arquivo=self._pasta_wine()/(nome+'.png')
            self.tpl[chave]=cv2.imread(str(arquivo),0) if arquivo.exists() else None
        return self.tpl[chave]
    def _aprender_wine(self,nome,tela,achado):
        x,y=achado['xy'];w,h=achado['tamanho']
        g=cv2.cvtColor(tela,cv2.COLOR_BGR2GRAY) if tela.ndim==3 else tela
        if x<0 or y<0 or x+w>g.shape[1] or y+h>g.shape[0]:return
        recorte=g[y:y+h,x:x+w].copy()
        if recorte.size==0 or recorte.std()<12:return
        self.tpl[nome+'_wine']=recorte
        try:
            pasta=self._pasta_wine();pasta.mkdir(parents=True,exist_ok=True)
            cv2.imwrite(str(pasta/(nome+'.png')),recorte)
        except (OSError,cv2.error):pass

    def achar_npc_texto(self,tela,nome,anterior=None):
        """No Wine a fonte do jogo sai diferente e o modelo de texto falha; acha o mesmo
        texto pelo OCR e devolve a posicao que o modelo teria, na escala 1."""
        alvo=TEXTO_MODELO[nome];modelo=self.tpl[nome];h,w=modelo.shape[:2]
        offsets=self.__dict__.setdefault('_offset_texto',{})
        if nome not in offsets:
            # Onde o texto fica dentro do recorte do modelo, lido pelo mesmo OCR.
            g=modelo if modelo.ndim==2 else cv2.cvtColor(modelo,cv2.COLOR_BGR2GRAY)
            g=cv2.copyMakeBorder(g,20,20,20,20,cv2.BORDER_CONSTANT)
            linhas=[l for l in self.ler(cv2.cvtColor(g,cv2.COLOR_GRAY2BGR)) if l['nome'].startswith(alvo[:6])]
            offsets[nome]=(w/2-(linhas[0]['ponto'][0]-20),h/2-(linhas[0]['ponto'][1]-20)) if len(linhas)==1 else (0.,0.)
        dx,dy=offsets[nome]
        def procurar(linhas):
            achados=[l for l in linhas if l['nome']==alvo or (l['nome'].startswith(alvo) and len(l['nome'])-len(alvo)<=2)]
            if len(achados)!=1:return None
            x,y=achados[0]['ponto'];cx,cy=round(x+dx),round(y+dy)
            return dict(ponto=(cx,cy),xy=(round(cx-w/2),round(cy-h/2)),escala=1.,score=1.,tamanho=(w,h),texto=True)
        if anterior:
            # Mesmo lugar da ultima vez: so reconhece a linha, sem detectar texto.
            from huntingaitan.rotas.texto_npc_rapido import faixa
            x,y=anterior['xy']
            for cor in ('claro','ouro'):
                linha=faixa(tela,(x-60,y-4,x+w+60,y+h+4),cor,self.ocr)
                r=procurar([linha]) if linha else None
                if r:return r
            r=procurar(self.ler(tela,(x-40,y-20,x+w+40,y+h+20)))
            if r:return r
        # O OCR da tela inteira leva segundos no Wine. Uma leitura recente que nao
        # achou o texto vale como ausencia; so um texto presente pede leitura nova,
        # para a posicao devolvida ser sempre do quadro atual.
        import time
        cache=self.__dict__.get('_ocr_tela');agora=time.monotonic()
        if cache and cache[0] is tela:return procurar(cache[2])
        if cache and cache[0].shape==tela.shape and agora-cache[1]<OCR_TELA_VALIDO and not procurar(cache[2]):return None
        linhas=self.ler(tela);self._ocr_tela=cache=(tela,time.monotonic(),linhas)
        return procurar(cache[2])

    def nada_aberto(self,tela):
        """True quando nenhuma pergunta de venda/reparo nem loja aparece na tela.
        Modelos primeiro; no Wine, uma unica leitura OCR da tela cobre os quatro
        textos (antes eram ate tres leituras de 4 a 16 s cada)."""
        for nome in ('npc_pergunta_venda','npc_pergunta_reparo','npc_inventario','npc_comercio'):
            if self.achar(tela,nome,limiar=.90):return False
        from huntingaitan.plataforma import rodando_no_wine
        if not rodando_no_wine():return True
        nomes=('npc_pergunta_venda','npc_pergunta_reparo','npc_inventario','npc_comercio')
        if all(self._modelo_wine(n) is not None for n in nomes):
            # Os quatro recortes do Wine ja aprendidos dizem a ausencia sem OCR.
            return not any(self.achar(tela,n+'_wine',limiar=.93) for n in nomes)
        import time
        linhas=self.ler(tela);self._ocr_tela=(tela,time.monotonic(),linhas)
        alvos=set(TEXTO_MODELO.values())
        return not any(l['nome'].startswith(a) for l in linhas for a in alvos)

    def ler(self,tela,roi=None):
        if self.ocr is None:
            from huntingaitan.rotas.texto_npc_rapido import motor
            self.ocr=motor()
        h,w=tela.shape[:2];x0,y0,x1,y1=map(round,roi or (0,0,w,h));x0,y0=max(0,x0),max(0,y0);x1,y1=min(w,x1),min(h,y1)
        if x1<=x0 or y1<=y0:return []
        fator=max(1.,min(2.,1100/max(x1-x0,y1-y0)))
        from huntingaitan.rotas.texto_npc_rapido import LOCK
        with LOCK:linhas,_=self.ocr(cv2.resize(tela[y0:y1,x0:x1],None,fx=fator,fy=fator))
        saida=[]
        for caixa,texto,score in linhas or []:
            c=np.asarray(caixa,dtype=float)/fator
            if c.shape==(4,2) and float(score)>=.85:
                saida.append(dict(texto=texto,nome=normalizar(texto),ponto=(round(x0+c[:,0].mean()),round(y0+c[:,1].mean())),caixa=(x0+c[:,0].min(),y0+c[:,1].min(),x0+c[:,0].max(),y0+c[:,1].max())))
        return saida

    def dialogo(self,tela,tipo):
        resultado=self._dialogo_modelo(tela,tipo)
        if resultado is None and tipo=='reparo' and getattr(self,'_titulo_reparo',False):return self.dialogo_reparo_texto(tela)
        return resultado

    def _dialogo_modelo(self,tela,tipo):
        q=self.achar_npc(tela,'npc_pergunta_'+tipo,limiar=.90)
        if tipo=='reparo':self._titulo_reparo=bool(q)
        if not q:return None
        x,y=q['ponto'];s=q['escala'];roi=(x-180*s,y-12*s,x+180*s,y+115*s)
        confirmar=self.achar(tela,'confirmar',roi,.88)
        if not confirmar and self.confirmar_atual is not None:
            self.tpl['npc_confirmar_atual']=self.confirmar_atual
            confirmar=self.achar(tela,'npc_confirmar_atual',roi,.9)
        from huntingaitan.rotas.texto_npc_rapido import dialogo as ler_dialogo
        textos=ler_dialogo(tela,x,y,s,tipo,self.ocr)
        if textos is None:textos=self.ler(tela,roi)
        if not confirmar:
            botoes=[t for t in textos if t['nome'] in ('confirmar','confimar')]
            if len(botoes)==1:confirmar=dict(ponto=botoes[0]['ponto'])
        cancelar=next((t for t in textos if t['nome'] in ('cancelar','cancel')),None)
        if not confirmar or not cancelar:return None
        r=dict(tipo=tipo,confirmar=confirmar['ponto'],cancelar=cancelar['ponto'])
        if tipo=='reparo':
            valores=[inteiro_moeda(t['texto']) for t in textos if abs(t['ponto'][0]-x)<100*s and y+20*s<t['ponto'][1]<y+65*s]
            valores=[v for v in valores if v is not None]
            if len(valores)!=1:return None
            return dict(r,custo=valores[0])
        nomes=[t['texto'] for t in textos if abs(t['ponto'][0]-x)<100*s and y+6*s<t['ponto'][1]<y+32*s]
        # O zero no rotulo "Prec0" e uma confusao recorrente do OCR.
        # Os algarismos do valor continuam sujeitos a inteiro_moeda.
        precos=[re.search(r'(?:pre[cçgq]?[o0]|precio|price)\s*:?\s*([\d., ]+)',t['texto'],re.I) for t in textos]
        precos=[inteiro_moeda(m[1].strip()) for m in precos if m]
        if len(nomes)!=1 or len(precos)!=1 or precos[0] is None:return None
        rect=tuple(map(round,(x-105*s,y+5*s,x+105*s,y+65*s)))
        x0,y0,x1,y1=rect
        assinatura=cv2.cvtColor(tela[y0:y1,x0:x1],cv2.COLOR_BGR2GRAY)>100
        return dict(r,nome=nomes[0],preco=precos[0],conferencia=(rect,assinatura))

    def dialogo_reparo_texto(self,tela):
        """Alternativa para o painel de reparo cujo título não bate com o modelo."""
        h,w=tela.shape[:2]
        linhas=self.ler(tela,(w*.2,h*.1,w*.8,h*.65))
        titulos=[t for t in linhas if t['nome']=='reparartodososequipamentos']
        if len(titulos)!=1:return None
        titulo=titulos[0];x,y=titulo['ponto']
        altura=max(8,titulo['caixa'][3]-titulo['caixa'][1])
        perto=[t for t in linhas if abs(t['ponto'][0]-x)<18*altura and y<t['ponto'][1]<11*altura+y]
        custos=[t for t in perto if t['nome']=='custodereparo']
        confirmar=[t for t in perto if t['nome'] in ('confirmar','confimar')]
        cancelar=[t for t in perto if t['nome']=='cancelar']
        if len(custos)!=1 or len(confirmar)!=1 or len(cancelar)!=1:return None
        fim=min(confirmar[0]['ponto'][1],cancelar[0]['ponto'][1])
        inicio=custos[0]['caixa'][3]
        numeros=self.ler(tela,(x-3.5*altura,inicio,x+3.5*altura,fim-altura))
        valores=[inteiro_moeda(t['texto']) for t in numeros]
        valores=[v for v in valores if v is not None]
        if len(valores)!=1 or abs(confirmar[0]['ponto'][1]-cancelar[0]['ponto'][1])>altura:return None
        return dict(tipo='reparo',custo=valores[0],confirmar=confirmar[0]['ponto'],cancelar=cancelar[0]['ponto'])

    def cancelar_venda_pendente(self,tela):
        """Localiza Cancelar da pergunta conhecida mesmo sem ler nome/preço."""
        q=self.achar_npc(tela,'npc_pergunta_venda',limiar=.90)
        if not q:return None
        x,y=q['ponto'];s=q['escala']
        from huntingaitan.rotas.texto_npc_rapido import faixa
        rapido=faixa(tela,(x,y+65*s,x+170*s,y+95*s),'branco',self.ocr)
        if rapido and rapido['nome'] in ('cancelar','cancel'):return rapido['ponto']
        textos=self.ler(tela,(x-180*s,y-12*s,x+180*s,y+115*s))
        cancelar=[t for t in textos if t['nome'] in ('cancelar','cancel')]
        return cancelar[0]['ponto'] if len(cancelar)==1 else None

    def pergunta_venda_presente(self,tela):
        return self.achar_npc(tela,'npc_pergunta_venda',limiar=.90) is not None

    def confirmacao_estavel(self,tela,venda):
        rect,antes=venda['conferencia'];x0,y0,x1,y1=rect
        depois=cv2.cvtColor(tela[y0:y1,x0:x1],cv2.COLOR_BGR2GRAY)>100
        return depois.shape==antes.shape and np.array_equal(antes,depois)

    def loja(self,tela,ler_saldo=True):
        inv=self.achar_npc(tela,'npc_inventario',limiar=.91)
        if not inv and self.tpl.get('npc_inventario_atual') is not None:
            inv=self.achar_npc(tela,'npc_inventario_atual',limiar=.94)
        if not inv:return None
        com=self.achar_npc(tela,'npc_comercio',limiar=.91)
        if not com and self.tpl.get('npc_comercio_atual') is not None:
            com=self.achar_npc(tela,'npc_comercio_atual',limiar=.94)
        if not com:return None
        x,y=inv['ponto'];s=inv['escala']
        moedas=[None]
        if ler_saldo:
            valores=self.ler(tela,(x+4*s,y+12*s,x+120*s,y+38*s))
            moedas=[inteiro_moeda(t['texto']) for t in valores];moedas=[m for m in moedas if m is not None]
            if len(moedas)!=1:return None
        paginas=[];px=round(x+118*s);yt=max(0,round(y+42*s));yb=min(tela.shape[0],round(y+225*s));raio=max(5,round(10*s))
        r=tela[yt:yb,max(0,px-raio):px+raio]
        if r.size:
            b,g,v=[r[...,j].astype(float) for j in range(3)]
            ouro=(v>100)&(g>65)&(b<g*.85)&(v>g*.9)
            linhas=(ouro.sum(axis=1)>=max(2,round(3*s))).astype('uint8')[:,None]
            linhas=cv2.morphologyEx(linhas,cv2.MORPH_CLOSE,np.ones((max(1,round(3*s)),1),np.uint8))
            _,_,stats,_=cv2.connectedComponentsWithStats(linhas)
            for _,py,_,altura,_ in stats[1:]:
                if 8*s<=altura<=30*s:paginas.append((px,round(yt+py+altura/2)))
        return dict(ouro=moedas[0],escala=s,origem=(x,y),fechar=(round(x+131*s),round(y-4*s)),
                    slots=[(round(x+(-124+46*c)*s),round(y+(70+47*r)*s)) for r in range(4) for c in range(5)],paginas=paginas)

    def menu(self,tela,opcao,texto=True):
        cache=getattr(self,'_menu_texto',{}).get(opcao)
        if cache and cache['shape']==tela.shape:
            iguais=True
            for (x0,y0,x1,y1),antes in cache['provas']:
                atual=cv2.cvtColor(tela[y0:y1,x0:x1],cv2.COLOR_BGR2GRAY)>210
                if atual.shape!=antes.shape or not np.array_equal(atual,antes):iguais=False;break
            if iguais:return cache['ponto']
        # Rótulos atuais capturados no cliente: procurar os dois controles
        # juntos evita OCR e não confunde uma frase solta do chat com menu.
        h,w=tela.shape[:2];roi_menu=(w*.15,h*.6,w*.85,h)
        nome='npc_menu_compra' if opcao=='loja' else 'npc_menu_reparar_mina'
        if self.tpl.get(nome) is not None:
            p=self.achar(tela,nome,roi_menu,.94,binario='branco')
            if p:
                fechar=self.achar(tela,'npc_menu_cerrar',roi_menu,.93,binario='branco')
                if fechar and abs(fechar['ponto'][0]-p['ponto'][0])<40*p['escala'] and 0<fechar['ponto'][1]-p['ponto'][1]<100*p['escala']:
                    return p['ponto']
        # Texto branco isolado do fundo animado e do realce do menu.
        h,w=tela.shape[:2];x0,x1=round(w*.3),round(w*.7);y0=round(h*.68)
        g=cv2.cvtColor(tela[y0:,x0:x1],cv2.COLOR_BGR2GRAY)
        g=(g>210).astype(np.uint8)*255
        pontos={}
        for nome,t in getattr(self,'menu_atual',{}).items():
            if t is None or g.shape[0]<t.shape[0] or g.shape[1]<t.shape[1]:continue
            _,score,_,(x,y)=cv2.minMaxLoc(cv2.matchTemplate(g,t,cv2.TM_CCOEFF_NORMED))
            if score>=.9:pontos[nome]=(x0+x+t.shape[1]//2,y0+y+t.shape[0]//2)
        if len(pontos)==2:
            return pontos['reparar' if opcao=='reparar' else 'tienda']
        b=self.achar_npc(tela,'npc_reparar_todo' if opcao=='reparar' else 'npc_tienda',limiar=.91)
        if b:return b['ponto']
        if not texto:return None
        # Sem a moldura da conversa e sem rótulo conhecido não há menu para
        # ler. Evita iniciar OCR sobre a paisagem antes de abrir o vendedor.
        npc_mina=normalizar(getattr(self,'nome_npc','Luis Mandez')) in ('danillsalenko','annalynneklein')
        if not npc_mina and not pontos and self.tpl.get('npc_dialogo_atual') is not None:
            if not self.achar_npc(tela,'npc_dialogo_atual',limiar=.93):return None
        nomes={'tienda','loja','store','shop','compradearticulos'} if opcao=='loja' else {'reparartodo','reparartodos','repairall'}
        # O menu do vendedor fica na parte inferior. Ler o jogo inteiro
        # quando ele está fechado atrasava a própria interação com o NPC.
        # Modelos antigos continuam procurando na tela toda antes do OCR.
        roi=(w*.15,h*.60,w*.85,h)
        if npc_mina:
            fechar=self.achar(tela,'npc_menu_cerrar',roi,.93,binario='branco')
            # No Wine o texto do jogo sai com outra fonte e os modelos de texto
            # nao batem; o OCR abaixo ainda exige Cerrar logo abaixo da opcao.
            from huntingaitan.plataforma import rodando_no_wine
            if not fechar and not rodando_no_wine():
                if texto=='existente':return None
                if not self.achar_npc(tela,'npc_dialogo_atual',limiar=.93):return None
            if fechar:
                x,y=fechar['ponto'];s=fechar['escala']
                roi=(x-230*s,max(h*.5,y-200*s),x+230*s,min(h,y+18*s))
        linhas=self.ler(tela,roi)
        for t in linhas:
            if t['nome'] not in nomes:continue
            fim=next((f for f in linhas if f['nome'] in ('cerrar','fechar','close') and abs(f['ponto'][0]-t['ponto'][0])<w*.15 and 0<f['ponto'][1]-t['ponto'][1]<h*.25),None)
            if npc_mina and not fim:continue
            if npc_mina and 'caixa' in t and 'caixa' in fim:
                provas=[]
                for linha in (t,fim):
                    x0,y0,x1,y1=map(round,linha['caixa']);x0=max(0,x0-1);y0=max(0,y0-1);x1=min(w,x1+1);y1=min(h,y1+1)
                    provas.append(((x0,y0,x1,y1),cv2.cvtColor(tela[y0:y1,x0:x1],cv2.COLOR_BGR2GRAY)>210))
                if not hasattr(self,'_menu_texto'):self._menu_texto={}
                self._menu_texto[opcao]=dict(shape=tela.shape,ponto=t['ponto'],provas=provas)
            return t['ponto']
        return None

    def fechamento_menu(self,tela):
        """Só fornece Cancelar/Fechar de painéis conhecidos, nunca Confirmar."""
        for tipo in ('venda','reparo'):
            d=self.dialogo(tela,tipo)
            if d and d.get('cancelar'):
                return dict(tipo=tipo,ponto=d['cancelar'])
        cancelar=self.cancelar_venda_pendente(tela)
        if cancelar:return dict(tipo='venda',ponto=cancelar)
        loja=self.loja(tela,False)
        if loja:return dict(tipo='loja',ponto=loja['fechar'])
        h,w=tela.shape[:2];roi=(w*.15,h*.6,w*.85,h)
        moldura=self.achar_npc(tela,'npc_dialogo_atual',limiar=.93)
        # Cerrar é comum às conversas da Liola e do vendedor. Exige também
        # a moldura da conversa ou uma opção conhecida na mesma região.
        fechar=self.achar(tela,'npc_menu_cerrar',roi,.93,binario='branco')
        npc_mina=normalizar(getattr(self,'nome_npc','Luis Mandez')) in ('danillsalenko','annalynneklein')
        if not moldura and not fechar:
            # No Wine esses modelos de texto nao batem; segue para a leitura
            # por OCR abaixo, que ainda exige uma opcao conhecida da conversa.
            from huntingaitan.plataforma import rodando_no_wine
            if not rodando_no_wine():return None
        if npc_mina and fechar and (self.menu(tela,'reparar',False) or self.menu(tela,'loja',False)):
            return dict(tipo='conversa_npc',ponto=fechar['ponto'])
        linhas=self.ler(tela,roi)
        conhecida=any(t['nome'] in ('reparartodo','reparartodos','tienda','loja','store','shop','compradearticulos')
                      or ('favordegiovanni' in t['nome'] and '50000' in t['nome']) for t in linhas)
        if not moldura and not conhecida:return None
        p=fechar['ponto'] if fechar else next((t['ponto'] for t in linhas if t['nome'] in ('cerrar','fechar','close','encerrar')),None)
        if not p:raise RuntimeError('Menu NPC identificado sem controle Fechar; nenhum clique enviado')
        return dict(tipo='conversa_npc',ponto=p)

    def npc(self,tela):
        esperado=normalizar(getattr(self,'nome_npc','Luis Mandez'))
        if esperado=='luismandez' and hasattr(self,'tpl') and 'npc_nome' in self.tpl:
            b,g,r=cv2.split(tela);mascara=((g>170)&(r<130)&(b<130)).astype('uint8')*255
            achado=self.achar_npc(mascara,'npc_nome',limiar=.88)
            if achado:
                x,y=achado['ponto'];s=achado['escala'];corpo=(x,round(y+43*s))
                if corpo[1]<tela.shape[0]-10:return corpo
        roi=getattr(self,'_npc_roi',None)
        nome=next((t for t in self.ler(tela,roi) if t['nome']==esperado),None) if roi else None
        if not nome:nome=next((t for t in self.ler(tela) if t['nome']==esperado),None)
        if not nome:return None
        x0,y0,x1,y1=nome['caixa'];self._npc_roi=(x0-30,y0-20,x1+30,y1+20)
        # O nome flutua acima do personagem e nao e uma superficie clicavel.
        # Clicar nele pode mandar andar no terreno atras do NPC.
        _,y0,_,y1=nome['caixa'];x=nome['ponto'][0]
        y=round(y1+3*max(6,y1-y0))
        if y>=tela.shape[0]-10:return None
        return x,y

    def descricao(self,tela,nome):
        linhas=self.ler(tela);alvo=normalizar(nome)
        for titulo in linhas:
            bruto=re.sub(r'[+＋]\s*\d+','',titulo['texto'])
            if normalizar(bruto)!=alvo:continue
            x0,y0,x1,y1=titulo['caixa']
            # O painel comparativo equipado e identificado separadamente.
            proximas=[t for t in linhas if x0-5<=t['caixa'][0]<=x0+40 and y0<=t['ponto'][1]<y0+340]
            textos=[titulo['texto']]+[t['texto'] for t in proximas if t is not titulo]
            if not any(t['nome'] in ('equipeditem','equippeditem','itemequipado') and y0<t['ponto'][1]<y0+45 and abs(t['caixa'][0]-x0)<15 for t in linhas):return textos
        return []

    def equipamento_sob_cursor(self,tela,ponto=None,escala=1.,nome_esperado=None,ampliar=False):
        if nome_esperado:
            return self.equipamento_esperado(tela,ponto,escala,nome_esperado,ampliar)
        roi=None
        if ponto:
            x,y=ponto;roi=(x-500*escala,y-400*escala,x+370*escala,y+400*escala)
        linhas=self.ler(tela,roi)
        for classe in linhas:
            if not re.search(r'clas[se]{1,2}\s*:',classe['texto'],re.I):continue
            x,y=classe['caixa'][:2]
            painel=[t for t in linhas if abs(t['caixa'][0]-x)<14 and y-75<=t['caixa'][1]<=y+300]
            if any(t['nome'] in ('equipeditem','equippeditem','itemequipado') for t in painel):continue
            anteriores=[t for t in painel if t['caixa'][1]<y-15 and t['texto'].strip() and not t['texto'].startswith('<')]
            if not anteriores:continue
            titulo=min(anteriores,key=lambda t:t['caixa'][1])
            textos=[titulo['texto']]+[t['texto'] for t in painel if t['caixa'][1]>titulo['caixa'][1]]
            from huntingaitan.rotas.servico_npc import avaliar_equipamento
            if avaliar_equipamento(titulo['texto'],textos)[0]:return titulo['texto'],textos
        return None

    def equipamento_esperado(self,tela,ponto,escala,nome,ampliar=False):
        """Localiza Classe por imagem e le somente o painel do nome esperado."""
        self.motivo_descricao='leitura';g=cv2.cvtColor(tela,cv2.COLOR_BGR2GRAY)
        tpl=cv2.resize(self.tpl['npc_classe'],None,fx=escala,fy=escala)
        if g.shape[0]<tpl.shape[0] or g.shape[1]<tpl.shape[1]:return None
        scores=cv2.matchTemplate(g,tpl,cv2.TM_CCOEFF_NORMED)
        # No maximo dois paineis comparativos; descarta duplicatas proximas.
        encontrados=[]
        for _ in range(4):
            _,score,_,(x,y)=cv2.minMaxLoc(scores)
            if score<.84:break
            scores[max(0,y-12):y+13,max(0,x-20):x+21]=-1
            if ponto and (abs(x-ponto[0])>520*escala or abs(y-ponto[1])>420*escala):continue
            encontrados.append((x,y))
        if ponto:encontrados.sort(key=lambda p:abs(p[0]-ponto[0]))
        regioes=[(x-8*escala,y-80*escala,x+320*escala,y+270*escala) for x,y in encontrados]
        if ampliar:
            x,y=ponto;regioes.append((x-500*escala,y-450*escala,x+450*escala,y+400*escala))
        for regiao in regioes:
            linhas=self.ler_tooltip(tela,regiao)
            titulo=next((t for t in linhas if nome_corresponde(re.sub(r'[+＋]\s*\d+','',t['texto']),nome,getattr(self,'nomes_inventario',()))),None)
            if not titulo:continue
            x0,y0,_,_=titulo['caixa']
            # Quantidades de itens da mochila acima do titulo nao participam.
            textos=[titulo['texto']]+[t['texto'] for t in linhas if t['caixa'][1]>y0+4*escala and abs(t['caixa'][0]-x0)<18*escala]
            from huntingaitan.rotas.servico_npc import avaliar_equipamento
            ok,motivo=avaliar_equipamento(nome,textos)
            if ok:return nome,textos
            self.motivo_descricao=motivo if motivo in ('Equipamento refinado','Painel de equipamento equipado','Item vinculado ou bloqueado') else 'leitura'
        return None

    def ler_tooltip(self,tela,regiao):
        # A segunda tentativa amplia a região da mesma captura. Não relê
        # por OCR os recortes já examinados; nunca conserva texto de outro frame.
        if getattr(self,'_tooltip_frame',None) is not tela:
            self._tooltip_frame=tela;self._tooltip_textos={}
        chave=tuple(map(round,regiao))
        if chave not in self._tooltip_textos:self._tooltip_textos[chave]=self.ler(tela,regiao)
        return self._tooltip_textos[chave]
