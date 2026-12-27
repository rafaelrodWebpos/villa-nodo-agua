#!/usr/bin/env bash
# Pruebas del protoboard del nodo-agua (banco-cableado-nodo-agua.md) con un solo comando.
# Copia tests/bench/protoboard_agua.py a la Pi del banco y lo corre allí (solo Python estándar,
# pinctrl y /dev/i2c-1: no instala nada); trae el registro a test-results/.
#   scripts/bench/protoboard.sh salidas            # IN1/IN2/RELÉ + flotador           (~1 min)
#   scripts/bench/protoboard.sh rearme             # rearme del permiso con el MCP4728 (~6 min con broker)
#   scripts/bench/protoboard.sh todo               # salidas + rearme
#   scripts/bench/protoboard.sh fase2 --v12 12.1   # DRV8871 + relé SRD-12VDC (12 V); dice qué cable mover
#   scripts/bench/protoboard.sh dae --galones 5 --caudal "llave abierta"   # medidor DAE (testing/plan-medidor-dae.md)
#   consumo_nivel y consumo_despues (A-38) van desde la ficha TC-MED-C15; el segundo reinicia antes la ES32-A por el banco
#   final_perdido va solo desde su ficha: scripts/bench/candados.py abrir TC-VAL-B2
#   scripts/bench/protoboard.sh vbat_fija --vbat-dac B   # solo pone el canal B en la batería de prueba (2,133 V en A2) y LO DEJA puesto (~10 s)
#   scripts/bench/protoboard.sh vref_fija   # solo pone el canal C (seguidor MCP6002 → A3 del 0x4A, referencia de los lazos) en 3,2 V y LO DEJA puesto (~10 s); --vref-v 3,0–3,2. Orden si se usan varias: vbat_fija, vref_fija, nivel_fijo ÚLTIMO
#   scripts/bench/protoboard.sh nivel_fijo   # solo pone el canal A (lazo de nivel, A0 de la Azul-3) en un nivel válido (50 %, 7,2 mA, 1,08 V) y LO DEJA puesto (~10 s); --nivel-pct 5–95. Va ÚLTIMO si también se usa vbat_fija
#   scripts/bench/protoboard.sh leer_dac    # SOLO LECTURA: lee de vuelta los 4 canales del MCP4728 (registro y EEPROM); no escribe nada ni toca pines (~5 s)
#   scripts/bench/protoboard.sh dac_cero    # ANTES DE SOLTAR EL BANCO: pone los 4 canales A, B, C y D del MCP4728 en 0 V y los lee de vuelta (PASA si los 4 dan 0 V); no toca pines ni la EEPROM (~5 s)
# Lo que va después de la prueba se pasa tal cual al script (ver --help en la Pi).
# Lee de .env (nunca se imprimen): TESTBENCH_URL (de ahí sale la Pi), DUT_MAC (id del nodo para el
# broker) y, si hacen falta, BENCH_SSH=usuario@pi (por defecto rafael@ y la Pi de TESTBENCH_URL)
# y BENCH_BASE=sitio/zona/nodo.
# ssh/scp van con BatchMode: nunca piden la clave de la Pi; usan la llave del agente del banco.
set -euo pipefail
cd "$(dirname "$0")/../.."
fallo() { echo "NO SE LANZA: $*" >&2; exit 2; }
[ $# -ge 1 ] || fallo "falta la prueba: salidas | rearme | fase2 | dae | final_perdido | palanca | vbat_fija | vbat_leida | vref_fija | nivel_fijo | leer_dac | dac_cero | d_apagado | puerto_a7 | pub_a7 | consumo_nivel | consumo_despues | todo"
case "$1" in salidas|rearme|fase2|dae|final_perdido|palanca|vbat_fija|vbat_leida|vref_fija|nivel_fijo|leer_dac|dac_cero|d_apagado|puerto_a7|pub_a7|consumo_nivel|consumo_despues|todo) ;; *) fallo "prueba desconocida: $1";; esac
PRUEBA="$1"; shift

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

# El candado del banco: nadie más con el banco mientras corre (piloto, 24 h…)
LOCK="$(python3 scripts/bench/candados.py candado scripts/bench/protoboard.sh "$PRUEBA")" || exit 2   # A-41: banco restaurado y sin pasos viejos
exec 9>"$LOCK"
flock -n 9 || fallo "el candado del banco está tomado"

HORA="$(date -u +%Y%m%dT%H%M%SZ)"
DIR="test-results/protoboard"; mkdir -p "$DIR"
LOCAL="$DIR/$HORA-$PRUEBA-$(git rev-parse --short HEAD).log"
CTL="${TMPDIR:-/tmp}/protoboard-ssh-%C"
# ServerAlive: si se pierde la Pi (red, corte, congelamiento del ssh -t) el ssh sale con error a los ~60 s
# (15 s × 4) en vez de quedarse colgado, y la prueba se marca «NO SE PUDO MEDIR (código 255)».
SSHO=(-q -o BatchMode=yes -o LogLevel=QUIET -o ControlMaster=auto -o "ControlPath=$CTL" -o ControlPersist=120 -o ServerAliveInterval=15 -o ServerAliveCountMax=4)
# Registro «vivo»: lo que sale en pantalla se escribe al disco DURANTE la prueba (si el ssh se congela o muere,
# queda lo que se alcanzó a ver). Si luego no se puede traer el registro de la Pi, este pasa a ser el registro.
VIVO="${LOCAL%.log}-vivo.log"
: > "$VIVO"

scp -q "${SSHO[@]}" tests/bench/protoboard_agua.py "$DESTINO:/tmp/protoboard_agua.py"
# A-21 §6.1: id de ESTA corrida; el registro remoto lleva el id en el nombre y como primera línea
ID="$(date -u +%s)-$(git rev-parse --short HEAD)"
REMOTO="/tmp/protoboard_agua-$ID.log"
ARGS=("$PRUEBA" --id-corrida "$ID" --salida "$REMOTO" "$@")
[ -n "$BASE" ] && ARGS+=(--base "$BASE")
[ "$PRUEBA" = dae ] && ARGS+=(--salida-traza "/tmp/protoboard_dae-$ID.txt")
if [ "$PRUEBA" = consumo_despues ]; then          # A-38: lo guardado se comprueba con un reinicio de verdad
  [ -n "${TESTBENCH_TOKEN:-}" ] || fallo ".env sin TESTBENCH_TOKEN"
  curl -sf -m 30 -H "X-Harness-Token: $TESTBENCH_TOKEN" -H 'Content-Type: application/json' -d '{"slot":"SLOT2"}' \
    "$TESTBENCH_URL/api/serial/reset" >/dev/null || fallo "el banco no reinició la ES32-A"
fi
ENVOLVER=(python3 scripts/bench/candados.py envolver --limpio 0,1 scripts/bench/protoboard.sh "$PRUEBA" --)
[ "$PRUEBA" = leer_dac ] && ENVOLVER=()          # solo lectura: no cambia el banco
set +e
"${ENVOLVER[@]}" ssh -t "${SSHO[@]}" "$DESTINO" "python3 /tmp/protoboard_agua.py $(printf "%q " "${ARGS[@]}")" 2>&1 | tee -a "$VIVO"
RC=${PIPESTATUS[0]}
set -e
sed -i 's/\r$//' "$VIVO"
[ "$RC" = 255 ] && echo "AVISO: se perdió la conexión con la Pi (ssh código 255): la prueba no terminó; ver $VIVO"
if ! scp -q "${SSHO[@]}" "$DESTINO:$REMOTO" "$LOCAL"; then
  echo "AVISO: no se trajo el registro de la Pi; queda el registro vivo como registro"
  cp "$VIVO" "$LOCAL"
  [ "$RC" = 0 ] && RC=2          # sin el registro de ESTA corrida no hay PASA
elif ! python3 scripts/bench/verificar_corrida.py log "$LOCAL" "$ID"; then
  # A-21 §6.1: el registro traído no es de esta corrida (uno viejo de la Pi): nunca PASA
  cp "$VIVO" "$LOCAL"; RC=2
fi
if [ "$PRUEBA" = dae ]; then
  scp -q "${SSHO[@]}" "$DESTINO:/tmp/protoboard_dae-$ID.txt" "${LOCAL%.log}-flancos.txt" || echo "AVISO: no se trajo la traza"
fi
ssh "${SSHO[@]}" "$DESTINO" "rm -f $REMOTO /tmp/protoboard_dae-$ID.txt" 2>/dev/null || true
ssh "${SSHO[@]}" -O exit "$DESTINO" 2>/dev/null || true
# Ningún ID de nodo en la evidencia (Rafael, 12-dic-2026): agua-xxxxxx, como la MAC
for f in "$LOCAL" "$VIVO" "${LOCAL%.log}-flancos.txt"; do [ -f "$f" ] && python3 scripts/ci/ids_nodo.py --redactar "$f"; done
[ -f "$LOCAL" ] && echo "registro: $LOCAL"
case $RC in 0) echo "PASA";; 1) echo "FALLA";; *) echo "NO SE PUDO MEDIR (código $RC)";; esac
exit $RC
