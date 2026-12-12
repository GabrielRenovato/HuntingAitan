import sys,threading,unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock,patch
import numpy as np
from huntingaitan.rotas.operacoes_npc import reparar_e_vender
from tests.test_servico_npc import DESC

class OperacaoTeste(unittest.TestCase):
    def executar(self,reparo_funciona=True,janela_alterada=False,descricao_indisponivel=False,leitura_lenta=False,venda_pendente=False,segundo_plano=False,menu_so_texto=False,segunda_interacao=False,somente_drops=False,venda_ilegivel=False,cancelar_indisponivel=False,atraso_menu=0,avisos_lentos=0,aviso_em=None,tipo_aviso='arena_elter',equipamentos_reparados=False,todos_drops=False,modo='completo',npc_cfg=None,venda_parcial=False,venda_nao_abre=False,loja_nao_fecha=False,venda_falha_uma_vez=False,por_memoria=False,menu_animado=False,menu_nunca_estabiliza=False,reparo_transitorio=False,disponibilidade_transitoria=False,reparo_custo_muda=False,primeira_venda_lenta=False,protecao_muda=False,falhas_venda=None,tela_limpa=False):
        fase=['venda' if venda_pendente else 'loja'];ouro=[1000];pos=[(0,0)];vendido=[False];tempo=[0.];cliques=[];eventos=[]
        self.teclas=[];self.movimentos=[];leituras_venda=[0];ordem=[];self.ordem=ordem
        interacoes=[0];leituras_menu={}
        quantidade=[3];cliques_direitos=[0]
        aviso=[False];aviso_enviado=[False];reparo_leituras=[0];indisponivel=[False];interrupcao_gerada=[False]
        protegido=[False]
        ponte=Mock()
        ponte.cancelar_cte.return_value=False
        instante_interacao=[None]
        def interagir(npc):
            interacoes[0]+=1;instante_interacao[0]=tempo[0];fase[0]='menu';return dict(resultado=1)
        ponte.interagir_luis.side_effect=interagir
        cfg=dict(ouro=1000,escala=1.,origem=(0,0),fechar=(10,10),paginas=[(50,50)],slots=[(70,70)])
        class UI:
            def loja(self,t,*a):
                # InterfaceNPC real lê ndim/shape; o mock não pode aceitar None.
                assert t.ndim==3
                assert t[0,0,0]==['loja','menu','reparo','venda','fechado'].index(fase[0])+1
                return dict(cfg,ouro=ouro[0]) if fase[0]=='loja' or loja_nao_fecha and fase[0]=='venda' else None
            def menu(self,t,op,*a):
                if fase[0]=='fechado':return None
                if atraso_menu and (instante_interacao[0] is None or tempo[0]-instante_interacao[0]<atraso_menu):return None
                if segunda_interacao and interacoes[0]<2:return None
                if menu_so_texto and a and a[0] is False:return None
                ponto=(30,30) if op=='reparar' else (20,20)
                leituras_menu[op]=leituras_menu.get(op,0)+1
                deslocamento=8 if menu_animado and leituras_menu[op]==1 or menu_nunca_estabiliza and leituras_menu[op]%2 else 0
                return ponto[0],ponto[1]+deslocamento
            def confirmacao_estavel(self,t,v):
                if protecao_muda:protegido[0]=True
                return not janela_alterada
            def npc(self,t):return (5,5)
            if tela_limpa:
                def nada_aberto(self,t):
                    ordem.append(('nada_aberto',fase[0]));return fase[0] not in ('venda','reparo','loja')
            def dialogo(self,t,tipo):
                if tela_limpa:ordem.append(('dialogo',tipo,fase[0]))
                if tipo=='reparo' and fase[0]=='reparo':
                    reparo_leituras[0]+=1
                    if reparo_transitorio and reparo_leituras[0]==2:return None
                    return dict(custo=10 if reparo_custo_muda and reparo_leituras[0]==1 else 20,confirmar=(40,40),cancelar=(45,45))
                if tipo=='venda' and fase[0]=='venda':
                    if venda_ilegivel:return None
                    leituras_venda[0]+=1
                    if primeira_venda_lenta and leituras_venda[0]==1:tempo[0]+=5;return None
                    return dict(nome='Espada de Termes',preco=99 if janela_alterada and leituras_venda[0]>1 else 50,confirmar=(40,40),cancelar=(45,45))
                return None
            def cancelar_venda_pendente(self,t):
                return (45,45) if fase[0]=='venda' and not cancelar_indisponivel else None
            def fechamento_menu(self,t):
                if fase[0] in ('venda','reparo'):return dict(tipo=fase[0],ponto=(45,45))
                if fase[0]=='loja':return dict(tipo='loja',ponto=(10,10))
                if fase[0]=='menu':return dict(tipo='conversa_npc',ponto=(15,15))
                return None
            def equipamento_sob_cursor(self,*a):
                ordem.append(('ler',tempo[0],fase[0]))
                if leitura_lenta:tempo[0]+=5
                return None if descricao_indisponivel else ('Espada de Termes',DESC)
        def mover(ent,x,y):
            if segundo_plano:raise AssertionError('Cursor global usado ao fundo')
            pos[0]=(x,y);return True
        def mover_fundo(x,y):pos[0]=(x,y);self.movimentos.append((fase[0],(x,y)));return True
        def down(button='left'):
            p=pos[0];cliques.append((fase[0],button,p,ouro[0]))
            if p==(90,90):aviso[0]=False;return
            if aviso[0]:raise AssertionError('Comando do NPC enviado sob aviso')
            if button=='right':
                cliques_direitos[0]+=1;ordem.append(('right',tempo[0],fase[0]))
                if not venda_nao_abre and not (venda_falha_uma_vez and cliques_direitos[0]==1):fase[0]='venda'
                return
            if p==(10,10):
                if not (loja_nao_fecha and fase[0]=='venda'):fase[0]='menu'
            elif p==(15,15):fase[0]='fechado'
            elif p==(30,30):fase[0]='reparo'
            elif p==(20,20):fase[0]='loja'
            elif p==(45,45):fase[0]='loja'
            elif p==(40,40) and fase[0]=='reparo':fase[0]='menu';ouro[0]-=20 if reparo_funciona else 0
            elif p==(40,40) and fase[0]=='venda':fase[0]='loja';ouro[0]+=50;vendido[0]=True
        class MSS:
            def __enter__(self):return self
            def __exit__(self,*a):pass
        def capturar():
            if disponibilidade_transitoria and not interrupcao_gerada[0] and fase[0]=='loja' and pos[0]==(50,50):indisponivel[0]=True;interrupcao_gerada[0]=True
            im=np.zeros((500,600,3),np.uint8)
            im[0,0,0]=['loja','menu','reparo','venda','fechado'].index(fase[0])+1
            if vendido[0]:im[54:86,54:86]=255
            return im
        cap=SimpleNamespace(area=dict(left=0,top=0),capturar=capturar)
        d=SimpleNamespace(hwnd=1,pid=20,sha256='cliente-validado',u=SimpleNamespace(GetForegroundWindow=lambda:999 if segundo_plano else 1),snapshot=lambda:dict(player=dict(hp=100,position=npc_cfg['posicao'] if npc_cfg else (1892,1067))))
        c=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='',background_keys=segundo_plano)
        if falhas_venda is not None:c.venda_falhou=falhas_venda
        class WGC:
            def __enter__(self):return cap
            def __exit__(self,*a):pass
        def key_down(k):
            if k=='esc':
                if fase[0]=='venda' and not loja_nao_fecha:fase[0]='loja'
                return
            ordem.append(('enter',tempo[0],fase[0]))
            self.assertEqual(k,'enter');self.assertEqual(fase[0],'venda');self.teclas.append(k)
            fase[0]='loja';ouro[0]+=50
            quantidade[0]-=1;vendido[0]=not venda_parcial or quantidade[0]==0
        def disponivel():
            if indisponivel[0]:indisponivel[0]=False;return False
            return True
        entrada=SimpleNamespace(disponivel=disponivel,mover_sem_cursor=mover_fundo,PAUSE=0,mouseDown=down,mouseUp=lambda **k:None,keyDown=key_down,keyUp=lambda k:None)
        def clique_sincrono(x,y,esperar,button='left'):
            mover_fundo(x,y);down(button=button);return True
        entrada.clique_sincrono=Mock(side_effect=clique_sincrono)
        entrada.tecla_sincrona=Mock(side_effect=lambda tecla,esperar:(key_down(tecla),True)[1])
        def inventario(d):
            return dict(ouro=ouro[0],bolsas=[0],itens=[dict(slot=0,id=0 if vendido[0] else 1042,serial=123,atual=8,maxima=151,refino=0)])
        def sleep(v):tempo[0]+=max(.01,v)
        with patch('huntingaitan.rotas.operacoes_npc.captura_servico',side_effect=lambda *a:nullcontext(cap)),patch('huntingaitan.leitura.npc_luis.localizar_luis',return_value=dict(id=1)),patch('huntingaitan.rotas.operacoes_npc.ponte_servico',side_effect=lambda *a:nullcontext(ponte if segunda_interacao or atraso_menu or aviso_em else None)),patch('huntingaitan.visao.captura_janela.CapturaJanela',return_value=WGC()),patch('huntingaitan.entrada.entrada_janela.EntradaJanela',return_value=entrada),patch('cv2.imwrite',return_value=True),patch('huntingaitan.rotas.operacoes_npc.precisa_reparar',return_value=True),patch('huntingaitan.rotas.operacoes_npc.ler_inventario',inventario),patch('huntingaitan.rotas.operacoes_npc.equipamento_candidato',lambda d,i:bool(i['id']) and not somente_drops),patch('huntingaitan.rotas.operacoes_npc.nome_item',return_value='Espada de Termes'),patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False),mss=SimpleNamespace(MSS=MSS),pydirectinput=entrada),patch('huntingaitan.rotas.interface_npc.InterfaceNPC',UI),patch('huntingaitan.visao.captura_aika.CapturaAika',return_value=cap),patch('huntingaitan.entrada.entrada_segura.mover_cursor_fisico',mover),patch('huntingaitan.visao.avisos_hunt.DetectorAvisos') as av,patch('huntingaitan.rotas.operacoes_npc.time.monotonic',lambda:tempo[0]),patch('huntingaitan.rotas.operacoes_npc.time.sleep',sleep),patch('huntingaitan.rotas.validacao_menu_npc.reconfirmar_imagem',return_value=(90,90)):
            if equipamentos_reparados:
                import huntingaitan.rotas.operacoes_npc as operacoes
                operacoes.precisa_reparar.return_value=False
            def localizar_aviso(im):
                if avisos_lentos:tempo[0]+=avisos_lentos
                ordem.append(('avisos',tempo[0],fase[0]))
                disparar=(fase[0]==aviso_em or aviso_em=='apos_reparo' and ouro[0]==980 and fase[0]=='menu')
                if disparar and not aviso_enviado[0]:aviso[0]=True;aviso_enviado[0]=True
                return dict(tipo=tipo_aviso) if aviso[0] else None
            av.return_value.localizar.side_effect=localizar_aviso
            if npc_cfg or por_memoria:
                import huntingaitan.rotas.operacoes_npc as operacoes
                operacoes.precisa_reparar.side_effect=lambda *a:ouro[0]==1000 and modo!='vender' and not equipamentos_reparados
            if todos_drops:
                def registro_drop(dados,slot):
                    return dict(item=inventario(dados)['itens'][0],quantidade=0 if vendido[0] else quantidade[0],raw=b'vazio' if vendido[0] else bytes([quantidade[0]]),nome='Espada de Termes')
                with patch('huntingaitan.rotas.venda_mina.candidato',lambda dados,item:bool(item['id'])),patch('huntingaitan.rotas.venda_mina.ler_item',registro_drop):
                    ok=reparar_e_vender(d,c,eventos.append,npc=npc_cfg,modo=modo,todos_drops=True)
            elif npc_cfg or por_memoria:
                with patch('huntingaitan.rotas.venda_mina.candidato_equipamento',lambda dados,item:bool(item['id']) and not somente_drops and not protegido[0]),patch('huntingaitan.rotas.catalogo_vendas.CatalogoVendas') as catalogo:
                    self.catalogo=catalogo.return_value;self.catalogo.consultar.return_value=None
                    ok=reparar_e_vender(d,c,eventos.append,npc=npc_cfg,modo=modo,equipamentos_por_memoria=por_memoria)
            else:ok=reparar_e_vender(d,c,eventos.append,npc=npc_cfg,modo=modo)
        self.avisos=[e for e in ordem if e[0]=='avisos']
        ordem[:]=[e for e in ordem if e[0]!='avisos']
        return ok,cliques,eventos,c

    def test_jardim_nativo_vende_sem_tooltip_com_botao_na_thread(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,por_memoria=True,descricao_indisponivel=True)
        self.assertTrue(ok)
        self.assertFalse(self.teclas)
        self.assertFalse(any(e[0]=='ler' for e in self.ordem))
        self.assertIn(('venda',(300,8)),self.movimentos)
        self.assertEqual(sum(f=='venda' and p==(40,40) for f,b,p,o in cliques),1)
        self.assertTrue(any(e.get('state')=='jardim_npc_concluido' and e.get('vendidos')==1 for e in eventos))
        self.catalogo.registrar.assert_called_once_with('cliente-validado',1042,'Espada de Termes',50)

    def test_jardim_nativo_material_nao_recebe_clique_de_venda(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,por_memoria=True,somente_drops=True)
        self.assertTrue(ok)
        self.assertFalse(any(b=='right' for _,b,_,_ in cliques))
        self.catalogo.registrar.assert_not_called()

    def test_jardim_nativo_historico_nao_libera_preco_alterado(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,por_memoria=True,janela_alterada=True)
        self.assertFalse(ok)
        self.assertFalse(any(f=='venda' and p==(40,40) for f,b,p,o in cliques))
        self.catalogo.registrar.assert_not_called()

    def test_jardim_nativo_reconfere_protecao_no_quadro_final(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,por_memoria=True,protecao_muda=True)
        self.assertFalse(ok)
        self.assertFalse(any(f=='venda' and p==(40,40) for f,b,p,o in cliques))
        self.catalogo.registrar.assert_not_called()

    def test_jardim_nativo_reparo_sem_debito_nao_inicia_venda(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,por_memoria=True,reparo_funciona=False)
        self.assertFalse(ok)
        self.assertFalse(any(b=='right' for _,b,_,_ in cliques))
        self.catalogo.registrar.assert_not_called()

    def test_afasta_hover_na_janela_apos_abrir_venda_antes_de_confirmar(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',por_memoria=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok)
        self.assertIn(('venda',(300,8)),self.movimentos)

    def test_primeiro_ocr_lento_nao_impede_ler_a_pergunta_ja_pronta(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',primeira_venda_lenta=True,por_memoria=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok)
        self.assertEqual(sum(b=='right' for _,b,_,_ in cliques),1)
        self.assertFalse(any(p==(45,45) for _,_,p,_ in cliques))

    def test_reparo_desaparece_em_um_quadro_reconfirma_sem_repetir_cobranca(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,reparo_transitorio=True)
        self.assertTrue(ok)
        self.assertEqual(sum(f=='reparo' and p==(40,40) for f,b,p,ouro in cliques),1)

    def test_custo_novo_estavel_e_reconferido_antes_do_unico_pagamento(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,reparo_custo_muda=True)
        self.assertTrue(ok)
        self.assertEqual(sum(f=='reparo' and p==(40,40) for f,b,p,ouro in cliques),1)
        self.assertTrue(any(e.get('custo')==20 and 'Reparar Todo confirmado' in e.get('message','') for e in eventos))

    def test_indisponibilidade_entre_captura_e_clique_nao_encerra_venda(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',disponibilidade_transitoria=True,por_memoria=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok)
        self.assertEqual(sum(b=='right' for _,b,_,_ in cliques),1)
        self.assertEqual(sum(f=='venda' and p==(40,40) for f,b,p,ouro in cliques),1)

    def test_menu_deslizando_aguarda_posicao_estavel_em_vez_de_parar(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,menu_animado=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok)
        self.assertFalse(any(p in ((30,38),(20,28)) for _,_,p,_ in cliques))
        self.assertTrue(any('estável' in e.get('message','') for e in eventos))

    def test_menu_que_nao_estabiliza_nao_clica_em_opcao_antiga(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,menu_nunca_estabiliza=True)
        self.assertFalse(ok)
        self.assertFalse(any(p in ((30,30),(30,38)) for _,_,p,_ in cliques))
        self.assertTrue(any('não estabilizou' in e.get('detail','') for e in eventos))

    def test_itens_ja_reparados_continuam_ate_venda_com_quadro_fresco(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,equipamentos_reparados=True)
        self.assertTrue(ok)
        self.assertTrue(any('já reparados' in e.get('message','') for e in eventos))
        self.assertFalse(any(fase=='reparo' for fase,_,_,_ in cliques))
        self.assertEqual(self.teclas,['enter'])

    def test_mina_reparo_so_fecha_menu_sem_tentar_abrir_loja(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='reparar',npc_cfg=dict(NPCS['reparar'],funcao='reparar'))
        self.assertTrue(ok);self.assertFalse(self.teclas)
        self.assertFalse(any(botao=='right' for _,botao,_,_ in cliques))
        self.assertTrue(any(e.get('state')=='mina_reparo_concluido' for e in eventos))

    def test_mina_reparo_com_loja_aberta_ainda_confere_janelas_pendentes(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='reparar',npc_cfg=dict(NPCS['reparar'],funcao='reparar'),tela_limpa=True)
        self.assertTrue(ok);self.assertEqual(self.ordem[0],('nada_aberto','loja'))
        self.assertEqual(self.ordem[1:3],[('dialogo','venda','loja'),('dialogo','reparo','loja')])
        self.assertTrue(any(e.get('state')=='mina_reparo_concluido' for e in eventos))

    def test_mina_confirma_botao_de_venda_na_thread_sem_depender_de_enter(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok);self.assertFalse(self.teclas)
        self.assertEqual(sum(fase=='venda' and p==(40,40) for fase,_,p,_ in cliques),1)
        self.assertTrue(any(e.get('state')=='mina_npc_concluido' and e.get('vendidos')==1 for e in eventos))

    def test_identificacao_nativa_vende_sem_tooltip_e_registra_so_apos_confirmacao(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',descricao_indisponivel=True,por_memoria=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok);self.assertFalse(self.teclas)
        self.assertFalse(any(e[0]=='ler' for e in self.ordem))
        self.catalogo.registrar.assert_called_once_with('cliente-validado',1042,'Espada de Termes',50)

    def test_historico_nao_autoriza_preco_de_janela_alterada(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',janela_alterada=True,por_memoria=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertFalse(ok);self.catalogo.registrar.assert_not_called()

    def test_mina_nao_abre_pergunta_de_venda_para_material(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',somente_drops=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok);self.assertFalse(any(botao=='right' for _,botao,_,_ in cliques))

    def test_mina_vende_pilha_sem_exigir_classe_e_durabilidade_de_equipamento(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',todos_drops=True,descricao_indisponivel=True,npc_cfg=dict(NPCS['vender'],funcao='vender'))
        self.assertTrue(ok);self.assertEqual(self.teclas,['enter'])
        self.assertTrue(any(e.get('state')=='mina_npc_concluido' and e.get('vendidos')==1 for e in eventos))

    def test_mina_se_npc_vender_uma_unidade_revisita_slot_ate_zerar(self):
        from huntingaitan.leitura.npc_mina import NPCS
        ok,cliques,eventos,c=self.executar(segundo_plano=True,modo='vender',todos_drops=True,descricao_indisponivel=True,npc_cfg=dict(NPCS['vender'],funcao='vender'),venda_parcial=True)
        self.assertTrue(ok);self.assertEqual(self.teclas,['enter']*3)
        self.assertTrue(any(e.get('state')=='mina_npc_concluido' and e.get('vendidos')==3 for e in eventos))

    def test_reconhecimento_da_loja_nao_dispara_ocr_de_avisos_em_cada_leitura(self):
        from huntingaitan.rotas.validacao_menu_npc import GuardaMenuNPC
        original=GuardaMenuNPC.conferir;sondagens=[]
        def conferir(guarda,visual=True):
            imagem=original(guarda,visual);sondagens.append((visual,imagem is None));return imagem
        with patch.object(GuardaMenuNPC,'conferir',conferir):
            ok,cliques,eventos,c=self.executar(segundo_plano=True,equipamentos_reparados=True,atraso_menu=.5)
        self.assertTrue(ok)
        self.assertTrue(any(not visual and sem_imagem for visual,sem_imagem in sondagens))

    def test_aviso_antes_do_reparo_reabre_npc_com_controles_novos(self):
        for tipo in ('arena_elter','cte_elter','season_pass'):
            with self.subTest(tipo=tipo):
                ok,cliques,eventos,c=self.executar(segundo_plano=True,aviso_em='reparo',tipo_aviso=tipo)
                self.assertTrue(ok)
                self.assertTrue(any('Reabrindo Luis' in e.get('message','') for e in eventos))
                reparos=[p for f,b,p,o in cliques if f=='reparo' and p==(40,40)]
                self.assertEqual(len(reparos),1)
                self.assertEqual(self.teclas,['enter'])

    def test_aviso_na_venda_nao_repete_reparo_ja_confirmado(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,aviso_em='venda')
        self.assertTrue(ok)
        self.assertEqual(sum(f=='reparo' and p==(40,40) for f,b,p,o in cliques),1)
        self.assertEqual(self.teclas,['enter'])

    def test_aviso_apos_debito_de_reparo_confere_sem_cobrar_de_novo(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,aviso_em='apos_reparo')
        self.assertTrue(ok)
        self.assertEqual(sum(f=='reparo' and p==(40,40) for f,b,p,o in cliques),1)
        self.assertEqual(self.teclas,['enter'])

    def test_repara_e_vende_ao_fundo_sem_cursor_global(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True)
        self.assertTrue(ok)
        self.assertTrue(any(e.get('state')=='jardim_npc_concluido' and e.get('vendidos')==1 for e in eventos))
        self.assertEqual(self.teclas,['enter'])

    def test_menu_aberto_so_por_texto_nao_recebe_nova_interacao(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,menu_so_texto=True)
        self.assertTrue(ok)
        self.assertFalse(any('Interação com Luis' in e.get('message','') for e in eventos))

    def test_primeira_interacao_sem_menu_repete_so_abertura(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,segunda_interacao=True)
        self.assertTrue(ok)
        tentativas=[e for e in eventos if 'Interação com Luis' in e.get('message','')]
        self.assertEqual(len(tentativas),2)
        self.assertEqual(self.teclas,['enter'])

    def test_varredura_lenta_nao_consume_prazo_de_espera_do_menu(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,atraso_menu=.4,avisos_lentos=3)
        self.assertTrue(ok)
        tentativas=[e for e in eventos if 'Interação com Luis' in e.get('message','')]
        self.assertEqual(len(tentativas),1)
        espera=next(e for e in eventos if e.get('message')=='Resposta visual da abertura de Luis Mandez.')
        self.assertTrue(espera['encontrado']);self.assertLess(espera['segundos'],1)
        # A checagem visual permanece imediatamente antes de clicar.
        self.assertGreaterEqual(len(self.avisos),3)

    def test_menu_no_limite_do_prazo_nao_recebe_interacao_que_o_fecharia(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,atraso_menu=2.5)
        self.assertTrue(ok)
        tentativas=[e for e in eventos if 'Interação com Luis' in e.get('message','')]
        self.assertEqual(len(tentativas),1)

    def test_drops_comuns_nao_recebem_descricao_clique_ou_venda(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,somente_drops=True)
        self.assertTrue(ok)
        self.assertEqual(self.teclas,[])
        self.assertEqual(self.ordem,[])
        self.assertFalse(any(botao=='right' or ponto==(50,50) for _,botao,ponto,_ in cliques))

    def test_repara_antes_de_vender_e_verifica_remocao_e_saldo(self):
        ok,cliques,eventos,c=self.executar()
        self.assertTrue(ok)
        self.assertEqual(self.teclas,['enter'])
        self.assertFalse(any(fase=='venda' and botao=='left' for fase,botao,_,_ in cliques))
        direitos=[e for e in cliques if e[1]=='right'];self.assertEqual(len(direitos),1);self.assertEqual(direitos[0][3],980)
        self.assertTrue(any(e.get('state')=='jardim_npc_concluido' and e.get('vendidos')==1 for e in eventos))

    def test_reparo_sem_resposta_nao_clica_para_vender(self):
        ok,cliques,eventos,c=self.executar(False)
        self.assertFalse(ok);self.assertFalse(any(e[1]=='right' for e in cliques))
        self.assertEqual(c.reason,'servico_npc_nao_confirmado')

    def test_janela_alterada_nao_recebe_enter(self):
        ok,cliques,eventos,c=self.executar(janela_alterada=True)
        self.assertFalse(ok);self.assertEqual(self.teclas,[])
        self.assertTrue(any('Venda mudou' in e.get('detail','') for e in eventos))

    def test_item_sem_leitura_e_mantido_sem_travar_o_circuito(self):
        ok,cliques,eventos,c=self.executar(descricao_indisponivel=True)
        self.assertTrue(ok);self.assertEqual(self.teclas,[])
        self.assertTrue(any(e.get('state')=='jardim_npc_concluido' and e.get('vendidos')==0 for e in eventos))

    def test_pergunta_ilegivel_cancelada_mantem_item_e_retoma_sem_enter(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_ilegivel=True)
        self.assertTrue(ok);self.assertEqual(self.teclas,[])
        self.assertTrue(any(ponto==(45,45) for _,_,ponto,_ in cliques))
        self.assertTrue(any(e.get('state')=='jardim_npc_concluido' and e.get('vendidos')==0 for e in eventos))

    def test_item_ilegivel_em_duas_visitas_fica_na_mochila_sem_novo_clique(self):
        falhas={}
        for _ in range(2):
            ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_ilegivel=True,falhas_venda=falhas)
            self.assertTrue(ok);self.assertTrue(any(b=='right' for _,b,_,_ in cliques))
        self.assertEqual(set(falhas.values()),{2})
        ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_ilegivel=True,falhas_venda=falhas)
        self.assertTrue(ok);self.assertFalse(any(b=='right' for _,b,_,_ in cliques))
        self.assertTrue(any('duas visitas' in e.get('message','') for e in eventos))

    def test_pergunta_ilegivel_sem_cancelar_identificado_permanece_bloqueada(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_ilegivel=True,cancelar_indisponivel=True,loja_nao_fecha=True)
        self.assertFalse(ok);self.assertEqual(self.teclas,[])

    def test_clique_que_nao_abriu_venda_e_repetido_uma_vez_sem_duplica_la(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_falha_uma_vez=True)
        self.assertTrue(ok);self.assertEqual(self.teclas,['enter'])
        self.assertEqual(sum(botao=='right' for _,botao,_,_ in cliques),2)

    def test_item_sem_pergunta_e_preservado_loja_reabre_e_nao_para_o_ciclo(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_nao_abre=True)
        self.assertTrue(ok);self.assertFalse(self.teclas)
        self.assertEqual(sum(botao=='right' for _,botao,_,_ in cliques),2)
        self.assertTrue(any('loja recuperada' in e.get('message','') for e in eventos))
        self.assertTrue(any(e.get('state')=='jardim_npc_concluido' and e.get('vendidos')==0 for e in eventos))

    def test_pergunta_sem_cancelar_recupera_por_escape_sem_confirmar_venda(self):
        ok,cliques,eventos,c=self.executar(segundo_plano=True,venda_ilegivel=True,cancelar_indisponivel=True)
        self.assertTrue(ok);self.assertFalse(self.teclas)
        self.assertTrue(any('loja recuperada' in e.get('message','') for e in eventos))

    def test_leitura_lenta_nao_atrasa_clique_mas_bloqueia_enter(self):
        ok,cliques,eventos,c=self.executar(leitura_lenta=True)
        self.assertTrue(ok)
        self.assertEqual([e[0] for e in self.ordem],['right','ler','enter'])
        self.assertEqual(self.ordem[1][2],'venda')
        self.assertGreaterEqual(self.ordem[2][1]-self.ordem[1][1],5)

    def test_reinicio_cancela_pergunta_antiga_antes_de_reparar(self):
        ok,cliques,eventos,c=self.executar(venda_pendente=True)
        self.assertTrue(ok)
        self.assertEqual(cliques[0],('venda','left',(45,45),1000))
        self.assertEqual(self.teclas,['enter'])

if __name__=='__main__':unittest.main()
