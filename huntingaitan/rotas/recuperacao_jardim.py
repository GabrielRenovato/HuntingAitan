"""Replanejamento por colisao confirmada, preservando a grade e os objetos."""
import math
from dataclasses import replace
from huntingaitan.rotas.navegacao_grade import Grade


class RecuperacaoJardim:
    def __init__(self,inicio):
        self.bloqueios=set();self.trilha=[tuple(inicio)];self.recuo=None
        self.ancora=tuple(inicio);self.progresso_em=None;self.observado_em=None
        self.ultima_tentativa=-float('inf');self.reiniciar=False
        self.tempo_sem_avanco=0.
        self.passagens=set();self.colisoes_locais=[];self.ancora_colisoes=None

    def registrar_passagem(self,grade,passagem,pos,agora):
        """Guarda somente uma aresta que falhou no movimento, em coordenadas do mundo."""
        a,b=passagem
        if a==b or grade.indice(a) is None or grade.indice(b) is None:return False
        mundo=lambda c:tuple(map(math.floor,grade.mundo(c)))
        a,b=mundo(a),mundo(b)
        if (a,b) in self.passagens:return False
        self.passagens.update(((a,b),(b,a)))
        if self.ancora_colisoes is None or math.dist(pos,self.ancora_colisoes)>12:
            self.ancora_colisoes=tuple(pos);self.colisoes_locais=[]
        self.colisoes_locais=[t for t in self.colisoes_locais if agora-t<=45]+[agora]
        # Mudar de alvo não prova que saiu do obstáculo. Sem abate nem avanço,
        # várias passagens falhando no mesmo lugar não podem repetir por minutos.
        if len(self.colisoes_locais)>=4 and agora-self.colisoes_locais[0]>=15:self.reiniciar=True
        return True

    def abate_confirmado(self):
        self.colisoes_locais=[];self.ancora_colisoes=None

    def aplicar(self,grade,pos):
        flags=bytearray(grade.flags);atual=grade.celula(pos)
        for x,y in self.bloqueios:
            c=grade.celula((x+.5,y+.5));i=grade.indice(c)
            if i is not None and c!=atual:flags[i]|=1
        arestas=set(grade.arestas_bloqueadas)
        for inicio,fim in self.passagens:
            a=grade.celula((inicio[0]+.5,inicio[1]+.5));b=grade.celula((fim[0]+.5,fim[1]+.5))
            if grade.indice(a) is not None and grade.indice(b) is not None:arestas.add((a,b))
        return replace(grade,flags=bytes(flags),arestas_bloqueadas=frozenset(arestas))

    def observar(self,circuito,pos,agora,plano):
        if self.observado_em is None:
            self.ancora=tuple(pos);self.progresso_em=agora
        else:
            # Leituras lentas não zeram o prazo. Limita saltos para não
            # contabilizar todo um combate entre observações de navegação.
            self.tempo_sem_avanco+=min(3.,max(0.,agora-self.observado_em))
        self.observado_em=agora
        if math.dist(pos,self.ancora)>=1.2:
            self.ancora=tuple(pos);self.progresso_em=agora
            self.tempo_sem_avanco=0.
            if math.dist(pos,self.trilha[-1])>=1:self.trilha=(self.trilha+[tuple(pos)])[-96:]
        parado=self.tempo_sem_avanco
        if parado>=15:
            self.reiniciar=True;return False
        falhou=plano['estado'] in ('replanejar','bloqueado','sem_caminho')
        # Uma quina reconhecida pela grade tambem pode impedir W sem gerar
        # deslocamento. Nao espere indefinidamente virado para essa quina.
        quina=plano['estado']=='andando' and not plano.get('w') and not plano.get('giro') and parado>=1.5
        if not (falhou or quina) or agora-self.ultima_tentativa<.6:return False
        self.ultima_tentativa=agora
        alvo=plano.get('ponto')
        if alvo is None:
            alvo=circuito.grade.proximo(pos,circuito.rota_planejada,3)
        if alvo is None or math.dist(pos,alvo)<.2:return False
        dx,dy=alvo[0]-pos[0],alvo[1]-pos[1];d=math.hypot(dx,dy)
        centro=(pos[0]+dx/d*1.4,pos[1]+dy/d*1.4)
        novos={(math.floor(centro[0]),math.floor(centro[1]))}
        # Nunca bloqueia a celula ocupada nem a saida de um recuo conhecido.
        novos.discard(tuple(map(math.floor,pos)))
        self.bloqueios.update(novos)
        grade=circuito.aplicar_grade(circuito.grade_terreno,pos)
        rota=grade.caminho(pos,circuito.pontos[-1]['pos'],max_nos=grade.largura*grade.altura)
        if rota:
            circuito.adotar_rota(grade,rota,pos);self.recuo=None;return True
        # Se a passagem ficou fechada, recua por um trecho ja percorrido.
        # Os bloqueios continuam ativos; o proximo plano nao repete a parede.
        for anterior in reversed(self.trilha):
            if not 1.5<=math.dist(pos,anterior)<=10:continue
            retorno=grade.caminho(pos,anterior,alcance=.7,max_nos=8192)
            if retorno:
                self.recuo=anterior;circuito.adotar_rota(grade,retorno,pos);return True
        return False
