#!/usr/bin/env bash
# Reinicia la ES32-A (SLOT2) UNA vez por /api/serial/reset y captura su arranque por serial (≥ 60 s) para ver el escaneo
# I²C, la autoprueba, las sondas en falla (por número), la referencia de los lazos (A3), falla_adc y el cierre por
# «ciego». Lo ÚNICO que escribe en el banco es ese reset: no flashea, no borra el NVS, no toca el MCP4728 ni los pines.
#   scripts/bench/capturar_arranque.sh          # captura 70 s desde el reset
#   scripts/bench/capturar_arranque.sh 90       # captura 90 s (mínimo 60)
# Guarda test-results/serial/<fecha>-RD-arranque-slot2.txt (IP, MAC e id del nodo enmascarados). El token sale del .env
# (TESTBENCH_TOKEN) y no se imprime. Toma el candado del banco y falla si está tomado o si falta el token o la URL.
set -euo pipefail
cd "$(dirname "$0")/../.."
fallo() { echo "NO SE LANZA: $*" >&2; exit 1; }
ENV_FILE="${ENV_FILE:-./.env}"
[ -f "$ENV_FILE" ] || fallo "no existe el .env"
set -a; . "$ENV_FILE"; set +a
[ -n "${TESTBENCH_URL:-}" ] || fallo ".env sin TESTBENCH_URL"
[ -n "${TESTBENCH_TOKEN:-}" ] || fallo ".env sin TESTBENCH_TOKEN"
LOCK="$(python3 scripts/bench/candados.py candado scripts/bench/capturar_arranque.sh)" || exit 2   # A-41: banco restaurado y sin pasos viejos
exec 9>"$LOCK"
flock -n 9 || fallo "el candado del banco está tomado"
exec python3 scripts/bench/candados.py envolver scripts/bench/capturar_arranque.sh -- python3 -I scripts/bench/capturar_arranque.py "$@"
