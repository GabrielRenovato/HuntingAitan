"""Abre outro Aika no mesmo wineserver sem alterar o AIKACL.exe.

O cliente (0x406218 e 0x405f6b no build de 25/11) sai logo ao abrir quando
FindWindowA(NULL, "AikaClient") acha uma janela. O AikaLauncher so procura
outra janela "AIKA Launcher". Enquanto o novo cliente passa por essa checagem,
os clientes abertos ficam com outro titulo; depois o titulo volta a
"AikaClient", que e o nome que o HuntingAitan procura.
"""
import ctypes,subprocess,sys,time
from ctypes import wintypes as w

TITULO='AikaClient';TEMPORARIO='AikaClient (aberto)'
u=ctypes.WinDLL('user32',use_last_error=True)
CB=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
u.EnumWindows.argtypes=[CB,w.LPARAM];u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,ctypes.c_int]
u.SetWindowTextW.argtypes=[w.HWND,w.LPCWSTR];u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]


def janelas(titulo):
    achadas=[]
    @CB
    def visitar(hwnd,_):
        b=ctypes.create_unicode_buffer(256);u.GetWindowTextW(hwnd,b,256)
        if b.value==titulo:
            pid=w.DWORD();u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid));achadas.append((hwnd,pid.value))
        return True
    u.EnumWindows(visitar,0);return achadas


def main():
    launcher=sys.argv[1] if len(sys.argv)>1 else r'C:\GoLevel\AikaOnline\AikaLauncher.exe'
    abertas=janelas(TITULO)
    if not abertas:print('Nenhum Aika aberto; abra o primeiro normalmente.')
    for hwnd,_ in abertas:u.SetWindowTextW(hwnd,TEMPORARIO)
    pids={pid for _,pid in abertas}
    try:
        subprocess.Popen([launcher],cwd=launcher.rsplit('\\',1)[0])
        print('Launcher aberto. Entre e clique em Jogar; espero ate 10 minutos pela janela nova.',flush=True)
        fim=time.monotonic()+600
        while time.monotonic()<fim:
            novas=[j for j in janelas(TITULO) if j[1] not in pids]
            if novas:print('Segundo Aika aberto: pid',novas[0][1],flush=True);time.sleep(2);break
            time.sleep(.5)
        else:print('Nenhuma janela nova apareceu; titulos restaurados.')
    finally:
        for hwnd,_ in janelas(TEMPORARIO):u.SetWindowTextW(hwnd,TITULO)


if __name__=='__main__':main()
