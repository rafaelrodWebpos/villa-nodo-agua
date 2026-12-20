#!/usr/bin/env python3
"""Comprobador de `fsd_pending` en testing/test-plan.yaml (herramienta de CI, solo lectura).

Cada entrada debe traer exactamente `date` (fecha real), `origen` y `nota`; `origen` no vacío; `nota` con contenido
(≥ 30 caracteres); sin entradas repetidas; sin la palabra de la unidad prohibida (regla del propietario: una sola
unidad de volumen, galones) y un número sin asignar se escribe «H-?? (pendiente de número)» o «CR-TB-?? (pendiente de
número)» (regla 2.3: los números H-NN y CR-TB-NN son del registro del propietario; nunca se inventan).
  python3 scripts/ci/fsd_pending_check.py testing/test-plan.yaml
Sale 0 si todo está bien; 1 con una línea «::error» por cada problema."""
import datetime
import re
import sys

import yaml

CLAVES = {"date", "origen", "nota"}
PROHIBIDA = re.compile("lit" + "ros?", re.I)       # escrita partida: este archivo tampoco la lleva
SIN_NUMERO = re.compile(r"(?:CR-TB|H)-\?\?(?! \(pendiente de número\))")


def revisar(plan):
    """Devuelve la lista de problemas (vacía si todo está bien)."""
    errores = []
    pend = plan.get("fsd_pending")
    if not isinstance(pend, list):
        return ["fsd_pending no es una lista"]
    vistos = {}
    for i, e in enumerate(pend, 1):
        et = f"fsd_pending[{i}]"
        if not isinstance(e, dict):
            errores.append(f"{et}: no es un mapa con date, origen y nota")
            continue
        faltan, sobran = CLAVES - set(e), set(e) - CLAVES
        if faltan:
            errores.append(f"{et}: faltan {sorted(faltan)}")
        if sobran:
            errores.append(f"{et}: claves no permitidas {sorted(sobran)}")
        f = e.get("date")
        if "date" in e and not isinstance(f, datetime.date):
            errores.append(f"{et}: «date» no es una fecha real ({f!r})")
        if "origen" in e and not str(e["origen"]).strip():
            errores.append(f"{et}: «origen» vacío")
        if "nota" in e and len(str(e["nota"]).strip()) < 30:
            errores.append(f"{et}: «nota» sin contenido (menos de 30 caracteres)")
        texto = f"{e.get('origen', '')} {e.get('nota', '')}"
        if PROHIBIDA.search(texto):
            errores.append(f"{et}: usa la unidad prohibida; escribe galones (origen: {str(e.get('origen'))[:50]})")
        if SIN_NUMERO.search(texto):
            errores.append(f"{et}: número sin asignar mal escrito; usa «H-?? (pendiente de número)» (origen: {str(e.get('origen'))[:50]})")
        clave = (str(e.get("origen")).strip(), str(e.get("nota")).strip())
        if clave in vistos:
            errores.append(f"{et}: repite la entrada {vistos[clave]}")
        vistos.setdefault(clave, i)
    return errores


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 1:
        print(__doc__)
        return 2
    with open(a[0], encoding="utf-8") as f:
        plan = yaml.safe_load(f)
    errores = revisar(plan)
    n = len(plan.get("fsd_pending") or [])
    print(f"fsd_pending: {n} entradas")
    for e in errores:
        print(f"::error title=fsd_pending::{e}")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
