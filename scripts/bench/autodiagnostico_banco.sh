#!/usr/bin/env bash
# A-21 (tarea de AGUA) · PR 1: autodiagnóstico del banco, SOLO LECTURA. Una orden, sin tocar cables: dice en una
# frase QUÉ señal falta del MCP4728/I²C de la Pi y cuál es la ÚNICA acción física mínima (o «software/reintento»).
#   scripts/bench/autodiagnostico_banco.sh --rapido     # niveles SDA/SCL, direcciones, 10 lecturas del MCP4728 (duración: no medida)
#   … --rapido --convertidor                            # SOLO si el banco tiene convertidor de nivel entre la Pi y el MCP4728
# Códigos: 0 sano · 3 falla física (senal + accion) · 4 sin acción física (software/reintento) · 2 NO SE PUDO MEDIR.
# Diseño: compartido/diseno-autodiagnostico-banco-a21.md (repo de la casa). No escribe en el MCP4728 ni en ningún pin
# (la escritura de prueba es el PR 2). Mismo ssh con agente que protoboard.sh; no instala nada en la Pi (scp a /tmp).
# Dentro de protoboard.sh/diagnostico.sh (que ya tienen el candado) se llama con BANCO_LOCK_TOMADO=1.
set -euo pipefail
cd "$(dirname "$0")/../.."
fallo() { echo "NO SE PUDO MEDIR: $*" >&2; exit 2; }
[ "${1:-}" = "--rapido" ] || fallo "falta --rapido (en esta versión es la única forma)"
shift
set -a; . ./.env; set +a
# Llave del banco: solo se usa el agente que el propietario ya abrió (también desde la ventana de candados.py,
# que no hereda SSH_AUTH_SOCK). Aquí no se lee ni se guarda la llave; si el agente no sirve, no se lanza.
AGENTE="$HOME/.ssh/agent.sock"
if ! { [ -S "$AGENTE" ] && [ -O "$AGENTE" ] && SSH_AUTH_SOCK="$AGENTE" timeout 10 ssh-add -l >/dev/null 2>&1; }; then
  fallo "el agente de la llave del banco no responde o no tiene la llave: se carga una vez con ssh-add y se repite"
fi
export SSH_AUTH_SOCK="$AGENTE"
[ -n "${TESTBENCH_URL:-}" ] || fallo ".env sin TESTBENCH_URL"
HOST="${TESTBENCH_URL#*://}"; HOST="${HOST%%/*}"; HOST="${HOST%%:*}"
DESTINO="${BENCH_SSH:-rafael@$HOST}"

if [ "${BANCO_LOCK_TOMADO:-}" != 1 ]; then
  LOCK="$HOME/villa/banco.lock"
  exec 9>"$LOCK"
  flock -n 9 || fallo "el candado del banco está tomado"
fi

ID="$(date -u +%s)-$(git rev-parse --short HEAD)"
REMOTO="/tmp/autodiagnostico_banco-$ID.json"
DIR="test-results/banco"; mkdir -p "$DIR"
LOCAL="$DIR/$(date -u +%Y%m%dT%H%M%SZ)-autodiagnostico.json"
CTL="${TMPDIR:-/tmp}/autodiag-ssh-%C"
# -q y LogLevel=QUIET: sin el aviso «Shared connection to <IP> closed» (A-21 §6.3: no mostrar la IP del banco)
SSHO=(-q -o BatchMode=yes -o LogLevel=QUIET -o ControlMaster=auto -o "ControlPath=$CTL" -o ControlPersist=60 -o ServerAliveInterval=15 -o ServerAliveCountMax=4)

scp -q "${SSHO[@]}" tests/bench/protoboard_agua.py tests/bench/autodiagnostico_banco.py "$DESTINO:/tmp/" \
  || fallo "la Pi no responde por ssh (¿llave sin cargar? ssh-add -t 8h) — software/reintento, sin acción en cables"
set +e
ssh "${SSHO[@]}" "$DESTINO" "cd /tmp && python3 /tmp/autodiagnostico_banco.py --rapido --id-corrida $ID --salida $REMOTO $*"
RC=$?
set -e
if ! scp -q "${SSHO[@]}" "$DESTINO:$REMOTO" "$LOCAL"; then
  ssh "${SSHO[@]}" -O exit "$DESTINO" 2>/dev/null || true
  fallo "no se trajo el resultado de esta corrida (la Pi no llegó a escribirlo)"
fi
ssh "${SSHO[@]}" "$DESTINO" "rm -f $REMOTO" 2>/dev/null || true
ssh "${SSHO[@]}" -O exit "$DESTINO" 2>/dev/null || true
python3 scripts/bench/verificar_corrida.py json "$LOCAL" "$ID" || exit 2
echo "resultado: $LOCAL"
# Regla 4.11: la misma falla física dos veces seguidas → aparcar, no pedir una tercera acción
python3 scripts/bench/regla_411.py "$LOCAL" || true
exit "$RC"
