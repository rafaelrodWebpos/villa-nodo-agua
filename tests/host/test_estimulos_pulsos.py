"""estimulos.pulsos contra una API simulada de CR-TB-27 (/api/stim/meter, fork PR #8): cuerpo,
límites del banco, verificación del tren (sent, late, errors) y periodos de más de 60 s
partidos en trenes de 1. No toca el banco."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import estimulos as e  # noqa: E402


class Reloj:
    def __init__(self):
        self.t = 1000.0

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += max(s, 0.0)


class BancoFalso:
    """Cada POST arranca un tren; el GET lo da por terminado (con `late`/`errors`/`falta`)."""
    def __init__(self, late=0, errors=0, falta=0):
        self.posts, self.late, self.errors, self.falta, self.n = [], late, errors, falta, 0

    def _api_post(self, ruta, cuerpo=None, timeout=10):
        self.posts.append((ruta, cuerpo, e.time.time()))
        self.n = cuerpo["count"]
        return {"ok": True, "duration_s": cuerpo["count"] * cuerpo["period_ms"] / 1000}

    def _api_get(self, ruta, timeout=10):
        return {"ok": True, "running": False, "count": self.n, "sent": self.n - self.falta,
                "late": self.late, "errors": self.errors, "max_error_ms": 0.4, "tolerance_ms": 2.0}


fallos = []
reloj = Reloj()
e.time.time, e.time.sleep = reloj.time, reloj.sleep


def chequear(nombre, cond):
    if not cond:
        fallos.append(nombre)


def rechaza(nombre, llamada, exc):
    try:
        llamada()
        fallos.append(f"{nombre}: no rechazó")
    except exc:
        pass


tb = BancoFalso()
e.pulsos(tb, 3, 100, 200, rebotes=3, rebote_ms=2)
chequear("cuerpo", tb.posts == [("/api/stim/meter", {"count": 3, "close_ms": 100, "period_ms": 200,
                                                    "bounces": 3, "bounce_ms": 2}, 1000.0)])
for nombre, args, kw in [("0 pulsos", (0, 100, 200), {}), ("1001 pulsos", (1001, 100, 200), {}),
                         ("cierre 2 ms", (1, 2, 200), {}), ("cierre 1001 ms", (1, 1001, 2000), {}),
                         ("no abre", (1, 200, 200), {}), ("6 rebotes", (1, 200, 400), {"rebotes": 6, "rebote_ms": 2}),
                         ("rebote 1 ms", (1, 200, 400), {"rebotes": 1, "rebote_ms": 1}),
                         ("rebotes no caben", (1, 60, 200), {"rebotes": 5, "rebote_ms": 3}),
                         ("más de 1 h", (100, 100, 40000), {}),
                         ("periodo largo sin esperar", (2, 100, 85000), {"esperar": False})]:
    t = BancoFalso()
    rechaza(nombre, lambda a=args, k=kw, t=t: e.pulsos(t, *a, **k), ValueError)
    chequear(f"{nombre}: escribió", t.posts == [])

for nombre, banco in [("late", BancoFalso(late=1)), ("errors", BancoFalso(errors=1)), ("sent", BancoFalso(falta=1))]:
    rechaza(f"tren malo ({nombre})", lambda b=banco: e.pulsos(b, 10, 100, 200), e.BancoPulsosError)

tb = BancoFalso()
fin = e.pulsos(tb, 5, 100, 200, esperar=False)
chequear("sin esperar: hora del final", abs(fin - (reloj.t + 1.0)) < 1e-6)
chequear("verificar_tren ok", e.verificar_tren(tb, 5)["sent"] == 5)
rechaza("verificar_tren con n distinto", lambda: e.verificar_tren(tb, 6), e.BancoPulsosError)

tb = BancoFalso()
t0 = reloj.t
e.pulsos(tb, 7, 100, 85_000)
chequear("periodo 85 s: 7 trenes de 1", [c["count"] for _, c, _ in tb.posts] == [1] * 7)
chequear("periodo 85 s: cada tren cabe en el banco", all(c["period_ms"] <= e.PERIODO_MAX_MS for _, c, _ in tb.posts))
chequear("periodo 85 s: separación del host", [round(t - t0, 3) for _, _, t in tb.posts] == [85.0 * i for i in range(7)])

print("estimulos-pulsos:", "FALLA" if fallos else "OK")
for f in fallos:
    print("  -", f)
sys.exit(1 if fallos else 0)
