import copy,sys,threading,unittest
from types import SimpleNamespace
from unittest.mock import MagicMock,patch
from huntingaitan.configuracao.perfil_hunt import DEFAULT
from huntingaitan.rotas.ciclo_giovanni import CicloGiovanni,VidaRenovacaoError


class FallbackVidaTest(unittest.TestCase):
    def setUp(self):
        self.p=copy.deepcopy(DEFAULT);self.p.update(heal_enabled=False,hp_keys=['f7','',''],return_key='f5')
        self.hp=30;self.d=MagicMock(pid=10,hwnd=20,base=0x400000)
        self.d.snapshot.side_effect=lambda:dict(player=dict(position=(2800,750),hp=self.hp,hp_max=100))
        self.d.estados_controle.return_value={};self.d.u32.return_value=0x200000
        self.motor=MagicMock();self.motor.keyDown.return_value=True
        self.motor.fechar_bloqueadores.return_value=False
        self.control=SimpleNamespace(stop=threading.Event(),pause=threading.Event())
        self.eventos=[];self.c=CicloGiovanni(self.d,self.motor,self.control,self.p,self.eventos.append)
        self.c.esperar=MagicMock()

    def verificar(self):
        with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)):
            return self.c.verificar()

    def test_cura_desativada_usa_pocao_sem_encerrar_hunting(self):
        def enviar(tecla):self.assertEqual(tecla,'f7');self.hp=65;return True
        self.motor.keyDown.side_effect=enviar
        with patch.object(self.c,'pocao_vida_na_barra',return_value='f7'):
            self.assertEqual(self.verificar()['hp'],65)
        self.assertFalse(self.control.stop.is_set());self.motor.keyUp.assert_called_once_with('f7')
        self.assertTrue(any(e['state']=='giovanni_pocao_vida' for e in self.eventos))

    def test_sem_pocao_continua_vivo_e_nao_reavalia_em_loop_apertado(self):
        with patch.object(self.c,'pocao_vida_na_barra',return_value=None) as procurar,patch('time.monotonic',return_value=0):
            for _ in range(50):self.assertEqual(self.verificar()['hp'],30)
        procurar.assert_called_once();self.motor.keyDown.assert_not_called()
        self.assertFalse(self.control.stop.is_set());self.assertEqual(len(self.eventos),1)

    def test_pocao_recusada_nao_encerra_fluxo(self):
        self.motor.keyDown.return_value=False
        with patch.object(self.c,'pocao_vida_na_barra',return_value='f7'):
            self.assertEqual(self.verificar()['hp'],30)
        self.assertFalse(self.control.stop.is_set());self.motor.keyUp.assert_not_called()

    def test_morte_nao_e_tratada_como_fallback_de_vida_baixa(self):
        self.hp=0
        with self.assertRaises(VidaRenovacaoError):self.verificar()
        self.motor.keyDown.assert_not_called()

    def test_para_ainda_interrompe_mesmo_sem_cura(self):
        self.control.stop.set()
        with self.assertRaises(InterruptedError):self.verificar()
        self.motor.keyDown.assert_not_called()

    def test_poção_e_identificada_pelo_item_e_nao_usa_pergaminho(self):
        from huntingaitan.rotas import ciclo_giovanni as m
        slots=[(15521<<4)|6,(4380<<4)|6,(4521<<4)|6]
        with patch.object(m,'atalhos_slots',return_value={0:'f5',1:'f7',2:'f8'}),patch.object(m,'ler_slots',return_value=slots),patch.object(m,'nome_item',side_effect=lambda d,i:'Aegis Health Potion [Event]' if i['id']==4380 else 'Pergamino de retorno'):
            self.assertEqual(self.c.pocao_vida_na_barra(),'f7')

    def test_item_nao_confirmado_ou_barra_mudando_nao_e_usado(self):
        from huntingaitan.rotas import ciclo_giovanni as m
        with patch.object(m,'atalhos_slots',return_value={0:'f7'}),patch.object(m,'ler_slots',side_effect=[[(4380<<4)|6],[(15521<<4)|6]]),patch.object(m,'nome_item',return_value='Health Potion'):
            self.assertIsNone(self.c.pocao_vida_na_barra())
        self.motor.keyDown.assert_not_called()
