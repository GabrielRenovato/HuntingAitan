"""Vínculo direto ao painel do PC, sem iniciar caça ou enviar cliques reais."""
import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_hunting as panel
import server


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.titles = {11: 'ErzaSama', 22: 'SweThc'}
        def title(hwnd, buf, size):
            buf.value = self.titles.get(hwnd, '')
            return len(buf.value)
        def enum(callback, arg):
            for hwnd in self.titles:
                callback(hwnd, arg)
            return True
        self.identity = patch.object(panel, 'identity', side_effect=lambda h: dict(hwnd=h, pid=h + 100, title=self.titles[h]))
        self.identity.start();self.addCleanup(self.identity.stop)
        p = patch.object(panel.win.user32, 'EnumWindows', side_effect=enum);p.start();self.addCleanup(p.stop)
        p = patch.object(panel.win.user32, 'GetWindowTextW', side_effect=title);p.start();self.addCleanup(p.stop)

    def test_seleciona_mesmo_painel_por_nome_e_pid_sem_usar_janela_do_jogo(self):
        self.assertEqual(panel.resolve('swethc'), dict(hwnd=22, pid=122, title='SweThc'))

    def test_painel_ausente_ou_duplicado_nao_escolhe_outra_conta(self):
        with self.assertRaisesRegex(RuntimeError, 'Abra o Hunting'):panel.resolve('alfeim')
        self.titles[33] = 'swethc'
        with self.assertRaisesRegex(RuntimeError, 'mais de um Hunting'):panel.resolve('swethc')

    def test_pid_reciclado_e_personagem_trocado_rejeitam_clique(self):
        for data in (dict(personagem='erza', panel_hwnd=11, panel_pid=999),
                     dict(personagem='erza', panel_hwnd=22, panel_pid=122),
                     dict(personagem='erza', panel_hwnd='11', panel_pid=111)):
            with self.assertRaises(ValueError):panel.checked(data)

    def test_tecla_global_de_parada_nao_e_aceita_no_painel(self):
        with patch.object(panel, 'activate') as focus, patch.object(panel.desktop, 'key') as key:
            with self.assertRaises(ValueError):panel.key(dict(hwnd=11), 'F12')
        focus.assert_not_called();key.assert_not_called()

    def test_entrada_e_enviada_ao_painel_confirmado(self):
        target = dict(hwnd=11, pid=111)
        with patch.object(panel, 'activate') as focus, patch.object(panel.desktop, 'key') as key:
            panel.key(target, 'ENTER')
        focus.assert_called_once_with(target);key.assert_called_once_with('ENTER')

    def test_setas_e_confirmacao_do_seletor_usam_mesmo_painel(self):
        target=dict(hwnd=11,pid=111)
        with patch.object(panel,'activate') as focus,patch.object(panel.desktop,'key') as key:
            for value in ['UP','DOWN','ENTER','ESC']:panel.key(target,value)
        self.assertEqual(focus.call_count,4)
        self.assertEqual([call.args[0] for call in key.call_args_list],['UP','DOWN','ENTER','ESC'])


class DirectSessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = dict(action='hunt_pointer', personagem='erza', panel_hwnd=11, panel_pid=111, x=.4, y=.5)

    async def test_toque_e_arrastar_controlam_painel_existente_e_soltam(self):
        session = server.MovementSession()
        with patch.object(panel, 'checked', return_value=dict(hwnd=11, pid=111)), patch.object(panel, 'position') as position, patch.object(server.desktop_control, 'set_mouse_button') as mouse:
            await session.update_hunt_pointer(dict(self.data, phase='down'))
            await session.update_hunt_pointer(dict(self.data, phase='move', x=.6))
            await session.update_hunt_pointer(dict(self.data, phase='up'))
        self.assertEqual(position.call_count, 2)
        self.assertEqual([c.args[0] for c in mouse.call_args_list], [True, False])
        self.assertIsNone(session.mouse_hwnd)

    async def test_perda_de_foco_interrompe_arrastar_sem_clicar_em_outro_app(self):
        session = server.MovementSession();session.mouse_hwnd = ('hunt', 11, 111, 'erza')
        with patch.object(panel, 'checked', return_value=dict(hwnd=11, pid=111)), patch.object(panel, 'position', side_effect=ValueError('sem foco')), patch.object(server.desktop_control, 'set_mouse_button') as mouse:
            with self.assertRaises(ValueError):await session.update_hunt_pointer(dict(self.data, phase='move'))
        mouse.assert_called_once_with(False)
        self.assertIsNone(session.mouse_hwnd)

    async def test_soltar_funciona_depois_do_painel_fechar(self):
        session = server.MovementSession();session.mouse_hwnd = ('hunt', 11, 111, 'erza')
        with patch.object(panel, 'checked', side_effect=ValueError('fechado')) as checked, patch.object(server.desktop_control, 'set_mouse_button') as mouse:
            await session.update_hunt_pointer(dict(self.data, phase='up'))
        checked.assert_not_called();mouse.assert_called_once_with(False)

    async def test_desconexao_solta_botao_do_painel(self):
        session = server.MovementSession();session.mouse_hwnd = ('hunt', 11, 111, 'erza')
        with patch.object(server.desktop_control, 'set_mouse_button') as mouse:
            await session.release()
        mouse.assert_called_once_with(False)

    async def test_gesto_em_outro_painel_nao_reutiliza_botao_pressionado(self):
        session = server.MovementSession();session.mouse_hwnd = ('hunt', 22, 122, 'swethc')
        with patch.object(panel, 'checked', return_value=dict(hwnd=11, pid=111)), patch.object(panel, 'position') as move:
            with self.assertRaises(ValueError):await session.update_hunt_pointer(dict(self.data, phase='move'))
        move.assert_not_called()

    async def test_api_antiga_nao_inicia_ou_salva_outra_sessao(self):
        request = SimpleNamespace(headers={})
        with patch.object(server.hunting, 'rpc', new_callable=AsyncMock) as rpc:
            for method in ('start', 'save', 'watcher', 'stop'):
                response = await server.hunting_rpc('erza', method, request)
                self.assertEqual(response.status_code, 409)
        rpc.assert_not_called()

    async def test_abrir_bot_nao_cria_motor_ou_importa_perfil(self):
        with patch.object(server.hunting, 'spawn', new_callable=AsyncMock) as spawn, patch.object(server.hunting, 'save', new_callable=AsyncMock) as save:
            response = await server.hunting_page('erza')
        self.assertIn(b'Painel real do Hunting', response.body)
        spawn.assert_not_called();save.assert_not_called()

    async def test_status_informa_pid_do_painel_existente(self):
        with patch.object(panel, 'resolve', return_value=dict(hwnd=11, pid=111, title='ErzaSama')), patch.object(server.win.user32, 'IsIconic', return_value=False):
            state = await server.desktop_hunting_status('erza')
        self.assertEqual(state['panel']['pid'], 111)
        self.assertEqual(state['mode'], 'desktop_panel')

    async def test_stream_encerra_se_o_painel_for_substituido(self):
        request = SimpleNamespace(is_disconnected=AsyncMock(return_value=False))
        current = AsyncMock(side_effect=[True, True, False])
        with patch.object(server, 'video_frame', new_callable=AsyncMock, return_value=b'jpeg') as capture:
            response = await server.stream_response(11, request, 640, 85, current)
            frames = [part async for part in response.body_iterator]
        self.assertEqual(len(frames), 1)
        self.assertEqual(capture.call_args.args[0], 11)


if __name__ == '__main__':
    unittest.main()
