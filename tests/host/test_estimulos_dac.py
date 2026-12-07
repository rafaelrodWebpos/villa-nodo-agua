"""estimulos.py contra una API simulada de CR-TB-20 (/api/dac/*): conversión de psi y Vbat a
voltios, canal correcto, y rechazo sin escribir cuando la tensión pasa del max_v del canal o el
canal no está configurado. No toca el banco."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import estimulos as e  # noqa: E402

CANALES = [  # como pi/config/dac.json del fork (13a4036), con el canal 3 libre
    {"channel": 0, "configured": True, "label": "pressure", "max_v": 5.0},
    {"channel": 1, "configured": True, "label": "battery", "max_v": 3.3},
    {"channel": 2, "configured": True, "label": "loop ref", "max_v": 3.3},
    {"channel": 3, "configured": False, "label": "", "max_v": 0.0},
]


class BancoFalso:
    def __init__(self):
        self.escritos, self.resets = [], 0

    def _api_get(self, ruta, timeout=10):
        assert ruta == "/api/dac/status", ruta
        return {"ok": True, "bus": 1, "address": 96, "vdd_v": 5.0, "channels": CANALES}

    def _api_post(self, ruta, cuerpo=None, timeout=10):
        if ruta == "/api/dac/reset":
            self.resets += 1
        else:
            assert ruta == "/api/dac/set", ruta
            self.escritos.append((cuerpo["channel"], cuerpo["volts"]))
        return {"ok": True}


fallos = []


def cerca(a, b, tol=1e-6):
    return abs(a - b) <= tol


def chequear(nombre, cond):
    if not cond:
        fallos.append(nombre)


# conversiones puras (C-HW-28 / FR-PRE-01 y P5)
for psi, v in [(0, 0.5), (72.519, 2.5), (145.038, 4.5), (3.0, 0.583)]:
    chequear(f"presion {psi} psi", cerca(e.presion_a_voltios(psi), v, 1e-3))
for vb, v in [(12.0, 2.0), (12.4, 12.4 / 6), (13.2, 2.2)]:
    chequear(f"vbat {vb} V", cerca(e.vbat_a_voltios(vb), v))

tb = BancoFalso()
e.presion(tb, e.PRE_FONDO_PSI / 2)          # mitad de escala → 2,5 V
e.vbat(tb, 11.9)
e.vref_lazos(tb, 3.3)
e.vref_lazos(tb, 0)
chequear("escritos", tb.escritos == [(0, 2.5), (1, round(11.9 / 6, 4)), (2, 3.3), (2, 0.0)])

# fuera de max_v o de 0: ValueError y nada escrito
for nombre, llamada in [("vref 3,4 V", lambda: e.vref_lazos(tb, 3.4)),
                        ("vbat 20 V (3,33 V en A2)", lambda: e.vbat(tb, 20.0)),
                        ("presion 174 psi (5,3 V)", lambda: e.presion(tb, 174)),
                        ("negativa", lambda: e.dac_volts(tb, 0, -0.1)),
                        ("canal 3 sin configurar", lambda: e.dac_volts(tb, 3, 1.0)),
                        ("canal inexistente", lambda: e.dac_volts(tb, 7, 1.0))]:
    antes = len(tb.escritos)
    try:
        llamada()
        fallos.append(f"{nombre}: no rechazó")
    except ValueError:
        chequear(f"{nombre}: escribió", len(tb.escritos) == antes)

e.dac_reposo(tb)
chequear("reset", tb.resets == 1)

for x in fallos:
    print("FALLO:", x)
print("estimulos-dac:", "FALLA" if fallos else "OK")
sys.exit(1 if fallos else 0)
