#!/usr/bin/env python3
"""Captura el arranque de la ES32-A (SLOT2) por serial y dice qué falló: escaneo I²C, autoprueba, sondas, referencia
de los lazos (A3 del 0x4A), falla_adc y el cierre de la válvula.

LO ÚNICO QUE ESCRIBE EN EL BANCO: un reset de la ES32-A (SLOT2) por POST /api/serial/reset (como el P-BOOT-CAPTURE
de docs/Method/standards/testing.md). No flashea, no borra el NVS, no toca el MCP4728, los pines de la Pi, el AP ni el
broker. Antes del reset comprueba por GET que SLOT2 está presente, libre y sin sesión de depuración; después comprueba
que el slot siga presente y que el nodo no haya quedado en modo de descarga.

Lo usa scripts/bench/capturar_arranque.sh (que carga el .env y toma el candado). El token no se imprime ni se guarda.
"""
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request
import zoneinfo

RD = zoneinfo.ZoneInfo("America/Santo_Domingo")
SLOT = "SLOT2"
SONDAS_POR_ADS = {0x48: (1, 2, 3, 4), 0x49: (5, 6, 7, 8)}
CLASES_FALLA = {"falla", "abierta", "corto", "indeterminada"}
PROT_CIEGO_MIN_SONDAS = 2     # proteccion.h: g_ciego con ≥ 2 sondas activas en falla
RE_DESCARGA = re.compile(r"waiting for download|boot:0x[0-9a-f]+\s*\(DOWNLOAD", re.I)


# --------------------------------------------------------------------------- limpieza (nada de la casa en el archivo)
def enmascarar(txt):
    txt = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "x.x.x.x", txt)
    txt = re.sub(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b", "xx:xx:xx:xx:xx:xx", txt)
    txt = re.sub(r"(?i)\bagua-[0-9a-f]{4,}\b", "agua-xxxxxx", txt)
    txt = re.sub(r"(boot: )(\S+)", r"\1<id>", txt)
    return txt


def a_lineas(x):
    """La respuesta del banco trae `output` como lista de líneas o como un solo texto."""
    if x is None:
        return []
    if isinstance(x, str):
        return x.splitlines()
    out = []
    for e in x:
        out.extend(str(e).splitlines() or [""])
    return out


def unir(*listas):
    """Une las listas sin repetir líneas ya vistas, en orden (el reset y el monitor pueden traslaparse)."""
    visto, res = set(), []
    for lista in listas:
        for l in lista:
            if l.strip() and l not in visto:
                visto.add(l)
                res.append(l)
    return res


# --------------------------------------------------------------------------- análisis
def analizar(lineas):
    txt = "\n".join(lineas)
    r = {"descarga": bool(RE_DESCARGA.search(txt))}
    r["boot"] = [l for l in lineas if "nodo: boot:" in l or "Init complete" in l]
    scan = [l for l in lineas if "i2c: scan" in l]
    r["scan"] = scan
    ack = set()
    for l in scan:
        m = re.search(r"ack=([0-9a-fx,]*)", l)
        if m:
            ack |= {int(x, 16) for x in m.group(1).split(",") if x.startswith("0x")}
    r["ack"] = sorted(ack)
    r["autoprueba"] = [l for l in lineas if "autoprueba:" in l]
    clase = {}                                  # última clase por sonda, de «son: sN <clase>»
    for l in lineas:
        m = re.search(r"nodo: son: s(\d+) (\w+)", l)
        if m:
            clase[int(m.group(1))] = m.group(2)
    r["clase"] = clase
    r["falla_sonda"] = sorted({int(m.group(1)) for l in lineas for m in [re.search(r"eve: falla_sonda s(\d+)", l)] if m})
    r["sondas_en_falla"] = sorted({n for n, c in clase.items() if c in CLASES_FALLA} | set(r["falla_sonda"]))
    r["falla_adc"] = sorted({int(m.group(1), 16) for l in lineas for m in [re.search(r"eve: falla_adc (0x[0-9a-f]+)", l)] if m})
    r["vref_nominal"] = any("son: vref nominal" in l for l in lineas)
    r["vref_medida"] = any("son: vref medida" in l for l in lineas)
    r["falla_vref"] = any("eve: falla_vref" in l for l in lineas)
    r["vref_sin_falla"] = any("son: vref sin falla" in l for l in lineas)
    r["valvula"] = [l for l in lineas if re.search(r"nodo: (val:|est:|eve: falla_valvula)", l)]
    r["ciego"] = any("(ciego)" in l for l in lineas)
    return r


def veredicto(r):
    """Texto en español de lo que se ve y de lo que NO se puede ver."""
    v = []
    if r["descarga"]:
        v.append("¡EL NODO QUEDÓ EN MODO DE DESCARGA! No se ve el arranque del firmware. No flashear: avisar a Rafael.")
        return v
    if not r["boot"]:
        v.append("No se vio la línea «boot:» ni «Init complete»: puede que el nodo NO haya reiniciado (o que el log llegara tarde).")
    falta = [f"0x{a:02x}" for a in (0x48, 0x49, 0x4A) if a not in r["ack"]]
    if not r["scan"]:
        v.append("Escaneo I²C: no salió la línea «i2c: scan».")
    else:
        v.append("Escaneo I²C: responden " + (",".join(f"0x{a:02x}" for a in r["ack"]) or "ninguno")
                 + (f"; NO responden {', '.join(falta)}" if falta else "; los tres ADS responden"))
    if r["falla_adc"]:
        v.append("falla_adc: " + ", ".join(f"0x{a:02x}" for a in r["falla_adc"]))
    elif r["scan"]:
        v.append("falla_adc: ninguno")
    # referencia de los lazos (A3 del 0x4A): el firmware no imprime el voltaje, solo si usa la medida o la nominal
    if r["falla_vref"]:
        v.append("Referencia A3: FUERA de 3,0–3,6 V (o el 0x4A caído) durante ≥ 5 s: salió «eve: falla_vref». "
                 + ("Luego se recuperó («son: vref sin falla»)." if r["vref_sin_falla"] else "No se recuperó en la captura."))
    elif r["vref_nominal"]:
        v.append("Referencia A3: salió «son: vref nominal» (usa 3,3 V nominal: A3 fuera de 3,0–3,6 V o el 0x4A caído), "
                 "pero sin «falla_vref» (se recuperó antes de 5 s).")
    elif r["vref_medida"]:
        v.append("Referencia A3: «son: vref medida»: dentro de 3,0–3,6 V.")
    else:
        v.append("Referencia A3: sin líneas de vref. Se interpreta como DENTRO de 3,0–3,6 V (no hubo cambio desde el "
                 "valor inicial), pero el firmware no imprime el voltaje y esto es una deducción del código.")
    # sondas
    if r["clase"] or r["falla_sonda"]:
        detalle = ", ".join(f"s{n}={r['clase'].get(n, '?')}" for n in sorted(r["clase"]))
        v.append(f"Sondas leídas: {detalle or 'ninguna línea «son:»'}")
        if r["sondas_en_falla"]:
            ads = {f"0x{a:02x}" for a, s in SONDAS_POR_ADS.items() if set(s) & set(r["sondas_en_falla"])}
            v.append("Sondas en falla: " + ", ".join(f"s{n}" for n in r["sondas_en_falla"]) + f" (ADS {', '.join(sorted(ads))})")
        else:
            v.append("Sondas en falla: ninguna")
    else:
        v.append("Sondas: no salió ninguna línea «son:» ni «falla_sonda» (¿sin sondas activas o captura corta?).")
    # ciego
    n_f = len(r["sondas_en_falla"])
    if r["ciego"] or r["falla_vref"] or n_f >= PROT_CIEGO_MIN_SONDAS:
        causas = []
        if r["falla_vref"]:
            causas.append("referencia en falla (A3)")
        if n_f >= PROT_CIEGO_MIN_SONDAS:
            causas.append(f"{n_f} sondas en falla (mínimo {PROT_CIEGO_MIN_SONDAS})")
        v.append("Ciego: " + ("la válvula cerró por «ciego»" if r["ciego"] else "no salió el cierre por ciego en la captura")
                 + ("; causa vista: " + " y ".join(causas) if causas else "; con lo capturado no se ve la causa"))
    else:
        v.append("Ciego: no hubo cierre por ciego ni causas en la captura.")
    return v


def formatear(r, lineas, ahora):
    v = veredicto(r)
    out = [f"# Captura del arranque de la ES32-A (SLOT2), {ahora} (hora de RD)", "", "## Resumen"]
    out += [f"- {x}" for x in v]
    if r["autoprueba"]:
        out += ["", "## autoprueba"] + [enmascarar(l) for l in r["autoprueba"]]
    if r["valvula"]:
        out += ["", "## válvula"] + [enmascarar(l) for l in r["valvula"]]
    out += ["", f"## Líneas capturadas ({len(lineas)}; IP, MAC e id del nodo enmascarados)"] + [enmascarar(l) for l in lineas]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- banco
class Banco:
    def __init__(self, url, token):
        self.url, self.token = url.rstrip("/"), token

    def _pedir(self, metodo, ruta, cuerpo=None, espera=30):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(self.url + ruta, data=datos, method=metodo)
        req.add_header("X-Harness-Token", self.token)
        if datos:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=espera) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{metodo} {ruta}: HTTP {e.code} (si es 401/403, el token del .env no vale)") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise RuntimeError(f"{metodo} {ruta}: {type(e).__name__}") from None

    def slot(self):
        d = self._pedir("GET", "/api/devices", espera=10)
        lista = d if isinstance(d, list) else d.get("devices", d.get("slots", []))
        return next((x for x in lista if x.get("label") == SLOT), None)

    def reset(self):
        return self._pedir("POST", "/api/serial/reset", {"slot": SLOT}, espera=60)

    def monitor(self, segundos):
        return self._pedir("POST", "/api/serial/monitor", {"slot": SLOT, "timeout": segundos}, espera=segundos + 30)


def main(argv):
    segundos = 70
    if len(argv) > 1:
        try:
            segundos = int(argv[1])
        except ValueError:
            print("NO SE LANZA: el argumento es la duración en segundos", file=sys.stderr)
            return 1
    if segundos < 60:
        print("NO SE LANZA: la captura debe durar al menos 60 s desde el reset", file=sys.stderr)
        return 1
    url, token = os.environ.get("TESTBENCH_URL"), os.environ.get("TESTBENCH_TOKEN")
    if not url or not token:
        print("NO SE LANZA: falta TESTBENCH_URL o TESTBENCH_TOKEN", file=sys.stderr)
        return 1
    b = Banco(url, token)
    try:
        s = b.slot()
        if not s or not s.get("present"):
            print("NO SE LANZA: SLOT2 no está presente", file=sys.stderr)
            return 1
        if s.get("state") != "idle" or s.get("debugging"):
            print(f"NO SE LANZA: SLOT2 ocupado (estado {s.get('state')}, depuración {s.get('debugging')}): el reset iría por JTAG",
                  file=sys.stderr)
            return 1
        print("SLOT2 libre. Reiniciando la ES32-A (único cambio en el banco)…", flush=True)
        rr = b.reset()
        if not rr.get("ok", True):
            print("NO SE LANZÓ BIEN: el banco respondió ok=false:", str(rr.get("error", "?"))[:160], file=sys.stderr)
            return 2
        if rr.get("method") == "jtag":
            print("AVISO: el reset fue por JTAG: la respuesta es de OpenOCD, no del nodo", file=sys.stderr)
        del_reset = a_lineas(rr.get("output"))
        print(f"Reset hecho ({len(del_reset)} líneas en la respuesta). Leyendo {segundos} s más…", flush=True)
        try:
            del_monitor = a_lineas(b.monitor(segundos).get("output"))
        except RuntimeError as e:
            print(f"AVISO: el monitor falló ({e}); se sigue con lo que trajo el reset", file=sys.stderr)
            del_monitor = []
        estado = b.slot()
    except RuntimeError as e:
        print("NO SE PUDO:", e, file=sys.stderr)
        return 2
    lineas = unir(del_reset, del_monitor)
    r = analizar(lineas)
    ahora = datetime.datetime.now(RD).strftime("%Y-%m-%d %I:%M:%S %p")
    texto = formatear(r, lineas, ahora)
    if not estado or not estado.get("present"):
        texto = texto.replace("## Resumen\n", "## Resumen\n- ¡SLOT2 YA NO APARECE en el banco tras el reset (¿USB re-enumerando?)!\n", 1)
    directorio = "test-results/serial"
    os.makedirs(directorio, exist_ok=True)
    nombre = datetime.datetime.now(RD).strftime("%Y%m%dT%H%M%S") + "-RD-arranque-slot2.txt"
    ruta = os.path.join(directorio, nombre)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(texto)
    print("Guardado:", ruta, f"({len(lineas)} líneas)")
    print("\n".join(texto.splitlines()[: 4 + len(veredicto(r)) + 1]))
    return 3 if r["descarga"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
