import threading,unittest
from types import SimpleNamespace
from unittest.mock import Mock,MagicMock,patch
from huntingaitan.rotas.ciclo_jardim import CicloJardim
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.entrada_jardim import PORTAL
from huntingaitan.rotas import ciclo_giovanni as g

class BencaoJardimTeste(unittest.TestCase):
    def preparar(self,dentro=True,ativa=False,renova=True):
        self.pos=[3351,3295] if dentro else list(PORTAL)
        self.ativa=ativa
        self.control=SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason='')
        self.eventos=[]
        perfil=dict(DEFAULT,patrol_mode='jardim_aereo',jardim_goal='antes_shiraz',jardim_difficulty='elite',renew_giovanni=True)
        def ler():return dict(position=self.pos[:],hp=1,pasta='jogo',bencao_ativa=self.ativa)
        def motor(p,e,c,**kw):e(dict(event='jardim_limit'))
        def sair():self.pos[:]=PORTAL;return True
        def renovar():self.ativa=renova;return renova
        self.renovar=Mock(side_effect=renovar)
        self.motor=Mock(side_effect=motor)
        return CicloJardim(perfil,self.control,self.eventos.append,ler,self.motor,Mock(side_effect=sair),Mock(return_value=True),renovar=self.renovar)

    def test_bencao_ausente_dentro_termina_circuito_e_sai_antes_de_renovar(self):
        c=self.preparar()
        c.passo()
        self.motor.assert_called_once();self.renovar.assert_not_called()
        self.assertEqual(c.etapa,'jardim_sair')
        c.passo();self.renovar.assert_not_called()
        c.passo();self.renovar.assert_called_once()
        self.assertEqual(c.trechos,1)
        self.assertFalse(self.control.stop.is_set())
        self.assertEqual(c.etapa,'jardim_retornar')
        c.passo();self.assertEqual(c.etapa,'jardim_entrar')

    def test_com_bencao_fora_nao_vai_a_cidade(self):
        c=self.preparar(dentro=False,ativa=True)
        c.passo();self.renovar.assert_not_called()
        self.assertEqual(c.etapa,'jardim_entrar')

    def test_expira_durante_combate_sem_interromper_motor(self):
        c=self.preparar(ativa=True)
        def motor(p,evento,control):
            self.ativa=False
            self.renovar.assert_not_called()
            self.assertFalse(control.stop.is_set())
            evento(dict(event='jardim_limit'))
        self.motor.side_effect=motor
        c.passo();self.assertEqual(c.etapa,'jardim_sair')
        c.passo();c.passo()
        self.renovar.assert_called_once()

    def test_servico_npc_continua_depois_da_renovacao(self):
        c=self.preparar(dentro=False)
        c.servico=Mock(return_value=True)
        c.passo()
        self.assertEqual(c.etapa,'jardim_npc_retornar')
        self.assertTrue(self.ativa)

    def test_falha_renovacao_impede_reentrada(self):
        c=self.preparar(dentro=False,renova=False)
        c.passo()
        self.assertTrue(self.control.stop.is_set())
        c.entrar.assert_not_called()

    def test_perfil_aceita_jardim_elite_com_renovacao(self):
        p=validar(dict(DEFAULT,patrol_mode='jardim_aereo',jardim_difficulty='elite',renew_giovanni=True,background_keys=True,return_key='f5',client_hwnd=10,client_pid=20,buffs_enabled=False,extra_buffs_enabled=False))
        self.assertTrue(p['renew_giovanni'])

    def test_retorno_valida_save_jardim_sem_exigir_termes(self):
        ciclo=g.CicloGiovanni.__new__(g.CicloGiovanni)
        ciclo.perfil=dict(patrol_mode='jardim_aereo',giovanni_inventory_key='i')
        ciclo.dados=MagicMock()
        ciclo.dados.estados_controle.return_value=dict(active_skill_ids=list(g.EFEITOS))
        ciclo.abrir_mochila_dois=Mock(return_value=dict(ponto=(200,200),escala=1))
        ciclo.clicar=Mock();ciclo.evento=Mock();ciclo.aguardar_destino=Mock();ciclo.tecla=Mock()
        with patch.object(g,'conferir_retorno',return_value=dict(id=4521,serial=9)),patch.object(g,'estado_inventario',return_value=dict(aberto=False)):
            ciclo.usar_retorno()
        ciclo.clicar.assert_called_once()
        regra=ciclo.aguardar_destino.call_args.kwargs['regiao']
        self.assertTrue(regra(PORTAL))
        self.assertFalse(regra((3351,3295)))
        self.assertFalse(regra((2682,676)))

if __name__=='__main__':unittest.main()
