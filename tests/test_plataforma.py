import unittest
from unittest.mock import patch

from huntingaitan import plataforma


class PlataformaTeste(unittest.TestCase):
    def setUp(self):
        plataforma.rodando_no_wine.cache_clear()

    def tearDown(self):
        plataforma.rodando_no_wine.cache_clear()

    def test_detecta_wine_pelo_ntdll(self):
        ntdll = type('N', (), {'wine_get_version': object()})()
        with patch.object(plataforma.ctypes, 'WinDLL', create=True, return_value=ntdll):
            self.assertTrue(plataforma.rodando_no_wine())

    def test_windows_nativo(self):
        with patch.object(plataforma.ctypes, 'WinDLL', create=True, return_value=object()):
            self.assertFalse(plataforma.rodando_no_wine())

    def test_sem_windll(self):
        with patch.object(plataforma.ctypes, 'WinDLL', create=True, side_effect=OSError):
            self.assertFalse(plataforma.rodando_no_wine())


if __name__ == '__main__':
    unittest.main()
