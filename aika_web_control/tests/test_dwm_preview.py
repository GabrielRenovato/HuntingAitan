"""Encaixe das janelas e ciclo de vida dos recursos do compositor."""
import unittest
from unittest.mock import Mock
from dwm_preview import Thumbnail,fit_rect


class DwmPreviewTest(unittest.TestCase):
    def test_cliente_inteiro_cabe_em_mosaico_sem_mudar_proporcao(self):
        self.assertEqual(fit_rect((0,0,640,360),(1280,960)),(80,0,560,360))
        self.assertEqual(fit_rect((10,20,650,500),(1280,960)),(10,20,650,500))
        self.assertEqual(fit_rect((0,0,480,640),(1920,1080)),(0,185,480,455))

    def test_area_invalida_nao_registra_geometria(self):
        for bounds,size in [((0,0,0,30),(1280,960)),((0,0,30,30),(0,960))]:
            with self.assertRaises(ValueError):fit_rect(bounds,size)

    def test_preencher_ocupa_quadro_inteiro_inclusive_laterais(self):
        for bounds,size in [((10,20,950,470),(1280,960)),((0,0,400,700),(1920,1080))]:
            self.assertEqual(fit_rect(bounds,size,fill=True),bounds)
        with self.assertRaises(ValueError):fit_rect((0,0,0,400),(1280,960),fill=True)

    def test_atualiza_so_geometria_alterada_e_libera_handle_uma_vez(self):
        api=Mock();api.register.return_value=100
        preview=Thumbnail(api,10,20,30);rect=(0,0,640,480)
        preview.place(rect);preview.place(rect);self.assertEqual(api.update.call_count,1)
        preview.place(rect,False);self.assertEqual(api.update.call_count,2)
        preview.close();preview.close();api.unregister.assert_called_once_with(100)


if __name__=='__main__':unittest.main()
