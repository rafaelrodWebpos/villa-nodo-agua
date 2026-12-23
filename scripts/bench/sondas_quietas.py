#!/usr/bin/env python3
"""A-30: decide la ventana de sondas quietas a partir de un UDP log ya guardado por leer_udplog.sh --todo.

  python3 -I scripts/bench/sondas_quietas.py <archivo> <inicio_epoch> <fin_epoch>

Códigos: 0 = PASA, 1 = NO PASA (se midió y no cumple), 2 = NO CONCLUYENTE (no se pudo medir).
Solo lee el archivo.
"""
import datetime
import re
import sys
import zoneinfo

RD = zoneinfo.ZoneInfo("America/Santo_Domingo")
LINEA = re.compile(r"^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d [AP]M) RD \[\w+\] \w \((\d+)\) (.*)$")
SON = re.compile(r"\bson: s([1-8]) (\S+)")
HUECO_S = 60          # el nodo escribe al menos cada ~10 s (medido el 23-dic)
PASA, NO_PASA, NO_CONCLUYENTE = 0, 1, 2


def lineas(texto):
    for cruda in texto.splitlines():
        m = LINEA.match(cruda)
        if m:
            t = datetime.datetime.strptime(m[1], "%Y-%m-%d %I:%M:%S %p").replace(tzinfo=RD).timestamp()
            yield t, int(m[2]), m[3]


def decidir(texto, ini, fin):
    """(código, motivo)."""
    todas = [x for x in lineas(texto) if x[0] <= fin]
    ventana = [x for x in todas if x[0] >= ini]
    if not ventana:
        return NO_CONCLUYENTE, "no hay ninguna línea del nodo en la ventana"
    # Reinicio = el nodo arrancó después del inicio de la ventana. No basta con que el contador baje:
    # el 23-dic salió una línea suelta con el contador 600 s atrasado, sin reinicio.
    if any(ms / 1000 < t - ini - 5 for t, ms, _ in ventana):
        return NO_CONCLUYENTE, "el nodo se reinició dentro de la ventana"
    cambios = [x[2] for x in ventana if "son:" in x[2]]
    if cambios:
        return NO_PASA, f"{len(cambios)} línea(s) «son:» en la ventana; la primera: {cambios[0]}"
    marcas = [ini] + [x[0] for x in ventana] + [fin]
    hueco = max(b - a for a, b in zip(marcas, marcas[1:]))
    if hueco > HUECO_S:
        return NO_CONCLUYENTE, f"hueco de {int(hueco)} s sin líneas del nodo (tope {HUECO_S} s)"
    estado = {}
    for _, _, resto in todas:
        m = SON.search(resto)
        if m:
            estado[int(m[1])] = m[2]
    mal = [f"s{n} {e}" for n, e in sorted(estado.items()) if e != "seca"]
    if mal:
        return NO_PASA, "quietas pero no todas secas: " + ", ".join(mal)
    falta = [f"s{n}" for n in range(1, 9) if n not in estado]
    if falta:
        return NO_CONCLUYENTE, "el registro no trae el estado de " + ", ".join(falta)
    return PASA, "cero líneas «son:» y s1–s8 en «seca»"


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return NO_CONCLUYENTE
    with open(argv[0], encoding="utf-8") as f:
        codigo, motivo = decidir(f.read(), float(argv[1]), float(argv[2]))
    print(f"sondas quietas: {['PASA', 'NO PASA', 'NO CONCLUYENTE'][codigo]} — {motivo}")
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
