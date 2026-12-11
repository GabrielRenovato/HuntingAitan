import struct
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
from huntingaitan.leitura.paineis_nativos import avisos_ausentes
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.recargas_barra import atalhos_slots
from huntingaitan.visao.avisos_hunt import DetectorAvisos
from huntingaitan.visao.controle_avisos import ObservadorAvisos
from tests.test_paineis_nativos import Dados

class AusenciaNativaTeste(unittest.TestCase):
    def test_paineis_ausentes_dispensam_somente_buscas_correspondentes(self):
        d=Dados();self.assertEqual(avisos_ausentes(d),{'season_pass','cte_elter'})
        d.painel(0xedae0,0x7579,0x300000)
        self.assertEqual(avisos_ausentes(d),{'cte_elter'})
    def test_convite_cte_visivel_mantem_busca_visual(self):
        d=Dados();d.put(d.cena+0xe84c4,0x200000);d.put(0x200004,d.cena)
        d.put(0x200008,0x300000);d.put(0x2000a4,0x6171);d.mem[0x300029]=1
        self.assertEqual(avisos_ausentes(d),{'season_pass'})
    def test_versao_desconhecida_falha_ou_troca_de_cena_preservam_todas_buscas(self):
        d=Dados();d.sha256='outro';self.assertFalse(avisos_ausentes(d))
        d=Dados();d.read=Mock(side_effect=RuntimeError('carregando'));self.assertFalse(avisos_ausentes(d))
        d=Dados();d.cena_validada=Mock(side_effect=[0x100000,0x200000,0x300000,0x400000]);self.assertFalse(avisos_ausentes(d))
    def detector(self):
        d=DetectorAvisos.__new__(DetectorAvisos)
        for nome in ('season','elter','eventos','conversa'):setattr(d,nome,SimpleNamespace(localizar=Mock(return_value=None)))
        return d
    def test_ausencia_nao_desativa_arena_ou_social(self):
        d=self.detector();self.assertIsNone(d.localizar(None,ausentes={'season_pass','cte_elter'}))
        d.season.localizar.assert_not_called();d.elter.localizar.assert_not_called()
        d.eventos.localizar.assert_called_once();d.conversa.localizar.assert_called_once()
        d.eventos.localizar.return_value={'tipo':'arena_elter','ponto':(1,2)}
        self.assertEqual(d.localizar(None,ausentes={'season_pass','cte_elter'})['tipo'],'arena_elter')
    def test_passe_presente_continua_com_prioridade(self):
        d=self.detector();d.season.localizar.return_value=(1,2)
        self.assertEqual(d.localizar(None,ausentes={'cte_elter'})['tipo'],'season_pass')
        d.eventos.localizar.assert_not_called()
    def test_erro_na_sonda_do_monitor_usa_detector_completo(self):
        d=Mock();d.localizar.return_value=None
        m=ObservadorAvisos(threading.Event(),lambda:True,Mock(),detector=d,ausentes_nativos=Mock(side_effect=RuntimeError('falha')))
        m.observar(None);self.assertNotIn('ausentes',d.localizar.call_args.kwargs)
    def test_monitor_sonda_cada_novo_quadro_sem_cache_de_visibilidade(self):
        d=self.detector();sonda=Mock(side_effect=[{'season_pass','cte_elter'},set()])
        m=ObservadorAvisos(threading.Event(),lambda:True,Mock(),detector=d,ausentes_nativos=sonda)
        m.observar(None);d.season.localizar.return_value=(1,2);m.observar(None)
        self.assertTrue(m.bloqueio.is_set());self.assertEqual(m.atual()['tipo'],'season_pass');self.assertEqual(sonda.call_count,2)

class CacheMapaTeste(unittest.TestCase):
    def dados(self):
        d=DadosInternos.__new__(DadosInternos);d.base=0x400000;d.hwnd=10;d.u=SimpleNamespace()
        contexto=0x2000000;gestor=0x3000000
        d.u32=lambda a:{d.base+d.cfg('context_rva'):contexto,d.base+d.cfg('bar_manager_rva'):gestor,gestor+0x614:0}[a]
        hot=bytearray(468);hot[27*4:27*4+2]=bytes([49,1])
        memoria={contexto+0x8129c:struct.pack('<40I',(113<<4)|2,*([0]*39)),gestor+0x430:bytes(hot),contexto+0x8bda0:bytes(172)}
        d.read=lambda a,n:memoria[a]
        return d,memoria,contexto,gestor,hot
    def test_mapa_reutilizado_mas_skill_e_recarga_lidas_a_cada_chamada(self):
        d,m,c,g,hot=self.dados()
        with patch('huntingaitan.entrada.layout_teclado.layout_da_janela',return_value=123),patch('huntingaitan.leitura.recargas_barra.atalhos_slots',wraps=atalhos_slots) as decoder:
            self.assertTrue(d.recargas_atalhos()['1']['ready'])
            cds=[0.]*43;cds[7]=.5;m[c+0x8bda0]=struct.pack('<43f',*cds)
            self.assertFalse(d.recargas_atalhos()['1']['ready'])
            m[c+0x8129c]=struct.pack('<40I',(129<<4)|2,*([0]*39))
            self.assertEqual(d.recargas_atalhos()['1']['skill'],129);self.assertEqual(decoder.call_count,1)
    def test_troca_de_atalho_ou_layout_invalida_cache_imediatamente(self):
        d,m,c,g,hot=self.dados()
        with patch('huntingaitan.entrada.layout_teclado.layout_da_janela',return_value=123) as layout,patch('huntingaitan.leitura.recargas_barra.atalhos_slots',wraps=atalhos_slots) as decoder:
            d.recargas_atalhos();hot[27*4]=50;m[g+0x430]=bytes(hot)
            self.assertIn('2',d.recargas_atalhos());self.assertEqual(decoder.call_count,2)
            layout.return_value=456;d.recargas_atalhos();self.assertEqual(decoder.call_count,3)

if __name__=='__main__':unittest.main()
