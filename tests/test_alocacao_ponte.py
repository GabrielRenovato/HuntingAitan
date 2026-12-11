import ctypes,unittest
from types import SimpleNamespace
from unittest.mock import Mock
from huntingaitan.entrada.ponte_camera import PonteCamera


class AlocacaoPonteTeste(unittest.TestCase):
    def criar(self,erro=8,saida=259,consulta=True):
        ponte=PonteCamera.__new__(PonteCamera)
        ponte.h=123;ponte.pid=456
        def consultar(handle,valor):
            ctypes.set_last_error(0)
            valor._obj.value=saida
            return consulta
        def alocar(*args):
            ctypes.set_last_error(erro)
            return 0
        ponte.k=SimpleNamespace(VirtualAllocEx=Mock(side_effect=alocar),GetExitCodeProcess=Mock(side_effect=consultar))
        return ponte

    def test_preserva_erro_antes_da_consulta_e_informa_etapa_e_pid(self):
        p=self.criar()
        with self.assertRaisesRegex(RuntimeError,r'código, PID 456, Windows 8:.*32 bits'):
            p._alocar_pagina('código')
        p.k.VirtualAllocEx.assert_called_once_with(123,None,4096,0x3000,4)

    def test_cliente_encerrado_nao_e_reportado_como_falta_de_ram(self):
        p=self.criar(saida=0)
        with self.assertRaisesRegex(RuntimeError,'cliente foi encerrado'):
            p._alocar_pagina('dados')

    def test_acesso_negado_e_limite_de_commit_tem_orientacoes_distintas(self):
        for erro,texto in ((5,'administrador'),(1455,'memória comprometida'),(487,'cliente selecionado')):
            with self.subTest(erro=erro):
                with self.assertRaisesRegex(RuntimeError,texto):self.criar(erro)._alocar_pagina('dados')

    def test_consulta_falhando_nao_apaga_erro_original(self):
        with self.assertRaisesRegex(RuntimeError,'Windows 14:'):
            self.criar(14,consulta=False)._alocar_pagina('dados')

    def test_alocacao_valida_nao_faz_consultas_extras(self):
        p=self.criar();p.k.VirtualAllocEx.side_effect=None;p.k.VirtualAllocEx.return_value=8192
        self.assertEqual(p._alocar_pagina('dados'),8192)
        p.k.GetExitCodeProcess.assert_not_called()

    def test_falha_da_segunda_pagina_libera_primeira_e_mantem_outras_contas(self):
        p=self.criar();p.d=4096;p.codigo=0;p.instalada=False;p.incerta=False;p.mutex=None
        p.k.VirtualFreeEx=Mock();p.k.CloseHandle=Mock()
        with self.assertRaises(RuntimeError):p._alocar_pagina('código')
        p.close()
        p.k.VirtualFreeEx.assert_called_once_with(123,4096,0,0x8000)
        p.k.CloseHandle.assert_called_once_with(123)


if __name__=='__main__':unittest.main()
