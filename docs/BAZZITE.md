# Rodar no Bazzite (Linux)

O Aika (`AIKACL.exe`) e um programa Windows, entao no Bazzite ele roda pelo Wine/Proton
(Lutris, Bottles ou `umu-run`). O motor do HuntingAitan usa APIs Win32 direto no processo
do jogo (`ReadProcessMemory`, `CreateRemoteThread`, `PostMessageW`, janelas por HWND).
Essas APIs so enxergam o jogo de dentro do **mesmo prefixo Wine e do mesmo wineserver**.

Por isso a arquitetura no Bazzite e:

- **Painel (Electron)**: roda nativo no Linux (`npm start`).
- **Motor (`hunt_bridge.py`)**: roda com Python 3.12 para Windows **dentro do prefixo do Aika**.
  O painel chama `wine C:\Python312\python.exe -u Z:\...\hunt_bridge.py` e converte os
  caminhos de perfil e dados para `Z:\...`.

## Instalacao

1. Instale o Aika pelo Lutris/Bottles e anote o prefixo (ex.: `~/Games/aika`) e o Wine usado.
2. Node 22 para o painel: `brew install node@22` (o Bazzite ja traz o Homebrew).
3. No repositorio:
   ```
   tools/bazzite/instalar.sh ~/Games/aika [caminho/do/wine-do-lutris]
   npm install
   ```
4. Abra o Aika, depois `npm start`.

O script grava `aika_hunt_app/runtime.local.json` (fora do git):
```json
{"wineprefix": "/home/voce/Games/aika", "wine": "/caminho/wine", "python": "C:\\Python312\\python.exe"}
```
Tambem da para usar variaveis: `AIKA_WINEPREFIX`, `AIKA_WINE`, `AIKA_PYTHON`.

## Limitacoes conhecidas (precisam de teste real)

| Recurso | Situacao no Wine |
|---|---|
| Leitura de memoria / ponte binaria | Deve funcionar no mesmo prefixo |
| Teclas e cliques para a janela ativa (`pydirectinput`) | Deve funcionar (XWayland) |
| F12 global (`keyboard`) | Ganchos globais do Wine so pegam teclas com janela Wine em foco |
| Captura ao fundo (`windows-capture`) | **Nao existe no Wine**; o motor avisa e pede o modo em primeiro plano |
| Captura em primeiro plano (`mss`) | Usa GDI; jogos DirectX pelo DXVK podem sair pretos, testar |
| Build do instalador `.exe` | Continua so para Windows |

Se o jogo usar DXVK e a captura vier preta, testar o prefixo com `PROTON_USE_WINED3D=1`
ou `WINEDLLOVERRIDES="d3d9=b"` antes de mexer no codigo.
