import copy,sys,threading,unittest
import numpy,cv2
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from huntingaitan.combate.reacoes import Reacoes,validar_regra,grupo_de_recarga
from huntingaitan.combate.confirmacao_reacao import ConfirmacaoReacao


def sangue(**kw):return validar_regra(dict(nome='Sangre Sagrada',tecla='3',tipo='cura',skill_id=1146,mp_min=284,intervalo_s=120,**kw))
def remediar():return validar_regra(dict(nome='Remediar',tecla='f4',tipo='cura',skill_id=1088,mp_min=1497))
def player(hp=55):return dict(hp=hp,hp_max=100,mp=5000,mp_max=5000,position=(10.,20.),heading=90.,height=0.)


class SustentoTemplariaTest(unittest.TestCase):
    def setUp(self):
        self.s=sangue();self.r=remediar();self.m=Reacoes([self.r,self.s])
        self.cd=[0.]*43;self.alvo=dict(hp_pct=80,dist=2.)

    def escolher(self,hp=.55,alvo=True,mp=5000):
        return self.m.escolher(1,hp,1,mp,True,[],self.cd,self.alvo if alvo else None)

    def test_sangue_passa_na_frente_do_remediar_mesmo_com_lista_antiga(self):
        self.assertIs(self.escolher(),self.s)

    def test_sangue_ativo_preserva_ataques_e_nao_se_repete(self):
        self.m.atualizar_efeitos([1146])
        self.assertIsNone(self.escolher())
        self.assertTrue(self.m.reservar_remediar(1,.55,1,5000,True,[],self.cd,self.alvo))

    def test_vida_critica_sem_alvo_ou_alvo_longe_libera_cura_direta(self):
        self.m.atualizar_efeitos([1146])
        self.assertIs(self.escolher(hp=.35),self.r)
        self.assertIs(self.escolher(alvo=False),self.r)
        self.alvo['dist']=5
        self.assertIs(self.escolher(),self.r)

    def test_recarga_ou_envio_recusado_libera_fallback(self):
        self.cd[grupo_de_recarga(1146)]=1
        self.assertIs(self.escolher(),self.r)
        self.cd[grupo_de_recarga(1146)]=0
        self.m.recusada(self.s,1)
        self.assertIs(self.escolher(),self.r)

    def test_sangue_sem_mana_nao_reserva_cura_prioritaria(self):
        self.assertFalse(self.m.reservar_remediar(1,.55,1,200,True,[],self.cd,self.alvo))

    def test_pocao_emergencial_preserva_prioridade_e_sangue_respeita_limite_de_vida(self):
        pocao=validar_regra(dict(nome='Poção',tecla='f8',tipo='emergencia',hp_max_pct=30))
        m=Reacoes([self.r,self.s,pocao])
        self.assertIs(m.escolher(1,.25,1,5000,True,[],self.cd,self.alvo),pocao)
        self.assertIsNone(self.m.escolher(1,1,1,5000,True,[],self.cd,self.alvo))
        self.assertIsNone(self.m.escolher(1,0,1,5000,True,[],self.cd,self.alvo))

    def test_nao_muda_cura_de_guerreiro_nem_sem_regra_de_sangue(self):
        m=Reacoes([self.r]);m.atualizar_efeitos([1146])
        self.assertIs(m.escolher(1,.55,1,5000,True,[],self.cd,self.alvo),self.r)
        self.assertFalse(m.reservar_remediar(1,.55,1,5000,True,[],self.cd,self.alvo))

    def test_confirma_ativacao_sem_esperar_hp_subir(self):
        for sinal in ('recarga','efeito'):
            with self.subTest(sinal=sinal):
                v=ConfirmacaoReacao();v.falhas_cura=1;v.recuperando=True
                v.enviada(self.s,0,player(),dict(recargas_grupos=self.cd,active_skill_ids=[]))
                cd=self.cd.copy()
                if sinal=='recarga':cd[grupo_de_recarga(1146)]=1
                cc=dict(recargas_grupos=cd,active_skill_ids=[1146] if sinal=='efeito' else [])
                self.assertTrue(v.observar(.3,player(54),cc)['ok'])
                self.assertFalse(v.proteger(.54));self.assertIsNone(v.pendente)

    def test_falha_de_ativacao_nao_entra_em_guard_manual_como_cura_instantanea(self):
        v=ConfirmacaoReacao()
        for i in range(6):
            v.enviada(self.s,i*3,player(),dict(recargas_grupos=self.cd))
            self.assertFalse(v.observar(i*3+1.3,player(50),dict(recargas_grupos=self.cd))['ok'])
            self.assertIsNone(v.recuperacao())
        self.assertFalse(v.manual);self.assertEqual(v.falhas_cura,0)

    def test_efeito_antigo_sem_recarga_nao_confirma_novo_envio(self):
        v=ConfirmacaoReacao();cc=dict(recargas_grupos=self.cd,active_skill_ids=[1146])
        v.enviada(self.s,0,player(),cc)
        self.assertIsNone(v.observar(.3,player(),cc))
        self.assertFalse(v.observar(1.3,player(),cc)['ok'])

    def test_motor_prioriza_sangue_e_retoma_ataque_com_hp_ainda_baixo(self):
        import huntingaitan.combate.hunt_native as h
        from huntingaitan.configuracao.perfil_hunt import DEFAULT
        for reacao_remediar,hp,em_recarga in ((False,55,False),(True,55,False),(False,30,False),(False,55,True),(True,55,True)):
            with self.subTest(remediar_em_reacao=reacao_remediar,hp=hp,em_recarga=em_recarga):
                p=copy.deepcopy(DEFAULT)
                p.update(buffs_enabled=False,minimize_on_start=False,heal_enabled=True,heal_key='f4',hp_percent=60,hp_keys=['','',''],mp_keys=['','',''],reacoes=([self.r] if reacao_remediar else [])+[self.s])
                for sk in p['skills']:sk['enabled']=False
                c=SimpleNamespace(stop=threading.Event(),pause=threading.Event());t=[0.];ativado=[False];teclas=[];eventos=[]
                mob=dict(ref=2,id=9000,name='Verit Mutante',hp=80,hp_max=100,hostile=True,position=(12.,20.),height=0.)
                class Dados:
                    hwnd=1
                    def snapshot(self):return dict(player=player(hp),target=mob)
                    def entidade(self,ref):return mob
                    def listar_mobs(self,*a):return [mob]
                    def estados_controle(self):return dict(stunned=False,casting=False,active_skill_ids=[1146] if ativado[0] else [])
                    def recargas_atalhos(self):return {'f4':dict(skill=1088,ready=True,cooldown=0.)}
                    def recargas_grupos(self):
                        cds=[0.]*43
                        if ativado[0] or em_recarga:cds[grupo_de_recarga(1146)]=1
                        return cds
                    def close(self):pass
                def down(k):
                    teclas.append(k)
                    if k=='3':ativado[0]=True
                    if k=='1' or k=='f4':c.stop.set()
                    return True
                def dormir(dt):
                    t[0]+=max(.001,dt)
                    if t[0]>6:c.stop.set()
                u=MagicMock();u.GetForegroundWindow.return_value=1
                entrada=SimpleNamespace(PAUSE=0,keyDown=down,keyUp=lambda k:None)
                with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False),pydirectinput=entrada),patch.object(h,'DadosInternos',Dados),patch.object(h.threading,'Thread') as threads,patch.object(h.ctypes.windll,'user32',u),patch.object(h.time,'monotonic',lambda:t[0]),patch.object(h.time,'sleep',dormir):
                    threads.return_value.is_alive.return_value=False
                    h.main(p,eventos.append,c)
                self.assertTrue(teclas,eventos)
                if hp<=35 or em_recarga:
                    self.assertEqual(teclas[0],'f4')
                else:
                    self.assertEqual(teclas[0],'3');self.assertIn('1',teclas)
                    self.assertNotIn('f4',teclas)
                    self.assertTrue(any(e.get('event')=='reaction_result' and e.get('ok') is True for e in eventos),eventos)
