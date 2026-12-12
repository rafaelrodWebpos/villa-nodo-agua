#!/usr/bin/env python3
"""CI: los procedimientos A-34 de diagnostico/procedimientos/ cumplen el formato 1 (diagnostico/esquema.py)
y cada uno tiene su prueba de banco escrita en tests/bench/diagnostico_banco.py (A-34 §4: un
procedimiento sin prueba no se publica). Sale con 1 y la lista de errores si algo falla."""
import os
import re
import sys

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "diagnostico"))

from esquema import cargar  # noqa: E402
from motor import REGLAS  # noqa: E402

procs, errores = cargar(os.path.join(RAIZ, "diagnostico", "procedimientos"))
banco = open(os.path.join(RAIZ, "tests", "bench", "diagnostico_banco.py"), encoding="utf-8").read()
casos = set(re.findall(r'"(TB-DIAG-[A-Z]{3}-\d{2})"', banco))
for p in procs:
    if not isinstance(p, dict) or not isinstance(p.get("prueba_banco"), dict):
        continue
    pb = p["prueba_banco"]
    if pb.get("id") not in casos:
        errores.append(f"{p.get('codigo')}: la prueba {pb.get('id')} no está en tests/bench/diagnostico_banco.py")
    regla = (p.get("deteccion") or {}).get("regla")
    validos = set(REGLAS.get(regla, ())) | {"semana_dias", "bajo", "alto", "duracion_s"}
    for k in (pb.get("ajustes") or {}):
        if k not in validos:
            errores.append(f"{p.get('codigo')}: ajuste de banco «{k}» no es un parámetro de la regla {regla}")
huerfanos = casos - {p["prueba_banco"]["id"] for p in procs if isinstance(p, dict) and isinstance(p.get("prueba_banco"), dict)}
errores += [f"tests/bench/diagnostico_banco.py: {c} sin procedimiento" for c in sorted(huerfanos)]

for e in errores:
    print("ERROR", e)
print(f"{len(procs)} procedimientos A-34; {len(errores)} errores")
sys.exit(1 if errores else 0)
