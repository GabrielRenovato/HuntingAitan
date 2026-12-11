import unittest
from contextlib import ExitStack
from unittest.mock import Mock,patch
from tests import test_paineis_nativos as apoio
from huntingaitan.leitura.paineis_nativos import estado_mina,estado_jardim,controle_visivel
from huntingaitan.rotas.entrada_mina_nativa import EntradaMinaNativa
from huntingaitan.entrada.ponte_camera import PonteCamera,montar


class MinaNativaTeste(unittest.TestCase):
    def criar(self):
        d=apoio.PaineisTeste().criar();d.put(d.cena+0xd8a44,4)
        return d

    def test_mina_e_jardim_nao_confundem_paineis_com_mesmos_ids(self):
        d=self.criar()
        self.assertIsNotNone(estado_mina(d));self.assertIsNone(estado_jardim(d))
        self.assertIsNone(controle_visivel(d,0x3c04))
        d.put(d.cena+0xd8a44,5)
        self.assertIsNone(estado_mina(d));self.assertIsNotNone(estado_jardim(d))
        self.assertIsNone(controle_visivel(d,0x3c04,4))
        self.assertIsNone(controle_visivel(d,0x3c04,6))

    def test_elite_duas_leituras_um_envio_por_painel_e_confirmacao_grupo(self):
        d=self.criar();envios=[];eventos=[]
        class Ponte:
            def __init__(self,dados):pass
            def fechar_passe(self):return False
            def cancelar_cte(self):return False
            def close(self):pass
            def acionar_controle_mina(self,controle):
                envios.append(controle)
                if controle==0x3c19:d.put(d.cena+0xd8a48,2)
                return True
        n=EntradaMinaNativa(d,eventos.append,ponte=Ponte)
        n.passo();self.assertEqual(envios,[0x3c19]);self.assertFalse(n.confirmada)
        n.passo();self.assertFalse(n.confirmada)
        n.passo();n.passo();self.assertTrue(n.confirmada)
        self.assertEqual(envios,[0x3c19,0x3c04])
        d.painel(0xd8a70,0x45a1,0x304000);d.painel(0xd8a74,0x45a9,0x305000)
        n.passo();n.passo();n.passo();self.assertEqual(envios,[0x3c19,0x3c04,0x45a9])
        self.assertEqual([e['state'] for e in eventos],['selecionar_elite','confirmar_calabouco','entrar_grupo_mazmorra'])

    def test_grupo_com_dificuldade_errada_nao_envia_confirmacao(self):
        d=self.criar();d.put(d.cena+0xd8a48,1)
        d.painel(0xd8a70,0x45a1,0x304000);d.painel(0xd8a74,0x45a9,0x305000)
        n=EntradaMinaNativa(d,Mock(),ponte=Mock())
        with self.assertRaises(RuntimeError):n.passo()
        n.ponte.assert_not_called()

    def test_painel_invisivel_nao_e_acionado_e_id_mudado_e_recusado(self):
        d=self.criar();d.mem[0x300000+0x29]=0
        n=EntradaMinaNativa(d,Mock(),ponte=Mock())
        self.assertIsNone(n.passo());n.ponte.assert_not_called()
        d.mem[0x300000+0x29]=1;d.put(0x301000+0x34,0x9999)
        with self.assertRaises(RuntimeError):n.passo()

    def test_ponte_mina_usa_operacao16_sem_aceitar_atalhos_de_outros_paineis(self):
        d=self.criar();p=PonteCamera.__new__(PonteCamera);p.dados=d;p.pedir=Mock(return_value=dict(resultado=1))
        self.assertTrue(p.acionar_controle_mina(0x3c04))
        p.pedir.assert_called_once_with(16,parametro=0x3c04,alvo_id=0x300000,lparam=2)
        for controle in (0x7578,0x3c18,0x1234):
            with self.assertRaises(ValueError):p.acionar_controle_mina(controle)
        self.assertGreater(len(montar(0x20000000,0x21000000,0x400000)),0)

    def test_grupo_nativo_avanca_sem_consultar_ocr_ou_clicar_no_portal(self):
        from tests.test_mina_segundo_plano import MinaAoFundoTeste
        from huntingaitan.rotas.operacoes_mina import entrar_elite
        with ExitStack() as pilha:
            c,d,e,captura=MinaAoFundoTeste().preparar(pilha,[(2716,1611)]*2+[(2850,3344)]*2)
            n=pilha.enter_context(patch('huntingaitan.rotas.entrada_mina_nativa.EntradaMinaNativa')).return_value
            n.passo.return_value='aguardar';n.confirmada=True
            d.u32=Mock(side_effect=[1,30005,30005])
            ui=pilha.enter_context(patch('huntingaitan.rotas.operacoes_mina.InterfaceMina')).return_value
            ui.entrada.side_effect=AssertionError('OCR não deveria controlar o grupo nativo')
            v=pilha.enter_context(patch('huntingaitan.rotas.interface_mina.VerificadorElite')).return_value
            v.confirmar.return_value=True;v.diagnostico={}
            eventos=[]
            self.assertTrue(entrar_elite(d,c,eventos.append));self.assertEqual(n.passo.call_count,2)
            ui.entrada.assert_not_called();e.clique_sincrono.assert_not_called()
            captura.assert_not_called()
            cap=captura.return_value.__enter__.return_value
            cap.capturar.assert_not_called();v.confirmar.assert_not_called()
            self.assertTrue(any(e.get('state')=='elite_confirmado' and e.get('origem')=='memoria' for e in eventos))
