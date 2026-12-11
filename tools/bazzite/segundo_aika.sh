#!/usr/bin/env bash
# Abre um segundo Aika no mesmo prefixo e wineserver do primeiro, para o
# HuntingAitan enxergar os dois. Abra o primeiro pelo Lutris antes.
# Uso: tools/bazzite/segundo_aika.sh
set -euo pipefail
RAIZ=$(cd "$(dirname "$0")/../.." && pwd)
CFG="$RAIZ/aika_hunt_app/runtime.local.json"
[ -f "$CFG" ] || { echo "Rode tools/bazzite/instalar.sh antes."; exit 1; }
PREFIXO=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["wineprefix"])' "$CFG")
WINE=$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["wine"])' "$CFG")
# O cliente aberto pelo Lutris traz as DLLs do DXVK e o fsync; o segundo usa o mesmo ambiente.
PID=$(pgrep -f -i 'GoLevel.AikaOnline.AikaCL\.exe' | head -1 || true)
if [ -n "$PID" ] && [ -r "/proc/$PID/environ" ]; then
  while IFS= read -r -d '' v; do
    case "$v" in WINEDLLOVERRIDES=*|WINEDLLPATH=*|WINEESYNC=*|WINEFSYNC=*|DXVK_*|WINE_LARGE_ADDRESS_AWARE=*) export "$v";; esac
  done < "/proc/$PID/environ"
fi
export WINEPREFIX="$PREFIXO" WINEDEBUG=-all
exec "$WINE" 'C:\Python312\python.exe' "Z:$(echo "$RAIZ/tools/bazzite/segundo_aika.py" | tr / '\\')" "$@"
