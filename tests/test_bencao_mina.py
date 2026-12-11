import threading,unittest
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
from huntingaitan.rotas.ciclo_mina import CicloMina
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.entrada_mina import SAVE_MINA,PORTAL
from huntingaitan.rotas.renovacao_termes import base_segura
from huntingaitan.rotas import ciclo_giovanni as g


class BencaoMinaTeste(unittest.TestCase):
    def preparar(self,dentro=True,ativa=False,renova=True,servico=False):
        self.pos=[2850,3344] if dentro else list(SAVE_MINA);self.ativa=ativa
        self.control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
        self.perfil=dict(DEFAULT,patrol_mode='mina_lenfer',mina_repeat=True,renew_giovanni=True,background_keys=True)
        def ler():return dict(position=self.pos[:],hp=1,pasta='cliente',bencao_ativa=self.ativa)
        def motor(p,evento,c,**kw):
            if kw.get('percurso') is not None:c.reason='entrada_alcancada';self.pos[:]=(2628,1794)
            else:evento(dict(event='dungeon_complete'))
        def sair():self.pos[:]=SAVE_MINA;return True
        def renovar():self.ativa=renova;return renova
        self.renovar=Mock(side_effect=renovar);self.motor=Mock(side_effect=motor);self.servico=Mock(return_value=True)
        return CicloMina(self.perfil,self.control,Mock(),ler,self.motor,Mock(side_effect=sair),Mock(return_value=True),criar_rota=Mock(return_value=object()),criar_rota_npc=Mock(return_value=object()),servico=self.servico if servico else None,renovar=self.renovar)

    def test_expiracao_dentro_termina_dg_sai_e_so_entao_renova(self):
        c=self.preparar(ativa=True)
        def motor(p,evento,control):self.ativa=False;evento(dict(event='dungeon_complete'));self.renovar.assert_not_called()
        self.motor.side_effect=motor;c.passo();self.assertEqual(c.etapa,'sair')
        c.passo();self.assertEqual(c.etapa,'retornar');self.renovar.assert_not_called()
        c.passo();self.renovar.assert_not_called();c.passo();self.renovar.assert_called_once()
        self.assertEqual(c.concluidas,1);self.assertEqual(c.etapa,'retornar');self.assertFalse(self.control.stop.is_set())

    def test_repara_e_vende_antes_de_renovar_e_nao_compra_com_bencao_ativa(self):
        c=self.preparar(dentro=False,servico=True)
        for _ in range(5):c.passo()
        self.assertEqual([v.args[0] for v in self.servico.call_args_list],['reparar','vender'])
        self.renovar.assert_not_called();c.passo();c.passo();self.renovar.assert_called_once()
        self.renovar.reset_mock();c.passo();self.renovar.assert_not_called()

    def test_ausencia_transitoria_nao_envia_a_cidade(self):
        c=self.preparar(dentro=False);c.etapa='retornar';c.passo();self.ativa=True
        c.criar_rota=Mock(return_value=object());c.passo();self.renovar.assert_not_called()

    def test_nao_renova_depois_da_ultima_dg(self):
        c=self.preparar(dentro=False,servico=True);c.etapa='npc_vender';c.encerrar_apos_servico=True
        c.passo();self.assertTrue(self.control.stop.is_set());self.renovar.assert_not_called()

    def test_falha_na_renovacao_nao_entra_na_dg(self):
        c=self.preparar(dentro=False,renova=False);c.etapa='retornar';c.passo();c.passo()
        self.assertTrue(self.control.stop.is_set());self.assertEqual(self.control.reason,'mina_bencao_nao_confirmada');c.entrar.assert_not_called()

    def test_base_segura_e_perfil_da_mina_sao_especificos(self):
        p=validar(dict(self.preparar().perfil,client_pid=20,client_hwnd=10,buffs_enabled=False,extra_buffs_enabled=False))
        self.assertTrue(p['renew_giovanni']);self.assertEqual(base_segura(p),SAVE_MINA)
        self.assertGreater(__import__('math').dist(SAVE_MINA,PORTAL),100)

    def test_retorno_mina_usa_uma_vez_pergaminho_e_exige_save_externo_correto(self):
        ciclo=g.CicloGiovanni.__new__(g.CicloGiovanni)
        ciclo.perfil=dict(patrol_mode='mina_lenfer',giovanni_inventory_key='i')
        ciclo.dados=MagicMock();ciclo.dados.estados_controle.return_value=dict(active_skill_ids=list(g.EFEITOS))
        ciclo.abrir_mochila_dois=Mock(return_value=dict(ponto=(200,200),escala=1))
        ciclo.clicar=Mock();ciclo.evento=Mock();ciclo.aguardar_destino=Mock();ciclo.tecla=Mock()
        with patch.object(g,'conferir_retorno',return_value=dict(id=4521,serial=9)),patch.object(g,'estado_inventario',return_value=dict(aberto=False)):
            ciclo.usar_retorno()
        ciclo.clicar.assert_called_once();regra=ciclo.aguardar_destino.call_args.kwargs['regiao']
        self.assertTrue(regra(SAVE_MINA));self.assertFalse(regra(PORTAL));self.assertFalse(regra((2850,3344)));self.assertFalse(regra(g.CIDADE))


if __name__=='__main__':unittest.main()
