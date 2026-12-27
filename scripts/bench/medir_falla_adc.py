#!/usr/bin/env python3
"""Mide cuánto tarda el nodo de banco en avisar `eve: falla_adc 0x4a` al soltar el SDA de la Azul-3 (≤ 2 s).

Reloj: solo el de la laptop. t0 = Enter del operador, que suelta el cable en ese mismo instante; t1 = primera
consulta a /api/udplog en que aparece la línea. t1 - t0 incluye la mano, el UDP y la consulta: es una COTA
SUPERIOR del tiempo del nodo. Una ronda con cota ≤ 2 s es concluyente; con cota > 2 s no cuenta ni a favor ni en
contra (puede ser la mano). PASA = al menos 3 rondas concluyentes y ninguna sin aviso; si no, NO CONCLUYENTE.
Este método nunca da FALLA: no sirve para descubrir un aviso lento de vez en cuando.
Solo hace GET a /api/udplog; no graba ni configura nada. Se corre con scripts/bench/medir_falla_adc.sh."""
import datetime
import json
import os
import sys
import time
import urllib.request

LIMITE_S = 2.0
MANO_MIN_S = 0.15            # menos que esto: el cable se soltó antes del Enter
ESPERA_S = 15.0
ENTRE_RONDAS_S = 75            # A-40 (P59): el aviso se repite solo tras 60 s sin falla; se deja holgura
CONCLUYENTES_MIN = 3
URL = os.environ["TESTBENCH_URL"] + "/api/udplog?slot=SLOT2&limit=100000"


def lineas():
    p = urllib.request.Request(URL, headers={"X-Harness-Token": os.environ["TESTBENCH_TOKEN"]})
    with urllib.request.urlopen(p, timeout=10) as r:
        d = json.load(r)
    return [(float(x["ts"]), str(x.get("line", "")).rstrip()) for x in d["lines"]]


def ultimo_ts():
    return max((t for t, _ in lineas()), default=0.0)


def esperar(texto, desde, tope_s):
    """(instante de la laptop, línea) de la primera línea nueva con `texto`, o (None, None)."""
    fin = time.monotonic() + tope_s
    while time.monotonic() < fin:
        for ts, l in lineas():
            if ts > desde and texto in l:
                return time.monotonic(), l
        time.sleep(0.05)
    return None, None


def veredicto_de(rondas):
    """(veredicto, cotas concluyentes, cotas que no cuentan)."""
    buenas = [r["cota_s"] for r in rondas if r["valida"] and r["cota_s"] <= LIMITE_S]
    lentas = [r["cota_s"] for r in rondas if r["valida"] and r["cota_s"] > LIMITE_S]
    sin_aviso = any(r["cota_s"] is None for r in rondas)
    v = "PASA" if len(buenas) >= CONCLUYENTES_MIN and not sin_aviso else "NO CONCLUYENTE"
    return v, buenas, lentas


def main(rondas):
    res = []
    n = 0
    while sum(r["valida"] for r in res) < rondas and n < rondas + 3:
        n += 1
        if n > 1:
            print(f"  Espera {ENTRE_RONDAS_S} s: antes de eso el nodo no repite el aviso (P59). No toques nada.")
            time.sleep(ENTRE_RONDAS_S)
        desde = ultimo_ts()
        input(f"\nRonda {n}. Agarra el cable SDA de la Azul-3 (columna 55). "
              "Pulsa Enter y SÁCALO EN ESE MISMO INSTANTE (no antes): ")
        t0 = time.monotonic()
        hora = datetime.datetime.now().astimezone().isoformat(timespec="milliseconds")
        t1, l = esperar("eve: falla_adc 0x4a", desde, ESPERA_S)
        r = {"ronda": n, "enter": hora, "linea": l,
             "cota_s": None if t1 is None else round(t1 - t0, 3)}
        r["valida"] = r["cota_s"] is not None and r["cota_s"] >= MANO_MIN_S
        r["otros_adc"] = sorted({x.split("falla_adc ")[1][:4] for ts, x in lineas()
                                 if ts > desde and "falla_adc " in x and "0x4a" not in x})
        res.append(r)
        if t1 is None:
            print(f"  NO salió falla_adc 0x4a en {ESPERA_S:.0f} s (¿era otro cable?).")
        elif not r["valida"]:
            print(f"  {r['cota_s']} s: el cable salió antes del Enter. No cuenta.")
        else:
            print(f"  falla_adc 0x4a en {r['cota_s']} s o menos.")
        desde = ultimo_ts()
        input("  Vuelve a poner el cable en el mismo hueco y pulsa Enter: ")
        t2, _ = esperar("niv: falla -> valido", desde - 5, 30)
        r["recupero"] = t2 is not None
        print("  nivel válido otra vez." if t2 else "  AVISO: no vi el nivel válido; revisa el cable antes de seguir.")
        if t2 is None:
            break
    veredicto, buenas, lentas = veredicto_de(res)
    ruta = "test-results/tiempos/%s-falla_adc-0x4a.json" % time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"caso": "falla_adc_0x4a_tiempo", "limite_s": LIMITE_S, "metodo": __doc__,
                   "veredicto": veredicto, "rondas": res}, f, ensure_ascii=False, indent=1)
    print(f"\n{veredicto}: {len(buenas)} rondas concluyentes {buenas} s, {len(lentas)} que no cuentan {lentas} s "
          f"(límite {LIMITE_S} s)\nguardado: {ruta}")
    return 0 if veredicto == "PASA" else 3


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
