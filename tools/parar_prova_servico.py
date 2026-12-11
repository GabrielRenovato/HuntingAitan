"""Aciona a parada cooperativa F12 da prova de serviço em andamento."""
import time,keyboard
keyboard.press('f12')
try:time.sleep(1)
finally:keyboard.release('f12')
