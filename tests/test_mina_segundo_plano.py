"""Mina ao fundo: entradas simuladas; nenhum comando chega ao Windows/jogo."""
import copy,sys,threading,unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
from huntingaitan.rotas.operacoes_mina import entrar_elite,sair_grupo
from huntingaitan.rotas.mina_lenfer import MinaLenfer
from huntingaitan.rotas.recuperacao_jardim import RecuperacaoJardim
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.configuracao.perfil_hunt import DEFAULT


class MinaAoFundoTeste(unittest.TestCase):
    def test_recuo_da_mina_e_seguido_antes_de_retomar_objetivo_malik(self):
        m=MinaLenfer((2850,3344))
        m.grade=m.grade_terreno=Grade((2830,3320),(0,0),60,60,bytes(3600),(0,)*3600,1)
        m.pontos=[dict(id=1,pos=(2875.5,3344.5),chefe='malik',espera=0)]
        m.trechos=[dict(ate=1,caminho=[(2850.5,3344.5),(2875.5,3344.5)])];m.rota_planejada=m.trechos[0]['caminho']
        m.recuperacao.recuo=(2847.5,3344.5)
        passo=m.destino((2850.5,3344.5),0)
        self.assertEqual(passo['destino'],m.recuperacao.recuo);self.assertEqual(passo['ponto'],'recuo_mina')
        novo=m.destino((2847.5,3344.5),1)
        self.assertIsNone(m.recuperacao.recuo);self.assertEqual(novo['ponto'],1)
        self.assertFalse(m.concluida);self.assertFalse(m.abates)

    def test_falha_repetida_na_mina_guarda_arestas_e_preserva_colisao_real(self):
        m=MinaLenfer((2850,3344));g=Grade((2830,3320),(0,0),60,60,bytes(3600),(0,)*3600,1);m.grade=m.grade_terreno=g
        for i,t in enumerate([0,5,10,16]):
            a=(20+i,24);b=(21+i,24)
            self.assertTrue(m.registrar_passagem_bloqueada(g,(a,b),(2850.5,3344.5),t))
            self.assertFalse(m.aplicar_grade(g,(2850.5,3344.5)).passagem(a,b))
        self.assertTrue(m.recuperacao.reiniciar)
        self.assertTrue(m.grade.livre((20,24)))

    def preparar(self,pilha,posicoes):
        c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),background_keys=True)
        d=SimpleNamespace(hwnd=10,pid=20,u=MagicMock(),cena_validada=lambda:100,u32=lambda p:1)
        d.snapshot=Mock(side_effect=[dict(player=dict(position=p,hp=100,hp_max=100)) for p in posicoes])
        d.listar_mobs=Mock(return_value=[])
        cap=SimpleNamespace(area=dict(left=100,top=200),capturar=Mock(return_value=object()))
        captura=pilha.enter_context(patch('huntingaitan.visao.captura_isolada.CapturaIsolada'));captura.return_value.__enter__.return_value=cap
        pilha.enter_context(patch('huntingaitan.visao.captura_janela.CapturaJanela',side_effect=AssertionError('Captura nao isolada')))
        entrada=pilha.enter_context(patch('huntingaitan.entrada.entrada_janela.EntradaJanela')).return_value
        entrada.disponivel.return_value=True;entrada.mover_sem_cursor.return_value=True;entrada.clique_sincrono.return_value=True
        global_=MagicMock();global_.mouseDown.side_effect=AssertionError('Mouse global');global_.keyDown.side_effect=AssertionError('Tecla global')
        mss=MagicMock();mss.MSS.side_effect=AssertionError('Captura global')
        pilha.enter_context(patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda key:False),pydirectinput=global_,mss=mss))
        pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.mover_cursor_fisico',side_effect=AssertionError('Cursor fisico')))
        pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.time.sleep'))
        avisos=pilha.enter_context(patch('huntingaitan.visao.avisos_hunt.DetectorAvisos')).return_value;avisos.localizar.return_value=None
        pilha.enter_context(patch('huntingaitan.rotas.interacao_portal_mina.buscar_portal',return_value=None))
        return c,d,entrada,captura

    def test_abre_mina_pela_entidade_e_confirma_spawn_sem_clique_visual(self):
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2716,1611),(2850,3344),(2850,3344)])
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.entrada.return_value=dict(acao='aguardar_portal')
            portal=dict(ref=123456,id=2200,nome='Entrada Mina')
            pilha.enter_context(patch('huntingaitan.rotas.interacao_portal_mina.buscar_portal',return_value=portal))
            ponte=pilha.enter_context(patch('huntingaitan.entrada.ponte_camera.PonteCamera')).return_value
            ponte.interagir_portal_mina.return_value=dict(resultado=1)
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={};eventos=[]
            self.assertTrue(entrar_elite(d,c,eventos.append))
            ponte.interagir_portal_mina.assert_called_once_with(portal);ponte.close.assert_called_once()
            e.clique_sincrono.assert_not_called();e.mouseDown.assert_not_called()
            self.assertTrue(any(x.get('state')=='portal_mina_interagido' for x in eventos))

    def test_saida_mina_confirma_save_sem_foco_e_sem_mouse_global(self):
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2850,3344)]+[(2628,1792)]*3)
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.saida.return_value=dict(acao='abrir_menu_grupo',ponto=(30,40),botao='right')
            self.assertTrue(sair_grupo(d,c,lambda evento:None))
            captura.assert_called_once_with(10,20);d.u.GetForegroundWindow.assert_not_called()
            e.clique_sincrono.assert_called_once_with(130,240,unittest.mock.ANY,button='right')
            e.mouseDown.assert_not_called()

    def test_nao_reabre_portal_durante_transicao_apos_entrar_mina_1(self):
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2716,1611),(2716,1611),(2850,3344),(2850,3344)])
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            opcao=dict(acao='entrar_mina_1',ponto=(30,40))
            # O Mock possui reconfirmar; mantém a assinatura real da operação.
            ui.reconfirmar.return_value=opcao
            ui.entrada.side_effect=[opcao,dict(acao='aguardar_portal')]
            buscar=pilha.enter_context(patch('huntingaitan.rotas.interacao_portal_mina.buscar_portal'))
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={}
            self.assertTrue(entrar_elite(d,c,lambda e:None))
            buscar.assert_not_called();e.clique_sincrono.assert_called_once()

    def test_entrada_mina_confirma_elite_em_duas_leituras_sem_foco(self):
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2716,1611),(2850,3344),(2850,3344)])
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.entrada.return_value=ui.reconfirmar.return_value=dict(acao='abrir_portal',ponto=(30,40),duplo=True)
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={}
            self.assertTrue(entrar_elite(d,c,lambda evento:None))
            captura.assert_called_once_with(10,20);self.assertEqual(v.confirmar.call_count,2)
            d.u.GetForegroundWindow.assert_not_called()
            e.clique_sincrono.assert_called_once_with(130,240,unittest.mock.ANY,duplo=True)
            e.mouseDown.assert_not_called();e.mouseUp.assert_not_called()

    def test_regressao_menu_portal_menu_nao_envia_duplo_clique_apos_menu(self):
        acoes=[dict(acao='entrar_mina_1',ponto=(30,40)),
               dict(acao='abrir_portal',ponto=(50,60),duplo=True),
               dict(acao='abrir_portal',ponto=(50,60),duplo=True),
               dict(acao='selecionar_elite',ponto=(70,80)),
               dict(acao='entrar_mina_1',ponto=(30,40)),
               dict(acao='confirmar_calabouco',ponto=(90,100)),
               dict(acao='entrar_grupo_mazmorra',ponto=(110,120))]
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2716,1611)]*len(acoes)+[(2850,3344)]*2)
            pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.time.monotonic',side_effect=(n*.5 for n in range(1000))))
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.entrada.side_effect=acoes;ui.reconfirmar.side_effect=lambda tela,acao,elite:acao
            buscar=pilha.enter_context(patch('huntingaitan.rotas.interacao_portal_mina.buscar_portal'))
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={};eventos=[]
            self.assertTrue(entrar_elite(d,c,eventos.append))
            cliques=[x['control'] for x in eventos if x.get('state')=='clique_enviado']
            self.assertEqual(cliques,['entrar_mina_1','selecionar_elite','confirmar_calabouco','entrar_grupo_mazmorra'])
            self.assertEqual(e.clique_sincrono.call_count,4);buscar.assert_not_called()
            self.assertFalse(any(x.kwargs.get('duplo') for x in e.clique_sincrono.call_args_list))

    def test_nova_tentativa_do_mesmo_cliente_nao_esquece_menu_ja_aberto(self):
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2716,1611)])
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            def menu(*args):c.stop.set();return dict(acao='entrar_mina_1',ponto=(30,40))
            ui.entrada.side_effect=menu;ui.reconfirmar.side_effect=lambda tela,acao,elite:acao
            self.assertFalse(entrar_elite(d,c,lambda e:None))
            self.assertTrue(c.mina_entrada_estado['menu'])
            c.stop.clear();d.snapshot=Mock(side_effect=[dict(player=dict(position=p,hp=100,hp_max=100)) for p in [(2716,1611),(2850,3344),(2850,3344)]])
            ui.entrada.side_effect=None;ui.entrada.return_value=dict(acao='abrir_portal',ponto=(50,60),duplo=True)
            buscar=pilha.enter_context(patch('huntingaitan.rotas.interacao_portal_mina.buscar_portal'))
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={}
            self.assertTrue(entrar_elite(d,c,lambda e:None))
            self.assertFalse(ui.portal_permitido);buscar.assert_not_called();e.clique_sincrono.assert_not_called()
            self.assertIsNone(c.mina_entrada_estado)

    def test_estado_de_outra_conta_nao_bloqueia_novo_portal(self):
        with ExitStack() as pilha:
            c,d,e,captura=self.preparar(pilha,[(2716,1611),(2850,3344),(2850,3344)])
            c.mina_entrada_estado=dict(cliente=(999,998),menu=True,fase=4,elite=True)
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.entrada.return_value=ui.reconfirmar.return_value=dict(acao='abrir_portal',ponto=(30,40),duplo=True)
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={}
            self.assertTrue(entrar_elite(d,c,lambda e:None))
            self.assertTrue(ui.portal_permitido);e.clique_sincrono.assert_called_once_with(130,240,unittest.mock.ANY,duplo=True)

    def executar_motor(self,bloqueio=False):
        import huntingaitan.combate.hunt_native as h
        from huntingaitan.visao.controle_avisos import preparar_runtime_visual
        preparar_runtime_visual()
        tempo=[0.];vida=[100];selecionado=[False];eventos=[];rotas=[];teclas=[]
        c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
        pos=(2850.5,3344.5)
        def alvo():return dict(ref=1,id=3000,name='Malik',hp=vida[0],hp_max=100,position=(2851.5,3344.5),height=0,hostile=True)
        class Dados:
            hwnd=10;pid=20;caminho=Path('AIKACL.exe');tipos_atalhos={}
            def snapshot(self):return dict(player=dict(position=pos,heading=90,height=0,hp=100,hp_max=100,mp=100,mp_max=100),target=alvo() if selecionado[0] else None)
            def cena_validada(self):return 1
            def u32(self,*args):return 30005
            def listar_mobs(self,*args):return [alvo()] if vida[0]>0 else []
            def estados_controle(self):return dict(normal_skill=1,normal_ready=True)
            def recargas_atalhos(self):return {'1':dict(skill=1,cooldown=0,ready=True)}
            def close(self):pass
        def pressionar(key,*args,**kw):
            teclas.append(key)
            if key=='1':
                if bloqueio:rotas[0].recuperacao.reiniciar=True
                else:vida[0]=0
            return True
        def focar(mob):selecionado[0]=True;return True
        entrada=SimpleNamespace(PAUSE=0,ultima_resposta=None,disponivel=lambda:True,conectar=lambda d:None,validar_regras=lambda p:[],recuperar_alvo=focar,keyDown=pressionar,keyUp=lambda *a,**kw:True,parar_movimento=lambda:None,finalizar=lambda:None)
        def conferir(m,pasta):
            g=Grade((2830,3320),(0,0),60,60,bytes(3600),(0,)*3600,1)
            m.grade=m.grade_terreno=g;m.pontos=[dict(id=1,pos=pos,chefe='malik',espera=0)];m.trechos=[dict(ate=1,caminho=[pos])];m.rota_planejada=[pos];rotas.append(m)
        class Monitor:
            def __init__(self,*args,**kw):self.b=kw['bloqueio']
            def iniciar(self):self.b.clear()
            def atual(self):return None
        def dormir(segundos):
            tempo[0]+=max(.001,segundos)
            if tempo[0]>20:c.stop.set()
        p=copy.deepcopy(DEFAULT);p.update(patrol_mode='mina_lenfer',background_keys=True,client_hwnd=10,client_pid=20,buffs_enabled=False,extra_buffs_enabled=False,f3_enabled=False,heal_enabled=False,hp_keys=['','',''],reacoes=[])
        for skill in p['skills']:skill['enabled']=False
        global_=MagicMock();global_.keyDown.side_effect=AssertionError('Tecla global')
        u=MagicMock();u.GetForegroundWindow.return_value=999
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda key:False),pydirectinput=global_),patch('huntingaitan.entrada.entrada_motor.EntradaMotor',return_value=entrada),patch.object(h,'DadosInternos',Dados),patch.object(MinaLenfer,'conferir',conferir),patch.object(h,'ObservadorAvisos',Monitor),patch.object(h.ctypes.windll,'user32',u),patch.object(h.threading,'Thread',return_value=SimpleNamespace(start=lambda:None,join=lambda **kw:None,is_alive=lambda:False)),patch.object(h.time,'monotonic',lambda:tempo[0]),patch.object(h.time,'sleep',dormir):
            h.main(p,eventos.append,c)
        u.GetForegroundWindow.assert_not_called()
        return vida,c,eventos,teclas

    def test_malik_morto_e_confirmado_antes_da_conclusao_ao_fundo(self):
        vida,c,eventos,teclas=self.executar_motor()
        self.assertEqual(vida[0],0);self.assertIn('1',teclas)
        self.assertEqual(c.reason,'mina_finalizada')
        self.assertEqual(len([e for e in eventos if e.get('event')=='dungeon_complete']),1)

    def test_colisao_com_malik_vivo_acessa_recuperacao_sem_falsa_conclusao(self):
        vida,c,eventos,teclas=self.executar_motor(bloqueio=True)
        self.assertEqual(vida[0],100);self.assertFalse(c.stop.is_set())
        self.assertEqual(c.reason,'mina_reiniciar_bloqueio')
        self.assertEqual(len([e for e in eventos if e.get('event')=='mina_reset']),1)
        self.assertFalse(any(e.get('event')=='dungeon_complete' for e in eventos))
