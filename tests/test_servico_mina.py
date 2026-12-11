import copy,struct,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.ciclo_mina import CicloMina
from huntingaitan.rotas.servico_npc import TransacaoNPC
from huntingaitan.rotas.servico_mina import criar_rota
from huntingaitan.rotas.venda_mina import candidato,candidato_equipamento,diminuiu,ids_protegidos,ler_item
from huntingaitan.leitura.npc_mina import NPCS,conferir_npc_mina
from huntingaitan.entrada.ponte_camera import PonteCamera,montar


class CicloServicoMinaTeste(unittest.TestCase):
    def test_servico_mina_solicita_somente_equipamentos(self):
        from huntingaitan.rotas.servico_mina import executar
        with patch('huntingaitan.rotas.operacoes_npc.reparar_e_vender',return_value=True) as atender:
            self.assertTrue(executar(Mock(),Mock(),Mock(),'vender'))
            self.assertFalse(atender.call_args.kwargs['todos_drops'])
            self.assertTrue(atender.call_args.kwargs['equipamentos_por_memoria'])

    def test_filtro_mina_preserva_materiais_e_itens_protegidos(self):
        with patch('huntingaitan.rotas.venda_mina.equipamento_reparavel',return_value=False):
            self.assertFalse(candidato_equipamento(Mock(),dict(id=50)))
        with patch('huntingaitan.rotas.venda_mina.equipamento_reparavel',return_value=True),patch('huntingaitan.rotas.venda_mina.candidato',return_value=False):
            self.assertFalse(candidato_equipamento(Mock(),dict(id=50)))
        with patch('huntingaitan.rotas.venda_mina.equipamento_reparavel',return_value=True),patch('huntingaitan.rotas.venda_mina.candidato',return_value=True):
            self.assertTrue(candidato_equipamento(Mock(),dict(id=50)))

    def criar(self,repetir=True,limite=0):
        self.control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
        self.pos=(2628.,1794.);self.servico=Mock(return_value=True);self.motor=Mock();self.rota=Mock(return_value=object())
        perfil=dict(DEFAULT,mina_repeat=repetir,mina_cycles=limite,mina_servico_npc=True)
        c=CicloMina(perfil,self.control,Mock(),lambda:dict(position=self.pos,hp=1,pasta='cliente'),self.motor,Mock(return_value=True),Mock(),servico=self.servico,criar_rota_npc=self.rota)
        c.etapa='sair';c.concluidas=1;return c

    def atender(self,c):
        c.passo();self.assertEqual(c.etapa,'npc_reparar_rota')
        c.passo();self.assertEqual(c.etapa,'npc_reparar')
        c.passo();self.assertEqual(c.etapa,'npc_vender_rota')
        c.passo();self.assertEqual(c.etapa,'npc_vender')
        c.passo();self.assertEqual([x.args[0] for x in self.servico.call_args_list],['reparar','vender'])

    def test_repara_no_primeiro_vende_no_segundo_e_so_entao_retorna(self):
        c=self.criar();self.atender(c)
        self.assertEqual(c.etapa,'retornar');self.assertFalse(self.control.stop.is_set());self.motor.assert_not_called()

    def test_ultima_dg_tambem_repara_e_vende_antes_de_encerrar(self):
        for repetir,limite in ((False,0),(True,1)):
            c=self.criar(repetir,limite);self.atender(c)
            self.assertTrue(self.control.stop.is_set());self.assertEqual(self.control.reason,'ciclos_concluidos')

    def test_reparo_nao_confirmado_nunca_chega_a_venda(self):
        c=self.criar();c.passo();c.passo();self.servico.return_value=False;c.passo()
        self.servico.assert_called_once_with('reparar');self.assertTrue(self.control.stop.is_set())

    def test_saida_por_recuperacao_nao_inventa_uma_dg_concluida(self):
        c=self.criar();c.etapa='corrigir_entrada';c.passo()
        self.assertEqual(c.etapa,'retornar');self.servico.assert_not_called()

    def test_servico_desativado_conserva_ciclo_sem_vender(self):
        c=self.criar();c.perfil['mina_servico_npc']=False;c.passo()
        self.assertEqual(c.etapa,'retornar');self.servico.assert_not_called()
        with self.assertRaises(ValueError):validar(dict(mina_servico_npc='sim'))

    def test_percorre_rota_ate_o_reparador_antes_de_abrir_o_menu(self):
        c=self.criar();self.pos=(2660,1750);c.etapa='npc_reparar_rota'
        self.motor.side_effect=lambda *a,**kw:setattr(self.control,'reason','entrada_alcancada')
        c.passo();self.assertEqual(c.etapa,'npc_reparar')
        self.rota.assert_called_once_with('cliente',self.pos,'reparar');self.servico.assert_not_called()

    def test_rota_para_cada_npc_e_retorno_preservam_a_colisao_real(self):
        pasta=Path(r'C:\GoLevel\AikaOnline')
        if not pasta.exists():self.skipTest('Cliente local ausente')
        for funcao in NPCS:
            r=criar_rota(pasta,(2627.4,1792.4),funcao)
            self.assertEqual(r.portal,NPCS[funcao]['posicao']);self.assertTrue(r.chegou(r.rota[-1]))
            self.assertTrue(all(r.grade.passagem(r.grade.celula(a),r.grade.celula(b)) for a,b in zip(r.rota,r.rota[1:])))


class VendaDropsMinaTeste(unittest.TestCase):
    def test_leitura_da_pilha_confere_quantidade_e_detecta_mudanca(self):
        d=Mock(base=0x400000);d.cfg.return_value=0x100;d.u32.return_value=0x100000
        raw=bytearray(20);struct.pack_into('<HHI',raw,0,50,50,123);struct.pack_into('<h',raw,16,73)
        meta=bytearray(0x144);meta[:8]=b'Mithril\0';struct.pack_into('<H',meta,0x100,1);struct.pack_into('<h',meta,0x142,9999)
        d.read.side_effect=lambda a,n:bytes(raw) if n==20 else bytes(meta)
        v=ler_item(d,0);self.assertEqual(v['quantidade'],73);self.assertEqual(v['nome'],'Mithril')
        d.read.side_effect=[bytes(raw),bytes(meta),bytes(20)]
        with self.assertRaises(RuntimeError):ler_item(d,0)
        struct.pack_into('<h',raw,16,0);d.read.side_effect=lambda a,n:bytes(raw) if n==20 else bytes(meta)
        with self.assertRaises(RuntimeError):ler_item(d,0)

    def test_protege_todos_itens_da_barra_pocoes_pergaminhos_e_mochilas(self):
        d=Mock();dado=dict(id=50,slot=0)
        with patch('huntingaitan.rotas.venda_mina.ler_slots',return_value=[(50<<4)|6]+[0]*39):
            self.assertEqual(ids_protegidos(d),{50});self.assertFalse(candidato(d,dado))
        for nome in ('Pergaminho de retorno','Return Scroll','Poción HP','Poção MP','Mochila 2','Elixir'):
            with patch('huntingaitan.rotas.venda_mina.ler_slots',return_value=[0]*40),patch('huntingaitan.rotas.venda_mina.nome_item',return_value=nome):
                self.assertFalse(candidato(d,dado),nome)
        for nome in ('Mithril','Agiotita','Tela Timo','Espada del Tirpitz'):
            with patch('huntingaitan.rotas.venda_mina.ler_slots',return_value=[0]*40),patch('huntingaitan.rotas.venda_mina.nome_item',return_value=nome):
                self.assertTrue(candidato(d,dado),nome)

    def test_barra_mudando_nao_libera_venda_por_engano(self):
        with patch('huntingaitan.rotas.venda_mina.ler_slots',side_effect=[[0]*40,[(50<<4)|6]+[0]*39]):
            with self.assertRaises(RuntimeError):ids_protegidos(Mock())

    def test_diminuiu_exige_mesmo_item_e_serial_ou_slot_vazio(self):
        a=dict(item=dict(id=1,serial=8),quantidade=10)
        self.assertTrue(diminuiu(a,dict(item=dict(id=1,serial=8),quantidade=9)))
        self.assertTrue(diminuiu(a,dict(item=dict(id=0,serial=0),quantidade=0)))
        for id_,serial,q in ((1,8,10),(2,8,9),(1,9,9),(1,8,11)):
            self.assertFalse(diminuiu(a,dict(item=dict(id=id_,serial=serial),quantidade=q)))

    def test_transacao_de_drop_sem_durabilidade_exige_protecao_reparo_e_saldo(self):
        t=TransacaoNPC();self.assertFalse(t.preparar_drop('Mithril',230,1000,quantidade=3,protegido=False)[0])
        t.reparado=True
        self.assertFalse(t.preparar_drop('Mithril',230,1000,quantidade=3,protegido=True)[0])
        self.assertTrue(t.preparar_drop('Mithril',690,1000,quantidade=3,protegido=False)[0])
        self.assertFalse(t.confirmar_venda(1690,False));self.assertFalse(t.confirmar_venda(1000,True))
        self.assertTrue(t.confirmar_venda(1690,True))


class IdentidadeNpcMinaTeste(unittest.TestCase):
    def test_nome_local_e_id_conferidos_e_operacao_distinta_da_liola(self):
        from tests.test_interacao_portal_mina import Dados
        for funcao,npc in NPCS.items():
            d=Dados();d.portal(0x200000,nome=npc['nome'],pos=(*npc['posicao'],0),id_=2000)
            alvo=conferir_npc_mina(d,0x200000,funcao)
            self.assertEqual(alvo['funcao'],funcao)
            outra='vender' if funcao=='reparar' else 'reparar'
            self.assertIsNone(conferir_npc_mina(d,0x200000,outra))
            d.put(d.base+0x10f720,bytes.fromhex('558bec83ec28833d'))
            p=PonteCamera.__new__(PonteCamera);p.dados=d;p.pedir=Mock()
            p.interagir_npc_mina(alvo);p.pedir.assert_called_once_with(17,parametro=0x200000,alvo_id=2000)
            d.put(0x200004,0);self.assertIsNone(conferir_npc_mina(d,0x200000,funcao))
        self.assertGreater(len(montar(0x20000000,0x21000000,0x400000)),0)


class MenuMinaImagemTeste(unittest.TestCase):
    def test_imagens_reais_reconhecem_reparar_todo_e_compra_de_articulos(self):
        import cv2,numpy as np
        from huntingaitan.rotas.interface_npc import InterfaceNPC
        for arquivo,nome,opcao,x,y in [('mina_reparo.png','Danill Salenko','reparar',300,0),('mina_compra.png','Annalynne Klein','loja',516,680)]:
            imagem=cv2.imread(str(Path(__file__).parent/'fixtures/npc'/arquivo))
            self.assertIsNotNone(imagem)
            tela=np.zeros((960,1280,3),np.uint8);h,w=imagem.shape[:2];tela[y:y+h,x:x+w]=imagem
            ui=InterfaceNPC();ui.nome_npc=nome
            ponto=ui.menu(tela,opcao)
            self.assertIsNotNone(ponto,(nome,opcao))
            self.assertTrue(500<ponto[0]<800 and 700<ponto[1]<920,ponto)
