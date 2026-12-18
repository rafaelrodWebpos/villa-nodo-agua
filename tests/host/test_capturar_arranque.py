#!/usr/bin/env python3
"""Prueba de host de scripts/bench/capturar_arranque.py: análisis del arranque, enmascarado, y que solo se haga UN reset
y solo con SLOT2 libre. Sin banco: Banco falso."""
import contextlib
import importlib.util
import io
import os
import sys
import tempfile

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
spec = importlib.util.spec_from_file_location("ca", os.path.join(RAIZ, "scripts", "bench", "capturar_arranque.py"))
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)

fallos = []


def check(cond, msg):
    if not cond:
        fallos.append(msg)


IP_FALSA = ".".join(["10", "20", "30", "40"])                        # armada aquí: ninguna IP privada literal
IP_FALSA2 = ".".join(["172", "20", "1", "9"])
P = "I (123) nodo: "
LIMPIO = [
    P + "boot: AABBCCDDEEFF fw=0.0.0-c6aa677-bench reset=power part=ota_0 img=valida",
    P + "i2c: scan sda=8 scl=9 hz=100000 ack=0x48,0x49,0x4a",
    P + "autoprueba: v=1 motivo=arranque res=ok ads48=ok ads49=ok ads4a=ok flotador=ok:sin_agua fin=ok:ninguna",
    P + "son: s1 seca", P + "son: s2 seca", P + "son: s5 mojada",
    "I (900) wifi: sta ip: " + IP_FALSA + " mask 255.255.255.0",
]
r = ca.analizar(ca.unir(LIMPIO))
check(not r["descarga"] and r["ack"] == [0x48, 0x49, 0x4A] and r["sondas_en_falla"] == [] and not r["ciego"], f"arranque limpio mal leído: {r}")
txt = "\n".join(ca.veredicto(r))
check("los tres ADS responden" in txt and "falla_adc: ninguno" in txt and "Sondas en falla: ninguna" in txt, f"veredicto limpio: {txt}")
check("DENTRO de 3,0–3,6 V" in txt and "deducción del código" in txt, f"sin líneas vref debía decir dentro (como deducción): {txt}")
check("no hubo cierre por ciego" in txt, f"limpio no debía hablar de ciego: {txt}")

# el 0x49 cae: sondas 5 a 8 en falla y ciego por sondas
CIEGO_SONDAS = LIMPIO[:3] + [P + "eve: falla_adc 0x49", P + "son: s5 falla", P + "son: s6 falla", P + "eve: falla_sonda s7 falla",
                             P + "eve: falla_sonda s8 falla", P + "val: FALLA -> CERRANDO (ciego)", P + "est: cerrada_por=sondas bloqueo_fuga=1 intentos=0"]
r = ca.analizar(CIEGO_SONDAS)
txt = "\n".join(ca.veredicto(r))
check(r["falla_adc"] == [0x49] and r["sondas_en_falla"] == [5, 6, 7, 8], f"sondas del 0x49: {r['falla_adc']} {r['sondas_en_falla']}")
check("s5, s6, s7, s8 (ADS 0x49)" in txt and "cerró por «ciego»" in txt and "4 sondas en falla" in txt, f"veredicto sondas: {txt}")
check("referencia en falla" not in txt, "no debía culpar a la referencia")

# referencia fuera de rango
VREF = LIMPIO[:3] + [P + "son: vref nominal", P + "eve: falla_vref", P + "val: FALLA -> CERRANDO (ciego)"]
r = ca.analizar(VREF)
txt = "\n".join(ca.veredicto(r))
check(r["falla_vref"] and "FUERA de 3,0–3,6 V" in txt and "No se recuperó" in txt and "referencia en falla (A3)" in txt, f"vref fuera de rango: {txt}")
r = ca.analizar(VREF + [P + "son: vref sin falla"])
check("Luego se recuperó" in "\n".join(ca.veredicto(r)), "debía decir que se recuperó")
r = ca.analizar(LIMPIO[:3] + [P + "son: vref nominal"])
check("sin «falla_vref»" in "\n".join(ca.veredicto(r)), "nominal sin falla_vref debía decirlo")
r = ca.analizar(LIMPIO[:3] + [P + "son: vref medida"])
check("«son: vref medida»: dentro" in "\n".join(ca.veredicto(r)), "vref medida debía decir dentro")
# un solo ADS que no responde: 0x4A fuera del escaneo
r = ca.analizar([P + "i2c: scan sda=8 scl=9 hz=100000 ack=0x48,0x49"])
check("NO responden 0x4a" in "\n".join(ca.veredicto(r)), "debía avisar que el 0x4a no responde")

# modo de descarga: se avisa y no se interpreta nada más
r = ca.analizar(["ESP-ROM:esp32s3-20210327", "rst:0x1 (POWERON),boot:0x0 (DOWNLOAD(USB/UART0))", "waiting for download"])
v = ca.veredicto(r)
check(r["descarga"] and len(v) == 1 and "MODO DE DESCARGA" in v[0], f"modo de descarga: {v}")
# sin línea de arranque: puede no haber reiniciado
check("NO haya reiniciado" in "\n".join(ca.veredicto(ca.analizar([P + "ana: niv=100 p=30 i=1 vbat=12.85 red=0"]))), "sin boot debía avisar")

# formas de la respuesta y traslape reset+monitor
check(ca.a_lineas("a\nb") == ["a", "b"] and ca.a_lineas(["a\nb", "c"]) == ["a", "b", "c"] and ca.a_lineas(None) == [], "a_lineas")
check(ca.unir(["a", "b"], ["b", "c", " "]) == ["a", "b", "c"], "unir debía quitar repetidas y vacías")

# enmascarado: ni IP, ni MAC, ni id del nodo, ni sufijo del AP
ID_FALSO = "agua-" + "1a2b" + "3c"                                  # armado aquí: ningún id literal en el repo
MAC_FALSA = ":".join(["de", "ad", "be", "ef", "00", "01"])     # inventada y armada aquí: ninguna MAC literal en el repo
m = ca.enmascarar(f"sta ip: {IP_FALSA} gw {IP_FALSA2} mac {MAC_FALSA} ap {ID_FALSO} nodo: boot: AABBCCDDEEFF fw=0.0.0")
check(IP_FALSA not in m and IP_FALSA2 not in m and MAC_FALSA not in m and ID_FALSO not in m and "AABBCC" not in m and "fw=0.0.0" in m, f"enmascarado: {m}")
salida = ca.formatear(ca.analizar(LIMPIO), LIMPIO, "hora")
check(IP_FALSA not in salida and "AABBCCDDEEFF" not in salida and "x.x.x.x" in salida, "el archivo no debía llevar IP ni id")


# --- main con banco falso: un solo reset, solo con SLOT2 libre
class BancoFalso:
    llamadas = []
    slot_estado = {"label": "SLOT2", "present": True, "state": "idle", "debugging": False}
    despues = {"label": "SLOT2", "present": True, "state": "idle", "debugging": False}

    def __init__(self, url, token):
        pass

    def slot(self):
        BancoFalso.llamadas.append("slot")
        return BancoFalso.slot_estado if BancoFalso.llamadas.count("slot") == 1 else BancoFalso.despues

    def reset(self):
        BancoFalso.llamadas.append("reset")
        return {"ok": True, "output": LIMPIO[:3]}

    def monitor(self, s):
        BancoFalso.llamadas.append(f"monitor{s}")
        return {"ok": True, "output": CIEGO_SONDAS[3:]}


def correr(argv, **ent):
    BancoFalso.llamadas = []
    ca.Banco = BancoFalso
    viejo = {k: os.environ.get(k) for k in ("TESTBENCH_URL", "TESTBENCH_TOKEN")}
    os.environ.update({"TESTBENCH_URL": "http://x", "TESTBENCH_TOKEN": "secreto-no-imprimir"})
    for k, v in ent.items():
        if v is None:
            os.environ.pop(k, None)
    out, err = io.StringIO(), io.StringIO()
    cwd = os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = ca.main(["capturar_arranque.py"] + argv)
            archivos = os.listdir("test-results/serial") if os.path.isdir("test-results/serial") else []
            correr.texto = "".join(open(os.path.join("test-results/serial", x), encoding="utf-8").read() for x in archivos)
        finally:
            os.chdir(cwd)
    for k, v in viejo.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    return rc, out.getvalue(), err.getvalue(), archivos


rc, o, e, arch = correr([])
check("YA NO APARECE" not in correr.texto and IP_FALSA not in correr.texto, "el archivo normal no debía avisar de slot ausente ni llevar IP")
check(rc == 0 and BancoFalso.llamadas.count("reset") == 1 and "monitor70" in BancoFalso.llamadas, f"flujo normal: {rc} {BancoFalso.llamadas} {e}")
check(len(arch) == 1 and arch[0].endswith("-RD-arranque-slot2.txt"), f"debía guardar un archivo: {arch}")
check("secreto-no-imprimir" not in o + e, "el token no debía salir")
check("s5, s6, s7, s8" in o and "ciego" in o, f"el resumen debía salir en pantalla: {o}")
for ocupado in ({"label": "SLOT2", "present": True, "state": "monitoring", "debugging": False},
                {"label": "SLOT2", "present": True, "state": "idle", "debugging": True},
                {"label": "SLOT2", "present": False, "state": "idle", "debugging": False}, None):
    BancoFalso.slot_estado = ocupado
    rc, o, e, arch = correr([])
    check(rc == 1 and "reset" not in BancoFalso.llamadas and arch == [], f"con SLOT2 {ocupado} no debía resetear: {rc} {BancoFalso.llamadas}")
BancoFalso.slot_estado = {"label": "SLOT2", "present": True, "state": "idle", "debugging": False}
rc, o, e, arch = correr(["30"])
check(rc == 1 and BancoFalso.llamadas == [], f"menos de 60 s debía rechazarse sin llamar al banco: {rc} {BancoFalso.llamadas}")
rc, o, e, arch = correr(["abc"])
check(rc == 1 and BancoFalso.llamadas == [], "argumento no numérico debía rechazarse")
rc, o, e, arch = correr([], TESTBENCH_TOKEN=None)
check(rc == 1 and BancoFalso.llamadas == [], f"sin token no debía llamar al banco: {rc} {BancoFalso.llamadas}")
BancoFalso.despues = None
rc, o, e, arch = correr([])
check(rc == 0 and "YA NO APARECE" in correr.texto, "si SLOT2 desaparece tras el reset, el archivo debía avisarlo")
BancoFalso.despues = {"label": "SLOT2", "present": True, "state": "idle", "debugging": False}

# reset que devuelve modo de descarga: código 3
class BancoDescarga(BancoFalso):
    def reset(self):
        BancoFalso.llamadas.append("reset")
        return {"ok": True, "output": ["boot:0x0 (DOWNLOAD(USB/UART0))", "waiting for download"]}

    def monitor(self, s):
        return {"ok": True, "output": []}


ca.Banco = BancoDescarga
BancoDescarga.llamadas = []
os.environ.update({"TESTBENCH_URL": "http://x", "TESTBENCH_TOKEN": "t"})
with tempfile.TemporaryDirectory() as d:
    cwd = os.getcwd(); os.chdir(d)
    try:
        with contextlib.redirect_stdout(io.StringIO()) as o2, contextlib.redirect_stderr(io.StringIO()):
            rc = ca.main(["x"])
    finally:
        os.chdir(cwd)
check(rc == 3 and "MODO DE DESCARGA" in o2.getvalue(), f"modo de descarga: rc={rc}")

if fallos:
    print("FALLA test_capturar_arranque:")
    for x in fallos:
        print("  -", x)
    sys.exit(1)
print("ok test_capturar_arranque")
