"""Compara os destinos enviados pelos três fluxos no mesmo terreno com parede."""
import copy,sys,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT
from huntingaitan.rotas.ciclo_giovanni import CicloGiovanni
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.rotas.navegador_local import NavegadorLocal
from huntingaitan.rotas.renovacao_termes import acesso_retomada,registrar_saida
from huntingaitan.rotas.chegada_circuito import RotaChegada,ponto_inicial
from huntingaitan.rotas.retomada_morte import RotaRetomada


class CaminhadaUnificadaTest(unittest.TestCase):
    def perfil(self):
        p=copy.deepcopy(DEFAULT)
        p.update(patrol_mode='termes_verit_leste',background_keys=True,client_pid=5,client_hwnd=6,base=[2864,821],auto_base=False,buffs_enabled=False,extra_buffs_enabled=False)
        return p

    def test_mesmos_destinos_enviados_apos_bencao_ao_iniciar_e_apos_reviver(self):
        import huntingaitan.combate.hunt_native as h
        p=self.perfil();destino=(2903.22314453125,821.3145751953125)
        flags=bytearray(330*250)
        for y in range(35,191):flags[y*330+150]=1
        grade=Grade((2600,620),(0,0),330,250,bytes(flags),(0,)*(330*250),30005)
        trajetos=[]
        with tempfile.TemporaryDirectory() as pasta:
            for fluxo in ('bencao','chegada','revive'):
                pos=[2681.4,683.4];tempo=[0.];enviados=[];teclas=[]
                control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason=None)
                class Dados:
                    pid=5;hwnd=6;caminho=Path('AIKACL.exe')
                    def snapshot(self):return dict(player=dict(name='ErzaSama',position=tuple(pos),heading=90,hp=100,hp_max=100,mp=5000,mp_max=5000),target=None)
                    def estados_controle(self):return dict(casting=False,stunned=False,paralyzed=False,frozen=False)
                    def cena_validada(self):return 999
                    def u32(self,ptr):return 30005
                    def close(self):pass
                class Entrada:
                    replanejar_movimento=False
                    def __init__(self,*args):pass
                    def conectar(self,*args):pass
                    def mover_para(self,ponto,*args,**kw):
                        enviados.append(tuple(ponto));pos[:]=ponto
                        if len(enviados)>300:raise RuntimeError('Caminhada não concluiu no teste')
                        return True
                    def keyDown(self,k,*args):teclas.append(k);return True
                    def keyUp(self,*args):pass
                    def parar_movimento(self):pass
                    def finalizar(self):pass
                def dormir(dt):tempo[0]+=max(.001,dt)
                def nav():return NavegadorLocal(leitor=lambda *args:grade)
                with patch.dict('os.environ',AIKA_DATA_DIR=pasta),patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)),patch.object(h,'DadosInternos',Dados),patch('huntingaitan.entrada.entrada_motor.EntradaMotor',Entrada),patch('huntingaitan.rotas.ciclo_giovanni.NavegadorLocal',nav),patch('time.monotonic',lambda:tempo[0]),patch('time.sleep',dormir):
                    if fluxo=='bencao':
                        ciclo=CicloGiovanni(Dados(),Entrada(),control,p,lambda e:None)
                        ciclo.voltar_ao_setor(destino)
                    else:
                        via=acesso_retomada(p,pos)
                        rota=RotaChegada('.',pos,destino,p['patrol_mode'],(5,6),999,via=via) if fluxo=='chegada' else RotaRetomada('.',pos,destino,via=via)
                        h.main(p,lambda e:None,control,percurso=rota)
                        self.assertEqual(control.reason,'entrada_alcancada')
                self.assertTrue(enviados);self.assertEqual(teclas,[])
                trajetos.append(enviados)
        self.assertEqual(trajetos[0],trajetos[1])
        self.assertEqual(trajetos[0],trajetos[2])
        self.assertGreater(len(trajetos[0]),10)

    def test_chegada_reutiliza_destino_salvo_da_bencao_em_vez_de_outra_base(self):
        p=self.perfil();destino=(2903.22314453125,821.3145751953125)
        with tempfile.TemporaryDirectory() as pasta,patch.dict('os.environ',AIKA_DATA_DIR=pasta):
            registrar_saida(p,SimpleNamespace(),destino,p['base'],5)
            self.assertEqual(ponto_inicial(p,pid=5,control=SimpleNamespace()),destino)
            self.assertNotEqual(destino,tuple(p['base']))
            self.assertEqual(ponto_inicial(p,pid=50,control=SimpleNamespace()),tuple(p['base']))
