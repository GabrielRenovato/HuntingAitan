import copy,os,tempfile,unittest
from types import SimpleNamespace
from unittest.mock import patch,MagicMock
from huntingaitan.configuracao.perfil_hunt import DEFAULT,validar
from huntingaitan.rotas.renovacao_termes import base_segura,registrar_saida,origem_retomada,dentro_circuito
from huntingaitan.rotas.retirada_penza import RetiradaPenza
from huntingaitan.rotas.circuito_cinzas import plano_cinzas
from huntingaitan.rotas.circuito_cinzas_sul import plano_cinzas_sul

class CinzasTeste(unittest.TestCase):
    def profile(self,mode):
        p=copy.deepcopy(DEFAULT)
        p.update(client_pid=123,client_hwnd=456,patrol_mode=mode,background_keys=True,renew_giovanni=True,
                 return_key='f5',buffs_enabled=False,extra_buffs_enabled=False)
        return p
    def test_ambos_circuitos_exigem_base_explicita_sem_copiar_termes(self):
        for mode in ('cinzenta_croshu_trio','cinzenta_croshu_sul'):
            p=self.profile(mode);p['giovanni_safe_points']={}
            with self.assertRaisesRegex(ValueError,'base segura'):validar(p)
            p['giovanni_safe_points']={mode:[2800,1250]}
            self.assertEqual(validar(p)['patrol_mode'],mode)
            self.assertEqual(base_segura(p),(2800,1250))
    def test_retirada_vai_para_base_do_circuito_nao_para_termes(self):
        r=RetiradaPenza(direta=True,base_segura=(2800,1250))
        r.iniciar((2955,1310))
        self.assertEqual(r.destino((2955,1310))['destino'],(2800,1250))
        self.assertEqual(r.destino((2800,1250))['estado'],'chegou')
    def test_retorno_preserva_circuito_e_setor_correto(self):
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'AIKA_DATA_DIR':folder}):
            for mode,route in [('cinzenta_croshu_trio',plano_cinzas()),('cinzenta_croshu_sul',plano_cinzas_sul())]:
                p=self.profile(mode);point=route['pontos'][0]['pos'];p['base']=point
                self.assertTrue(dentro_circuito(mode,point))
                registrar_saida(p,SimpleNamespace(),point,point,123)
                self.assertEqual(origem_retomada(p,SimpleNamespace(),123),tuple(point))
    def test_base_nan_e_base_de_outro_circuito_nao_ativam_renovacao(self):
        p=self.profile('cinzenta_croshu_sul')
        p['giovanni_safe_points']={'cinzenta_croshu_trio':[2800,1250]}
        with self.assertRaises(ValueError):validar(p)
        p['giovanni_safe_points']={'cinzenta_croshu_sul':[float('nan'),1250]}
        with self.assertRaises(ValueError):validar(p)

    def test_pergaminho_de_retorno_exige_chegada_ao_circuito_cinzenta(self):
        import numpy as np
        from huntingaitan.rotas import ciclo_giovanni as module
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'AIKA_DATA_DIR':folder}):
            for mode,route in [('cinzenta_croshu_trio',plano_cinzas()),('cinzenta_croshu_sul',plano_cinzas_sul())]:
                p=self.profile(mode);p['base']=route['pontos'][0]['pos'];p['giovanni_safe_points']={mode:[2800,1250]}
                dados=MagicMock(pid=123,hwnd=456);dados.estados_controle.return_value={'active_skill_ids':[4960]}
                cycle=module.CicloGiovanni(dados,MagicMock(),SimpleNamespace(),p,MagicMock())
                cycle.abrir_mochila_dois=MagicMock(return_value={'ponto':(182,24),'escala':1})
                for name in ('mover_cursor','confirmar_tooltip_retorno','clicar','aguardar_destino','caminhar'):setattr(cycle,name,MagicMock())
                with patch.object(module,'conferir_retorno',return_value={'id':4521,'serial':10}):cycle.usar_retorno()
                predicate=cycle.aguardar_destino.call_args.kwargs['regiao']
                self.assertTrue(predicate(p['base']))
                self.assertTrue(predicate((2800,1250)))
                self.assertFalse(predicate(module.TERMES))
                self.assertEqual(cycle.caminhar.call_args.args,(tuple(p['base']),))
                cycle.confirmar_tooltip_retorno.assert_not_called()
                cycle.clicar.assert_called_once_with((115,96),button='right')

    def test_bases_independentes_dos_cinco_e_seis_croshus(self):
        for mode in ('cinzenta_croshu_trio','cinzenta_croshu_sul'):
            p=self.profile(mode)
            self.assertEqual(base_segura(p),(2641,1394) if mode=='cinzenta_croshu_trio' else (3004,1154))
            self.assertTrue(validar(p)['renew_giovanni'])
