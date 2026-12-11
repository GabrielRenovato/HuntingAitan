"""Deslocamento real do motor simulado com hostis seguindo o personagem."""
import copy,sys,threading,unittest
import numpy,cv2
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.rotas.navegador_local import NavegadorLocal
from huntingaitan.rotas.retomada_morte import RotaRetomada
from huntingaitan.rotas.chegada_circuito import RotaChegada,MAPA_CAMPO
from huntingaitan.rotas.renovacao_termes import acesso_retomada


class RetornoSemCombateTest(unittest.TestCase):
    def executar(self,chegada=False,hp=100,parar=False,cura_ativa=True):
        import huntingaitan.combate.hunt_native as h
        pos=[2682.,676.];vida=[hp];tempo=[0.];teclas=[];movimentos=[];eventos=[];selecoes=[]
        controle=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason=None)
        p=copy.deepcopy(DEFAULT)
        p.update(patrol_mode='termes_verit_leste',base=[2864,821],auto_base=False,background_keys=True,client_pid=20,client_hwnd=10,
            heal_key='f4',hp_percent=60,hp_keys=['','',''],mp_keys=['','',''],reacoes=[dict(nome='Sangre Sagrada',tecla='3',tipo='cura',skill_id=1146,hp_max_pct=80),dict(nome='Área',tecla='4',tipo='ataque',skill_id=1257),dict(nome='Thymos',tecla='5',tipo='buff_combate',skill_id=1319)])
        for habilidade in p['skills']:
            if habilidade['key'] in ('3','4','5'):habilidade['enabled']=False
        p.update(buff_keys=['f2','','','',''],extra_buffs_enabled=False,heal_enabled=cura_ativa)
        original=copy.deepcopy(p)
        grade=Grade((2500,500),(0,0),600,450,bytes(270000),(0,)*270000,MAPA_CAMPO)
        via=acesso_retomada(p,pos)
        rota=RotaChegada('.',pos,p['base'],p['patrol_mode'],(20,10),900,via=via) if chegada else RotaRetomada('.',pos,p['base'],via=via,relogio=lambda:tempo[0])
        def mobs():return [dict(ref=i,id=i,name='Verit Mutante',template_id=1378,hp=100,hp_max=100,position=(pos[0]+i*.3,pos[1]),height=0,hostile=True) for i in (1,2,3)]
        class Dados:
            pid=20;hwnd=10;caminho=Path('AIKACL.exe');tipos_atalhos={}
            def snapshot(self):return dict(player=dict(name='Teste',position=tuple(pos),heading=90,height=0,hp=vida[0],hp_max=100,mp=5000,mp_max=5000),target=mobs()[0])
            def listar_mobs(self,*a):return mobs()
            def estados_controle(self):return dict(stunned=False,casting=False,normal_ready=True,active_skill_ids=[])
            def recargas_atalhos(self):return {'1':dict(skill=961,ready=True,cooldown=0),'4':dict(skill=1257,ready=True,cooldown=0),'f4':dict(skill=1088,ready=vida[0]<100,cooldown=0 if vida[0]<100 else 1)}
            def recargas_grupos(self):return [0.]*43
            def caca_original_ativa(self):return False
            def cena_validada(self):return 900
            def u32(self,ptr):return MAPA_CAMPO
            def close(self):pass
        class Entrada:
            replanejar_movimento=False;PAUSE=0
            def __init__(self,*a):self.ultima_resposta={}
            def conectar(self,*a):pass
            def validar_regras(self,*a):return []
            def disponivel(self):return True
            def recuperar_alvo(self,m):selecoes.append(m['id']);return True
            def keyDown(self,k,_pause=False):
                teclas.append(k)
                if k=='f4':vida[0]=100
                return True
            def keyUp(self,*a):return True
            def mover_para(self,ponto,*a,**kw):
                movimentos.append(tuple(ponto));pos[:]=ponto
                if parar:controle.stop.set();controle.reason='botao_parar'
                return True
            def parar_movimento(self):pass
            def finalizar(self):pass
        class Monitor:
            def __init__(self,*a,**kw):self.bloqueio=kw['bloqueio']
            def iniciar(self):self.bloqueio.clear()
            def atual(self):return None
        def dormir(dt):
            tempo[0]+=max(.001,dt)
            if tempo[0]>20:controle.stop.set()
        def navegador(**kw):return NavegadorLocal(leitor=lambda *a:grade)
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False),pydirectinput=SimpleNamespace(PAUSE=0,keyDown=Mock())),patch.object(h,'DadosInternos',Dados),patch('huntingaitan.entrada.entrada_motor.EntradaMotor',Entrada),patch('huntingaitan.rotas.ciclo_giovanni.NavegadorLocal',navegador),patch.object(h,'ObservadorAvisos',Monitor),patch.object(h.threading,'Thread') as threads,patch.object(h.time,'monotonic',lambda:tempo[0]),patch.object(h.time,'sleep',dormir):
            threads.return_value.is_alive.return_value=False
            h.main(p,eventos.append,controle,percurso=rota)
        self.assertTrue(movimentos);self.assertEqual(selecoes,[])
        self.assertEqual([k for k in teclas if k!='f4'],[])
        self.assertFalse(any(e.get('kind') in ('normal','skill','alvo_movel') or e.get('tipo') in ('ataque','buff_combate') for e in eventos))
        self.assertEqual(p,original)
        self.assertEqual(controle.reason,'botao_parar' if parar else 'entrada_alcancada')
        if hp<60 and cura_ativa:self.assertIn('f4',teclas)
        if not cura_ativa:self.assertNotIn('f4',teclas)
        if not parar:self.assertTrue(any(abs(x-2821)<5 and abs(y-854)<5 for x,y in movimentos),movimentos)

    def test_chegada_nao_ataca_tres_mobs_que_seguem_e_passa_pelo_acesso_da_bencao(self):self.executar(chegada=True)
    def test_retorno_apos_reviver_nao_ataca_tres_mobs_que_seguem(self):self.executar()
    def test_cura_direta_permanece_durante_deslocamento(self):self.executar(chegada=True,hp=30)
    def test_parar_interrompe_caminhada_sem_iniciar_caca(self):self.executar(chegada=True,parar=True)
    def test_retorno_com_vida_baixa_sem_cura_nem_pocao_continua_ate_spot(self):self.executar(hp=30,cura_ativa=False)
