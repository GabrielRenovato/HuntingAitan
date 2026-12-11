"""Saída por inatividade, sem confundir lutas, caminhada e pausas com DG vazia."""
import threading,unittest,sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
from huntingaitan.combate.vigia_dg_vazia import VigiaDGVazia
from huntingaitan.rotas.ciclo_mina import CicloMina
from huntingaitan.rotas.ciclo_jardim import CicloJardim
from huntingaitan.configuracao.perfil_hunt import DEFAULT


class VigiaDGVaziaTeste(unittest.TestCase):
    def test_trinta_segundos_continuos_sem_movimento_e_sem_inimigos(self):
        v=VigiaDGVazia()
        for tempo in range(30):self.assertFalse(v.observar((10,20),tempo,[]))
        self.assertTrue(v.observar((10.2,20.1),30,[]))

    def test_avanco_gradual_reinicia_prazo_mas_jitter_nao(self):
        v=VigiaDGVazia()
        for tempo in range(100):self.assertFalse(v.observar((10+tempo*.1,20),tempo,[]))

    def test_inimigo_vivo_proximo_ou_alvo_proximo_impede_saida(self):
        mob=dict(position=(15,20),hostile=True,hp=1)
        for como_alvo in (False,True):
            v=VigiaDGVazia()
            for t in range(100):self.assertFalse(v.observar((10,20),t,[] if como_alvo else [mob],mob if como_alvo else None))

    def test_npc_mob_morto_e_mob_distante_nao_prendem_a_dg_vazia(self):
        v=VigiaDGVazia();mobs=[dict(position=(10,20),hp=1,hostile=False),dict(position=(10,20),hp=0,hostile=True),dict(position=(90,90),hp=1,hostile=True)]
        for t in range(30):self.assertFalse(v.observar((10,20),t,mobs))
        self.assertTrue(v.observar((10,20),30,mobs))

    def test_pausa_buff_modal_cast_e_leitura_indisponivel_reiniciam_prazo(self):
        for tipo in ('suspenso','lista_ausente','lacuna'):
            v=VigiaDGVazia()
            for t in range(25):v.observar((10,20),t,[])
            if tipo=='suspenso':self.assertFalse(v.observar((10,20),25,[],suspenso=True))
            if tipo=='lista_ausente':self.assertFalse(v.observar((10,20),25,None))
            for t in range(40,70):self.assertFalse(v.observar((10,20),t,[]))
            self.assertTrue(v.observar((10,20),70,[]))

    def test_ciclos_mina_e_jardim_saem_sem_contar_conclusao(self):
        for modo,pos,cls,evento,etapa,retorno in [('mina_lenfer',(2850,3344),CicloMina,'mina_reset','corrigir_entrada','retornar'),('jardim_aereo',(3351,3295),CicloJardim,'jardim_reset','jardim_corrigir_entrada','jardim_retornar')]:
            c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
            perfil=dict(DEFAULT,patrol_mode=modo,mina_repeat=True,jardim_repeat=True)
            ponto=[pos]
            def sair():ponto[0]=(2627,1792) if modo=='mina_lenfer' else (1892,1066);return True
            motor=Mock(side_effect=lambda p,e,c:e(dict(event=evento,motivo='dg_vazia_sem_progresso')))
            ciclo=cls(perfil,c,Mock(),lambda:dict(position=ponto[0],hp=1,pasta='cliente'),motor,Mock(side_effect=sair),Mock())
            ciclo.passo();self.assertEqual(ciclo.etapa,etapa);self.assertFalse(c.stop.is_set())
            ciclo.passo();self.assertEqual(ciclo.etapa,retorno);self.assertFalse(c.stop.is_set())
            self.assertEqual(getattr(ciclo,'concluidas',getattr(ciclo,'trechos',None)),0)

    def test_motor_real_emite_reset_apos_aguardar_sem_mobs(self):
        import huntingaitan.combate.hunt_native as h
        pos=(2850.,3344.);tempo=[0.];eventos=[]
        control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
        class Dados:
            hwnd=1;caminho=Path('cliente/AIKACL.exe')
            def snapshot(self):return dict(player=dict(position=pos,heading=90,height=0,hp=100,hp_max=100,mp=100,mp_max=100),target=None)
            def listar_mobs(self,*args):return []
            def cena_validada(self):return 1
            def u32(self,*args):return 30005
            def close(self):pass
        circuito=SimpleNamespace(conferir=lambda p:None,contem=lambda *a,**kw:True,trecho=0,trechos=[dict(ate='vazio')],voltas=0,
            filtrar_mobs=lambda lista,*args:lista,combate_ativo=lambda:None,recuperacao=SimpleNamespace(reiniciar=False),
            destino=lambda pos,t:dict(estado='aguardar_chefe',ponto='vazio',voltas=0))
        def dormir(v):
            tempo[0]+=max(.001,v)
            if tempo[0]>36:control.stop.set()
        u=MagicMock();u.GetForegroundWindow.return_value=1;u.GetWindowTextW.side_effect=lambda hwnd,buf,n:setattr(buf,'value','AikaClient')
        entrada=SimpleNamespace(PAUSE=0,keyDown=lambda k:None,keyUp=lambda k:None)
        perfil=dict(DEFAULT,patrol_mode='mina_lenfer',target='qualquer',background_keys=False,buffs_enabled=False,extra_buffs_enabled=False,f3_enabled=False,minimize_on_start=False)
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False),pydirectinput=entrada),patch.object(h,'DadosInternos',Dados),patch.object(h,'MinaLenfer',return_value=circuito),patch.object(h.ctypes.windll,'user32',u),patch.object(h.threading,'Thread',return_value=SimpleNamespace(start=lambda:None,join=lambda **kw:None,is_alive=lambda:False)),patch.object(h.time,'monotonic',lambda:tempo[0]),patch.object(h.time,'sleep',dormir):
            h.main(perfil,eventos.append,control)
        self.assertTrue(any(e.get('event')=='mina_reset' and e.get('motivo')=='dg_vazia_sem_progresso' for e in eventos))
        self.assertFalse(control.stop.is_set());self.assertFalse(any(e.get('event')=='dungeon_complete' for e in eventos))
        self.assertEqual(control.reason,'mina_reiniciar_sem_mobs');self.assertLess(tempo[0],32)


if __name__=='__main__':unittest.main()
