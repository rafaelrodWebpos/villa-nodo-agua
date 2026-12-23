#!/usr/bin/env python3
"""Filtra la respuesta JSON de /api/udplog (entrada estándar) y escribe un texto con la hora de RD.

Solo lee la entrada estándar; no abre la red ni archivos. Lo usa scripts/bench/leer_udplog.sh.
"""
import datetime
import json
import re
import sys
import zoneinfo

RD = zoneinfo.ZoneInfo("America/Santo_Domingo")
ULTIMAS = 2000
INTERES = re.compile(
    r"bater|vbat|ciego|0x49|falla_adc|autoprueba|v[aá]lvula|valve|cerrada_por|bloqueo_fuga|ads4[89a]|i2c",
    re.IGNORECASE,
)


def hora(ts):
    return datetime.datetime.fromtimestamp(float(ts), RD).strftime("%Y-%m-%d %I:%M:%S %p RD")


def main(todo=False):
    datos = json.load(sys.stdin)
    if not datos.get("ok"):
        print("respuesta del banco con ok=false:", str(datos.get("error", "?"))[:200], file=sys.stderr)
        return 1
    lineas = datos.get("lines", [])[-ULTIMAS:]        # las más nuevas
    fuentes = sorted({str(x.get("source", "?")) for x in lineas})
    # Las IP de la red del banco son del AP de pruebas (192.168.4.x), no de la casa; aun así no se guardan:
    # se dejan como «nodo1», «nodo2»… para que el archivo se pueda citar.
    alias = {f: f"nodo{i + 1}" for i, f in enumerate(fuentes)}
    print(f"# UDP log, filtro: batería, ciego, 0x49, falla_adc, autoprueba, válvula (hora de RD)")
    print(f"# líneas en el buffer: {len(lineas)}; fuentes distintas: {len(fuentes)}")
    if lineas:
        print(f"# rango: {hora(lineas[0]['ts'])} → {hora(lineas[-1]['ts'])}")
    pasan = [x for x in lineas if INTERES.search(str(x.get("line", "")))]
    print(f"# líneas que pasan el filtro: {len(pasan)}")
    print()
    for x in pasan:
        print(f"{hora(x['ts'])} [{alias[str(x.get('source', '?'))]}] {str(x.get('line', '')).rstrip()[:400]}")
    if todo:
        print("\n# --- resto de las líneas ---")
        for x in lineas:
            if x not in pasan:
                print(f"{hora(x['ts'])} [{alias[str(x.get('source', '?'))]}] {str(x.get('line', '')).rstrip()[:400]}")
    return 0


if __name__ == "__main__":
    sys.exit(main("--todo" in sys.argv[1:]))
