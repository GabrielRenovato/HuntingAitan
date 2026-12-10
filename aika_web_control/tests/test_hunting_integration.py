"""Testa isolamento e controle de processos sem enviar ações ao Aika."""
import asyncio
import json
import sys
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hunting_integration import HuntingManager


class FakeProcess:
    def __init__(self):
        self.returncode = None
        self.commands = []
        self.stdout = asyncio.StreamReader()
        self.stderr = asyncio.StreamReader()
        self.done = asyncio.Event()
        self.stdin = self

    def write(self, data):
        command = json.loads(data)['command']
        self.commands.append(command)
        if command == 'stop':
            self.returncode = 0
            self.stdout.feed_eof()
            self.stderr.feed_eof()
            self.done.set()

    async def drain(self):
        pass

    async def wait(self):
        await self.done.wait()
        return self.returncode


class HuntingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.manager = HuntingManager({'erza': {'hwnd': 11}, 'swethc': {'hwnd': 22}})
        self.manager.save = AsyncMock(side_effect=lambda character, profile: profile)
        self.processes = []

        async def spawn(*args):
            child = FakeProcess()
            self.processes.append(child)
            return child

        self.manager.spawn = AsyncMock(side_effect=spawn)

    async def asyncTearDown(self):
        await self.manager.close()
        tasks = [task for session in self.manager.sessions.values() for task in session['tasks']]
        await asyncio.gather(*tasks, return_exceptions=True)

    def profile(self, hwnd, background=True):
        return {'client_hwnd': hwnd, 'client_pid': hwnd + 100, 'background_keys': background}

    async def test_separate_processes_and_pause(self):
        await self.manager.start('erza', self.profile(11))
        await self.manager.start('swethc', self.profile(22))
        await self.manager.command('erza', 'pause')
        await self.manager.command('erza', 'resume')
        self.assertEqual(self.processes[0].commands, ['pause', 'resume'])
        self.assertEqual(self.processes[1].commands, [])
        await self.manager.command('erza', 'stop')
        self.assertIsNone(self.processes[1].returncode)

    async def test_foreground_modes_cannot_run_together(self):
        await self.manager.start('erza', self.profile(11, False))
        with self.assertRaises(ValueError):
            await self.manager.start('swethc', self.profile(22))
        self.assertEqual(len(self.processes), 1)

    async def test_duplicate_hwnd_is_rejected(self):
        await self.manager.start('erza', self.profile(11))
        with self.assertRaises(ValueError):
            await self.manager.start('swethc', self.profile(11))

    async def test_events_do_not_leak_between_clients(self):
        self.manager.event('erza', {'event': 'log', 'message': 'somente Erza'})
        self.assertEqual(len((await self.manager.rpc('erza', 'events', 0))['events']), 1)
        self.assertEqual((await self.manager.rpc('swethc', 'events', 0))['events'], [])

    async def test_named_desktop_profile_precedes_generic_even_with_old_hwnd(self):
        self.manager.personagens['erza']['nome'] = 'ErzaSama'
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'APPDATA': folder}):
            named = Path(folder) / 'HuntingAitan-ErzaSama/profile.json'
            generic = Path(folder) / 'aika-caca-automatica/profile.json'
            named.parent.mkdir()
            generic.parent.mkdir()
            named.write_text(json.dumps({'client_hwnd': 999, 'heal_key': 'f4', 'hp_percent': 60}), encoding='utf-8')
            generic.write_text(json.dumps({'client_hwnd': 11, 'heal_key': '7', 'hp_percent': 40}), encoding='utf-8')
            imported = self.manager.desktop_profile('erza')
            self.assertEqual(imported['heal_key'], 'f4')
            self.assertEqual(imported['hp_percent'], 60)
            self.assertEqual(imported['client_hwnd'], 999)


if __name__ == '__main__':
    unittest.main()
