import unittest
from unittest import mock
from huntingaitan.entrada.entrada_janela import EntradaJanela

class U:
    def __init__(self):self.alt=True;self.fg=1;self.soltos=[]
    def IsWindow(self,h):return True
    def IsIconic(self,h):return False
    def GetAsyncKeyState(self,vk):return 0x8000 if vk==0x12 and self.alt else 0
    def GetForegroundWindow(self):return self.fg
    def keybd_event(self,vk,sc,f,e):
        self.soltos.append(vk)
        if vk==0x12 and f==2:self.alt=False

class ModificadorPresoTeste(unittest.TestCase):
    def entrada(self,u):
        e=EntradaJanela.__new__(EntradaJanela);e.hwnd=99;e.pid=1;e.u=u;e.validar=lambda:None;return e
    def test_alt_preso_com_aika_fora_de_foco_e_solto_apos_5s(self):
        u=U();e=self.entrada(u);t=[100.]
        with mock.patch('time.monotonic',lambda:t[0]):
            self.assertIn('Alt',e.motivo_indisponivel());t[0]=104.;self.assertIn('Alt',e.motivo_indisponivel())
            t[0]=105.5;self.assertIsNone(e.motivo_indisponivel())
        self.assertEqual(u.soltos,[0x12])
    def test_aika_em_foco_respeita_o_alt(self):
        u=U();u.fg=99;e=self.entrada(u);t=[100.]
        with mock.patch('time.monotonic',lambda:t[0]):
            e.motivo_indisponivel();t[0]=120.;self.assertIn('Alt',e.motivo_indisponivel())
        self.assertEqual(u.soltos,[])

if __name__=='__main__':unittest.main()
