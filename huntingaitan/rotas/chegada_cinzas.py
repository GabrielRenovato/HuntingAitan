"""Confirma saves das Cinzas fora da faixa de caça, exigindo caminho completo."""
import math
from huntingaitan.rotas.renovacao_termes import MODOS_CINZAS,base_segura,dentro_circuito
from huntingaitan.rotas.retirada_cinzas import carregar_grade


class ChegadaCinzas:
    def __init__(self,perfil,origem,pasta):
        self.modo=perfil['patrol_mode'];self.origem=tuple(origem);self.base=base_segura(perfil)
        if self.modo not in MODOS_CINZAS or not dentro_circuito(self.modo,self.origem):
            raise RuntimeError('Destino de retorno incompatível com o circuito das Cinzas')
        self.pasta=pasta;self.grade=None;self.resultados={}

    def aceita(self,pos):
        if (len(pos)!=2 or not all(math.isfinite(v) for v in pos)
                or not 2560<=pos[0]<3072 or not 1024<=pos[1]<1536):return False
        if dentro_circuito(self.modo,pos) or math.dist(pos,self.base)<=8:return True
        # A grade estática é carregada apenas na chegada alternativa. A
        # caminhada ainda reconfirma cada trecho na grade viva do cliente.
        if self.grade is None or self.grade.indice(self.grade.celula(pos)) is None:
            self.grade=carregar_grade(self.pasta,[pos,self.origem,self.base]);self.resultados.clear()
        key=self.grade.celula(pos)
        if key not in self.resultados:
            caminho=self.grade.caminho(pos,self.origem,alcance=3,max_nos=300000)
            self.resultados[key]=bool(caminho and math.dist(caminho[-1],self.origem)<=8)
        return self.resultados[key]
