import copy,hashlib,tempfile,threading,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT
from huntingaitan.rotas.navegacao_grade import Grade
from huntingaitan.rotas.chegada_circuito import MAPA_CAMPO,no_mapa,ponto_inicial,RotaChegada,preparar_chegada,executar_chegada

MODULO='huntingaitan.rotas.chegada_circuito.'


class ChegadaTest(unittest.TestCase):
    def perfil(self,**kw):return dict(copy.deepcopy(DEFAULT),patrol_mode='termes_verit_leste',**kw)

    def controle(self):return SimpleNamespace(stop=threading.Event(),pause=threading.Event(),reason=None)

    def test_identifica_familia_do_mapa_sem_confundir_cidade_ou_dg(self):
        for mode,pos in [('termes_verit_leste',(2682,676)),('termes_penza',(3000,990)),('cinzenta_croshu_sul',(2641,1394)),('cinzenta_buto_todos',(3004,1154)),('leopold_ancioes',(800,2800)),('ungor_plantas',(1900,1150))]:
            self.assertTrue(no_mapa(mode,pos,30005),(mode,pos))
            self.assertFalse(no_mapa(mode,pos,2))
            self.assertFalse(no_mapa(mode,(3474,745),MAPA_CAMPO))
        self.assertFalse(no_mapa('termes_verit_leste',(2641,1394),MAPA_CAMPO))
        self.assertFalse(no_mapa('cinzenta_buto_todos',(2682,676),MAPA_CAMPO))
        self.assertFalse(no_mapa('termes_verit_leste',(float('nan'),800),MAPA_CAMPO))

    def test_reproduz_posicoes_reais_de_termes_com_id_30005(self):
        for modo,pos in [('termes_verit_misto',(2871.369384765625,719.3524169921875)),('termes_verit_leste',(2681.39990234375,683.4000244140625)),('termes_verit_leste',(2829.81982421875,814.4302978515625))]:
            self.assertTrue(no_mapa(modo,pos,30005),(modo,pos))
            self.assertFalse(no_mapa(modo,pos,1))
            self.assertFalse(no_mapa(modo,pos,30006))

    def test_destino_usa_base_valida_ou_primeiro_ponto_do_circuito(self):
        self.assertEqual(ponto_inicial(self.perfil(auto_base=False,base=[2864,821])),(2864,821))
        self.assertEqual(ponto_inicial(self.perfil(auto_base=False,base=[679,2677])),(2957,825))
        self.assertEqual(ponto_inicial(self.perfil(auto_base=True)),(2957,825))

    def test_no_circuito_nao_carrega_grade_nem_envia_comandos(self):
        d=Mock();d.snapshot.return_value=dict(player=dict(hp=100,position=(2864,821)))
        with patch(MODULO+'ler_grade') as ler:
            self.assertIsNone(preparar_chegada(self.perfil(),lambda:d));ler.assert_not_called()
        d.close.assert_called_once()

    def test_morto_entrega_ao_supervisor_sem_calcular_rota(self):
        d=Mock();d.snapshot.return_value=dict(player=dict(hp=0,position=(2682,676)))
        with patch(MODULO+'ler_grade') as ler:
            self.assertIsNone(preparar_chegada(self.perfil(),lambda:d));ler.assert_not_called()

    def test_cliente_errado_e_recusado_antes_da_grade(self):
        d=Mock(pid=2,hwnd=3);d.snapshot.return_value=dict(player=dict(hp=100,position=(2682,676)))
        with self.assertRaisesRegex(RuntimeError,'Cliente de chegada'):
            preparar_chegada(self.perfil(client_pid=10,client_hwnd=20),lambda:d)
        d.close.assert_called_once()

    def test_outro_mapa_nao_constroi_rota(self):
        d=Mock(pid=2,hwnd=3);d.snapshot.return_value=dict(player=dict(hp=100,position=(3474,745)))
        with patch(MODULO+'ler_grade',return_value=SimpleNamespace(mapa=30005)),patch(MODULO+'RotaChegada') as rota:
            with self.assertRaisesRegex(RuntimeError,'fora do mapa'):preparar_chegada(self.perfil(),lambda:d)
            rota.assert_not_called()
        d.close.assert_called_once()

    def test_preparacao_aceita_id_real_e_valida_terreno_antes_de_criar_rota(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo=Path(pasta)/'terreno';arquivo.write_bytes(b'colisao validada')
            plano=dict(fontes={'terreno':hashlib.sha256(arquivo.read_bytes()).hexdigest()})
            d=Mock(pid=2,hwnd=3,caminho=Path(pasta)/'AIKACL.exe')
            d.snapshot.return_value=dict(player=dict(hp=100,position=(2681.4,683.4)))
            d.cena_validada.return_value=900
            perfil=self.perfil(auto_base=False,base=[2864,821],client_pid=2,client_hwnd=3)
            with patch(MODULO+'ler_grade',return_value=SimpleNamespace(mapa=30005)),patch(MODULO+'plano_do_modo',return_value=plano),patch(MODULO+'setores_mapa',return_value={(5,1)}),patch(MODULO+'RotaChegada') as classe:
                self.assertIs(preparar_chegada(perfil,lambda:d),classe.return_value)
                classe.return_value.validar_cena.assert_called_once_with(d)
                self.assertEqual(classe.call_args.args[2],(2864,821))
                self.assertEqual(classe.call_args.kwargs['via'],((2821.,854.),))
            d.close.assert_called_once()

    def rota(self):
        return RotaChegada('.',(2.5,2.5),(30.5,2.5),'termes_verit_leste',(2,3),900)

    def test_chegada_usa_executor_giovanni_sem_calcular_rota_global(self):
        with patch('huntingaitan.rotas.retirada_cinzas.carregar_grade') as carregar:
            r=self.rota()
        carregar.assert_not_called()
        self.assertTrue(r.caminhada_giovanni)
        self.assertFalse(hasattr(r,'grade'))

    def test_aproximacao_exige_regiao_valida_e_map_change_interrompe(self):
        r=self.rota()
        with patch(MODULO+'regiao_do_modo',return_value=True):self.assertTrue(r.chegou((25,2.5)))
        with patch(MODULO+'regiao_do_modo',return_value=False):self.assertFalse(r.chegou((25,2.5)))
        d=Mock(pid=2,hwnd=3);d.cena_validada.return_value=900;d.u32.return_value=30005
        r.validar_cena(d);d.u32.return_value=2
        with self.assertRaisesRegex(RuntimeError,'mapa mudou'):r.validar_cena(d)

    def test_conclusao_avanca_para_caca_e_parar_permanece_definitivo(self):
        rota=SimpleNamespace(portal=(2864,821),modo='termes_verit_leste');c=self.controle();eventos=[]
        def motor(p,emitir,control,percurso):
            self.assertIs(percurso,rota);self.assertEqual(p['duration_minutes'],0)
            control.reason='entrada_alcancada';emitir(dict(event='finished',reason='entrada_alcancada'))
        with patch(MODULO+'preparar_chegada',return_value=rota):
            self.assertTrue(executar_chegada(self.perfil(),eventos.append,c,motor,Mock()))
        self.assertIsNone(c.reason);self.assertEqual(eventos[-1]['state'],'chegada_concluida')
        self.assertFalse(any(e['event']=='finished' for e in eventos))
        c.stop.set();m=Mock()
        with patch(MODULO+'preparar_chegada') as preparar:
            self.assertFalse(executar_chegada(self.perfil(),eventos.append,c,m,Mock()))
            preparar.assert_not_called();m.assert_not_called()
