"""Alternativa de idioma/escala sob demanda, com reconfirmação no quadro atual."""
import queue,threading,time
import cv2,numpy as np
from huntingaitan.visao.dialogos_evento import normalizar


class ReconhecimentoMina:
    def __init__(self,interface):
        self.interface=interface;self.fila=queue.Queue(maxsize=1)
        self.worker=None;self.atual=None;self.proximo=0.

    def entrada(self,tela,elite=False):
        acao=self.interface.entrada(tela,elite)
        portal_permitido=getattr(self.interface,'portal_permitido',True)
        if acao['acao']=='abrir_portal' and not portal_permitido:acao=dict(acao='aguardar_portal')
        if 'ponto' in acao and acao['acao']!='abrir_portal':return acao
        try:self.atual=self.fila.get_nowait()
        except queue.Empty:pass
        preferida=None
        if self.atual and self.atual['elite']==elite:
            atual=self.reconfirmar(tela,self.atual)
            if atual and (atual['acao']!='abrir_portal' or portal_permitido):preferida=atual
        if time.monotonic()>=self.proximo and (self.worker is None or not self.worker.is_alive()):
            imagem=tela.copy();self.proximo=time.monotonic()+1.
            def reconhecer():
                try:
                    resultado=self.texto(imagem,elite)
                    self.interface.texto_erro=None
                    if resultado:self.fila.put_nowait(resultado)
                except queue.Full:pass
                except Exception as e:self.interface.texto_erro=str(e)
            self.worker=threading.Thread(target=reconhecer,name='mina-entrada-ocr',daemon=True)
            self.worker.start()
        return preferida or acao

    @staticmethod
    def reconfirmar(tela,resultado):
        if tuple(tela.shape)!=resultado['shape']:return None
        for caixa,modelo in resultado['provas']:
            x0,y0,x1,y1=caixa;atual=tela[y0:y1,x0:x1]
            if atual.shape!=modelo.shape or modelo.std()<5:return None
            if float(cv2.matchTemplate(atual,modelo,cv2.TM_CCOEFF_NORMED)[0,0])<.94:return None
        return dict(resultado['acao'])

    def texto(self,tela,elite=False,area=None):
        ui=self.interface
        if area is None and getattr(ui,'portal_interagido',False):
            h,w=tela.shape[:2]
            menu=self.texto(tela,elite,(round(w*.2),round(h*.6),round(w*.8),round(h*.94)))
            if menu:return menu
        if ui.ocr is None:
            from rapidocr_onnxruntime import RapidOCR
            ui.ocr=RapidOCR(intra_op_num_threads=1,inter_op_num_threads=1,use_cls=False)
        h,w=tela.shape[:2];x0,y0,x1,y1=area or (0,0,w,h)
        fator=max(1.,min(2.,1600/(x1-x0)))
        linhas,_=ui.ocr(cv2.resize(tela[y0:y1,x0:x1],None,fx=fator,fy=fator))
        textos=[]
        for caixa,texto,score in linhas or []:
            c=np.asarray(caixa,dtype=float)/fator
            if c.shape==(4,2):c+=np.asarray((x0,y0))
            if float(score)<.86 or c.shape!=(4,2) or not np.isfinite(c).all():continue
            ponto=tuple(round(float(v)) for v in c.mean(axis=0))
            # Não utiliza chat, atalhos, HUD ou minimapa como controles.
            n=normalizar(texto)
            menu_baixo=n in {'entrarmina1','entermine1','ingresarmina1','cerrar','fechar','close'}
            if not (.12*w<ponto[0]<.87*w and .10*h<ponto[1]<(.94 if menu_baixo else .84)*h):continue
            textos.append(dict(nome=n,ponto=ponto,caixa=(max(0,int(c[:,0].min())-2),max(0,int(c[:,1].min())-2),min(w,int(c[:,0].max())+3),min(h,int(c[:,1].max())+3))))
        def resultado(acao,provas):
            return dict(acao=acao,elite=elite,shape=tuple(tela.shape),provas=[(t['caixa'],tela[t['caixa'][1]:t['caixa'][3],t['caixa'][0]:t['caixa'][2]].copy()) for t in provas])
        grupos={'grupodemazmorra','grupodecalabouco','dungeongroup','dungeonparty','partydungeon'}
        titulos={'calaboucoinstantaneo','instantdungeon','dungeon','calabozo','mazmorrainstantanea'}
        for t in textos:
            if t['nome'] not in grupos|titulos:continue
            grupo=t['nome'] in grupos;x,y=t['ponto']
            nomes={'entrar','enter','ingresar','confirmar','confirm'} if grupo or elite else {'elite'}
            b=next((b for b in textos if b['nome'] in nomes and abs(b['ponto'][0]-x)<w*.3 and 12<b['ponto'][1]-y<h*.6),None)
            if b:
                nome='entrar_grupo_mazmorra' if grupo else 'confirmar_calabouco' if elite else 'selecionar_elite'
                return resultado(dict(acao=nome,ponto=b['ponto']),[t,b])
            return None
        for t in textos:
            n=t['nome']
            menu_primeira=n in {'entrarmina1','entermine1','ingresarmina1'}
            mina=menu_primeira or ('mina' in n or 'mine' in n) and ('lenfer' in n or 'enfer' in n)
            entrada=n.startswith(('entrada','entrance','enter','entrar','ingresar'))
            if not (mina and entrada):continue
            digitos=''.join(c for c in n if c.isdigit())
            if digitos and digitos!='1':continue
            if n.startswith(('entrar','enter','ingresar')):
                fechar=next((b for b in textos if b['nome'] in {'fechar','cerrar','close'} and abs(b['ponto'][0]-t['ponto'][0])<w*.15 and 8<b['ponto'][1]-t['ponto'][1]<h*.15),None)
                if fechar:return resultado(dict(acao='entrar_mina_1',ponto=t['ponto']),[t,fechar])
                continue
            if not getattr(ui,'portal_permitido',True):continue
            x0,y0,x1,y1=t['caixa'];b,g,r=[tela[y0:y1,x0:x1,i].astype(np.int16) for i in range(3)]
            if np.count_nonzero((g>150)&(g>r+35)&(g>b+20))<10:continue
            return resultado(dict(acao='abrir_portal',ponto=t['ponto'],duplo=True),[t])
        return None
