"""estimulos.py contra una API simulada de CR-TB-16, 17, 18 (/api/stim/*) y 22
(/api/dut_outputs/changes): rutas, cuerpos, traducciones del FSD (finales, flotador, red) y
rechazo de una ventana de salidas incompleta. No toca el banco."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import estimulos as e  # noqa: E402


class BancoFalso:
    def __init__(self, ventana=None):
        self.posts, self.gets, self.ventana = [], [], ventana or {}

    def _api_get(self, ruta, timeout=10):
        self.gets.append(ruta)
        return {"ok": True, **self.ventana}

    def _api_post(self, ruta, cuerpo=None, timeout=10):
        self.posts.append((ruta, cuerpo))
        return {"ok": True}


fallos = []


def chequear(nombre, cond):
    if not cond:
        fallos.append(nombre)


def rechaza(nombre, llamada, tb, exc=ValueError):
    antes = len(tb.posts)
    try:
        llamada()
        fallos.append(f"{nombre}: no rechazó")
    except exc:
        chequear(f"{nombre}: escribió", len(tb.posts) == antes)


# CR-TB-16: lazos
tb = BancoFalso()
t = e.mojar_sonda(tb, 3)
e.abrir_lazo(tb, 8)
e.secar_sondas(tb)
chequear("mojar devuelve hora", isinstance(t, float))
chequear("lazos", tb.posts == [("/api/stim/loop", {"loop": 3, "state": "mojada"}),
                               ("/api/stim/loop", {"loop": 8, "state": "abierta"})]
         + [("/api/stim/loop", {"loop": n, "state": "seca"}) for n in range(1, 9)])
rechaza("lazo 0", lambda: e.mojar_sonda(tb, 0), tb)
rechaza("lazo 9", lambda: e.abrir_lazo(tb, 9), tb)

# CR-TB-17: finales (FSD: contacto a GND, cerrado = activo)
tb = BancoFalso()
for est in ("abierta", "cerrada", "sigue"):
    e.finales_valvula(tb, est)
L = "/api/stim/limit"
chequear("finales", tb.posts == [
    (L, {"limit": "abierta", "state": "activo"}), (L, {"limit": "cerrada", "state": "cortado"}),
    (L, {"limit": "abierta", "state": "cortado"}), (L, {"limit": "cerrada", "state": "activo"}),
    (L, {"limit": "abierta", "state": "real"}), (L, {"limit": "cerrada", "state": "real"})])
rechaza("final «siguen»", lambda: e.finales_valvula(tb, "siguen"), tb)

# CR-TB-18: flotador (cerrado = hay agua), red (cerrado = presente), botón (pulso)
tb = BancoFalso()
e.flotador(tb, True)
e.flotador(tb, False)
e.red(tb, True)
e.red(tb, False)
e.boton(tb, 3500, esperar=False)
I = "/api/stim/input"
chequear("entradas", tb.posts == [
    (I, {"input": "flotador", "state": "cerrado"}), (I, {"input": "flotador", "state": "abierto"}),
    (I, {"input": "red", "state": "cerrado"}), (I, {"input": "red", "state": "abierto"}),
    ("/api/stim/pulse", {"input": "boton", "ms": 3500})])
e.estimulos_reposo(tb)
chequear("reset", tb.posts[-1] == ("/api/stim/reset", {}))

# CR-TB-22: salidas
tb = BancoFalso({"changes": [{"t": 100.5, "output": "rele", "value": 1},
                             {"t": 101.0, "output": "zumbador", "value": 0}],
                 "dropped": 0, "oldest": 90.0})
out = e.leer_salidas(tb, 100, 102)
chequear("salidas", out == [(100.5, "rele", 1), (101.0, "zumbador", 0)])
chequear("ruta salidas", tb.gets == ["/api/dut_outputs/changes?since=100&until=102"])
tb = BancoFalso({"changes": [], "dropped": 5, "oldest": 150.0})
rechaza("ventana incompleta", lambda: e.leer_salidas(tb, 100, 200), tb, RuntimeError)
tb = BancoFalso({"changes": [], "dropped": 5, "oldest": 50.0})
chequear("descartes viejos no afectan", e.leer_salidas(tb, 100, 200) == [])

for x in fallos:
    print("FALLO:", x)
print("estimulos-es:", "FALLA" if fallos else "OK")
sys.exit(1 if fallos else 0)
