#!/usr/bin/env bash
# Deja la ES32-A (SLOT2) en OPERATIVO contra el broker del banco, con el AP y el broker ENCENDIDOS, para
# TC-DIAG-B1 y TC-VAL-B2 (la regresión corta y TC-DIAG-A2 la dejan en PORTAL con la NVS en blanco).
# Aprovisiona por el portal (como JRN-01.2) con un AP desechable, sube el broker y el AP, y espera T11.
#   scripts/bench/dejar_operativo.sh            # la ES32-A ya tiene la imagen de banco: aprovisiona y deja OPERATIVO (~3 min)
#   scripts/bench/dejar_operativo.sh --grabar   # antes graba la imagen de .fw-run (JRN-01.0)
#   scripts/bench/dejar_operativo.sh --puente   # TC-PUB-A7: la ES32-A queda apuntando al puente que abre protoboard.sh pub_a7
#   scripts/bench/dejar_operativo.sh --check    # solo comprueba, no toca el banco
#   scripts/bench/dejar_operativo.sh --apagar   # al terminar el día: apaga el AP y el broker del banco
# Mismas precondiciones que tc_diag_a2.sh (candado libre, nadie en el panel, AP y broker apagados, SLOT2 idle).
set -euo pipefail
cd "$(dirname "$0")/../.."
LOCK="$(python3 scripts/bench/candados.py candado scripts/bench/dejar_operativo.sh)" || exit 2   # A-41: banco restaurado y sin pasos viejos
FW="${FW:-.fw-run}"
IMAGEN="nodo-clima-piloto-dev:latest"
SALIDA="${SALIDA:-${TMPDIR:-/tmp}/dejar_operativo.log}"
MODO="${1:-}"
fallo() { echo "NO SE LANZA: $*" >&2; exit 1; }
case "$MODO" in ""|--grabar|--check|--apagar|--puente) ;; *) fallo "opción desconocida: $MODO" ;; esac

set -a; . ./.env; set +a
[ -n "${TESTBENCH_URL:-}" ] && [ -n "${TESTBENCH_TOKEN:-}" ] || fallo ".env sin TESTBENCH_URL o TESTBENCH_TOKEN"
docker ps --format '{{.Image}} {{.Names}}' | grep -i piloto && fallo "corre un contenedor del piloto"
flock -n "$LOCK" true || fallo "el candado del banco está tomado"
api() { curl -sf -m 10 -H "X-Harness-Token: $TESTBENCH_TOKEN" "$TESTBENCH_URL/api/$1"; }
api info >/dev/null || fallo "el banco no responde"

if [ "$MODO" != "--apagar" ]; then
  [ -z "$(git status --porcelain --untracked-files=no)" ] || fallo "hay cambios sin commit"
  if [ "$MODO" = "--grabar" ] || [ "$MODO" = "--check" ]; then
    ls "$FW"/firmware_v*-bench.bin >/dev/null 2>&1 && [ -f "$FW/coldflash/flash_args" ] || fallo "falta la imagen de banco en $FW"
  fi
  python3 - "$(api wifi/ap_status)" "$(api mqtt/status)" "$(api test/progress)" "$(api devices)" <<'EOF' || fallo "el banco no está libre"
import json, sys
ap, mq, prog, devs = (json.loads(x) for x in sys.argv[1:])
mal = []
if ap.get("active"): mal.append("el AP está encendido (no es nuestro; si es de una corrida anterior, use --apagar)")
if mq.get("running"): mal.append("el broker está encendido (no es nuestro; si es de una corrida anterior, use --apagar)")
if prog.get("active"): mal.append(f"hay una prueba en el panel: {prog.get('spec')}")
devs = devs if isinstance(devs, list) else devs.get("devices", devs.get("slots", []))
s2 = next((d for d in devs if d.get("label") == "SLOT2"), None)
if not s2 or not s2.get("present"): mal.append("SLOT2 no está presente")
elif s2.get("state") != "idle" or s2.get("debugging"): mal.append(f"SLOT2 ocupado ({s2.get('state')})")
for m in mal: print("  -", m)
sys.exit(1 if mal else 0)
EOF
  echo "precondiciones: OK"
  [ "$MODO" = "--check" ] && exit 0
fi

# Imagen del contenedor: el firmware-dir solo hace falta si se graba (JRN-01.0); si no, el de .fw-run basta para el fixture
PRUEBAS=(tests/bench/test_operativo.py::test_dejar_operativo)
[ "$MODO" = "--grabar" ] && PRUEBAS=(tests/bench/test_jrn01.py::test_jrn_01_0_flash_ci_image "${PRUEBAS[@]}")
[ "$MODO" = "--apagar" ] && PRUEBAS=(tests/bench/test_operativo.py::test_apagar)
export BANCO_MQTT_PORT=1883
[ "$MODO" = "--puente" ] && BANCO_MQTT_PORT="$(sed -n 's/^PUENTE_PUERTO = \([0-9]*\).*/\1/p' tests/bench/protoboard_agua.py)"
[ -n "$BANCO_MQTT_PORT" ] || fallo "no se leyó el puerto del puente"
echo "corriendo $(date '+%F %T %z'); salida en $SALIDA"
set +e
python3 scripts/bench/candados.py envolver scripts/bench/dejar_operativo.sh -- flock -n "$LOCK" timeout 900 docker run --rm --network host -v "$PWD":/p -w /p \
    -u "$(id -u):$(id -g)" -e HOME=/tmp -e TZ=America/Santo_Domingo -e TESTBENCH_URL -e TESTBENCH_TOKEN -e BANCO_MQTT_PORT "$IMAGEN" \
    /opt/bench-venv/bin/python -m pytest "${PRUEBAS[@]}" --firmware-dir "$FW" -p no:cacheprovider -q -rA --tb=short > "$SALIDA" 2>&1
RC=$?
set -e
grep -E "^(PASSED|FAILED|SKIPPED|ERROR)|passed|failed" "$SALIDA" | tail -5
if [ $RC -eq 0 ] && [ "$MODO" != "--apagar" ]; then
  [ "$MODO" = "--puente" ] && echo "ES32-A apuntando al puente de TC-PUB-A7" || echo "ES32-A en OPERATIVO"
  echo "El AP y el broker del banco quedan ENCENDIDOS. Al terminar el día: scripts/bench/dejar_operativo.sh --apagar"
fi
exit $RC
