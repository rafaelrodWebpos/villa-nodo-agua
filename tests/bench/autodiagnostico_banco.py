#!/usr/bin/env python3
"""A-21 · autodiagnóstico del banco, al estilo árbol de fallas (PR 1: solo lectura, `--rapido`).

Corre EN LA PI DEL BANCO, solo con la biblioteca estándar (reusa BusI2C y Pines de protoboard_agua.py).
No escribe nada en el MCP4728 ni en ningún pin: lee el nivel de SDA/SCL, barre las direcciones esperadas y
hace una ventana de 10 lecturas del bloque de 24 bytes del MCP4728. Con eso decide, por software y sin que
nadie revise cables, QUÉ señal falta y cuál es la ÚNICA acción física mínima (o «software/reintento»).

Todo con un comando desde la laptop: scripts/bench/autodiagnostico_banco.sh --rapido

Salida (código de salida): 0 = banco sano · 3 = falla física (`senal` + `accion`) ·
4 = no hay acción física (software/reintento o un fallo suelto) · 2 = NO SE PUDO MEDIR.

Reglas de resiliencia (CLAUDE.md §7): un fallo suelto no es falla (ventana de lecturas); sano = al menos
9 de 10; ningún tope al filo (pausas de 1 s entre lecturas, 5 s antes de dar por perdidos los 0xFF).
La heurística por errno es «causa probable», no una prueba: la salida lo dice.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VENTANA = 10                # lecturas del bloque del MCP4728
SANO_MIN = 9                # ≥ 9 de 10 = sano; un fallo suelto no es falla
PAUSA_LECTURA_S = 1.0
PAUSA_FF_S = 5.0            # antes de dar por perdidos los 0xFF (puede ser un reinicio del chip)
REINTENTOS_FF = 3
SONDEOS_POR_DIRECCION = 3
PAUSA_SONDEO_S = 0.3
BLOQUE = 24                 # bytes de la lectura de los 4 canales (registro + EEPROM)
DAC_DIR = 0x60
ESPERADAS = (0x60,)         # direcciones del banco montadas hoy; se amplía con --esperadas (0x20,0x21,…)
PIN_SDA, PIN_SCL = 2, 3     # BCM de SDA1 y SCL1 de la Pi
PIN_FLOT = 26               # BCM del flotador simulado; en reposo, entrada sin pull («ip pn»)

ERR_NACK, ERR_BUS, ERR_TIEMPO = 121, 5, 110

# Lo IMPRESO en los módulos del banco (decisión de Rafael, 20-dic: no se etiquetan cables en el protoboard): cada
# acción de «reasentar» dice qué módulo y qué pin impreso tocar, de modo que baste mirar la placa.
# El convertidor de nivel NO está confirmado en el banco actual (el runbook del 17-dic alimenta el MCP4728 del VDD de
# 3,3 V de la Pi): sus etiquetas solo se usan con --convertidor y ninguna frase de pantalla lo nombra sin esa bandera.
ETIQUETAS = {
    "sda_dac": "el pin impreso «SDA» del MCP4728",
    "scl_dac": "el pin impreso «SCL» del MCP4728",
    "vdd_dac": "el pin impreso «VCC» del MCP4728",
    "gnd_dac": "el pin impreso «GND» del MCP4728",
    "sda_conv": "el pin impreso «SDA» del lado «LV» del convertidor de nivel",
    "scl_conv": "el pin impreso «SCL» del lado «LV» del convertidor de nivel",
    "vcc_conv": "los pines impresos «HV» y «LV» (alimentación) del convertidor de nivel",
    "gnd_conv": "el pin impreso «GND» del convertidor de nivel",
}


# --------------------------------------------------------------------------- medición
def tipo_lectura(datos):
    """'ok' si el bloque trae 24 bytes y no son todos 0xFF; 'ff' si todo es 0xFF; 'corto' si faltan bytes."""
    if len(datos) < BLOQUE:
        return "corto"
    if all(b == 0xFF for b in datos[:BLOQUE]):
        return "ff"
    return "ok"


def recolectar(bus, pines, esperadas=ESPERADAS, dac=DAC_DIR, dormir=time.sleep):
    """Todas las medidas, sin interpretarlas. `bus` tiene leer(addr, n)/responde(addr); `pines.leer([..])`."""
    m = {"dac": dac, "esperadas": list(esperadas), "niveles": None, "direcciones": {},
         "lecturas": [], "niveles_durante": [], "reintento_ff": []}

    def niveles():
        try:
            n = pines.leer([PIN_SDA, PIN_SCL])
            return {"sda": n[PIN_SDA], "scl": n[PIN_SCL]}
        except Exception:    # noqa: BLE001 — sin pinctrl no se decide por niveles, y se dice
            return None

    m["niveles"] = niveles()
    try:
        modo, pull, _ = pines.estado(PIN_FLOT)
        m["pin_flot"] = {"modo": modo, "pull": pull}
    except Exception:    # noqa: BLE001 — sin pinctrl no se sabe, y se dice
        m["pin_flot"] = None
    for a in esperadas:
        ok = False
        for i in range(SONDEOS_POR_DIRECCION):
            if bus.responde(a):
                ok = True
                break
            dormir(PAUSA_SONDEO_S)
        m["direcciones"][a] = ok
    for i in range(VENTANA):
        try:
            datos = bus.leer(dac, BLOQUE)
            m["lecturas"].append({"tipo": tipo_lectura(datos), "errno": None})
        except OSError as e:
            m["lecturas"].append({"tipo": "errno", "errno": e.errno})
        m["niveles_durante"].append(niveles())
        if i < VENTANA - 1:
            dormir(PAUSA_LECTURA_S)
    if m["lecturas"] and all(x["tipo"] == "ff" for x in m["lecturas"]):
        for i in range(REINTENTOS_FF):          # puede ser un reinicio del chip: se espera antes de concluir
            dormir(PAUSA_FF_S)
            try:
                datos = bus.leer(dac, BLOQUE)
                m["reintento_ff"].append(tipo_lectura(datos))
            except OSError:
                m["reintento_ff"].append("errno")
    return m


# --------------------------------------------------------------------------- árbol de fallas (lógica pura)
def _res(codigo, senal, causas, accion, frase, **extra):
    r = {"codigo": codigo, "senal": senal, "causas": causas, "accion": accion, "frase": frase}
    r.update(extra)
    return r


def _fisica(senal, causas, accion):
    return _res(3, senal, causas, accion, f"Falla física: falta {senal}. Acción: {accion}")


def _software(motivo):
    return _res(4, None, [motivo], "software/reintento",
                f"No hay acción física: es software o reintento ({motivo}).")


def clasificar(m, et=None, convertidor=False):
    """Árbol de fallas del MCP4728/I²C. `m` sale de recolectar(). Devuelve un dict con `codigo`, `senal`,
    `causas` (la primera es la más probable), `accion` (UNA) y `frase`.
    `convertidor`: solo si el banco TIENE convertidor de nivel entre la Pi y el MCP4728 (--convertidor); sin él,
    ninguna frase nombra esa pieza. Nada aquí manda a apagar nada: no hay una acción de apagado definida."""
    et = {**ETIQUETAS, **(et or {})}
    dac = m["dac"]
    niv = m.get("niveles")
    sda, scl = et["sda_dac"], et["scl_dac"]
    # 2. líneas en reposo: una línea en bajo no se arregla con reintentos
    if niv and niv["sda"] == 0 and niv["scl"] == 0:
        if convertidor:
            return _fisica("alimentación del tramo",
                           ["convertidor de nivel sin 5 V o sin 3,3 V", "GND del tramo suelto"],
                           f"reasienta {et['vcc_conv']} y {et['gnd_conv']}")
        return _fisica("alimentación del MCP4728",
                       ["VCC o GND del MCP4728 flojo", "SDA y SCL en corto a GND"],
                       f"reasienta {et['vdd_dac']} y {et['gnd_dac']}")
    if niv and (niv["sda"] == 0 or niv["scl"] == 0):
        linea = "SDA" if niv["sda"] == 0 else "SCL"
        k = "sda" if linea == "SDA" else "scl"
        causas = ["un esclavo trabado reteniendo la línea", f"corto de {linea} a GND"]
        if convertidor:
            causas.append("convertidor de nivel sin alimentar")
        return _fisica(linea, causas, f"reasienta {et[k + ('_conv' if convertidor else '_dac')]}")
    # 3. barrido de direcciones
    dirs = m["direcciones"]
    if dirs and not any(dirs.values()):
        if convertidor:
            return _fisica("bus I²C",
                           ["SDA o SCL de la Pi sin llegar al convertidor de nivel",
                            "lado de 5 V del convertidor sin alimentar"],
                           f"reasienta {et['sda_conv']} y {et['scl_conv']}")
        return _fisica("bus I²C",
                       ["SDA o SCL entre la Pi y el MCP4728 sin hacer contacto", "VCC o GND del MCP4728 flojo"],
                       f"reasienta {sda} y {scl}, en el MCP4728 y en el otro extremo de esos dos cables en la Pi")
    if dirs and not dirs.get(dac, True):
        return _fisica("MCP4728",
                       ["VDD o GND del MCP4728 flojo", "SDA o SCL del MCP4728 flojo (los demás chips sí responden)",
                        "pin de dirección mal puenteado"],
                       f"reasienta {et['vdd_dac']} y {et['gnd_dac']}; si no, {et['sda_dac']} y {et['scl_dac']}")
    # 4. ventana de lecturas
    lec = m["lecturas"]
    n = len(lec) or 1
    ok = sum(1 for x in lec if x["tipo"] == "ok")
    ff = sum(1 for x in lec if x["tipo"] == "ff")
    errs = {}
    for x in lec:
        if x["tipo"] == "errno":
            errs[x["errno"]] = errs.get(x["errno"], 0) + 1
    cuenta = {"ok": ok, "ff": ff, "errno": errs, "n": len(lec)}
    if ok >= SANO_MIN:
        if ok < len(lec):
            r = _software(f"un fallo suelto en {len(lec)} lecturas ({ok} de {len(lec)} bien); queda anotado")
        else:
            r = _res(0, None, [], None, f"Banco sano: bus y DAC estables ({ok} de {len(lec)}).")
        r["cuenta"] = cuenta
        return r
    if ff == len(lec) and lec:
        if any(t == "ok" for t in m["reintento_ff"]):
            r = _software("el MCP4728 devolvía 0xFF y se recuperó tras esperar (posible reinicio del chip)")
        else:
            r = _fisica("datos del MCP4728",
                        ["SDA flotando en un sentido (contacto flojo del lado del chip)",
                         "chip reiniciado o con VDD inestable", "pull-up insuficiente"],
                        f"reasienta {et['sda_dac']} y {et['vdd_dac']}")
        r["cuenta"] = cuenta
        return r
    # 6. intermitente o sin lectura: el errno separa las líneas (heurística, causa probable)
    malas = len(lec) - ok
    nack = errs.get(ERR_NACK, 0) + ff            # 0xFF = el chip no manejó la línea: mismo lado que el NACK
    bus_e = errs.get(ERR_BUS, 0)
    tiempo = errs.get(ERR_TIEMPO, 0)
    bajo = [x for x in (m.get("niveles_durante") or []) if x]
    sda_bajo = any(x["sda"] == 0 for x in bajo)
    scl_bajo = any(x["scl"] == 0 for x in bajo)
    if sda_bajo or scl_bajo:
        linea = "SDA" if sda_bajo and not scl_bajo else "SCL" if scl_bajo and not sda_bajo else "SDA y SCL"
        r = _fisica(linea, [f"{linea} se queda en bajo durante la falla"],
                    "reasienta " + (
                        (et['sda_conv'] if 'SDA' in linea else et['scl_conv']) if convertidor
                        else " y ".join(x for x, n in ((sda, "SDA"), (scl, "SCL")) if n in linea)))
    elif tiempo * 5 >= malas * 3:                # 110 domina (≥ 60 % de las malas)
        r = _fisica("SCL", ["SCL retenida (clock stretching o SCL pegada)"],
                    f"reasienta {et['scl_conv'] + ' y ' if convertidor else ''}{scl}")
    elif nack and bus_e and min(nack, bus_e) * 5 >= malas:      # mezcla: contacto general flojo (A-20)
        extra = f", y {et['sda_conv']} y {et['scl_conv']}" if convertidor else ""
        r = _fisica("contacto de los pines del MCP4728",
                    ["contacto flojo en los cables del MCP4728 (la falla de A-20)"],
                    f"presiona a fondo, sin retirar, {sda}, {scl}, {et['vdd_dac']} y {et['gnd_dac']}{extra}, "
                    "uno por uno, y vuelve a correr esta orden")
    elif bus_e * 5 >= malas * 3:
        r = _fisica("SDA o SCL",
                    ["el bus falló a mitad de la trama: línea pegada, ruido o contacto flojo"],
                    f"reasienta {et['sda_conv'] + ' y ' + et['scl_conv'] if convertidor else sda + ' y ' + scl}")
    else:
        r = _fisica("MCP4728", ["el chip no contestó a su dirección: alimentación, dirección o SDA flojo del lado del chip"],
                    f"reasienta {et['vdd_dac']} y {et['sda_dac']}")
    r["cuenta"] = cuenta
    r["frase"] += f" (causa probable, {ok} de {len(lec)} lecturas bien; no es una prueba)"
    return r


def avisos_pines(m):
    """Lo que no es falla del I²C pero cambia la medida de otra prueba. No cambia el código de salida."""
    p = m.get("pin_flot")
    if p is None:
        return [f"no se pudo leer el pin {PIN_FLOT} de la Pi (debe estar en «ip pn»)"]
    if (p["modo"], p["pull"]) == ("ip", "pn"):
        return []
    que = "es una salida: quedó puesto el flotador simulado" if p["modo"] == "op" \
        else f"está en «{p['pull']}» (así arranca la Pi)"
    return [f"el pin {PIN_FLOT} de la Pi {que}; debe estar en «ip pn». Lo deja así una corrida de "
            "scripts/bench/protoboard.sh salidas"]


# --------------------------------------------------------------------------- JSON y entrada
def hora_rd():
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/Santo_Domingo")).isoformat(timespec="seconds")
    except Exception:    # noqa: BLE001 — sin zoneinfo solo viaja el epoch
        return None


def armar_salida(m, res, id_corrida, inicio_epoch):
    return {"id_corrida": id_corrida, "inicio_epoch": inicio_epoch, "hora_rd": hora_rd(),
            "codigo": res["codigo"], "senal": res["senal"], "causas": res["causas"], "accion": res["accion"],
            "frase": res["frase"], "cuenta": res.get("cuenta"), "avisos": avisos_pines(m),
            "medidas": {"direcciones": {hex(k): v for k, v in m["direcciones"].items()},
                        "niveles": m["niveles"], "lecturas": m["lecturas"], "reintento_ff": m["reintento_ff"]}}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--rapido", action="store_true", help="solo lectura (la única forma en el PR 1)")
    p.add_argument("--i2c", default="/dev/i2c-1")
    p.add_argument("--dac-addr", type=lambda x: int(x, 0), default=DAC_DIR)
    p.add_argument("--convertidor", action="store_true",
                   help="solo si el banco TIENE convertidor de nivel entre la Pi y el MCP4728 (apagado por defecto)")
    p.add_argument("--esperadas", default="", help="otras direcciones montadas, p. ej. 0x20,0x21")
    p.add_argument("--id-corrida", required=True)
    p.add_argument("--salida", required=True)
    a = p.parse_args(argv)
    if not a.rapido:
        print("NO SE PUDO MEDIR: sin --rapido no hay nada que correr en esta versión (la escritura de prueba es el PR 2)")
        return 2
    inicio = int(time.time())
    esperadas = [a.dac_addr] + [int(x, 0) for x in a.esperadas.split(",") if x.strip()]
    from protoboard_agua import BusI2C, Pines
    if not os.path.exists(a.i2c):
        res = _software(f"no existe {a.i2c} (I²C desactivado en la Pi; se avisa a AGUA, no se cambia la Pi sola)")
        m = {"dac": a.dac_addr, "direcciones": {}, "niveles": None, "lecturas": [], "reintento_ff": []}
    else:
        bus = BusI2C(a.i2c)
        try:
            m = recolectar(bus, Pines(), esperadas, a.dac_addr)
        finally:
            bus.cerrar()
        res = clasificar(m, convertidor=a.convertidor)
    print(res["frase"], flush=True)
    if m["direcciones"]:                                        # sin I²C no se llegó a mirar ningún pin
        for aviso in avisos_pines(m):
            print(f"AVISO: {aviso}.", flush=True)
    with open(a.salida, "w", encoding="utf-8") as f:
        json.dump(armar_salida(m, res, a.id_corrida, inicio), f, ensure_ascii=False)
    return res["codigo"]


if __name__ == "__main__":
    sys.exit(main())
