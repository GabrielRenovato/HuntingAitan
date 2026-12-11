"""Save fora do corredor pode retomar a caça, sem relaxar mapa/caminho ou Parar."""
import math
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from huntingaitan.rotas.chegada_cinzas import ChegadaCinzas
from huntingaitan.rotas.ciclo_giovanni import CicloGiovanni
from huntingaitan.rotas.renovacao_termes import dentro_circuito


class ChegadaTeste(unittest.TestCase):
    def perfil(self):
        return dict(patrol_mode='cinzenta_croshu_sul',base=[2955,1311],heal_enabled=False,
                    giovanni_safe_points={'cinzenta_croshu_sul':[3004,1154]})

    def test_save_fora_dos_oito_metros_exige_caminho_completo_e_reutiliza_prova(self):
        grade=Mock();grade.celula.side_effect=lambda p:tuple(map(math.floor,p))
        grade.indice.return_value=1;grade.caminho.return_value=[(3004.5,1144.5),(2955,1311)]
        c=ChegadaCinzas(self.perfil(),(2955,1311),'cliente')
        self.assertFalse(dentro_circuito('cinzenta_croshu_sul',(3004,1144)))
        self.assertGreater(math.dist((3004,1144),(3004,1154)),8)
        with patch('huntingaitan.rotas.chegada_cinzas.carregar_grade',return_value=grade) as load:
            self.assertTrue(c.aceita((3004,1144)));self.assertTrue(c.aceita((3004.2,1144.2)))
        load.assert_called_once();grade.caminho.assert_called_once()

    def test_grade_sem_caminho_ou_parcial_nao_libera_nem_replaneja_todo_frame(self):
        for path in (None,[(3004,1144),(3004,1150)]):
            grade=Mock();grade.celula.return_value=(3004,1144);grade.indice.return_value=1
            grade.caminho.return_value=path
            with patch('huntingaitan.rotas.chegada_cinzas.carregar_grade',return_value=grade):
                c=ChegadaCinzas(self.perfil(),(2955,1311),'cliente')
                self.assertFalse(c.aceita((3004,1144)));self.assertFalse(c.aceita((3004,1144)))
                grade.caminho.assert_called_once()

    def test_cidade_termes_leopold_nan_nao_autorizam_caminhada(self):
        c=ChegadaCinzas(self.perfil(),(2955,1311),'cliente')
        with patch('huntingaitan.rotas.chegada_cinzas.carregar_grade') as load:
            for pos in ((3399,564),(2681,683),(679,2677),(float('nan'),1154),(3004,float('inf'))):
                self.assertFalse(c.aceita(pos))
            load.assert_not_called()

    def test_base_e_circuito_ja_conhecidos_preservam_caminho_rapido(self):
        c=ChegadaCinzas(self.perfil(),(2955,1311),'cliente')
        with patch('huntingaitan.rotas.chegada_cinzas.carregar_grade') as load:
            self.assertTrue(c.aceita((3004,1154)));self.assertTrue(c.aceita((2955,1311)))
            load.assert_not_called()

    def test_destino_de_outro_circuito_nao_e_trocado_silenciosamente(self):
        with self.assertRaises(RuntimeError):ChegadaCinzas(self.perfil(),(2748,833),'cliente')

    def test_passagens_no_terreno_local_para_os_seis_croshus(self):
        root=Path('C:/GoLevel/AikaOnline')
        if not (root/'Env/AttributeS01.dat').is_file():self.skipTest('Cliente local ausente')
        from huntingaitan.rotas.circuito_cinzas_sul import conferir_cinzas_sul
        conferir_cinzas_sul(root)
        c=ChegadaCinzas(self.perfil(),(2879.1708984375,1321.49560546875),root)
        self.assertTrue(c.aceita((3004,1144)))
        self.assertTrue(c.aceita((3004,1164)))
        self.assertTrue(c.aceita((3014,1154)))
        self.assertFalse(c.aceita((2994,1154)))


class EsperaNativaTeste(unittest.TestCase):
    def cenario(self,folder):
        import os
        dados=Mock(pid=123,hwnd=456);dados.snapshot.return_value={'player':{
            'position':(3004,1144),'hp':100,'hp_max':100}}
        ctrl=SimpleNamespace(stop=threading.Event(),pause=threading.Event())
        cycle=CicloGiovanni(dados,Mock(),ctrl,ChegadaTeste().perfil(),Mock())
        cycle.motor.fechar_bloqueadores.return_value=False
        cycle.captura=Mock();cycle.fechar_convite_elter=Mock()
        cycle.deadline=100
        return cycle

    def test_teleporte_confere_grade_e_cte_nativo_sem_captura_e_restaura_monitor(self):
        from huntingaitan.rotas import ciclo_giovanni as mod
        import os
        tempo=[0.]
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            cycle=self.cenario(folder)
            with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)),patch.object(mod.time,'monotonic',lambda:tempo[0]),patch.object(mod.time,'sleep',lambda t:tempo.__setitem__(0,tempo[0]+t)),patch.object(mod,'ler_grade') as grade:
                cycle.aguardar_destino(None,timeout=5,regiao=lambda pos:pos==(3004,1144))
                self.assertGreaterEqual(tempo[0],2);self.assertLess(tempo[0],3)
                grade.assert_called();cycle.motor.fechar_bloqueadores.assert_called()
                cycle.fechar_convite_elter.assert_not_called();self.assertFalse(cycle._aguardando_destino)
                cycle.verificar();cycle.fechar_convite_elter.assert_called_once()
            cycle.motor.keyDown.assert_not_called();cycle.motor.mouseDown.assert_not_called()

    def test_falha_de_grade_registra_motivo_e_nao_repete_pergaminho(self):
        from huntingaitan.rotas import ciclo_giovanni as mod
        import os
        tempo=[0.]
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            cycle=self.cenario(folder)
            with patch.dict(sys.modules,keyboard=SimpleNamespace(is_pressed=lambda k:False)),patch.object(mod.time,'monotonic',lambda:tempo[0]),patch.object(mod.time,'sleep',lambda t:tempo.__setitem__(0,tempo[0]+t)),patch.object(mod,'ler_grade',side_effect=RuntimeError('grade indisponível')):
                with self.assertRaisesRegex(RuntimeError,'Última posição:.*grade indisponível'):
                    cycle.aguardar_destino(None,timeout=1,regiao=lambda p:True)
            self.assertFalse(cycle._aguardando_destino)
            cycle.motor.keyDown.assert_not_called();cycle.motor.mouseDown.assert_not_called()
            self.assertTrue(any(c.args[0]['state']=='giovanni_aguardar_destino' for c in cycle.emitir.call_args_list))

    def test_parar_interrompe_espera_sem_comando_ou_captura(self):
        import os
        with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,AIKA_DATA_DIR=folder):
            cycle=self.cenario(folder);cycle.control.stop.set()
            with self.assertRaises(InterruptedError):cycle.aguardar_destino(None,regiao=lambda p:True)
            self.assertFalse(cycle._aguardando_destino);cycle.motor.keyDown.assert_not_called()


if __name__=='__main__':unittest.main()
