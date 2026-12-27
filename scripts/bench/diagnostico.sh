#!/usr/bin/env bash
# A-34 F1: pruebas de banco del diagnóstico guiado (nivel del nodo-agua) con un solo comando.
# ESCRITO, TODAVÍA SIN CORRER. Copia tests/bench/protoboard_agua.py y tests/bench/diagnostico_banco.py
# a la Pi, provoca la falla con el protoboard (MCP4728 → shunt de 150 Ω en A0 del 0x4A; pasos físicos
# con aviso; A-29: antes espera a que el nivel lleve válido, ~1–2 min más por caso), trae el historial MQTT y lo pasa por el motor en la laptop
# (scripts/diagnostico/verificar_banco.py): pasa si da el código y la primera causa del procedimiento.
#   scripts/bench/diagnostico.sh TB-DIAG-NIV-01      # lazo abierto fijo          (~3 min)
#   scripts/bench/diagnostico.sh TB-DIAG-NIV-02      # intermitente               (~12 min)
#   scripts/bench/diagnostico.sh TB-DIAG-NIV-03      # 21 mA                      (~3 min)
#   scripts/bench/diagnostico.sh TB-DIAG-NIV-04      # solo desde su ficha: candados.py abrir TC-DIAG-B1.NIV-04
#   scripts/bench/diagnostico.sh TB-DIAG-NIV-05      # nivel fijo + 5 gal por el DAE (físico) (~11 min)
#   scripts/bench/diagnostico.sh TB-DIAG-NIV-06      # deriva a escala            (~31 min)
#   scripts/bench/diagnostico.sh todo
# Necesita el broker del banco y el nodo del SLOT2 publicando. Lee .env como protoboard.sh.
# Códigos de salida (no cambian; aquí quedan escritos):
#   0 = PASA (el verificador dio el código y la primera causa esperados)
#   1 = FALLA (el verificador no los encontró: la prueba se midió y no pasó)
#   3 = BLOQUEADO (el verificador no pudo decidir con lo grabado)
#   2 = NO SE PUDO MEDIR (no se lanzó, la Pi no respondió, la corrida murió o el historial no es de esta corrida;
#       nunca cuenta como PASA ni como FALLA del nodo)
set -euo pipefail
cd "$(dirname "$0")/../.."
fallo() { echo "NO SE LANZA: $*" >&2; exit 2; }
[ $# -ge 1 ] || fallo "falta el caso: TB-DIAG-NIV-01…06 | todo"
case "$1" in TB-DIAG-NIV-0[1-6]|todo) ;; *) fallo "caso desconocido: $1";; esac
CASO="$1"; shift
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
BASE="${BENCH_BASE:-}"
if [ -z "$BASE" ] && [ -n "${DUT_MAC:-}" ]; then
  SUF="$(echo "$DUT_MAC" | tr -d ':-' | tr 'A-F' 'a-f' | tail -c 7)"
  BASE="sitio1/zona1/agua-$SUF"
fi

[ -n "$BASE" ] || fallo "sin BASE ni DUT_MAC en .env: el diagnóstico necesita el broker"

LOCK="$(python3 scripts/bench/candados.py candado scripts/bench/diagnostico.sh "$CASO")" || exit 2   # A-41: banco restaurado y sin pasos viejos
exec 9>"$LOCK"
flock -n 9 || fallo "el candado del banco está tomado"

HORA="$(date -u +%Y%m%dT%H%M%SZ)"
DIR="test-results/diagnostico"; mkdir -p "$DIR"
LOCAL="$DIR/$HORA-$CASO-$(git rev-parse --short HEAD).json"
CTL="${TMPDIR:-/tmp}/diagnostico-ssh-%C"
# A-21 §6.3: -q y LogLevel=QUIET: sin el aviso «Shared connection to <IP> closed» (mostraba la IP del banco en pantalla)
SSHO=(-q -o BatchMode=yes -o LogLevel=QUIET -o ControlMaster=auto -o "ControlPath=$CTL" -o ControlPersist=120)
# A-21 §6.1: id de ESTA corrida y archivo remoto con ese id en el nombre: un JSON viejo de la Pi no se puede confundir con el nuevo
ID="$(date -u +%s)-$(git rev-parse --short HEAD)"
REMOTO="/tmp/diagnostico_banco-$ID.json"

scp -q "${SSHO[@]}" tests/bench/protoboard_agua.py tests/bench/diagnostico_banco.py "$DESTINO:/tmp/"
ARGS=("$CASO" --base "$BASE" --id-corrida "$ID" --salida "$REMOTO" "$@")
set +e
python3 scripts/bench/candados.py envolver scripts/bench/diagnostico.sh "$CASO" -- \
  ssh -t "${SSHO[@]}" "$DESTINO" "cd /tmp && python3 /tmp/diagnostico_banco.py $(printf "%q " "${ARGS[@]}")"
RC=$?
set -e
if ! scp -q "${SSHO[@]}" "$DESTINO:$REMOTO" "$LOCAL"; then
  echo "NO SE PUDO MEDIR: no se trajo el historial de esta corrida (la corrida no llegó a escribirlo)"; RC=2
fi
ssh "${SSHO[@]}" "$DESTINO" "rm -f $REMOTO" 2>/dev/null || true
ssh "${SSHO[@]}" -O exit "$DESTINO" 2>/dev/null || true
# Ningún ID de nodo en la evidencia (Rafael, 12-dic-2026): agua-xxxxxx, como la MAC
[ -f "$LOCAL" ] && python3 scripts/ci/ids_nodo.py --redactar "$LOCAL"
[ $RC -eq 0 ] || { echo "NO SE PUDO MEDIR (código $RC)"; exit 2; }
# A-21 §6.1: solo vale si el archivo trae el id de esta corrida; si no, nunca PASA
python3 scripts/bench/verificar_corrida.py json "$LOCAL" "$ID" || exit 2
echo "historial: $LOCAL"
python3 scripts/diagnostico/verificar_banco.py "$LOCAL"
