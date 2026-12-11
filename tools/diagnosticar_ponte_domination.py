"""Instala e remove somente a ponte do cliente selecionado; não inicia caça."""
import ctypes
import json
import os
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from huntingaitan.leitura.dados_internos import DadosInternos
from huntingaitan.leitura.janela_cliente import enumerar_clientes
from huntingaitan.entrada.ponte_camera import PonteCamera


def main():
    perfil=json.loads((Path(os.environ['APPDATA'])/'HuntingAitan-Domination/profile.json').read_text(encoding='utf-8-sig'))
    resultado=dict(elevated=bool(ctypes.windll.shell32.IsUserAnAdmin()),python=sys.executable,
                   bits=ctypes.sizeof(ctypes.c_void_p)*8,client_pid=perfil['client_pid'],client_hwnd=perfil['client_hwnd'])
    dados=ponte=None
    try:
        janela=next(w for w in enumerar_clientes() if (w['pid'],w['hwnd'])==(perfil['client_pid'],perfil['client_hwnd']))
        dados=DadosInternos(janela)
        resultado['leitura_ok']=True
        ponte=PonteCamera(dados)
        resultado['ponte_instalada']=True
    except Exception as erro:
        resultado.update(erro=str(erro),ponte_instalada=False)
    finally:
        if ponte:
            try:ponte.close();resultado['ponte_removida']=not ponte.instalada and not ponte.incerta
            except Exception as erro:resultado['erro_remocao']=str(erro)
        if dados:dados.close()
    Path(sys.argv[1]).write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':main()
