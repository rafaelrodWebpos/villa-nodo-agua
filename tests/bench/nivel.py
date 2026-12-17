"""Nivel de riesgo de una prueba, sacado de `nivel:` del plan (reglas 4.1 y 4.12 del propietario).

La guardia del banco (fork, pi/guardia_riesgo.py) pide el nivel en cada paso de una prueba y
rechaza lo que no lo trae y lo CONFORT. Aquí se lee del plan; si no se puede leer, devuelve None
y la guardia rechaza (falla cerrado). PyYAML se importa al usar: es del devcontainer, no del banco.
"""
import pathlib
import re

PLAN = pathlib.Path(__file__).resolve().parents[2] / "testing" / "test-plan.yaml"
NIVELES = ("critico", "importante", "confort")


def _nivel_sin_yaml(texto, tid):
    """Respaldo sin PyYAML (la imagen del banco no lo trae): busca «- id: <tid>» y el primer «nivel:» de su
    bloque, antes del siguiente «- id:». Falla cerrado: si no hay bloque o el valor no es uno de NIVELES, None."""
    en_bloque = False
    for linea in texto.splitlines():
        m = re.match(r"^\s*-\s+id:\s*['\"]?([^'\"\s#]+)", linea)
        if m:
            if en_bloque:
                return None
            en_bloque = m.group(1) == tid
            continue
        if en_bloque:
            n = re.match(r"^\s+nivel:\s*['\"]?([A-Za-zÁÉÍÓÚáéíóú]+)", linea)
            if n:
                v = n.group(1).lower()
                return v if v in NIVELES else None
    return None


def nivel_del_plan(tid, plan=PLAN):
    try:
        texto = pathlib.Path(plan).read_text(encoding="utf-8")
    except Exception:
        return None
    try:
        import yaml
    except ImportError:
        return _nivel_sin_yaml(texto, tid)
    try:
        datos = yaml.safe_load(texto)
    except Exception:
        return None
    for t in datos.get("tests", []):
        if t.get("id") == tid:
            return t.get("nivel")
    return None
