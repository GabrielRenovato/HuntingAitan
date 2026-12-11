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

No Lutris com GE-Proton, o `wine` do instalador e o do proprio Proton
(`~/.local/share/Steam/compatibilitytools.d/GE-Proton*/files/bin/wine`); o prefixo e a
pasta do jogo (ex.: `~/Games/aika`, que tem `pfx -> .`).

Abra o jogo com **um clique so**. O Lutris usa o `umu-run`, que poe cada abertura num
container do pressure-vessel. Se o Aika abrir duas vezes seguidas, o cliente fica num
container diferente do wineserver e a leitura de memoria falha com acesso negado
("Nao foi possivel identificar o modulo do Aika"). Feche tudo e abra de novo.

O script grava `aika_hunt_app/runtime.local.json` (fora do git):
```json
{"wineprefix": "/home/voce/Games/aika", "wine": "/caminho/wine", "python": "C:\\Python312\\python.exe"}
```
Tambem da para usar variaveis: `AIKA_WINEPREFIX`, `AIKA_WINE`, `AIKA_PYTHON`.

## Recursos no Wine

| Recurso | Como funciona no Bazzite | Testado no jogo |
|---|---|---|
| Leitura de memoria / ponte binaria | Igual ao Windows, no mesmo prefixo (modulo do cliente pelo psapi) | Sim (GE-Proton11-17) |
| Comandos so ao Aika (segundo plano) | `PostMessageW` e a ponte rodam dentro do Wine | Nao |
| Captura ao fundo | Sem WGC no Wine: `visao/captura_gdi.py` copia a area cliente com `PrintWindow`/`BitBlt` | Sim, com DXVK ligado |
| F12 para parar | Atalho global do painel pelo portal do KDE (o sistema pede permissao uma vez) + vigia do motor | Nao |
| Build do instalador `.exe` | Continua so para Windows | - |

Se a captura vier preta (desvio zero), o motor suspende as teclas e avisa. Nesse caso,
testar o Aika no Lutris com DXVK desligado (wined3d) antes de mexer no codigo.

## Dois Aikas ao mesmo tempo

O AikaCL.exe fecha ao abrir se ja existe uma janela chamada `AikaClient`
(FindWindowA no inicio do cliente). Nao ha mutex. Para abrir o segundo sem
alterar o executavel, abra o primeiro pelo Lutris e rode:

    tools/bazzite/segundo_aika.sh

O script abre o launcher dentro do container do Steam Runtime em que o Lutris
rodou o primeiro (nsenter no namespace de usuario e de montagem dele), com o
mesmo ambiente. Aberto de fora do container, o segundo cliente aparece, mas o
wineserver nao le a memoria dele e o bot recebe acesso negado. Enquanto o segundo cliente abre, o primeiro fica
com outro titulo, que volta a `AikaClient` em seguida, e o painel enxerga os
dois clientes.
