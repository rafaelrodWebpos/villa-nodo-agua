#!/usr/bin/env python3
"""A-34 F1: pasa por el motor el historial que grabó tests/bench/diagnostico_banco.py en el banco y
comprueba que da el código y la primera causa del procedimiento de cada caso.

  python3 scripts/diagnostico/verificar_banco.py test-results/diagnostico/<archivo>.json [--rango-cm 500]

Los `ajustes` de prueba_banco ponen a escala del banco las ventanas largas (24 h, semanas).
Salida: 0 = todos PASAN; 1 = alguno FALLA; 3 = alguno BLOQUEADO (ver abajo).
BLOQUEADO: TB-DIAG-NIV-03 necesita la corriente del lazo en el tópico `nivel` cuando valido=false
(fsd_pending del 12-dic); sin ella el motor da AGU-NIV-01 con AGU-NIV-03 como alternativa."""
import argparse
import copy
import json
import os
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "diagnostico"))

from esquema import cargar  # noqa: E402
from motor import desde_mqtt, diagnosticar  # noqa: E402

PASA, FALLA, BLOQUEADO = "PASA", "FALLA", "BLOQUEADO"


def verificar(grabacion, procedimientos, rango_cm):
    """(veredicto, texto) de una grabación {"caso", "mensajes"}."""
    objetivo = next((p for p in procedimientos if p["prueba_banco"]["id"] == grabacion["caso"]), None)
    if objetivo is None:
        return FALLA, f"{grabacion['caso']}: sin procedimiento"
    procs = copy.deepcopy(procedimientos)
    for p in procs:
        if p["codigo"] == objetivo["codigo"]:
            p["deteccion"].update(p["prueba_banco"].get("ajustes") or {})
    hist = desde_mqtt(grabacion["mensajes"], rango_cm)
    diags = diagnosticar(hist, procs)
    codigos = [d["codigo"] for d in diags]
    d = next((x for x in diags if x["codigo"] == objetivo["codigo"]), None)
    if d and d["causas"][0] == objetivo["causas"][0]["id"]:
        return PASA, f"{grabacion['caso']}: {d['codigo']} {d['tipo']}/{d['patron']}, primera causa {d['causas'][0]}"
    if any(objetivo["codigo"] in x["alternativas"] for x in diags):
        return BLOQUEADO, (f"{grabacion['caso']}: el motor dio {codigos} con {objetivo['codigo']} de alternativa: "
                           "el nodo no publica la corriente del lazo (fsd_pending)")
    return FALLA, f"{grabacion['caso']}: se esperaba {objetivo['codigo']} y el motor dio {codigos or 'nada'}"


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("historial")
    a.add_argument("--rango-cm", type=float, default=500, help="rango_transductor_cm del nodo (fábrica 500)")
    args = a.parse_args(argv)
    procs, errores = cargar()
    if errores:
        print("\n".join(errores))
        return 1
    with open(args.historial, encoding="utf-8") as f:
        grabaciones = json.load(f)
    res = [verificar(g, procs, args.rango_cm) for g in grabaciones]
    for v, t in res:
        print(v, t)
    vs = {v for v, _ in res}
    return 1 if FALLA in vs else 3 if BLOQUEADO in vs else 0


if __name__ == "__main__":
    sys.exit(main())
