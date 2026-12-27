#!/usr/bin/env python3
"""A-21 PR 1 · prueba de host del autodiagnóstico del banco (árbol de fallas del MCP4728/I²C) y de la
verificación de «es de ESTA corrida» (§6.1). Sin banco: bus y pines falsos, sin esperas reales.
Un caso por falla (a–j, m, n, o, p del diseño; k y l son la escritura de prueba del PR 2), con la `senal`
y la `accion` exactas y, siempre, que ninguna salida traiga IP, MAC ni ID de nodo."""
import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "tests", "bench"))


def cargar(ruta, nombre):
    spec = importlib.util.spec_from_file_location(nombre, os.path.join(RAIZ, ruta))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ad = cargar("tests/bench/autodiagnostico_banco.py", "ad")
vc = cargar("scripts/bench/verificar_corrida.py", "vc")
r411 = cargar("scripts/bench/regla_411.py", "r411")

fallos = []


def check(cond, msg):
    if not cond:
        fallos.append(msg)


RE_RED = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}|agua-[0-9a-f]{6}")
BUENO = bytes([0xC0, 0x90, 0x00] * 8)       # 24 bytes, no todos 0xFF
TODO_FF = bytes([0xFF] * 24)


def err(n):
    e = OSError(n, "falso")
    return e


class BusFalso:
    """lecturas: lista de resultados (bytes o errno int) que se consumen en orden; luego repite el último."""
    def __init__(self, dirs, lecturas):
        self.dirs, self.lecturas, self.i = dirs, list(lecturas), 0

    def responde(self, addr):
        return self.dirs.get(addr, False)

    def leer(self, addr, n):
        r = self.lecturas[min(self.i, len(self.lecturas) - 1)]
        self.i += 1
        if isinstance(r, int):
            raise err(r)
        return r


class PinesFalsos:
    def __init__(self, sda=1, scl=1, falla=False, durante=None):
        self.n, self.sda, self.scl, self.falla, self.durante = 0, sda, scl, falla, durante or {}

    def leer(self, pines):
        if self.falla:
            raise RuntimeError("sin pinctrl")
        self.n += 1
        s = self.durante.get(self.n, (self.sda, self.scl))
        return {2: s[0], 3: s[1]}


ESCENARIOS = []      # (nombre, dirs, lecturas, pines, esperadas): se repiten con --convertidor


def correr(dirs, lecturas, pines=None, esperadas=(0x60,), conv=False):
    dormidas = []
    m = ad.recolectar(BusFalso(dirs, lecturas), pines or PinesFalsos(), esperadas, 0x60, dormir=dormidas.append)
    if not conv:
        ESCENARIOS.append((dirs, lecturas, pines, esperadas))
    return ad.clasificar(m, convertidor=conv), m, dormidas


def todo_res(r):
    return json.dumps(r, ensure_ascii=False, default=str)


SANO = {0x60: True}
casos = []

# sano
r, m, d = correr(SANO, [BUENO] * 10)
check(r["codigo"] == 0 and r["senal"] is None and r["accion"] is None, f"sano: {r}")
check("10 de 10" in r["frase"], f"sano frase: {r['frase']}")
casos.append(r)

# (a) bus sin respuesta: ninguna dirección, líneas en alto
r, *_ = correr({0x60: False, 0x20: False}, [121] * 10, esperadas=(0x60, 0x20))
check(r["codigo"] == 3 and r["senal"] == "bus I²C", f"(a): {r}")
check("«SDA»" in r["accion"] and "«SCL»" in r["accion"] and "MCP4728" in r["accion"], f"(a) accion: {r['accion']}")
casos.append(r)

# (b) SDA en bajo
r, *_ = correr(SANO, [BUENO] * 10, PinesFalsos(sda=0))
check(r["codigo"] == 3 and r["senal"] == "SDA" and r["accion"] == "reasienta el pin impreso «SDA» del MCP4728", f"(b): {r}")
casos.append(r)

# (c) SCL en bajo
r, *_ = correr(SANO, [BUENO] * 10, PinesFalsos(scl=0))
check(r["codigo"] == 3 and r["senal"] == "SCL", f"(c): {r}")
casos.append(r)

# (d) SDA y SCL en bajo
r, *_ = correr(SANO, [BUENO] * 10, PinesFalsos(sda=0, scl=0))
check(r["codigo"] == 3 and r["senal"] == "alimentación del MCP4728" and "«GND»" in r["accion"] and "«VCC»" in r["accion"], f"(d): {r}")
casos.append(r)

# (e) 0x60 ausente, otras presentes
r, *_ = correr({0x60: False, 0x20: True}, [121] * 10, esperadas=(0x60, 0x20))
check(r["codigo"] == 3 and r["senal"] == "MCP4728" and "«VCC»" in r["accion"] and "«GND»" in r["accion"], f"(e): {r}")
casos.append(r)

# (f) 0x60 presente con todo 0xFF, y sigue igual tras esperar 3 × 5 s
r, m, d = correr(SANO, [TODO_FF] * 20)
check(r["codigo"] == 3 and r["senal"] == "datos del MCP4728", f"(f): {r}")
check(d.count(ad.PAUSA_FF_S) == ad.REINTENTOS_FF, f"(f) debe esperar {ad.REINTENTOS_FF} × {ad.PAUSA_FF_S} s: {d}")
casos.append(r)

# (f2) todo 0xFF pero se recupera al esperar (reinicio del chip): no es acción física
r, *_ = correr(SANO, [TODO_FF] * 10 + [BUENO] * 5)
check(r["codigo"] == 4 and r["accion"] == "software/reintento", f"(f2): {r}")
casos.append(r)

# (g) intermitente, NACK (121): 6 de 10
r, *_ = correr(SANO, [BUENO, 121, BUENO, 121, BUENO, 121, BUENO, 121, BUENO, BUENO])
check(r["codigo"] == 3 and r["senal"] == "MCP4728" and r["cuenta"]["ok"] == 6, f"(g): {r}")
casos.append(r)

# (h) intermitente, bus (errno 5)
r, *_ = correr(SANO, [BUENO, 5, BUENO, 5, BUENO, 5, BUENO, 5, BUENO, BUENO])
check(r["codigo"] == 3 and r["senal"] == "SDA o SCL", f"(h): {r}")
casos.append(r)

# (h2) errno 5 con SCL visto en bajo durante la falla → SCL
r, *_ = correr(SANO, [BUENO, 5, BUENO, 5, BUENO, 5, BUENO, 5, BUENO, BUENO],
               PinesFalsos(durante={7: (1, 0)}))
check(r["codigo"] == 3 and r["senal"] == "SCL", f"(h2): {r}")
casos.append(r)

# (i) errno 110 (tiempo agotado): SCL retenida
r, *_ = correr(SANO, [BUENO, 110, BUENO, 110, BUENO, 110, BUENO, 110, BUENO, BUENO])
check(r["codigo"] == 3 and r["senal"] == "SCL", f"(i): {r}")
casos.append(r)

# (j) mezcla 121 + 5: contacto flojo general (la falla de A-20), UNA acción que cita los pines impresos
r, *_ = correr(SANO, [BUENO, 121, 5, BUENO, 121, 5, BUENO, BUENO, 121, 5])
check(r["codigo"] == 3 and r["senal"] == "contacto de los pines del MCP4728", f"(j): {r}")
check("sin retirar" in r["accion"] and "«SDA»" in r["accion"] and "«VCC»" in r["accion"], f"(j) accion: {r['accion']}")
check("no es una prueba" in r["frase"], "(j) debe decir que es causa probable")
casos.append(r)

# (m) un solo fallo suelto en 10: NO es falla
r, *_ = correr(SANO, [BUENO] * 4 + [121] + [BUENO] * 5)
check(r["codigo"] == 4 and r["accion"] == "software/reintento" and r["senal"] is None, f"(m): {r}")
casos.append(r)

# (n) falla en la 1.ª lectura y acierta el resto: reintenta y da sano en 9 de 10 (no se detiene)
r, m, d = correr(SANO, [121] + [BUENO] * 9)
check(r["codigo"] == 4 and len(m["lecturas"]) == 10, f"(n): {r}")
casos.append(r)

# umbral: 8 de 10 ya NO es sano (intermitente)
r, *_ = correr(SANO, [BUENO] * 8 + [121, 121])
check(r["codigo"] == 3, f"8 de 10 debe ser falla: {r}")
casos.append(r)

# sin pinctrl: no se decide por niveles y se sigue con lo demás
r, *_ = correr(SANO, [BUENO] * 10, PinesFalsos(falla=True))
check(r["codigo"] == 0, f"sin pinctrl, bus sano: {r}")

# esperas: 1 s entre lecturas (9 pausas) y nunca menos
r, m, d = correr(SANO, [BUENO] * 10)
check(d.count(ad.PAUSA_LECTURA_S) == ad.VENTANA - 1, f"pausas entre lecturas: {d}")

# (o) i2c ausente: código 4 (software/reintento, no se cambia la Pi) y JSON escrito
with tempfile.TemporaryDirectory() as t:
    sal = os.path.join(t, "r.json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = ad.main(["--rapido", "--i2c", os.path.join(t, "no-existe"), "--id-corrida", "ID1", "--salida", sal])
    check(rc == 4, f"(o) i2c ausente debe dar 4: {rc} {buf.getvalue()}")
    j = json.load(open(sal))
    check(j["id_corrida"] == "ID1" and j["codigo"] == 4, f"(o) json: {j}")
    check(vc.verificar_json(sal, "ID1")[0], "(o) el json propio debe ser de la corrida")
    casos.append(j)
    # sin --rapido: NO SE PUDO MEDIR
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = ad.main(["--i2c", "x", "--id-corrida", "ID1", "--salida", sal])
    check(rc == 2 and "NO SE PUDO MEDIR" in buf.getvalue(), f"sin --rapido debe dar 2: {rc}")

# (p) archivo viejo: nunca vale
with tempfile.TemporaryDirectory() as t:
    viejo = os.path.join(t, "viejo.json")
    json.dump([{"caso": "TB-DIAG-NIV-05", "mensajes": [], "notas": ["Abre la llave y pasa la cubeta de 5 gal"]}], open(viejo, "w"))
    ok, motivo = vc.verificar_json(viejo, "1700000000-abc1234")
    check(not ok and "otra corrida" in motivo, f"(p) sin id debe rechazarse: {motivo}")
    otro = os.path.join(t, "otro.json")
    json.dump([{"caso": "x", "id_corrida": "1600000000-abc1234"}], open(otro, "w"))
    check(not vc.verificar_json(otro, "1700000000-abc1234")[0], "(p) id distinto debe rechazarse")
    mix = os.path.join(t, "mix.json")
    json.dump([{"id_corrida": "N"}, {"id_corrida": "VIEJO"}], open(mix, "w"))
    check(not vc.verificar_json(mix, "N")[0], "(p) una sola grabación vieja basta para rechazar")
    bueno = os.path.join(t, "bueno.json")
    json.dump([{"caso": "x", "id_corrida": "N"}], open(bueno, "w"))
    check(vc.verificar_json(bueno, "N")[0], "(p) el archivo de la corrida debe aceptarse")
    check(not vc.verificar_json(os.path.join(t, "no-esta.json"), "N")[0], "(p) archivo ausente: no se pudo medir")
    check(not vc.verificar_json(bueno, "")[0], "(p) sin id esperado: no se pudo medir")
    for rc_esperado, args in ((2, ["json", viejo, "N"]), (0, ["json", bueno, "N"])):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = vc.main(args)
        check(rc == rc_esperado, f"(p) main {args[0]}: {rc} {buf.getvalue()}")
        if rc_esperado == 2:
            check("NO SE PUDO MEDIR" in buf.getvalue() and "PASA" not in buf.getvalue(), "(p) la salida no puede decir PASA")
    log_v = os.path.join(t, "v.log")
    open(log_v, "w").write("[    0.0 s] === leer_dac ===\nleer_dac: PASA\n")
    log_n = os.path.join(t, "n.log")
    open(log_n, "w").write("id_corrida=N\n[    0.0 s] === leer_dac ===\n")
    check(not vc.verificar_log(log_v, "N")[0], "(p) registro viejo sin id debe rechazarse")
    check(vc.verificar_log(log_n, "N")[0], "(p) registro con el id debe aceptarse")

# regla 4.11: la misma falla física dos veces seguidas → aparcar (no una tercera acción); otra falla o sano reinicia
with tempfile.TemporaryDirectory() as t:
    est = os.path.join(t, "e.json")
    f1 = {"codigo": 3, "senal": "MCP4728"}
    check(r411.evaluar(f1, est, ahora=1000) is None, "4.11: la 1.ª vez no aparca")
    ap = r411.evaluar(f1, est, ahora=1100)
    check(ap is not None and "regla 4.11" in ap and "MCP4728" in ap, f"4.11: la 2.ª vez seguida aparca: {ap}")
    check(r411.evaluar({"codigo": 3, "senal": "SDA"}, est, ahora=1200) is None, "4.11: otra falla reinicia la cuenta")
    check(r411.evaluar({"codigo": 3, "senal": "SDA"}, est, ahora=1300) is not None, "4.11: SDA dos veces aparca")
    check(r411.evaluar({"codigo": 0, "senal": None}, est, ahora=1400) is None, "4.11: sano reinicia")
    check(r411.evaluar(f1, est, ahora=1500) is None, "4.11: tras sano vuelve a contar desde 1")
    check(r411.evaluar(f1, est, ahora=1500 + r411.VENTANA_S + 1) is None, "4.11: fuera de los 30 min no cuenta como seguida")
    check(r411.evaluar({"codigo": 4, "senal": None}, est, ahora=9999) is None, "4.11: software/reintento nunca aparca")

# --convertidor y su ausencia (PR 3): sin la bandera NINGUNA frase nombra una pieza que el banco no tiene ni manda
# a apagar nada; con la bandera sí cita el convertidor donde corresponde
PROHIBIDO_SIN_CONV = ("convertidor", "tramo", "«LV»", "«HV»", "apaga", "enciende", "apagar", "5 V")
for c in casos:
    if isinstance(c, dict) and "frase" in c:
        for mala in PROHIBIDO_SIN_CONV:
            check(mala not in (c["frase"] or "") and mala not in (c["accion"] or ""),
                  f"sin --convertidor la pantalla dice «{mala}»: {c['frase']}")
con_conv = []
for dirs, lecturas, pines, esperadas in ESCENARIOS:
    r, *_ = correr(dirs, lecturas, pines, esperadas, conv=True)
    con_conv.append(r)
    check("apaga" not in (r["frase"] or "").lower() and "enciende" not in (r["frase"] or "").lower(),
          f"con --convertidor tampoco se manda a apagar: {r['frase']}")
check(any("convertidor de nivel" in (r["accion"] or "") for r in con_conv), "con --convertidor debe citarlo")
r, *_ = correr({0x60: False, 0x20: False}, [121] * 10, esperadas=(0x60, 0x20), conv=True)
check("lado «LV» del convertidor" in r["accion"] and r["senal"] == "bus I²C", f"bus con convertidor: {r}")
r, *_ = correr(SANO, [BUENO] * 10, PinesFalsos(sda=0, scl=0), conv=True)
check(r["senal"] == "alimentación del tramo" and "«HV»" in r["accion"], f"alimentación con convertidor: {r}")
r, *_ = correr(SANO, [BUENO] * 10, PinesFalsos(scl=0), conv=True)
check(r["accion"] == "reasienta el pin impreso «SCL» del lado «LV» del convertidor de nivel", f"SCL con convertidor: {r}")
# la bandera existe y está apagada por defecto
src = open(os.path.join(RAIZ, "tests/bench/autodiagnostico_banco.py"), encoding="utf-8").read()
check('"--convertidor", action="store_true"' in src, "falta la bandera --convertidor (apagada por defecto)")

# ninguna salida trae IP, MAC ni ID de nodo
for c in casos:
    check(not RE_RED.search(todo_res(c)), f"salida con datos de red: {todo_res(c)[:120]}")
for k, v in ad.ETIQUETAS.items():
    check(not RE_RED.search(v), f"etiqueta {k} con datos de red")
    check("pin impreso" in v or "pines impresos" in v, f"etiqueta {k} debe citar lo impreso en el módulo")

# los scripts: ssh -q y verificación de frescura puestas
for sh in ("diagnostico.sh", "protoboard.sh", "autodiagnostico_banco.sh"):
    t = open(os.path.join(RAIZ, "scripts", "bench", sh), encoding="utf-8").read()
    check(re.search(r"SSHO=\(-q ", t) is not None, f"{sh}: ssh sin -q (mostraría la IP del banco)")
    check("verificar_corrida.py" in t, f"{sh}: no verifica que el resultado sea de esta corrida")
    check("--id-corrida" in t, f"{sh}: no pasa el id de la corrida")
check("regla_411.py" in open(os.path.join(RAIZ, "scripts/bench/autodiagnostico_banco.sh"), encoding="utf-8").read(),
      "autodiagnostico_banco.sh: debe aplicar la regla 4.11")
check("ssh-add" in open(os.path.join(RAIZ, "scripts/bench/autodiagnostico_banco.sh"), encoding="utf-8").read(),
      "autodiagnostico_banco.sh: si la Pi no responde debe decir qué hacer (llave)")
db = open(os.path.join(RAIZ, "tests/bench/diagnostico_banco.py"), encoding="utf-8").read()
check('"id_corrida": args.id_corrida' in db, "diagnostico_banco.py: el id de la corrida debe ir dentro del JSON")

# A-51: el pin 26 de la Pi fuera de «ip pn» se dice, sin cambiar el código de salida
class PinesConFlot(PinesFalsos):
    def __init__(self, texto):
        super().__init__()
        self.texto = texto

    def estado(self, pin):
        return ad_pa.parse_pinctrl(self.texto)[pin]


ad_pa = cargar("tests/bench/protoboard_agua.py", "pa")
for linea, debe in (("26: ip    pn | hi // GPIO26 = input", None), ("26: ip    pd | lo // GPIO26 = input", "«pd»"),
                    ("26: ip    pu | hi // GPIO26 = input", "«pu»"), ("26: op dh pn | hi // GPIO26 = output", "salida"),
                    (None, "no se pudo leer")):
    r, m, _ = correr(SANO, [BUENO] * 10, PinesConFlot(linea) if linea else PinesFalsos())
    salida = ad.armar_salida(m, r, "c", 1)
    avisos = salida["avisos"]
    check(salida["codigo"] == 0, f"pin 26 «{linea}»: el código no cambia")
    check(not avisos if debe is None else len(avisos) == 1 and debe in avisos[0], f"pin 26 «{linea}»: {avisos}")
    check(not RE_RED.search(todo_res(salida)), f"pin 26: la salida trae datos de red: {avisos}")
r, m, _ = correr(SANO, [BUENO] * 10, PinesConFlot("26: ip    pd | lo // GPIO26 = input"))
pines_reales = ad_pa.Pines(run=lambda *a, **k: type("R", (), {"returncode": 0, "stderr": "", "stdout": " 26: op dh pd | hi // x\n"})())
check(pines_reales.estado(26) == ("op", "pd", 1), "Pines.estado")


# A-51: broker que no contesta (filtrado) frente a broker apagado (rechazado), sin escribir la dirección
def intentar(error):
    import types

    class Cliente:
        def __init__(self, *a, **k): pass
        def reconnect_delay_set(self, **k): pass
        def connect(self, *a, **k): raise error

    falso = types.ModuleType("paho.mqtt.client")
    falso.Client, falso.CallbackAPIVersion, falso.MQTTv311 = Cliente, types.SimpleNamespace(VERSION2=2), 4
    previos = {n: sys.modules.get(n) for n in ("paho", "paho.mqtt", "paho.mqtt.client", "pytest")}
    sys.modules.update({"paho": types.ModuleType("paho"), "paho.mqtt": types.ModuleType("paho.mqtt"),
                        "paho.mqtt.client": falso})
    sys.modules["paho"].mqtt, sys.modules["paho.mqtt"].client = sys.modules["paho.mqtt"], falso
    sys.modules.setdefault("pytest", types.ModuleType("pytest"))
    try:
        bl = cargar("tests/bench/benchlib.py", "bl")
        reloj = iter(range(0, 1000, 20))
        bl.time = types.SimpleNamespace(time=lambda: next(reloj), sleep=lambda _s: None, time_ns=lambda: 1)
        tb = types.SimpleNamespace(base_url="http://" + ".".join(["10", "9", "8", "7"]) + ":8080")
        try:
            with bl.suscriptor_mqtt(tb, "x"):
                pass
        except BaseException as e:       # noqa: BLE001 — se devuelve para mirarlo
            return e
    finally:
        for n, v in previos.items():
            sys.modules.pop(n, None) if v is None else sys.modules.__setitem__(n, v)


e = intentar(TimeoutError("timed out"))
check(isinstance(e, AssertionError) and "mqtt-allow" in str(e) and e.__suppress_context__, f"broker filtrado: {e!r}")
check(not RE_RED.search(str(e)), "broker filtrado: el mensaje trae una dirección")
e = intentar(ConnectionRefusedError("refused"))
check(isinstance(e, ConnectionRefusedError), f"broker apagado: no se le atribuye a la dirección: {e!r}")


if fallos:
    print("FALLA test_autodiagnostico_banco:")
    for f in fallos:
        print("  -", f)
    sys.exit(1)
print(f"test_autodiagnostico_banco: OK ({len(casos)} casos de falla + frescura + scripts)")
