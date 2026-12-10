# Aika Drops e acesso remoto mobile

Código do aplicativo Android nativo e do painel remoto do HuntingAitan.

## Executar no Windows

Na raiz do repositório, prepare o ambiente Python do Hunting conforme o README principal. Depois:

```powershell
python -m venv aika_web_control/.venv
./aika_web_control/.venv/Scripts/python.exe -m pip install -r aika_web_control/requirements.txt
./aika_web_control/start.bat
```

O painel remoto usa a porta 7890. Para iniciar o coletor de drops, use `aika_web_control/start_drops.ps1`. Ele solicita elevação e atende na porta 7891. Use rede local ou Tailscale para acessar pelo celular; o painel permite controlar o PC, portanto mantenha o acesso restrito à sua rede confiável.

A integração procura o Hunting na raiz deste repositório. Os módulos Python também aceitam `HUNTING_AITAN_ROOT` para uma instalação separada. O Remote acompanha o painel desktop existente; abrir a interface não inicia uma caça.

## Android

O projeto fica em `mobile_android/`. Instale Java 17 e Android SDK 35 em `%LOCALAPPDATA%/Android/Sdk`, com Build Tools 35.0.1. Execute:

```powershell
./aika_web_control/build_android.ps1 -Verify
```

O script obtém Gradle 8.11.1, verifica o checksum e gera `downloads/AikaDrops.apk`. Configuração e pareamento Firebase são locais; nenhuma credencial é distribuída no código. Consulte [Android e alertas](../docs/aika-drops-android.md).

## Verificar

```powershell
./aika_web_control/.venv/Scripts/python.exe -m unittest discover -s aika_web_control/tests
node aika_web_control/tests/test_touchpad.js
node aika_web_control/tests/test_hunting_menus.js
```

Os testes simulam entrada e leitura; não é necessário iniciar clientes, caças ou serviços. Bancos, perfis, caches, credenciais e APKs ficam fora do Git. A documentação histórica em `docs/aika-*.md` registra também provas locais, sem substituir testes em um celular físico.
