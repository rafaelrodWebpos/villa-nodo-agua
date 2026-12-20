#!/usr/bin/env python3
"""A-21 · regla 4.11 dentro del autodiagnóstico: si la MISMA falla física sale dos veces seguidas (en 30 min),
después de que Rafael hizo la acción, no se le pide una tercera: «aparcar, regla 4.11».

  python3 scripts/bench/regla_411.py <resultado.json> [estado.json]
Imprime la frase de aparcar (y sale 3) si es la 2.ª vez seguida; si no, no imprime nada (sale 0).
El estado vive en test-results/banco/.estado-411.json (local, no se sube).
Es conservadora a propósito: no puede saber si Rafael hizo la acción entre dos corridas, así que cuenta dos
corridas seguidas con la misma señal en 30 min como «ya se intentó la acción». Un caso sano, un código 4 u otra
señal reinician la cuenta."""
import json
import os
import sys
import time

VENTANA_S = 1800


def evaluar(resultado, estado_ruta, ahora=None):
    """Devuelve la frase de aparcar o None. Actualiza el estado."""
    ahora = time.time() if ahora is None else ahora
    try:
        with open(estado_ruta, encoding="utf-8") as f:
            est = json.load(f)
    except (OSError, ValueError):
        est = {}
    if resultado.get("codigo") != 3:
        est = {}
        veces = 0
    else:
        mismo = est.get("senal") == resultado.get("senal") and ahora - est.get("epoch", 0) <= VENTANA_S
        veces = est.get("veces", 0) + 1 if mismo else 1
        est = {"senal": resultado.get("senal"), "epoch": ahora, "veces": veces}
    os.makedirs(os.path.dirname(os.path.abspath(estado_ruta)), exist_ok=True)
    with open(estado_ruta, "w", encoding="utf-8") as f:
        json.dump(est, f)
    if veces >= 2:
        return (f"APARCAR, regla 4.11: la falla «{resultado['senal']}» salió {veces} veces seguidas después de la "
                "acción. No se pide una tercera: la capacidad del banco pasa a «no» con su motivo y el trabajo sigue "
                "sin esa pieza.")
    return None


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not 1 <= len(a) <= 2:
        print(__doc__)
        return 2
    with open(a[0], encoding="utf-8") as f:
        res = json.load(f)
    ruta = a[1] if len(a) == 2 else os.path.join(os.path.dirname(os.path.abspath(a[0])), ".estado-411.json")
    frase = evaluar(res, ruta)
    if frase:
        print(frase)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
