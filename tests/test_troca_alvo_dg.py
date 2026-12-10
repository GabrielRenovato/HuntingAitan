import unittest
from unittest.mock import Mock
from huntingaitan.combate.selecao_regional import BuscaRegional,troca_direta_ativa


class TrocaAlvoDGTeste(unittest.TestCase):
    def test_ativa_em_todas_as_variantes_pedidas_independente_do_perfil(self):
        for perfil in ('Domination','alfeim','SweThc','ErzaSama'):
            for modo in ('jardim_aereo','termes_verit','termes_verit_leste','termes_penza','ungor_croshu','cinzenta_croshu_trio','cinzenta_croshu_sul'):
                with self.subTest(perfil=perfil,modo=modo):self.assertTrue(troca_direta_ativa(modo,True))

    def test_trajeto_para_npc_e_modo_visual_nao_ativam_troca_direta(self):
        for modo in ('termes_verit','termes_verit_leste','termes_penza','ungor_croshu','cinzenta_croshu_trio','cinzenta_croshu_sul'):
            with self.subTest(modo=modo):
                self.assertFalse(troca_direta_ativa(modo,True,percurso=object()))
                self.assertFalse(troca_direta_ativa(modo,False))
        self.assertFalse(troca_direta_ativa('mina_lenfer',True))

    def mob(self,id,x,**kw):return dict(id=id,position=(x,0),hp=100,hostile=True,**kw)

    def test_escolhe_o_vivo_mais_proximo_sem_aguardar_tab_ou_giro(self):
        busca=BuscaRegional();busca.atualizar([self.mob(1,8),self.mob(2,2)])
        enviar=Mock(return_value=True)
        self.assertEqual(busca.selecionar_direto(0,(0,0),enviar)['id'],2)
        enviar.assert_called_once_with(busca.candidatos[1])
        self.assertIsNone(busca.sem_alvo_desde)

    def test_morto_e_nao_hostil_nunca_recebem_selecao(self):
        busca=BuscaRegional();morto=self.mob(1,1);morto['hp']=0
        npc=self.mob(2,2);npc['hostile']=False
        busca.atualizar([morto,npc]);enviar=Mock()
        self.assertIsNone(busca.selecionar_direto(0,(0,0),enviar));enviar.assert_not_called()

    def test_identidade_mudou_tenta_segundo_candidato_sem_presumir_sucesso(self):
        busca=BuscaRegional();busca.atualizar([self.mob(1,1),self.mob(2,2)])
        enviar=Mock(side_effect=[ValueError('ID mudou'),True])
        self.assertEqual(busca.selecionar_direto(0,(0,0),enviar)['id'],2)

    def test_recusa_dos_dois_ids_tem_intervalo_sem_loop_de_comandos(self):
        busca=BuscaRegional();busca.atualizar([self.mob(1,1),self.mob(2,2),self.mob(3,3)])
        enviar=Mock(return_value=False)
        self.assertIsNone(busca.selecionar_direto(0,(0,0),enviar))
        self.assertIsNone(busca.selecionar_direto(.1,(0,0),enviar))
        self.assertEqual(enviar.call_count,2)

    def test_timeout_da_thread_nao_e_tratado_como_alvo_selecionado(self):
        busca=BuscaRegional();busca.atualizar([self.mob(1,1)])
        with self.assertRaises(TimeoutError):busca.selecionar_direto(0,(0,0),Mock(side_effect=TimeoutError()))
