#!/usr/bin/env bash
# Lee el UDP log del banco para la ES32-A (SLOT2) y guarda las líneas de interés (batería, ciego, 0x49, falla_adc,
# autoprueba, válvula) con la hora de RD en test-results/udplog/. SOLO LECTURA: un GET a /api/udplog; no borra el
# buffer (nada de DELETE), no toca el banco y no usa el candado.
#   scripts/bench/leer_udplog.sh             # últimas 2000 líneas del buffer
# El API con `limit=N` devuelve las N líneas MÁS VIEJAS (visto el 22-dic): se pide el búfer entero y el
# filtro se queda con las 2000 últimas.
#   scripts/bench/leer_udplog.sh --todo      # guarda también las líneas que no pasan el filtro (sección aparte)
# El token sale del .env (TESTBENCH_TOKEN) y viaja por la entrada estándar de curl: no sale en pantalla, ni en
# `ps`, ni en el archivo. Si falta el token o la URL, falla sin mostrar nada de ellos.
set -euo pipefail
cd "$(dirname "$0")/../.."
fallo() { echo "NO SE LEE: $*" >&2; exit 1; }
MODO="${1:-}"
case "$MODO" in ""|--todo) ;; *) fallo "opción desconocida: $MODO" ;; esac

ENV_FILE="${ENV_FILE:-./.env}"
[ -f "$ENV_FILE" ] || fallo "no existe el .env"
set -a; . "$ENV_FILE"; set +a
[ -n "${TESTBENCH_URL:-}" ] || fallo ".env sin TESTBENCH_URL"
[ -n "${TESTBENCH_TOKEN:-}" ] || fallo ".env sin TESTBENCH_TOKEN"

SALIDA_DIR="test-results/udplog"
mkdir -p "$SALIDA_DIR"
TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT
SELLO="$(TZ=America/Santo_Domingo date +%Y%m%dT%H%M%S)-RD"
DESTINO="$SALIDA_DIR/$SELLO-udplog-slot2.txt"

# La cabecera con el token va por stdin (-H @-): no queda en la línea de comandos. Solo GET.
CODIGO="$(printf 'X-Harness-Token: %s\n' "$TESTBENCH_TOKEN" |
  curl -sS -m 20 -X GET -H @- -o "$TMP" -w '%{http_code}' \
    "$TESTBENCH_URL/api/udplog?slot=SLOT2&limit=100000" 2>&1)" || fallo "curl no pudo pedir el log (¿banco apagado o sin red?)"
[ "$CODIGO" = "200" ] || fallo "el banco respondió HTTP $CODIGO (si es 401/403, el token del .env no vale)"

python3 -I scripts/bench/leer_udplog_filtro.py ${MODO:+"$MODO"} <"$TMP" >"$DESTINO" || { rm -f "$DESTINO"; fallo "la respuesta no es un log válido"; }
echo "Guardado: $DESTINO ($(wc -l <"$DESTINO") líneas)"
head -n 6 "$DESTINO"
