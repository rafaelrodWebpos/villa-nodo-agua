#!/usr/bin/env bash
# Tiempo de detección de falla_adc 0x4a (≤ 2 s). Uso: scripts/bench/medir_falla_adc.sh [rondas, 5]
# Toma el candado del banco, lee .env (sin mostrarlo) y solo consulta /api/udplog. Paso físico: el operador.
set -euo pipefail
cd "$(dirname "$0")/../.."
exec 9>"$HOME/villa/banco.lock"
flock -n 9 || { echo "NO SE LANZA: el candado del banco está tomado" >&2; exit 1; }
ENV_FILE="${ENV_FILE:-$HOME/villa/villa-nodo-agua/.env}"
[ -f "$ENV_FILE" ] || { echo "NO SE LANZA: no existe el .env" >&2; exit 1; }
set -a; . "$ENV_FILE"; set +a
exec python3 scripts/bench/medir_falla_adc.py "$@"
