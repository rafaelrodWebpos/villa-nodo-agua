"""Nivel de riesgo de una prueba, sacado de `nivel:` del plan (reglas 4.1 y 4.12 del propietario).

La guardia del banco (fork, pi/guardia_riesgo.py) pide el nivel en cada paso de una prueba y
rechaza lo que no lo trae y lo CONFORT. Aquí se lee del plan; si no se puede leer, devuelve None
y la guardia rechaza (falla cerrado). PyYAML se importa al usar: es del devcontainer, no del banco.
"""
import pathlib

PLAN = pathlib.Path(__file__).resolve().parents[2] / "testing" / "test-plan.yaml"
NIVELES = ("critico", "importante", "confort")


def nivel_del_plan(tid, plan=PLAN):
    try:
        import yaml
        datos = yaml.safe_load(pathlib.Path(plan).read_text(encoding="utf-8"))
    except Exception:
        return None
    for t in datos.get("tests", []):
        if t.get("id") == tid:
            return t.get("nivel")
    return None
