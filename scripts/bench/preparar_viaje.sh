#!/usr/bin/env bash
# Antes de apagar el banco para el viaje: comprueba que nada corre, deja guardado lo que quedó en la Pi y escribe
# «qué quedó corrido». SOLO LEE en la Pi (pgrep, ls y scp de /tmp hacia aquí): no borra, no escribe, no apaga nada.
#   scripts/bench/preparar_viaje.sh
# Códigos de salida:
#   0 = LISTO PARA APAGAR (candado libre, árbol limpio, nada corriendo en la Pi, lo de la Pi guardado, estado escrito)
#   3 = NO APAGAR TODAVÍA: algo está en marcha o pendiente (candado tomado, árbol con cambios, prueba corriendo en la Pi);
#       dice qué es y no hay que revisar cables
#   2 = NO SE PUDO MEDIR: no se llegó a la Pi (llave o red), falta .env o no se pudo copiar/escribir; dice qué falta
# Escribe test-results/banco/<UTC>-estado-previo-viaje.json y copia lo de /tmp de la Pi a test-results/banco/pi-tmp-<UTC>/.
# Corre en la laptop con el agente ssh cargado por Rafael (como autodiagnostico_banco.sh). Sin IP ni MAC en pantalla ni en archivos.
set -euo pipefail
cd "$(dirname "$0")/../.."
no_medir() { echo "NO SE PUDO MEDIR: $*"; exit 2; }
no_apagar() { echo "NO APAGAR TODAVÍA: $*"; exit 3; }

[ -f ./.env ] || no_medir "falta el archivo .env (de ahí sale el destino del banco)"
set -a; . ./.env; set +a
[ -n "${TESTBENCH_URL:-}" ] || no_medir ".env sin TESTBENCH_URL"
HOST="${TESTBENCH_URL#*://}"; HOST="${HOST%%/*}"; HOST="${HOST%%:*}"
DESTINO="${BENCH_SSH:-rafael@$HOST}"
SSHO=(-q -o LogLevel=QUIET -o BatchMode=yes -o ConnectTimeout=8)

LOCK="$HOME/villa/banco.lock"
mkdir -p "$(dirname "$LOCK")"
exec 9>"$LOCK"
flock -n 9 || no_apagar "el candado del banco está tomado: otra prueba o sesión tiene el banco (regla 4.7)"

[ -z "$(git status --porcelain --untracked-files=no)" ] || no_apagar "hay cambios sin commit en el árbol de trabajo; súbelos o guárdalos antes de apagar"

# Todo lo que sigue es lectura en la Pi
# El patrón no puede casar con su propio texto (pgrep -f ve el shell remoto). «[d]iagnostico_banco» ya incluye
# autodiagnostico_banco; añadir «[a]utodiagnostico_banco» hacía que se encontrara a sí mismo (A4, 22-dic).
if ! CORRIENDO="$(ssh "${SSHO[@]}" "$DESTINO" "pgrep -af '[d]iagnostico_banco|[p]rotoboard_agua' ; true")"; then
  no_medir "la Pi no respondió por ssh (llave sin cargar o sin red): carga la llave con «ssh-add -t 8h» y comprueba la red"
fi
[ -z "$CORRIENDO" ] || no_apagar "hay una prueba corriendo en la Pi; espera a que termine"
if ! ARCHIVOS="$(ssh "${SSHO[@]}" "$DESTINO" "ls -1 /tmp/protoboard_agua*.log /tmp/diagnostico_banco-*.json /tmp/autodiagnostico_banco-*.json 2>/dev/null ; true")"; then
  no_medir "no se pudo leer la lista de archivos de la Pi"
fi

UTC="$(date -u +%Y%m%dT%H%M%SZ)"
GUARDA="test-results/banco/pi-tmp-$UTC"
N=0
if [ -n "$ARCHIVOS" ]; then
  mkdir -p "$GUARDA"
  while IFS= read -r f; do
    [ -n "$f" ] || continue
    scp -q "${SSHO[@]}" "$DESTINO:$f" "$GUARDA/" || no_medir "no se pudo copiar de la Pi uno de sus archivos (no se borró nada): $(basename "$f")"
    N=$((N + 1))
  done <<< "$ARCHIVOS"
  # Ningún ID de nodo en la evidencia (12-dic-2026), como diagnostico.sh
  if [ -f scripts/ci/ids_nodo.py ]; then
    for g in "$GUARDA"/*; do [ -f "$g" ] && python3 scripts/ci/ids_nodo.py --redactar "$g" || true; done
  fi
fi

mkdir -p test-results/banco
ESTADO="test-results/banco/$UTC-estado-previo-viaje.json"
python3 - "$ESTADO" "$N" "$(git rev-parse --short HEAD)" "$(TZ=America/Santo_Domingo date +%Y-%m-%dT%H:%M:%S%z)" <<'PY' || no_medir "no se pudo escribir el estado"
import glob, json, os, subprocess, sys
salida, n, commit, hora = sys.argv[1:5]
def ultimo(patron):
    fs = sorted(glob.glob(patron))
    return os.path.basename(fs[-1]) if fs else None
auto = None
fs = sorted(glob.glob("test-results/banco/*-autodiagnostico.json"))
if fs:
    try:
        d = json.load(open(fs[-1], encoding="utf-8"))
        auto = {"archivo": os.path.basename(fs[-1]), "codigo": d.get("codigo"), "hora_rd": d.get("hora_rd"), "frase": d.get("frase")}
    except (OSError, ValueError):
        auto = {"archivo": os.path.basename(fs[-1]), "codigo": None, "frase": "no se pudo leer"}
sin_subir = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "test-results"],
                           capture_output=True, text=True).stdout.splitlines()
casos = {}
for f in sorted(glob.glob("test-results/diagnostico/*TB-DIAG-NIV-0?-*.json")):
    casos[os.path.basename(f).split("TB-DIAG-")[1][:6]] = os.path.basename(f)
datos = {
    "hora_rd": hora, "commit": commit,
    "ultimo_autodiagnostico": auto,
    "ultimos_diagnosticos_por_caso": casos,
    "ultimo_protoboard": ultimo("test-results/protoboard/*.log"),
    "archivos_de_la_pi_guardados": int(n),
    "resultados_sin_subir_al_repo": len(sin_subir),
}
os.makedirs(os.path.dirname(salida), exist_ok=True)
with open(salida, "w", encoding="utf-8") as f:
    json.dump(datos, f, ensure_ascii=False, indent=2)
print(f"qué quedó corrido: autodiagnóstico = {auto['frase'] if auto else 'ninguno'}; "
      f"diagnósticos por caso = {', '.join(sorted(casos)) or 'ninguno'}; "
      f"archivos de la Pi guardados = {n}; resultados sin subir al repo = {len(sin_subir)}")
PY
echo "estado: $ESTADO"
echo "LISTO PARA APAGAR: candado libre, árbol limpio, nada corriendo en la Pi y su /tmp guardado aquí ($N archivos). Siguiente: apagar el AP y el broker (dejar_operativo.sh --apagar) y luego la Pi."
