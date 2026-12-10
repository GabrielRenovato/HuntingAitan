import struct
import unittest
from unittest.mock import patch
from huntingaitan.leitura.paineis_nativos import HASH_MULTI, controle_visivel, estado_jardim
from huntingaitan.rotas.entrada_jardim_nativa import EntradaJardimNativa
from huntingaitan.visao.captura_adiada import CapturaAdiada


class Dados:
    sha256=HASH_MULTI
    def __init__(self):self.mem={};self.cena=0x100000;self.put(self.cena+0xd8a44,5);self.put(self.cena+0xd8a48,0)
    def cena_validada(self):return self.cena
    def put(self,a,v):
        for i,b in enumerate(struct.pack('<I',v)):self.mem[a+i]=b
    def read(self,a,n):return bytes(self.mem.get(a+i,0) for i in range(n))
    def u32(self,a):return struct.unpack('<I',self.read(a,4))[0]
    def painel(self,off,id_,ptr,visivel=1):
        self.put(self.cena+off,ptr);self.put(ptr+0x34,id_);self.mem[ptr+0x29]=visivel


class PaineisTeste(unittest.TestCase):
    def criar(self):
        d=Dados();d.painel(0xc9c1c,0x3c01,0x300000);d.painel(0xc9c34,0x3c04,0x301000)
        d.painel(0xd8a50,0x3c18,0x302000);d.painel(0xd8a54,0x3c19,0x303000)
        return d
    def test_dificuldade_lida_sem_imagem_e_sem_aceitar_outra_dg(self):
        d=self.criar();self.assertEqual(estado_jardim(d)['dificuldade'],0)
        d.put(d.cena+0xd8a44,4);self.assertIsNone(estado_jardim(d))
        d.sha256='outra';self.assertIsNone(controle_visivel(d,0x3c18))
    def test_identidade_e_visibilidade_sao_obrigatorias(self):
        d=self.criar();d.mem[0x300000+0x29]=0;self.assertIsNone(estado_jardim(d))
        d.mem[0x300000+0x29]=1;d.put(0x301000+0x34,0x9999)
        with self.assertRaises(RuntimeError):estado_jardim(d)
    def test_duas_leituras_e_um_envio_por_etapa(self):
        d=self.criar();envios=[];eventos=[]
        class Ponte:
            def __init__(self,dados):pass
            def fechar_passe(self):return False
            def cancelar_cte(self):return False
            def close(self):pass
            def acionar_controle(self,id_,indice):
                envios.append(id_)
                if id_ in (0x3c18,0x3c19):d.put(d.cena+0xd8a48,indice)
                return True
        n=EntradaJardimNativa(d,'dificil',eventos.append,ponte=Ponte)
        n.passo();self.assertEqual(envios,[0x3c18]);self.assertFalse(n.confirmada)
        n.passo();self.assertFalse(n.confirmada)
        n.passo();n.passo();self.assertTrue(n.confirmada);self.assertEqual(envios,[0x3c18,0x3c04])
        d.painel(0xd8a70,0x45a1,0x304000);d.painel(0xd8a74,0x45a9,0x305000)
        n.passo();n.passo();n.passo();self.assertEqual(envios,[0x3c18,0x3c04,0x45a9])
        d.put(d.cena+0xd8a48,2)
        with self.assertRaises(RuntimeError):n.passo()
    def test_passe_usa_somente_o_painel_correto(self):
        d=self.criar();d.painel(0xedae0,0x7579,0x306000)
        self.assertIsNotNone(controle_visivel(d,0x7578))
        d.mem[0x306000+0x29]=0;self.assertIsNone(controle_visivel(d,0x7578))
    def test_caminho_sem_imagem_nao_inicia_worker(self):
        from unittest.mock import MagicMock
        contexto=MagicMock()
        with CapturaAdiada(contexto):pass
        contexto.__enter__.assert_not_called()

    def test_fechamento_nativo_nao_descarta_outro_modal(self):
        import threading
        from huntingaitan.visao.controle_avisos import ObservadorAvisos
        o=ObservadorAvisos(threading.Event(),lambda:True,lambda *a:None)
        o.ultimo=dict(tipo='cte_elter');o.modal_pendente=True;o.bloqueio.set()
        self.assertFalse(o.confirmar_fechamento_nativo('season_pass'));self.assertTrue(o.bloqueio.is_set())
        o.ultimo=dict(tipo='season_pass')
        self.assertTrue(o.confirmar_fechamento_nativo('season_pass'));self.assertFalse(o.bloqueio.is_set())

    def test_motor_confere_passe_antes_de_enviar_skill(self):
        from tests.test_entrada_motor import EntradaTeste
        e,d,u=EntradaTeste().criar()
        from unittest.mock import Mock
        e.ponte.fechar_passe=Mock(return_value=True)
        self.assertFalse(e.keyDown('f4'));self.assertEqual(e.ultimo_modal_fechado,'season_pass')
        self.assertEqual(e.ponte.acoes,[])
