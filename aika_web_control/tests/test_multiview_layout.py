"""Regressões da troca do HWND do Tk em tela cheia, sem operar os jogos."""
import sys,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from aika_multiview import Viewer


class FullscreenTests(unittest.TestCase):
    def viewer(self):
        v=Viewer.__new__(Viewer);v.root=Mock();v.root.winfo_id.return_value=10
        v.root.state.return_value='zoomed';v.root.geometry.return_value='1280x840+20+20'
        v.hwnd=20;v.fullscreen=False;v.windowed_state=None;v.windowed_geometry=None
        v.fullscreen_button=Mock();v.schedule_layout=Mock();v.record=Mock()
        v.thumbnails={'erza':Mock(),'swethc':Mock()};return v

    def test_hwnd_recriado_descarta_registros_do_destino_antigo(self):
        v=self.viewer();thumbs=list(v.thumbnails.values())
        with patch('aika_multiview.win.user32.GetAncestor',return_value=30),patch('aika_multiview.win.user32.IsWindow',return_value=True):
            self.assertTrue(v.sync_destination())
        self.assertEqual(v.hwnd,30);self.assertEqual(v.thumbnails,{})
        for preview in thumbs:preview.close.assert_called_once()
        v.record.assert_called_once_with('destino_recriado',previous_hwnd=20,hwnd=30)

    def test_destino_igual_preserva_recursos_e_nao_refaz_dwm(self):
        v=self.viewer();thumbs=list(v.thumbnails.values())
        with patch('aika_multiview.win.user32.GetAncestor',return_value=20),patch('aika_multiview.win.user32.IsWindow',return_value=True):
            self.assertTrue(v.sync_destination())
        for preview in thumbs:preview.close.assert_not_called()
        v.record.assert_not_called()

    def test_destino_ainda_indisponivel_nao_registra_previa(self):
        v=self.viewer()
        with patch('aika_multiview.win.user32.GetAncestor',return_value=0):
            self.assertFalse(v.sync_destination())
        self.assertEqual(v.hwnd,20)

    def test_entrar_e_sair_restauram_maximizacao_e_liberam_recursos(self):
        v=self.viewer();thumbs=list(v.thumbnails.values())
        v.toggle_fullscreen();self.assertTrue(v.fullscreen)
        v.root.attributes.assert_called_with('-fullscreen',True)
        for preview in thumbs:preview.close.assert_called_once()
        v.thumbnails={'erza':Mock()};novo=v.thumbnails['erza']
        v.toggle_fullscreen();self.assertFalse(v.fullscreen)
        novo.close.assert_called_once();v.root.state.assert_called_with('zoomed')
        v.root.attributes.assert_called_with('-fullscreen',False)
        self.assertEqual(v.root.after_idle.call_count,2)

    def test_janela_normal_recupera_geometria_anterior(self):
        v=self.viewer();v.root.state.return_value='normal'
        v.toggle_fullscreen();v.toggle_fullscreen()
        v.root.geometry.assert_called_with('1280x840+20+20')

    def test_handle_ja_descartado_pelo_windows_nao_impede_os_outros(self):
        v=self.viewer();primeiro=v.thumbnails['erza'];segundo=v.thumbnails['swethc']
        primeiro.close.side_effect=OSError('Destino antigo removido')
        v.release_thumbnails()
        segundo.close.assert_called_once();self.assertEqual(v.thumbnails,{})

    def test_escape_sai_de_tela_cheia_e_retorna_ao_mosaico(self):
        v=self.viewer();v.mosaic=Mock();v.toggle_fullscreen();v.escape()
        self.assertFalse(v.fullscreen);v.mosaic.assert_called_once()


if __name__=='__main__':unittest.main()
