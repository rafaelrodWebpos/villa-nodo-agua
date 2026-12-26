"""tests/bench/operativo.py contra un banco falso: el orden de las llamadas, que en el caso bueno el AP y el
broker quedan ENCENDIDOS, y que en cada falla (sin T11, status no online, aprovisionar que falla) se apaga lo
encendido y se propaga el error. Sin hardware."""
import contextlib
import json
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import operativo as o  # noqa: E402


class Banco:
    def __init__(self):
        self.llamadas = []

    def mqtt_start(self): self.llamadas.append("mqtt_start")
    def mqtt_stop(self): self.llamadas.append("mqtt_stop")
    def ap_start(self, ssid, clave, channel=1): self.llamadas.append(f"ap_start:{channel}")
    def ap_stop(self): self.llamadas.append("ap_stop")
    def serial_reset(self, slot): self.llamadas.append(f"reset:{slot}")


class Caso:
    def __init__(self): self.pasos, self.notas = [], []
    def step(self, t): self.pasos.append(t)
    def note(self, *t): self.notas += list(t)


def aprov_ok(tb, slot, nodo, c, tmp, mqtt_host):
    tb.llamadas.append(f"aprovisionar:{mqtt_host}")
    return "ssid", "clave"


def lineas(ok):
    return lambda tb, slot, t0, pats, timeout: [{"text": o.LINEA_T11 if ok else "otra", "ts": 1}]


def suscr(estado="online", retain=True, vacio=False):
    class S:
        def mensajes(self):
            if vacio:
                return []
            return [{"topic": "sitio1/zona1/agua-x/status", "payload": json.dumps({"estado": estado}), "retain": retain}]

    @contextlib.contextmanager
    def f(tb, filtros, limpiar=()):
        yield S()
    return f


fallos = []


def check(c, m):
    if not c:
        fallos.append(m); print("FALLA:", m)


def corre(aprov=aprov_ok, ok=True, **kw):
    tb, c = Banco(), Caso()
    o.time.sleep = lambda s: None
    try:
        o.dejar_operativo(tb, "SLOT2", "agua-x", c, tempfile.gettempdir(), aprov, lineas(ok), suscr(**kw))
        return tb, None
    except BaseException as e:  # noqa: BLE001
        return tb, e


# 1 · caso bueno: orden y AP + broker encendidos al final (sin ap_stop ni mqtt_stop)
tb, e = corre()
check(e is None, f"caso bueno falló: {e!r}")
check(tb.llamadas == ["aprovisionar:" + o.BROKER_BANCO, "mqtt_start", "reset:SLOT2", "ap_start:1"],
      f"orden de llamadas: {tb.llamadas}")

# 1b · TC-PUB-A7: apuntando al puente no se espera OPERATIVO (el puente lo abre después la prueba), solo la red
import os  # noqa: E402
os.environ["BANCO_MQTT_PORT"] = "18830"
pedidas = []


def con_puente(texto):
    def f(tb, slot, t0, pats, timeout):
        pedidas.append(pats)
        return [{"text": texto, "ts": 1}]
    tb = Banco()
    try:
        o.dejar_operativo(tb, "SLOT2", "agua-x", Caso(), tempfile.gettempdir(), aprov_ok, f, None)
        return tb, None
    except AssertionError as e:
        return tb, e


tb, e = con_puente(o.LINEA_T08)
check(e is None and pedidas == [[o.LINEA_T08]] and "ap_stop" not in tb.llamadas, f"con puente: {e!r} {pedidas} {tb.llamadas}")
tb, e = con_puente("otra")
check(e is not None and tb.llamadas[-2:] == ["ap_stop", "mqtt_stop"], f"con puente y sin red debía fallar y apagar: {e!r}")
del os.environ["BANCO_MQTT_PORT"]

# 2 · sin OPERATIVO: apaga AP y broker y propaga
tb, e = corre(ok=False)
check(isinstance(e, AssertionError), f"sin T11 debía fallar con AssertionError: {e!r}")
check(tb.llamadas[-2:] == ["ap_stop", "mqtt_stop"], f"sin T11 no apagó AP y broker: {tb.llamadas}")

# 3 · status no online, no retenido o ausente: apaga y propaga
for nombre, kw in (("offline", {"estado": "offline"}), ("sin retain", {"retain": False}), ("vacío", {"vacio": True})):
    tb, e = corre(**kw)
    check(isinstance(e, AssertionError), f"status {nombre} debía fallar: {e!r}")
    check(tb.llamadas[-2:] == ["ap_stop", "mqtt_stop"], f"status {nombre}: no apagó: {tb.llamadas}")

# 4 · aprovisionar que falla: no se enciende nada y no se apaga nada (no hay qué apagar)
def aprov_mal(tb, slot, nodo, c, tmp, mqtt_host):
    raise RuntimeError("not done")
tb, e = corre(aprov=aprov_mal)
check(isinstance(e, RuntimeError) and tb.llamadas == [], f"aprovisionar falla: {e!r} {tb.llamadas}")

# 5 · apagar_banco: apaga los dos aunque el primero falle, y avisa
tb = Banco()
def ap_roto(): tb.llamadas.append("ap_stop"); raise OSError("ap")
tb.ap_stop = ap_roto
try:
    o.apagar_banco(tb); check(False, "apagar_banco debía avisar del error del AP")
except RuntimeError:
    pass
check(tb.llamadas == ["ap_stop", "mqtt_stop"], f"apagar_banco: {tb.llamadas}")

print("test_operativo:", "OK" if not fallos else f"{len(fallos)} fallos")
sys.exit(1 if fallos else 0)
