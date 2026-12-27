#!/usr/bin/env bash
# Cinta aislante en los 5 V del banco (testing/pasada-unica-banco.md). Uso: cinta_5v.sh poner | quitar
# Muestra un paso, espera Enter sin límite de tiempo y sigue. Solo escribe en la ventana: no toca el nodo, la Pi ni la red.
# Ningún cable de 5 V figura en el cableado del banco: si hay uno, `poner` se detiene antes de empezar la pasada.
# Salida: 0 hecho; 2 mal uso o ventana cerrada antes de terminar; 3 hay un cable en 5 V.
set -uo pipefail
paso() {                              # $1 número, $2 total, resto: líneas del paso
    local n=$1 t=$2; shift 2
    printf '\n=== Paso %s de %s ===\n' "$n" "$t"
    printf '%s\n' "$@"
}
enter() {                             # espera Enter; escribir «cable» detiene (solo al poner)
    local r
    while true; do
        if [ -t 0 ]; then while IFS= read -r -t 0.05 r; do :; done; fi   # un Enter de más no adelanta el paso siguiente
        printf '\n%s' "$1"
        IFS= read -r r || { echo; echo "La ventana se cerró: la cinta queda sin confirmar."; exit 2; }
        case "${r,,}" in
            "") return 0 ;;
            cable) if [ "$modo" = poner ]; then
                       echo; echo "No toques ese cable. La pasada NO empieza: avisa en la sesión, ese cable no está en el cableado."; exit 3
                   fi ;;
        esac
        if [ "$modo" = poner ]; then echo "Responde solo con Enter, o escribe cable y Enter."; else echo "Responde solo con Enter."; fi
    done
}
modo=${1:-}
case "$modo" in
    poner)
        paso 1 2 "En la ES32-A (SLOT2): el pin con «5V» impreso, 2.º desde el USB-C, al lado del «G» del cable negro." \
                 "Ponle un pedazo de cinta aislante, sin mover los vecinos, y suelta." \
                 "Debes ver: el pin 5V tapado y el cable negro en su sitio." \
                 "Si el pin tiene un cable, no lo toques."
        enter "Enter cuando esté tapado (o escribe cable y Enter si tiene un cable): "
        paso 2 2 "En la Pi del banco, la regleta verde de bornes: en el extremo de una fila hay dos etiquetas rojas «5V», al lado de GND y TXD." \
                 "Pon un solo pedazo de cinta sobre la boca de esos dos bornes, y suelta." \
                 "Debes ver: los dos bornes 5V tapados y ningún cable movido." \
                 "Si alguno de los dos tiene un cable, no lo toques."
        enter "Enter cuando estén tapados (o escribe cable y Enter si hay un cable): "
        echo; echo "Listo: los 5 V están tapados." ;;
    quitar)
        paso 1 2 "En la ES32-A (SLOT2): quita la cinta del pin «5V», sin mover los vecinos, y suelta." "Debes ver: el pin sin cinta."
        enter "Enter cuando esté quitada: "
        paso 2 2 "En la Pi del banco: quita la cinta de los dos bornes rojos «5V», y suelta." "Debes ver: los dos bornes sin cinta."
        enter "Enter cuando esté quitada: "
        echo; echo "Listo: cinta quitada." ;;
    *) echo "Uso: $0 poner | quitar" >&2; exit 2 ;;
esac
