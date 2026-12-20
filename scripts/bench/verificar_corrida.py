#!/usr/bin/env python3
"""A-21 §6.1 · un resultado traído de la Pi solo vale si es de ESTA corrida.

El 20-dic-2026 `diagnostico.sh` trajo el /tmp/diagnostico_banco.json VIEJO de la Pi cuando la corrida nueva
murió antes de escribir el suyo, y el verificador dio un PASA falso. Ahora cada corrida lleva un `id_corrida`
(hora de inicio + commit) que se escribe DENTRO del archivo; si el archivo traído no lo trae igual, el
resultado es «NO SE PUDO MEDIR» (código 2), nunca PASA.

  python3 scripts/bench/verificar_corrida.py json  <archivo.json> <id_corrida>
  python3 scripts/bench/verificar_corrida.py log   <archivo.log>  <id_corrida>   # busca «id_corrida=<id>»
Salida: 0 = es de esta corrida · 2 = NO SE PUDO MEDIR (con el motivo)."""
import json
import sys


def verificar_json(ruta, id_esperado):
    """(ok, motivo). El archivo es una lista de grabaciones o un solo objeto; TODAS deben traer el id."""
    if not id_esperado:
        return False, "no se dio el id de la corrida"
    try:
        with open(ruta, encoding="utf-8") as f:
            datos = json.load(f)
    except (OSError, ValueError) as e:
        return False, f"no se pudo leer {ruta}: {e}"
    grabaciones = datos if isinstance(datos, list) else [datos]
    if not grabaciones:
        return False, "el archivo no trae ninguna grabación"
    for g in grabaciones:
        visto = g.get("id_corrida") if isinstance(g, dict) else None
        if visto != id_esperado:
            return False, (f"el archivo es de otra corrida (id {visto!r}, se esperaba {id_esperado!r}): "
                           "la corrida nueva no llegó a escribir el suyo")
    return True, "es de esta corrida"


def verificar_log(ruta, id_esperado):
    if not id_esperado:
        return False, "no se dio el id de la corrida"
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            cabeza = [next(f, "") for _ in range(5)]
    except OSError as e:
        return False, f"no se pudo leer {ruta}: {e}"
    if any(l.strip() == f"id_corrida={id_esperado}" for l in cabeza):
        return True, "es de esta corrida"
    return False, "el registro no trae el id de esta corrida: es uno viejo de la Pi"


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) != 3 or a[0] not in ("json", "log"):
        print(__doc__)
        return 2
    ok, motivo = (verificar_json if a[0] == "json" else verificar_log)(a[1], a[2])
    if not ok:
        print(f"NO SE PUDO MEDIR: {motivo}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
