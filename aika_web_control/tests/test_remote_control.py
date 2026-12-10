"""Regressões do Remote sem enviar entradas ao Windows."""
import asyncio
import ctypes
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop_control as desktop
import server
import window_registry as registry


class WindowRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pids = {11: 101, 22: 202}
        self.clients = [dict(hwnd=11, pid=101, name='ErzaSama', ready=True),
                        dict(hwnd=22, pid=202, name='SweThc', ready=True)]
        self.identify = Mock(side_effect=lambda: list(self.clients))
        self.characters = {key: dict(hwnd=999, nome=name) for key, name in registry.PROFILE_NAMES.items()}
        self.enum = patch.object(registry.win, 'find_aika_windows', side_effect=lambda: [dict(hwnd=h) for h in self.pids])
        self.enum.start()
        self.addCleanup(self.enum.stop)

    def create(self):
        return registry.WindowRegistry(self.characters, self.root / 'windows.json',
                                       identify=self.identify, pid_for=lambda h: self.pids.get(h, 0), profile_root=self.root)

    def test_identifica_nome_sem_usar_ordem_das_janelas(self):
        self.clients.reverse()
        r = self.create();r.refresh()
        self.assertEqual(self.characters['erza']['hwnd'], 11)
        self.assertEqual(self.characters['swethc']['hwnd'], 22)
        self.assertEqual(self.characters['alfeim']['hwnd'], 0)

    def test_reabertura_atualiza_so_personagem_correspondente(self):
        r = self.create();r.refresh()
        self.pids.pop(11);self.pids[33] = 303
        self.clients[0].update(hwnd=33, pid=303)
        r.refresh()
        self.assertEqual(self.characters['erza']['hwnd'], 33)
        self.assertEqual(self.characters['swethc']['hwnd'], 22)

    def test_nome_duplicado_ou_pid_incorreto_nao_vincula(self):
        self.clients.append(dict(hwnd=22, pid=202, name='ErzaSama', ready=True))
        r = self.create();r.refresh()
        self.assertEqual(self.characters['erza']['hwnd'], 0)
        self.clients = [dict(hwnd=11, pid=999, name='ErzaSama', ready=True)]
        r.refresh(force=True)
        self.assertEqual(self.characters['erza']['hwnd'], 0)

    def test_manual_persiste_e_nao_e_substituido_com_auto_desligado(self):
        r = self.create();r.configure(False);r.assign('erza', 11)
        self.clients = []
        other = self.create();other.refresh()
        self.assertFalse(other.auto)
        self.assertEqual(self.characters['erza']['hwnd'], 11)
        self.identify.assert_not_called()

    def test_reciclagem_do_hwnd_com_outro_pid_invalida_manual(self):
        r = self.create();r.configure(False);r.assign('erza', 11)
        self.pids[11] = 999
        self.create()
        self.assertEqual(self.characters['erza']['hwnd'], 0)

    def test_fallback_so_aceita_perfil_com_pid_e_hwnd_atuais(self):
        folder = self.root / 'HuntingAitan-ErzaSama';folder.mkdir()
        (folder / 'profile.json').write_text(json.dumps(dict(client_hwnd=11, client_pid=101)), encoding='utf-8')
        self.identify.side_effect = RuntimeError('acesso negado')
        r = self.create();r.refresh()
        self.assertEqual(self.characters['erza']['hwnd'], 11)
        self.assertEqual(self.characters['swethc']['hwnd'], 0)

    def test_nao_troca_janela_durante_hunting_web_e_nao_faz_polling_constante(self):
        r = self.create();r.assign('erza', 11)
        self.clients[0].update(hwnd=22, pid=202)
        r.refresh(busy={'erza'});r.refresh()
        self.identify.assert_called_once()
        self.assertEqual(self.characters['erza']['hwnd'], 11)

    def test_atribuicao_duplicada_e_opcao_invalida_sao_recusadas(self):
        r = self.create();r.assign('erza', 11)
        with self.assertRaises(ValueError):r.assign('swethc', 11)
        with self.assertRaises(ValueError):r.configure('false')


class DesktopTests(unittest.TestCase):
    def test_atalho_solta_todos_modificadores_na_ordem_inversa(self):
        with patch.object(desktop, 'send_input') as send:
            desktop.key('CTRL+SHIFT+A')
        self.assertEqual([(c.args[0].ki.wVk, c.args[0].ki.dwFlags) for c in send.call_args_list],
                         [(17, 0), (16, 0), (65, 0), (65, 2), (16, 2), (17, 2)])

    def test_falha_no_clique_ainda_solta_botao(self):
        with patch.object(desktop, 'set_mouse_button', side_effect=[OSError('falha'), None]) as send:
            with self.assertRaises(OSError):desktop.click()
        self.assertEqual([c.args[0] for c in send.call_args_list], [True, False])

    def test_falha_ao_soltar_tecla_ainda_tenta_liberar_ctrl(self):
        with patch.object(desktop, 'send_input', side_effect=[None, None, OSError('falha'), None]) as send:
            with self.assertRaises(OSError):desktop.key('CTRL+A')
        self.assertEqual(send.call_args_list[-1].args[0].ki.wVk, 17)
        self.assertEqual(send.call_args_list[-1].args[0].ki.dwFlags, 2)

    def test_texto_unicode_tem_down_up_e_rejeita_excesso(self):
        with patch.object(desktop, 'send_input') as send:
            desktop.text('á😀')
            self.assertEqual([c.args[0].ki.dwFlags for c in send.call_args_list], [4, 6, 4, 6, 4, 6])
            for value in ('', 'x' * 2001, None):
                with self.assertRaises(ValueError):desktop.text(value)

    def test_movimento_limitado_ao_monitor_principal(self):
        with patch.object(desktop, 'cursor', return_value=(ctypes.wintypes.POINT(999, 499), 1000, 500)), patch.object(desktop.win.user32, 'SetCursorPos', return_value=1) as move:
            desktop.move_cursor(1, -1)
        move.assert_called_once_with(999, 0)

    def test_dispatch_desktop_nao_envia_mensagens_ao_jogo(self):
        with patch.object(server.desktop_control, 'key') as key, patch.object(server.win, 'send_key') as game:
            server.dispatch(dict(action='key', personagem='desktop', key='ALT+TAB'))
        key.assert_called_once_with('ALT+TAB');game.assert_not_called()

    def test_estado_de_desktop_nao_aceita_acao_do_jogo(self):
        with self.assertRaises(ValueError):server.dispatch(dict(action='move_dir', personagem='desktop', direction='n'))


class ReleaseTests(unittest.IsolatedAsyncioTestCase):
    async def test_pulso_do_desktop_pode_repetir_sem_deixar_botao_preso(self):
        session=server.MovementSession()
        with patch.object(server.desktop_control,'set_mouse_button') as mouse:
            for pressed in [True,False,True,False]:
                await session.update_mouse(dict(personagem='desktop',pressed=pressed))
            await session.release()
        self.assertEqual([call.args[0] for call in mouse.call_args_list],[True,False,True,False])
        self.assertIsNone(session.mouse_hwnd)

    async def test_troca_de_modo_e_desconexao_soltam_arrastar_do_desktop(self):
        session = server.MovementSession()
        with patch.object(server.desktop_control, 'set_mouse_button') as mouse:
            await session.update_mouse(dict(personagem='desktop', pressed=True))
            await session.release()
        self.assertEqual([c.args[0] for c in mouse.call_args_list], [True, False])
        self.assertIsNone(session.mouse_hwnd)

    async def test_watchdog_solta_arrastar_sem_heartbeat(self):
        session = server.MovementSession();session.mouse_hwnd = 'desktop';session.mouse_updated = -100
        with patch.object(server.desktop_control, 'set_mouse_button') as mouse:
            task = asyncio.create_task(session.watchdog())
            async def released():
                while session.mouse_hwnd is not None:
                    await asyncio.sleep(.01)
            try:
                await asyncio.wait_for(released(), 2)
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
        mouse.assert_called_once_with(False)
        self.assertIsNone(session.mouse_hwnd)


if __name__ == '__main__':
    unittest.main()
