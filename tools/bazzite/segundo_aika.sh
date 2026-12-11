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
SCRIPT="Z:$(echo "$RAIZ/tools/bazzite/segundo_aika.py" | tr / '\\')"
PID=$(pgrep -f -i 'GoLevel.AikaOnline.AikaCL\.exe' | head -1 || true)
if [ -n "$PID" ] && [ -r "/proc/$PID/environ" ]; then
  # O Lutris roda o jogo num container do Steam Runtime com namespace de usuario
  # proprio. O wineserver de dentro so le a memoria de processos do mesmo
  # namespace: um segundo cliente aberto de fora fica ilegivel para o bot
  # (acesso negado). Por isso o segundo entra no container do primeiro, com o
  # mesmo ambiente (DXVK, fsync, bibliotecas do runtime).
  AMB=()
  while IFS= read -r -d '' v; do
    case "$v" in WINESERVERSOCKET=*|WINELOADERNOEXEC=*|WINEPRELOADRESERVE=*) ;; *) AMB+=("$v");; esac
  done < "/proc/$PID/environ"
  AMB+=("WINEDEBUG=-all")
  exec nsenter -t "$PID" -U -m --preserve-credentials -- env -i "${AMB[@]}" "$WINE" 'C:\Python312\python.exe' "$SCRIPT" "$@"
fi
echo "Abra o primeiro Aika pelo Lutris antes." >&2
exit 1
