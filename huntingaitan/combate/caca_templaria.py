"""Decisoes da templaria: custo de caminho e recuperacao sem trocar identidade."""
import math
from huntingaitan.combate.identidade_mob import verit_mutante
from huntingaitan.combate.normal_templaria import NormalTemplaria
from huntingaitan.combate.escolha_por_caminho import EscolhaPorCaminho
from huntingaitan.combate.limpeza_local import LimpezaLocal

class CacaTemplaria(EscolhaPorCaminho,LimpezaLocal):
    def __init__(self):
        super().__init__(prioridade=verit_mutante)
        LimpezaLocal.__init__(self)
        self.ultimo_reparo=-100.
        self.normal=NormalTemplaria()

    def reter_verit(self,mob,player):
        return bool(verit_mutante(mob) and mob.get('hostile') and mob.get('hp',0)>0 and
            abs(mob['height']-player['height'])<=3 and math.dist(mob['position'],player['position'])<=5)

    def pode_reparar(self,agora):return agora-self.ultimo_reparo>=4.5 and self.normal.parado(agora)

    def recuperar(self,dados,progresso,pos,raio,player):
        try:m=dados.entidade(progresso.ref)
        except RuntimeError:m=None
        if m and m['id']==progresso.id:return m
        # Uma referencia pode mudar durante stun. O ID e o nome precisam
        # continuar iguais; nunca usa o primeiro mob encontrado no pool.
        for m in dados.listar_mobs(pos,raio,player):
            if m['id']==progresso.id and (m.get('template_id')==getattr(progresso,'template_id',None) if m.get('template_id') is not None and getattr(progresso,'template_id',None) is not None else m['name']==progresso.nome_original):return m
        return None
