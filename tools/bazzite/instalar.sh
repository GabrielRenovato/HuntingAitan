#!/usr/bin/env bash
# Prepara o HuntingAitan no Bazzite: Python 3.12 para Windows dentro do MESMO
# prefixo Wine em que o Aika roda, dependencias do motor e runtime.local.json.
#
# Uso: tools/bazzite/instalar.sh <prefixo-wine> [binario-wine]
#   ex.: tools/bazzite/instalar.sh ~/Games/aika
#        tools/bazzite/instalar.sh ~/Games/aika ~/.local/share/lutris/runners/wine/wine-ge-8-26-x86_64/bin/wine
# Use o mesmo binario Wine que abre o jogo: motor e cliente precisam do mesmo wineserver.
set -euo pipefail
PREFIXO=${1:?Informe o prefixo Wine do Aika}
WINE=${2:-wine}
PY_VERSAO=3.12.10
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
export WINEPREFIX=$(realpath "$PREFIXO") WINEDEBUG=-all

command -v "$WINE" >/dev/null || { echo "Wine nao encontrado: $WINE"; exit 1; }
[ -d "$WINEPREFIX/drive_c" ] || { echo "Prefixo sem drive_c: $WINEPREFIX"; exit 1; }

PY_WIN='C:\Python312\python.exe'
if [ ! -f "$WINEPREFIX/drive_c/Python312/python.exe" ]; then
  INST=$(mktemp -d)/python-$PY_VERSAO-amd64.exe
  curl -fL -o "$INST" "https://www.python.org/ftp/python/$PY_VERSAO/python-$PY_VERSAO-amd64.exe"
  "$WINE" "$INST" /quiet InstallAllUsers=0 TargetDir='C:\Python312' PrependPath=0 Include_test=0 Include_launcher=0
fi

# windows-capture (captura ao fundo) nao funciona no Wine; o resto e instalado.
REQ=$(mktemp)
grep -v '^windows-capture' "$RAIZ/requirements.txt" > "$REQ"
"$WINE" "$PY_WIN" -m pip install --upgrade pip
"$WINE" "$PY_WIN" -m pip install -r "Z:$(echo "$REQ" | tr / '\\')"

CFG="$RAIZ/aika_hunt_app/runtime.local.json"
cat > "$CFG" <<JSON
{"wineprefix": "$WINEPREFIX", "wine": "$(command -v "$WINE")", "python": "C:\\\\Python312\\\\python.exe"}
JSON
echo "Pronto. Configuracao em $CFG"
echo "Teste: (cd '$RAIZ' && npm install && npm start) com o Aika aberto no mesmo prefixo."
