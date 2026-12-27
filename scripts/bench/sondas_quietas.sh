#!/usr/bin/env bash
# A-30: ventana de 10 min de sondas quietas con un solo comando. Nadie toca el banco mientras corre.
#   scripts/bench/sondas_quietas.sh
# Toma el candado del banco, espera 10 min, baja el UDP log (leer_udplog.sh --todo, solo lectura) y decide.
# Salida: 0 = PASA · 1 = NO PASA · 2 = NO CONCLUYENTE (no se pudo medir).
set -uo pipefail
cd "$(dirname "$0")/../.."
LOCK="$(python3 scripts/bench/candados.py candado scripts/bench/sondas_quietas.sh)" || exit 2   # A-41: banco restaurado y sin pasos viejos
exec 9>"$LOCK" || exit 2
flock -n 9 || { echo "sondas quietas: NO CONCLUYENTE — el candado del banco está tomado"; exit 2; }
INI="$(date +%s)"
echo "Empieza: $(TZ=America/Santo_Domingo date '+%I:%M:%S %p') (RD). Dura 10 min; no toques el banco."
sleep 600
FIN="$(date +%s)"
echo "Terminó: $(TZ=America/Santo_Domingo date '+%I:%M:%S %p') (RD). Bajando el registro…"
RET="$(mktemp)"; trap 'rm -f "$RET"' EXIT
( set -a; . ./.env; set +a
  docker run --rm --network host -v "$PWD":/p:ro -w /p -u "$(id -u):$(id -g)" -e HOME=/tmp -e TESTBENCH_URL \
    --entrypoint /opt/bench-venv/bin/python nodo-clima-piloto-dev:latest -B scripts/bench/leer_sondas.py ) > "$RET" \
  || echo "Aviso: no se leyó el estado de las sondas en el broker; se decide solo con el registro."
SALIDA="$(scripts/bench/leer_udplog.sh --todo)" || { echo "sondas quietas: NO CONCLUYENTE — no se pudo leer el registro"; exit 2; }
ARCHIVO="$(printf '%s\n' "$SALIDA" | sed -n 's/^Guardado: \(.*\) ([0-9]* líneas)$/\1/p')"
[ -f "$ARCHIVO" ] || { echo "sondas quietas: NO CONCLUYENTE — no se encontró el registro guardado"; exit 2; }
echo "Registro: $ARCHIVO"
python3 -I scripts/bench/sondas_quietas.py "$ARCHIVO" "$INI" "$FIN" "$RET"
