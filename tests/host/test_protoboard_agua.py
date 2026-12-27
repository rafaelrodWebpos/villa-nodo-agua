"""tests/bench/protoboard_agua.py contra una Pi y un nodo simulados (reloj falso): tramas del
MCP4728 y del ADS1115, lectura de pinctrl, MQTT mínimo, conversiones de nivel y del divisor, y los
veredictos de las tres pruebas (salidas, rearme, fase2) con un nodo bueno y con nodos que fallan.
No toca el banco."""
import re
import json
import pathlib
import sys
import types

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import protoboard_agua as pa  # noqa: E402

pa.print = lambda *a, **k: None   # el registro de Banco.nota no ensucia la salida de la CI

fallos = []


def check(cond, que):
    if not cond:
        fallos.append(que)


def cerca(a, b, tol=1e-3):
    return a is not None and abs(a - b) <= tol


# ----------------------------------------------------------------- reloj falso
class Reloj:
    def __init__(self):
        self.ahora = 1000.0

    def monotonic(self):
        return self.ahora

    def sleep(self, dt):
        self.ahora += max(0.0, dt)


# ----------------------------------------------------------------- nodo simulado
class Nodo:
    """El ES32-A visto desde la Pi. `t_rearme_s`: rearma tras ese tiempo con flotador agua y nivel ≥ 30 %.
    Defectos que se pueden inyectar: ignora_nivel, nunca_rearma, in_simultaneos, drv_malo."""

    def __init__(self, reloj, t_rearme_s=120, **defectos):
        self.r, self.t_rearme_s, self.d = reloj, t_rearme_s, defectos
        self.agua, self.v_dac, self.rele, self.desde = False, 0.0, 1, None
        self.in1, self.in2, self.mover_hasta = 0, 0, None
        self.cfg = {"t_rearme_min": 10, "nivel_rearme_pct": 30}
        self.salientes, self.estado_publicado = [], 1

    def _tick(self):
        pct = pa.nivel_pct_de_v(self.v_dac)
        cond = self.agua and (self.d.get("ignora_nivel") or (pct is not None and pct >= 30))
        if not self.agua:
            self.rele, self.desde = 1, None
        elif not cond:
            self.desde = None
        elif self.desde is None:
            self.desde = self.r.ahora
        if cond and self.rele and not self.d.get("nunca_rearma") and self.r.ahora - self.desde >= self.t_rearme_s:
            self.rele = 0

    def niveles(self):
        self._tick()
        if self.rele == 0 and self.estado_publicado != 0:
            self.estado_publicado = 0
            self.salientes.append(("bomba/state", '{"permiso":"permitida"}'))
        elif self.rele == 1:
            self.estado_publicado = 1
        if self.d.get("in_simultaneos"):
            return {23: 1, 24: 1, 25: self.rele}
        if self.mover_hasta is not None and self.r.ahora >= self.mover_hasta:
            self.in1 = self.in2 = 0
        return {23: self.in1, 24: self.in2, 25: self.rele}

    def orden(self, topic, payload):
        """Lo que el firmware haría con las órdenes que usa la prueba (simplificado)."""
        p = json.loads(payload)
        if topic.endswith("config/set"):
            self.cfg[p["param"]] = p["v"]
            if p["param"] == "t_rearme_min":
                self.t_rearme_s = p["v"] * 60
            return [("config/state", json.dumps(self.cfg))]
        acc = p["accion"]
        if acc in ("cerrar", "abrir"):
            self.in1, self.in2 = (1, 0) if acc == "cerrar" else (0, 1)
            self.mover_hasta = self.r.ahora + 5
        elif acc == "rearmar" and self.agua:
            self.rele = 0
        elif acc == "cortar":
            self.rele = 1
        return [("bomba/state", json.dumps({"permiso": "cortada" if self.rele else "permitida"}))]


class Pi:
    """`pinctrl` falso (texto como el de la Pi 4) + bus I²C falso con el MCP4728 y un ADS1115."""

    def __init__(self, nodo, v12=12.0, contacto_invertido=False, dirs=None):
        self.n, self.v12, self.inv = nodo, v12, contacto_invertido
        self.dirs = (pa.MCP4728_DIR, 0x48) if dirs is None else dirs
        self.modo = {}
        self.ads_canal = 0

    # pinctrl
    def run(self, cmd, capture_output, text, timeout):
        assert cmd[0] == "pinctrl", cmd
        if cmd[1] == "set":
            pin = int(cmd[2])
            assert pin not in pa.PINES_PROHIBIDOS, f"tocó BCM {pin}"
            self.modo[pin] = cmd[3:]
            if pin == pa.PIN_FLOT and cmd[3] == "op":
                self.n.agua = cmd[4] == "dl"
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")
        v = self.n.niveles()
        contacto = 1 - v[25] if not self.inv else v[25]           # NO cerrado (0) con la bobina
        v[16] = contacto
        v[26] = 0 if self.n.agua else 1
        lineas = []
        for pin in range(0, 28):
            nivel = "hi" if v.get(pin, 0) else "lo"
            if pin == 26:
                lineas.append(f"{pin}: op dh pd | {nivel} // GPIO{pin} = output")
            else:
                lineas.append(f"{pin}: ip    pd | {nivel} // GPIO{pin} = input")
        return types.SimpleNamespace(returncode=0, stdout="\n".join(lineas) + "\n", stderr="")

    # I²C
    def escribir(self, addr, datos):
        datos = bytes(datos)
        if addr == pa.MCP4728_DIR:
            assert datos[0] & 0xF8 == 0x40, "no es Multi-Write (escribiría la EEPROM)"
            codigo = ((datos[1] & 0x0F) << 8) | datos[2]
            self.n.v_dac = codigo * pa.MCP4728_FS_V * (2 if datos[1] & 0x10 else 1) / 4096
        elif addr == 0x48 and datos[0] == 0x01:
            self.ads_canal = ((datos[1] << 8 | datos[2]) >> 12) & 0x3

    def leer(self, addr, n):
        if addr == 0x48:
            e1, e2 = pa.drv8871_esperado(self.n.in1, self.n.in2)
            if self.n.d.get("drv_malo"):
                e1, e2 = e2, e1
            out = (e1 if self.ads_canal == 0 else e2) * self.v12
            raw = round(out * pa.DIV_BAJA / (pa.DIV_ALTA + pa.DIV_BAJA) / pa.ADS_FS_V * 32768)
            return raw.to_bytes(2, "big", signed=True)
        return b"\x00"

    def responde(self, addr):
        return addr in self.dirs


class MQTTFalso:
    """Lo que Banco usa de MQTT: publicar, bombear, ultimo y msgs (config/state retenido al conectar)."""

    def __init__(self, nodo, base):
        self.n, self.base, self.msgs = nodo, base, []
        self.publicadas = []
        self._entregar([("config/state", json.dumps(nodo.cfg))])

    def _entregar(self, pares):
        for sub, payload in pares:
            self.msgs.append({"t": self.n.r.ahora, "topic": f"{self.base}/{sub}", "payload": payload, "retain": False})

    def publicar(self, topic, payload):
        self.publicadas.append((topic, payload))
        self._entregar(self.n.orden(topic, payload))

    def bombear(self, espera=0.0):
        self.n.r.sleep(espera)
        self._entregar(self.n.salientes)
        self.n.salientes = []

    ultimo = pa.MQTT.ultimo


def correr(prueba, nodo_kw=None, args_extra=(), pi_kw=None, broker=False):
    reloj = Reloj()
    viejo = pa.time
    pa.time = types.SimpleNamespace(monotonic=reloj.monotonic, sleep=reloj.sleep)
    try:
        nodo = Nodo(reloj, **(nodo_kw or {}))
        pi = Pi(nodo, **(pi_kw or {}))
        a = pa.args_parser().parse_args([prueba, *args_extra])
        mq = MQTTFalso(nodo, "s/z/agua-x") if broker else None
        if broker:
            a.base = "s/z/agua-x"
        b = pa.Banco(a, pa.Pines(run=pi.run), pi, mq)
        b.mq = mq
        if prueba == "salidas":
            return pa.prueba_salidas(b), nodo, pi
        if prueba == "rearme":
            return pa.prueba_rearme(b), nodo, pi
        return pa.prueba_fase2(b), nodo, pi
    finally:
        pa.time = viejo


# ----------------------------------------------------------------- piezas
est = pa.parse_pinctrl(" 23: ip    pd | lo // GPIO23 = input\n 25: ip    pd | hi // GPIO25 = input\n"
                       " 26: op dh pd | hi // GPIO26 = output\n")
check(est == {23: ("ip", "pd", 0), 25: ("ip", "pd", 1), 26: ("op", "pd", 1)}, f"parse_pinctrl: {est}")

check(pa.mcp4728_trama("A", 1.0) == bytes([0x40, 0x87, 0xD0]), f"trama A 1,0 V: {pa.mcp4728_trama('A', 1.0).hex()}")
check(pa.mcp4728_trama("C", 0.0) == bytes([0x44, 0x80, 0x00]), "trama C 0 V")
check(pa.mcp4728_trama("A", 2.048) == bytes([0x40, 0x8F, 0xFF]), "2,048 V sigue en ×1 (código 4095)")
_t = pa.mcp4728_trama("A", 3.15)      # 21 mA sobre 150 Ω: ganancia ×2 (bit G = 0x10)
check(_t[1] & 0x10, f"3,15 V debe usar ganancia ×2: {_t.hex()}")
check(abs(((_t[1] & 0x0F) << 8 | _t[2]) * 2.048 * 2 / 4096 - 3.15) < 0.002, f"3,15 V mal codificado: {_t.hex()}")
for malo in (-0.1, 3.3):
    try:
        pa.mcp4728_trama("A", malo)
        fallos.append(f"MCP4728 aceptó {malo} V")
    except ValueError:
        pass

check(pa.ads_config(0) == 0xC383, f"ads_config(0) = {pa.ads_config(0):#x}")
check(pa.ads_config(1) == 0xD383, f"ads_config(1) = {pa.ads_config(1):#x}")
check(cerca(pa.ads_voltios(b"\x40\x00"), 2.048), "ads 0x4000 = 2,048 V")
check(cerca(pa.ads_voltios(b"\xff\xff"), -0.000125), "ads negativo")

check(cerca(pa.nivel_pct_de_v(1.0), 41.667, 0.01), f"1,0 V → {pa.nivel_pct_de_v(1.0)} %")
check(cerca(pa.nivel_pct_de_v(pa.v_para_nivel_pct(25)), 25.0), "25 % ida y vuelta")
check(pa.nivel_pct_de_v(0.0) is None, "0 V debe ser nivel inválido")
check(pa.nivel_pct_de_v(pa.v_para_nivel_pct(25)) < pa.NIVEL_REARME_PCT, "25 % debajo del rearme")
check(cerca(pa.out_de_adc(12 * 10 / 57), 12.0), "divisor 47k/10k")
check(pa.drv8871_esperado(1, 0) == (True, False) and pa.drv8871_esperado(1, 1) == (False, False), "tabla DRV8871")

for p in (17, 18, 22, 27):
    try:
        pa.pin_valido(p)
        fallos.append(f"pin_valido aceptó BCM {p}")
    except ValueError:
        pass
check(pa.pin_valido(16) == 16, "BCM 16 libre")

pq, resto = pa.mqtt_paquetes(pa.mqtt_publish("a/b", '{"x":1}', retain=True) + b"\x30")
check(len(pq) == 1 and resto == b"\x30", f"mqtt_paquetes: {pq} {resto}")
check(pa.mqtt_decodificar_publish(pq[0][1], pq[0][2]) == ("a/b", '{"x":1}', True), "PUBLISH ida y vuelta")
largo = "x" * 300
pq, _ = pa.mqtt_paquetes(pa.mqtt_publish("t", largo))
check(pa.mqtt_decodificar_publish(pq[0][1], pq[0][2])[1] == largo, "longitud de 2 bytes")
check(pa.mqtt_connect("c")[0] == 0x10 and pa.mqtt_subscribe(1, "a/#")[0] == 0x82, "CONNECT/SUBSCRIBE")

check(pa.veredicto_rearme(1120.5, 1000, 120) is None, "rearme a tiempo")
check("antes" in (pa.veredicto_rearme(1100, 1000, 120) or ""), "rearme temprano")
check("no bajó" in (pa.veredicto_rearme(None, 1000, 120) or ""), "sin rearme")
check("después" in (pa.veredicto_rearme(1200, 1000, 120) or ""), "rearme tarde")

m = [{"t": i, "in1": 1 if 2 <= i <= 4 else 0, "in2": 0, "rele": 1, "contacto": 0,
      "v1": 12.0 if 2 <= i <= 4 else 0.0, "v2": 0.0} for i in range(7)]
m[2]["v1"] = 0.0                                     # transición: se descarta
f, cob = pa.fallos_fase2(m, 12.0)
check(not f and ("in", 1, 0) in cob, f"fase2 buena: {f} {cob}")
m[3]["v1"] = 6.0
f, _ = pa.fallos_fase2(m, 12.0)
check(any("OUT1" in x for x in f), "OUT1 a medias debe fallar")

# ----------------------------------------------------------------- pruebas completas simuladas
f, nodo, pi = correr("salidas")
check(f == [], f"salidas con nodo bueno: {f}")
check(pi.modo.get(23) == ["ip", "pd"], f"IN1 no quedó en ip pd: {pi.modo.get(23)}")
pa.Pines(run=pi.run).reposo()                         # lo que main() hace al terminar
check(pi.modo.get(26) == ["ip", "pn"], f"el flotador (26) no quedó en ip pn sin pull (13-dic): {pi.modo.get(26)}")
check(all(pi.modo.get(p) == ["ip", "pd"] for p in (23, 24, 25)), f"23–25 no quedaron en ip pd: {[pi.modo.get(p) for p in (23, 24, 25)]}")
f, *_ = correr("salidas", {"in_simultaneos": True, "t_rearme_s": 9999})
check(any("C-HW-22" in x for x in f), "IN1 e IN2 a la vez debe fallar")
f, *_ = correr("salidas", {"ignora_nivel": True, "t_rearme_s": 5})
check(any("RELÉ=0" in x for x in f), "rearme sin nivel válido debe fallar")

(t, f), nodo, pi = correr("rearme", {"t_rearme_s": 120}, ["--t-rearme-min", "2"])
check(t == 2 and f == [], f"rearme con nodo bueno: {t} {f}")
check(cerca(nodo.v_dac, 0.0), "el DAC no volvió a 0 V")
(t, f), *_ = correr("rearme", {"t_rearme_s": 120, "ignora_nivel": True}, ["--t-rearme-min", "2"])
check(any("RELÉ=0" in x for x in f), f"rearme con nivel bajo debe fallar: {f}")
(t, f), *_ = correr("rearme", {"t_rearme_s": 120, "nunca_rearma": True}, ["--t-rearme-min", "2"])
check(any("no bajó" in x for x in f), f"sin rearme debe fallar: {f}")
(t, f), *_ = correr("rearme", {"t_rearme_s": 30}, ["--t-rearme-min", "2"])
check(any("antes" in x for x in f), f"rearme temprano debe fallar: {f}")

f, nodo, pi = correr("fase2")
check(f == [], f"fase2 sin broker, nodo bueno: {f}")
f, *_ = correr("fase2", pi_kw={"contacto_invertido": True})
check(any("contacto" in x for x in f), "contacto invertido debe fallar")
f, *_ = correr("fase2", args_extra=["--contacto-invertido"], pi_kw={"contacto_invertido": True})
check(f == [], f"--contacto-invertido con módulo en L: {f}")
f, *_ = correr("fase2", args_extra=["--pin-contacto", "25"])
check(f and "23–26" in f[0], f"contacto en 25 debe rechazarse: {f}")
try:
    correr("fase2", args_extra=["--pin-contacto", "17"])
    fallos.append("contacto en BCM 17 aceptado")
except ValueError:
    pass

(t, f), nodo, pi = correr("rearme", {"t_rearme_s": 600}, broker=True)
check(t == 2 and f == [], f"rearme con broker: {t} {f}")
check(nodo.cfg["t_rearme_min"] == 10, f"t_rearme_min no se devolvió a 10: {nodo.cfg}")
f, nodo, pi = correr("fase2", broker=True)
check(f == [], f"fase2 con broker, nodo bueno: {f}")
f, *_ = correr("fase2", {"drv_malo": True}, broker=True)
check(any("OUT1" in x for x in f), f"DRV con salidas cruzadas debe fallar: {f}")
# Azul-1 sin mover al bus de la Pi, o los dos buses unidos (dos maestros): no se mide
f, *_ = correr("fase2", pi_kw={"dirs": (pa.MCP4728_DIR,)})
check(f and "Azul-1" in f[0] and "0x48" in f[0], f"fase2 sin Azul-1 en la Pi: {f}")
f, *_ = correr("fase2", pi_kw={"dirs": (pa.MCP4728_DIR, 0x48, 0x49, 0x4A)})
check(f and "unidos" in f[0] and "0x49" in f[0] and "0x4a" in f[0], f"fase2 con buses unidos: {f}")
# main de la fase 2: imprime los pasos de ida y de vuelta (sin tty no espera Enter)
check("SLOT2" in pa.PASOS_FASE2_IDA and "47" in pa.PASOS_FASE2_IDA and "APAGADA" in pa.PASOS_FASE2_IDA,
      "pasos de ida de la fase 2 incompletos")
check("ack=0x48,0x49,0x4a" in pa.PASOS_FASE2_VUELTA, "pasos de vuelta sin la comprobación del scan")
check(pa.args_parser().parse_args(["fase2", "--cables-listos"]).cables_listos, "--cables-listos")

# ----------------------------------------------------------------- medidor DAE
def traza(cierres_ms, abierto_ms, n, rebotes=0, rebote_ms=3):
    """n cierres de `cierres_ms` cada uno con `abierto_ms` entre ellos; rebotes en cada flanco."""
    fl, t = [(0.0, False)], 200.0
    for _ in range(n):
        for _ in range(rebotes):
            fl += [(t, True), (t + rebote_ms, False)]
            t += 2 * rebote_ms
        fl.append((t, True))
        t += cierres_ms
        for _ in range(rebotes):
            fl += [(t, False), (t + rebote_ms, True)]
            t += 2 * rebote_ms
        fl.append((t, False))
        t += abierto_ms
    return fl, t + 200


fl, fin = traza(60, 60, 10)
check(pa.pulsos_fsd(fl, fin) == 10, f"60/60 ms: {pa.pulsos_fsd(fl, fin)}")
fl, fin = traza(40, 200, 5)
check(pa.pulsos_fsd(fl, fin) == 0, "cierres de 40 ms no cuentan")
fl, fin = traza(150, 300, 8, rebotes=5)
check(pa.pulsos_fsd(fl, fin) == 8, f"rebotes de 3 ms: {pa.pulsos_fsd(fl, fin)}")
res = pa.resumen_dae(fl, fin)
check(res["cierres"] == 8 and res["rebotes"] > 0 and res["cierre_min_ms"] >= 150, f"resumen con rebotes: {res}")
f, a = pa.veredicto_dae(res, 8, 8)
check(not f and not a, f"DAE bueno: {f} {a}")
fl, fin = traza(70, 300, 4)
f, a = pa.veredicto_dae(pa.resumen_dae(fl, fin), 4, 4)
check(not f and a, "cierre de 70 ms: aviso, no falla")
fl, fin = traza(45, 300, 4)
f, _ = pa.veredicto_dae(pa.resumen_dae(fl, fin), 0, 0)
check(any("< 50 ms" in x for x in f), "cierre de 45 ms debe fallar")
f, _ = pa.veredicto_dae(res, 8, 7)
check(any("contó 7" in x for x in f), "nodo con un pulso de menos debe fallar")


class LectorFalso:
    def __init__(self, reloj, fl, pin):
        self.r, self.fl, self.pin, self.t0 = reloj, fl, pin, reloj.ahora

    def nivel(self, pin):
        assert pin == self.pin
        t = (self.r.ahora - self.t0) * 1000
        c = [x for x in self.fl if x[0] <= t][-1][1]
        return 0 if c else 1


reloj = Reloj()
viejo = pa.time
pa.time = types.SimpleNamespace(monotonic=reloj.monotonic, sleep=reloj.sleep)
try:
    fl, fin = traza(150, 300, 6, rebotes=2)
    cap, fin_c = pa.capturar(LectorFalso(reloj, fl, 6), 6, fin / 1000, paso_s=0.0005)
    check(pa.pulsos_fsd(cap, fin_c) == 6, f"captura con reloj falso: {pa.pulsos_fsd(cap, fin_c)}")

    nodo = Nodo(reloj)
    pi = Pi(nodo)
    a = pa.args_parser().parse_args(["dae", "--segundos", str(fin / 1000), "--galones", "6"])
    a.base = "s/z/agua-x"
    mq = MQTTFalso(nodo, a.base)
    cuenta = {"n": 100}

    def bombear(espera=0.0):
        reloj.sleep(espera)
        mq._entregar([("medidor", json.dumps({"pulsos": cuenta["n"]}))])
    mq.bombear = bombear
    b = pa.Banco(a, pa.Pines(run=pi.run), pi, mq)
    lect = LectorFalso(reloj, fl, 6)
    orig = pa.capturar

    def capturar_y_contar(*args, **kw):
        lect.t0 = reloj.ahora
        r = orig(*args, **kw)
        cuenta["n"] += 6
        return r
    pa.capturar = capturar_y_contar
    f, res = pa.prueba_dae(b, lector=lect)
    pa.capturar = orig
    check(f == [] and res["cierres"] == 6, f"prueba_dae con nodo bueno: {f} {res}")
    check(pi.modo.get(6) == ["ip", "pn"], f"BCM 6 no quedó en ip pn: {pi.modo.get(6)}")
finally:
    pa.time = viejo

# ------------------------------------------------- PINGREQ: keepalive 60 s, mosquitto corta a los 90 s sin él
class SocketCaptura:
    def __init__(self):
        self.enviado = []

    def sendall(self, b):
        self.enviado.append(bytes(b))

    def settimeout(self, t):
        pass

    def recv(self, n):
        raise pa.socket.timeout()


_rel = Reloj()
_viejo_t = pa.time
pa.time = types.SimpleNamespace(monotonic=_rel.monotonic, sleep=_rel.sleep)
try:
    _m = pa.MQTT.__new__(pa.MQTT)
    _m.s, _m.buf, _m.msgs, _m.pid = SocketCaptura(), b"", [], 1
    _m.ping_cada, _m.ultimo_envio = 20.0, pa.time.monotonic()
    for _ in range(200):                      # 100 s de bombear(0.5) sin otro tráfico
        _rel.sleep(0.5)
        _m.bombear(0.5)
    _pings = [x for x in _m.s.enviado if x == b"\xc0\x00"]
    check(len(_pings) >= 4, f"bombear 100 s mandó {len(_pings)} PINGREQ (esperaba >= 4: sin ellos el broker corta a los 90 s)")
    _m.s.enviado.clear()
    _m.publicar("t", "x")
    _m.bombear(0.0)
    check(b"\xc0\x00" not in _m.s.enviado, "mandó PINGREQ recién publicado (el tráfico ya mantiene vivo el enlace)")
finally:
    pa.time = _viejo_t


# ------------------------------------------- TC-VAL-B2 (final perdido, causas batería y sondas): veredicto y corrida con un nodo falso
def _escenario(t_cierre=90.0, cp="sondas", extra_fv=False, motor_antes=None, ambos=False):
    """Muestras/eventos/estados de un nodo que pierde el final en t=100 s (reloj de la Pi)."""
    P = 100.0
    mu = []
    t = P
    while t < P + 260:
        rel = t - P
        in1 = (t_cierre <= rel < t_cierre + 30) or (t_cierre + 31 <= rel < t_cierre + 61) or (ambos and 200 <= rel < 201)
        if motor_antes is not None and motor_antes <= rel < motor_antes + 1:
            in1 = True
        mu.append({"t": t, "in1": int(in1), "in2": int(ambos and rel > 200 and rel < 201)})
        t += 0.1
    ev = [(P, "movimiento_manual"), (P + 12, "falla_adc"), (P + t_cierre + 30, "falla_valvula"), (P + t_cierre + 61, "falla_valvula")]
    if extra_fv:
        ev.append((P + t_cierre + 92, "falla_valvula"))
    es = [(P + 0.1, "desconocida", "ninguno"), (P + t_cierre, "cerrando", cp), (P + t_cierre + 30, "falla", cp)]
    return mu, ev, es, P, P + 12


_mu, _ev, _es, _P, _C = _escenario()
check(pa.veredicto_final_perdido(_mu, _ev, _es, _P, _C) == [], f"final perdido bueno: {pa.veredicto_final_perdido(_mu, _ev, _es, _P, _C)}")
_n = lambda **kw: pa.veredicto_final_perdido(*_escenario(**kw)[:3], _P, _C)
check(any("90 s" in x or "subió a los" in x for x in _n(t_cierre=70.0)), "cierre a los 70 s no se detectó")
check(any("subió a los" in x for x in _n(t_cierre=120.0)), "cierre a los 120 s no se detectó")
check(any("subió a los" in x for x in _n(t_cierre=91.5)), "cierre a 91,5 s (fuera de ±1 s) no se detectó")
check(_n(t_cierre=90.8) == [], "cierre a 90,8 s (dentro del margen) debía pasar")
check(any("cerrada_por" in x for x in _n(cp="bateria")), "cerrada_por bateria no se detectó")
check(any("bucle" in x for x in _n(extra_fv=True)), "tercer falla_valvula (bucle) no se detectó")
check(any("se movió" in x for x in _n(motor_antes=30.0)), "motor movido antes de los 90 s no se detectó")
check(any("a la vez" in x for x in _n(ambos=True)), "IN1 e IN2 a la vez no se detectó")
check(any("no cerró" in x for x in pa.veredicto_final_perdido(
    [dict(m, in1=0) for m in _mu], _ev, _es, _P, _C)), "válvula que nunca cierra no se detectó")


# V15 (ventana): «desconocida» que llega hasta 1 s antes del evento cuenta; 2 s antes o 6 s después, no
def _v15(dt):
    mu, ev, es, P, C = _escenario()
    es = [(P + dt, "desconocida", "ninguno")] + es[1:]
    return any("V15" in x for x in pa.veredicto_final_perdido(mu, ev, es, P, C))


check(not _v15(-0.05), "desconocida 50 ms antes del evento debía contar (V15)")
check(not _v15(0.0) and not _v15(4.9), "desconocida en t0 o a 4,9 s debía contar (V15)")
check(_v15(6.0), "desconocida a 6 s no debía contar (V15)")
_ev_l = pa.lineas_evidencia_fp(50.0, 100.0, _mu[:5] + [dict(_mu[0], t=101.0, in1=1)],
                               [(100.2, "movimiento_manual", 0.2)], [(99.9, "desconocida", "ninguno")])
check(any("desconocida" in x and "-0.100" in x for x in _ev_l), f"evidencia no trae el estado con su desfase: {_ev_l}")
check(any("edad_s=0.2" in x for x in _ev_l) and any("IN1=1 IN2=0" in x for x in _ev_l), f"evidencia sin edad_s o sin el flanco de IN1: {_ev_l}")


class _PinesFP:
    def __init__(self, reloj, fp):
        self.reloj, self.fp = reloj, fp

    def entrada(self, p, pull):
        pass

    def leer(self, pines):
        rel = self.reloj.ahora - self.fp.t_perdida if self.fp.t_perdida else -1
        in1 = 1 if (self.fp.cierre <= rel < self.fp.cierre + 30 or self.fp.cierre + 31 <= rel < self.fp.cierre + 61) else 0
        return {pa.PIN_IN1: in1, pa.PIN_IN2: 0, pa.PIN_RELE: 0}


# Lo que el nodo real rechaza (components/ordenes, configuracion.c, FR-ORD-05): ningún nodo de mentira lo acepta.
_CFG_C = (pathlib.Path(__file__).resolve().parents[2] / "components/configuracion/configuracion.c").read_text()
_PARAMS = {n: (tipo, float(lo), float(hi)) for n, tipo, lo, hi in re.findall(
    r'\{ "(\w+)",\s+CFG_(\w+),\s*[\d.]+,\s*([\d.]+),\s*([\d.]+) \}', _CFG_C)}
_ACCIONES = {"valvula/set": ("cerrar", "abrir", "ejercicio", "posponer_ejercicio"), "medidor/set": ("rearmar_consumo",),
             "bomba/set": ("cortar", "permitir", "rearmar")}
RECHAZADAS = []


def rechazo_nodo(nodo, topic, payload):
    """True si el nodo real no la ejecutaría; queda anotada en RECHAZADAS."""
    sub, d = "/".join(topic.split("/")[-2:]), json.loads(payload)
    motivo, limitada = None, False
    if sub == "config/set":
        tipo, lo, hi = _PARAMS.get(d.get("param"), (None, 0, 0))
        v = d.get("v")
        if set(d) != {"param", "v"} or isinstance(v, str):
            motivo = "payload"
        elif tipo is None:
            motivo = "desconocido"
        elif isinstance(v, bool) != (tipo == "BOOL") or (tipo == "ENTERO" and v != int(v)):
            motivo = "tipo"
        elif not lo <= v <= hi:
            motivo = "rango"
        limitada = True
    elif sub in _ACCIONES:
        if d.get("accion") not in _ACCIONES[sub] or set(d) - {"accion", "motivo"}:
            motivo = "accion"
        limitada = d.get("accion") in ("abrir", "ejercicio", "rearmar", "permitir", "rearmar_consumo")
    else:
        motivo = "tópico"
    if not motivo and limitada:
        if nodo.reloj.ahora - getattr(nodo, "t_admitida", -1e9) < 10:
            motivo = "ocupado"
        else:
            nodo.t_admitida = nodo.reloj.ahora
    if motivo:
        RECHAZADAS.append((sub, payload, motivo))
    return motivo is not None


class _MqttFP:
    """Nodo falso detrás del broker: la batería y las sondas salen de lo que la Pi puso en los canales B y D del DAC.
    `mano_s` = cuándo saca el operador el cable de IO6, contado desde LISTO. `cable_d` False = el cable de D no hace contacto;
    `pegadas` = las sondas no vuelven a «seca»; `falla_s` = cuánto tarda la falla (FR-SON-02: 5 s)."""

    def __init__(self, reloj, base="b/z/n", cierre=90.0, causa="bateria", mano_s=20.0, obedece=True, casa=False, bus=None,
                 cp=None, cable_d=True, pegadas=False, falla_s=5.0, cable_se_suelta=False):
        self.reloj, self.base, self.cierre, self.causa, self.bus = reloj, base, cierre, causa, bus
        self.mano_s, self.mano, self.obedece, self.cp = mano_s, None, obedece, cp or causa
        self.cable_d, self.pegadas, self.falla_s, self.suelta = cable_d, pegadas, falla_s, cable_se_suelta
        self.msgs, self.t_perdida, self.hechos, self.bat, self.t_config, self.t_corto = [], None, set(), None, [], None
        self.fallas = []
        self.config = {"casa_cerrada": casa}
        self._pub("config/state", dict(self.config), True)
        self.msgs[0]["t"] = 0.0
        self._pub("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno"}, True)
        self._sondas("seca")

    def _sondas(self, estado):
        for n in range(1, 9):
            self._pub(f"fuga/{n}", {"estado": estado}, True)

    def _pub(self, sub, obj, retain=False):
        self.msgs.append({"t": self.reloj.ahora, "topic": f"{self.base}/{sub}",
                          "payload": json.dumps(obj) if not isinstance(obj, str) else obj, "retain": retain})

    def listo(self):
        self.mano = self.reloj.ahora + self.mano_s

    def bombear(self, espera=0.0):
        self.reloj.sleep(espera)
        r = self.reloj.ahora
        vb = self.bus.v_b * 6 if self.bus else 0
        bat = "ok" if vb >= 12.4 else "critica" if vb < 12.0 else "baja"
        if bat != self.bat and (self.obedece or self.bat is None):
            self.bat = bat
            self._pub("bateria", {"v": vb, "estado": bat}, True)
            self._pub("red", "ausente", True)
        corto = bool(self.bus and self.bus.v_d == 0.0 and self.cable_d and not (self.suelta and self.mano))
        if corto and self.t_corto is None:
            self.t_corto = r
            self._sondas("corto")
        if not corto and self.t_corto is not None and not self.pegadas:
            self.t_corto = None
            self._sondas("seca")
        if corto and r - self.t_corto >= self.falla_s and self.t_corto not in self.fallas:
            self.fallas.append(self.t_corto)
            for n in range(1, 9):
                self._pub("evento", {"tipo": "falla_sonda", "sonda": n, "clase": "corto", "edad_s": 0})
        if self.t_perdida is None and self.mano is not None and r >= self.mano:
            self.t_perdida = r
            self._pub("evento", {"tipo": "movimiento_manual", "edad_s": 0})
            self._pub("valvula/state", {"estado": "desconocida", "cerrada_por": "ninguno"}, True)
        if self.t_perdida:
            for clave, dt, sub, obj in (("cierra", self.cierre, "valvula/state", {"estado": "cerrando", "cerrada_por": self.cp}),
                                        ("fv1", self.cierre + 30, "evento", {"tipo": "falla_valvula", "edad_s": 0}),
                                        ("fv1e", self.cierre + 30.1, "valvula/state", {"estado": "falla", "cerrada_por": self.cp}),
                                        ("fv2", self.cierre + 61, "evento", {"tipo": "falla_valvula", "edad_s": 0})):
                if clave not in self.hechos and r - self.t_perdida >= dt:
                    self.hechos.add(clave)
                    self._pub(sub, obj, sub != "evento")

    def publicar(self, topic, payload):
        if rechazo_nodo(self, topic, payload):
            return
        d = json.loads(payload)
        if topic.endswith("config/set"):
            self.config[d["param"]] = d["v"]
            self.t_config.append((self.reloj.ahora, d["v"]))
            self._pub("config/state", dict(self.config), True)

    def ultimo(self, topic, desde=0.0):
        m = [x for x in self.msgs if x["topic"] == topic and x["t"] >= desde]
        return json.loads(m[-1]["payload"]) if m else None


class _BusFP:
    """MCP4728 falso: guarda la tensión del canal B (Multi-Write, ganancia ×1 o ×2)."""

    def __init__(self):
        self.v_b, self.v_d, self.d, self.reloj = 0.0, None, [], None    # v_d None = canal D apagado
        self.escrituras, self.voltios = [], []

    def responde(self, addr):
        return addr == pa.MCP4728_DIR

    def escribir(self, addr, datos):
        d = bytes(datos)
        self.escrituras.append(d)
        if d[0] & 0xFE == 0x42:
            self.v_b = (((d[1] & 0x0F) << 8) | d[2]) * pa.MCP4728_FS_V * (2 if d[1] & 0x10 else 1) / 4096
            self.voltios.append(self.v_b)
        if d[0] & 0xFE == 0x46:
            self.v_d = None if d[1] & 0x60 else float((d[1] & 0x0F) << 8 | d[2])
            self.d.append((self.reloj.ahora if self.reloj else 0, self.v_d))


def _correr_fp(causa="bateria", con_bus=True, **kw):
    rel = Reloj()
    rel.ahora = 1000.0
    viejo = pa.time
    pa.time = types.SimpleNamespace(monotonic=rel.monotonic, sleep=rel.sleep)
    try:
        bus = _BusFP() if con_bus else None
        if bus:
            bus.reloj = rel
        mq = _MqttFP(rel, bus=bus, causa=causa, **kw)
        pines = _PinesFP(rel, mq)
        b = pa.Banco(types.SimpleNamespace(base=mq.base, pin_contacto=16, vbat_dac="B", vbat_v=12.8, dac_addr=pa.MCP4728_DIR,
                                           i2c="/dev/i2c-1", causa=causa), pines, bus, mq)
        dicho = []
        def _imprime(*x, **k):
            dicho.append(" ".join(map(str, x)))
            if x == ("LISTO-PARA-LAS-MANOS",):
                mq.listo()
        pa.print = _imprime
        return pa.prueba_final_perdido(b), mq, bus, dicho
    finally:
        pa.print = lambda *a, **k: None
        pa.time = viejo


_notas = []
pa.anotar_firmware(types.SimpleNamespace(mqtt=None, nota=_notas.append))
check("NO LEÍDO" in _notas[-1], f"sin broker la versión debía quedar como no leída: {_notas}")
_mq = _MqttFP(Reloj())
_mq._pub("status", {"estado": "online", "fw": "1.2.3"}, True)
pa.anotar_firmware(types.SimpleNamespace(mqtt=_mq, base=_mq.base, nota=_notas.append))
check("1.2.3" in _notas[-1], f"no anotó la versión del status: {_notas}")

# vbat_leida: antes de pedir manos, el nodo lee la batería que el banco pone (con un desfase de cable flojo, no pasa)
for _lee, _pasa in ((12.81, True), (16.01, False), (12.4, False)):
    _rel = Reloj()
    _mq = _MqttFP(_rel)
    _viejo, pa.time = pa.time, types.SimpleNamespace(monotonic=_rel.monotonic, sleep=_rel.sleep)
    try:
        _mq.bombear = lambda espera=0.0, _r=_rel, _m=_mq, _v=_lee: (_r.sleep(espera or 0.5), _m._pub("bateria", {"v": _v}, True))
        _b = pa.Banco(types.SimpleNamespace(base=_mq.base, vbat_dac="B", vbat_v=12.8, dac_addr=pa.MCP4728_DIR,
                                            i2c="/dev/i2c-1"), None, _BusFP(), _mq)
        _b.bus.reloj = _rel
        _t, _f = pa.prueba_vbat_leida(_b)
    finally:
        pa.time = _viejo
    check(_t is True and (_f == []) is _pasa, f"vbat_leida con {_lee} V: {_t} {_f}")

for _c in ("bateria", "sondas"):
    (_r, _f), _m, _bus, _out = _correr_fp(_c)
    check(_r is True and _f == [], f"final perdido, causa {_c}: {_r} {_f}")
    check(_m.config["casa_cerrada"] is False, f"{_c}: no devolvió casa_cerrada a 0 al terminar")
    check("LISTO-PARA-LAS-MANOS" in _out, f"{_c}: no avisó que ya se podía hacer el paso")
    (_r, _f), _m, _, _ = _correr_fp(_c, mano_s=5000.0)           # la mano tarda más de una hora: no hay tope
    check(_r is True and _f == [], f"{_c}: con la mano muy tardía: {_r} {_f}")
    (_r, _f), _, _, _ = _correr_fp(_c, cierre=60.0)
    check(_r is True and any("subió a los" in x for x in _f), f"{_c}: cierre a 60 s no falló: {_f}")
    (_r, _f), _, _, _ = _correr_fp(_c, cp="fuga")
    check(_r is True and any("cerrada_por" in x for x in _f), f"{_c}: cerrar por otra causa no falló: {_f}")
check(any(abs(d - 11.5 / 6) < 0.002 for d in _correr_fp()[2].voltios), "la batería crítica no se puso en el canal B")
# sondas: el canal D las pone en corto a los 10 s de la pérdida; antes se comprueba el cable con la casa abierta
(_r, _f), _m, _bus, _out = _correr_fp("sondas")
_t0d = [t for t, v in _bus.d if v == 0.0]
check(len(_t0d) == 2 and 10 <= _t0d[1] - _m.t_perdida <= 11, f"canal D a destiempo: {_t0d} pérdida {_m.t_perdida}")
check(_bus.d[-1][1] is None, "el canal D no quedó apagado al terminar")
_casa = dict((v, t) for t, v in reversed(_m.t_config))
check([v for _, v in _m.t_config][:2] == [0, 1] and _casa[0] < _t0d[0] < _casa[1] < _m.t_perdida, f"la casa debía estar abierta al probar el cable: {_m.t_config}")
(_r, _f), _m, _bus, _out = _correr_fp("sondas", cable_d=False)
check(_r is None and "columna 24" in _f[0] and _m.mano is None and _bus.d[-1][1] is None, f"sin el cable de D no se piden manos: {_r} {_f}")
(_r, _f), _m, _, _ = _correr_fp("sondas", pegadas=True)
check(_r is None and "no volvieron" in _f[0] and _m.mano is None, f"sondas que no vuelven: {_f}")
(_r, _f), _, _, _ = _correr_fp("sondas", falla_s=12.0)             # más lento que lo normal: todavía mide
check(_r is True and _f == [], f"falla de sonda lenta: {_r} {_f}")
(_r, _f), _m, _, _ = _correr_fp("sondas", casa=True)
check(_r is True and _m.config["casa_cerrada"] is True, f"casa cerrada de antes: no se devolvió: {_m.t_config}")
(_r, _f), _, _, _ = _correr_fp("sondas", cable_se_suelta=True)
check(_r is None and "no llegó en 60 s" in _f[0], f"cable de D suelto después: {_r} {_f}")
(_r, _f), _, _, _ = _correr_fp("bateria", obedece=False)
check(_r is None and "no llegó en 60 s" in _f[0], f"batería que no baja: {_r} {_f}")


# TC-VAL-B2 (b): el cable de IO6 sale y vuelve; con la válvula puesta a mano ninguna causa mueve el motor
class _MqttPal(_MqttFP):
    """`cierra`: el nodo (mal) cierra con esa causa. `ve_motor` False: la Pi no ve IN1. `sin_vis`: firmware sin `visibilidad`."""

    def __init__(self, *x, cierra=None, ve_motor=True, sin_vis=False, vuelve_s=700.0, falla_a_medias=False,
                 pierde_estado=False, **k):
        self.falla_a_medias, self.pierde_estado = falla_a_medias, pierde_estado
        self.cierra, self.ve_motor, self.sin_vis, self.vuelve_s, self.in1, self.t_vuelve, self.ciega = cierra, ve_motor, sin_vis, vuelve_s, 0, None, None
        self.t_causa, self.ordenes = None, []
        super().__init__(*x, cierre=1e12, **k)

    def bombear(self, espera=0.0):
        super().bombear(espera)
        r = self.reloj.ahora
        if self.falla_a_medias and self.t_vuelve and self.t_corto and r > self.t_corto + 40:
            self.cable_d = False                                   # el cable de D se suelta con la medida en marcha
        if self.pierde_estado and self.t_vuelve and self.bat == "critica":
            self.pierde_estado = False
            self._pub("valvula/state", {"estado": "desconocida", "cerrada_por": "ninguno"}, True)
        if self.t_perdida and self.t_vuelve is None and r >= self.t_perdida + self.vuelve_s:
            self.t_vuelve = r
            self._pub("evento", {"tipo": "movimiento_manual", "edad_s": 0})
            self._pub("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno"}, True)
        ciega = self.t_corto in self.fallas and self.t_corto is not None and self.config["casa_cerrada"]
        if ciega != self.ciega and not self.sin_vis:
            self.ciega = ciega
            self._pub("visibilidad", {"ciego": ciega}, True)
        activa = "bateria" if self.bat == "critica" else "sondas" if ciega else None
        if self.t_vuelve and activa and activa == self.cierra and not self.in1:
            self.in1 = 1
            self._pub("valvula/state", {"estado": "cerrando", "cerrada_por": activa}, True)

    def publicar(self, topic, payload):
        if topic.endswith("valvula/set"):
            if rechazo_nodo(self, topic, payload):
                return
            self.ordenes.append((self.reloj.ahora, payload))
            self.in1 = 1
            return
        super().publicar(topic, payload)


def _correr_pal(**kw):
    rel = Reloj()
    rel.ahora = 1000.0
    viejo = pa.time
    pa.time = types.SimpleNamespace(monotonic=rel.monotonic, sleep=rel.sleep)
    try:
        bus = _BusFP()
        bus.reloj = rel
        mq = _MqttPal(rel, bus=bus, **kw)
        pines = _PinesFP(rel, mq)
        leer = pines.leer
        pines.leer = lambda p: {**leer(p), pa.PIN_IN1: mq.in1 if mq.ve_motor else 0}
        b = pa.Banco(types.SimpleNamespace(base=mq.base, pin_contacto=16, vbat_dac="B", vbat_v=12.8, dac_addr=pa.MCP4728_DIR,
                                           i2c="/dev/i2c-1"), pines, bus, mq)
        pa.print = lambda *x, **k: mq.listo() if x == ("LISTO-PARA-LAS-MANOS",) else None
        r = pa.prueba_palanca(b)
        check(bus.d[-1][1] is None and mq.config["casa_cerrada"] is bool(kw.get("casa")), f"palanca {kw}: canal D o casa sin devolver")
        return r, mq, bus
    finally:
        pa.print = lambda *a, **k: None
        pa.time = viejo


for _kw in ({}, {"casa": True}, {"mano_s": 4000.0, "vuelve_s": 5000.0}):
    (_r, _f), _m, _bus = _correr_pal(**_kw)
    check(_r is True and _f == [], f"palanca {_kw}: {_r} {_f}")
    _d0 = [t for t, v in _bus.d if v == 0.0]
    check(len(_d0) == 2 and _d0[1] > _m.t_vuelve + 100 and _m.ordenes and json.loads(_m.ordenes[0][1])["accion"] == "cerrar"
          and _m.ordenes[0][0] - _d0[1] >= 105, f"palanca {_kw}: causas a destiempo {_d0} {_m.t_vuelve} {_m.ordenes}")
for _c, _t in (("bateria", "batería"), ("sondas", "sondas")):
    (_r, _f), _, _ = _correr_pal(cierra=_c)
    check(_r is True and any(_t in x and "motor se movió" in x for x in _f), f"palanca: cerrar por {_c} debía fallar: {_r} {_f}")
(_r, _f), _, _ = _correr_pal(pierde_estado=True)
check(_r is True and any("debía seguir «abierta»" in x for x in _f), f"palanca: perder «abierta» debía fallar: {_r} {_f}")
for _kw, _t in (({"falla_a_medias": True}, "no se mantuvo"), ({"ve_motor": False}, "no vio el motor"), ({"sin_vis": True}, "visibilidad"), ({"cable_d": False}, "columna 24"),
                ({"obedece": False}, "batería crítica"), ({"cable_se_suelta": True}, "visibilidad")):
    (_r, _f), _, _ = _correr_pal(**_kw)
    check(_r is None and _t in _f[0], f"palanca {_kw}: {_r} {_f}")
_b = types.SimpleNamespace(bus=_BusFP(), nota=lambda t: None, a=types.SimpleNamespace(dac_addr=pa.MCP4728_DIR, i2c="x"))
_b.bus.leer = lambda addr, n: bytes(18) + bytes([0x30, 0xE0, 0, 0x30, 0, 0])
check(pa.prueba_d_apagado(_b) == (True, []) and _b.bus.escrituras == [bytes([0x46, 0xE0, 0])], f"d_apagado: {_b.bus.escrituras}")
_b.bus.leer = lambda addr, n: bytes(18) + bytes([0x30, 0x80, 0, 0x30, 0, 0])
check(pa.prueba_d_apagado(_b)[0] is None, "d_apagado con el canal todavía encendido debía ser «no se pudo medir»")
# TC-PUB-A7: el puente de verdad, con sockets
import socket as _s7  # noqa: E402
import time as _t7  # noqa: E402
_brk = _s7.create_server(("127.0.0.1", 0))
_pu = pa.Puente("127.0.0.1", destino=_brk.getsockname(), puerto=0)
_nodo = _s7.create_connection(("127.0.0.1", _pu.puerto), timeout=3)
_lado, _ = _brk.accept()
_lado.settimeout(3)
_nodo.sendall(b"uno")
check(_lado.recv(16) == b"uno", "el puente no pasa hacia el broker")
_lado.sendall(b"dos")
check(_nodo.recv(16) == b"dos", "el puente no pasa hacia la ES32-A")
_pu.congelado.set()
_t7.sleep(0.15)
_nodo.sendall(b"tres")
_lado.settimeout(0.4)
try:
    check(False, f"frenado pasó {_lado.recv(16)!r}")
except TimeoutError:
    pass
_pu.congelado.clear()
_lado.settimeout(3)
check(_lado.recv(16) == b"tres", "al soltar no llegó lo retenido")
check(not pa.puerto_libre(_pu.puerto), "puerto_libre no ve el puente abierto")
try:
    pa.Puente("127.0.0.1", puerto=_pu.puerto)
    check(False, "dos puentes en el mismo puerto")
except OSError:
    pass
_pu.cerrar()
check(pa.puerto_libre(_pu.puerto), "el puerto siguió abierto tras cerrar")
check(_nodo.recv(16) == b"" and _lado.recv(16) == b"", "cerrar el puente dejó conexiones vivas")
_nodo.close(), _lado.close(), _brk.close()


class _MqttA7(_MqttFP):
    """El nodo de _MqttFP detrás de un puente falso: frenado, sus mensajes esperan y salen al soltar.
    `viejo`: el broker se queda con el mensaje anterior de ese tópico (lo que FR-PUB-06 no permite)."""

    def __init__(self, reloj, bus, viejo=(), llega=True, frena=True, reinicia=False, sin_vis=False, **kw):
        self.cola, self.guardado, self.viejo, self.frena, self.reinicia, self.sin_vis = [], {}, viejo, frena, reinicia, sin_vis
        self.t0, self.t_status, self.es_ciego, self.tarda = reloj.ahora, -1e9, None, 0.0
        self.congelado, self.conexiones, self.cerrado = __import__("threading").Event(), int(llega), False
        self.puerto = 1
        super().__init__(reloj, bus=bus, causa="sondas", **kw)

    def _pub(self, sub, obj, retain=False):
        m = {"t": self.reloj.ahora, "topic": f"{self.base}/{sub}", "payload": json.dumps(obj), "retain": retain}
        self.cola.append(m)
        self._vaciar()

    def _vaciar(self):
        if self.congelado.is_set() and self.frena:
            return
        for m in self.cola:
            sub = m["topic"][len(self.base) + 1:]
            self.msgs.append(dict(m, t=self.reloj.ahora))
            if m["retain"] and not (sub in self.viejo and m["t"] < self.reloj.ahora and self.guardado.get(sub, {}).get("t") == self.reloj.ahora):
                self.guardado[sub] = {"j": json.loads(m["payload"]), "t": self.reloj.ahora}
        self.cola = []

    def bombear(self, espera=0.0):
        super().bombear(espera)
        ciego = bool(self.t_corto is not None and self.t_corto in self.fallas) and self.config["casa_cerrada"]
        if ciego != self.es_ciego and not self.sin_vis:
            self.es_ciego = ciego
            self._pub("visibilidad", {"vref": "ok", "ciego": ciego}, True)
        if self.reloj.ahora - self.t_status >= 60 and self.conexiones:
            self.t_status = self.reloj.ahora
            up = int(self.reloj.ahora - self.t0) + 500
            if self.reinicia and self.congelado_ya:
                up = 5
            self._pub("status", {"estado": "online", "uptime_s": up}, True)
        self._vaciar()

    @property
    def congelado_ya(self):
        return len(self.fallas) >= 2

    def cerrar(self):
        self.cerrado = True


def _correr_a7(**kw):
    rel = Reloj()
    rel.ahora = 1000.0
    viejo, libre = pa.time, pa.puerto_libre
    pa.time = types.SimpleNamespace(monotonic=rel.monotonic, sleep=rel.sleep)
    pa.puerto_libre = lambda p=0: True
    try:
        bus = _BusFP()
        bus.reloj = rel
        mq = _MqttA7(rel, bus, **kw)
        b = pa.Banco(types.SimpleNamespace(base=mq.base, dac_addr=pa.MCP4728_DIR, i2c="x", broker="x"), _PinesFP(rel, mq), bus, mq)
        r = pa.prueba_pub_a7(b, mq, retenidos=lambda _b: {k: v["j"] for k, v in mq.guardado.items()})
        check(mq.cerrado and not bus.v_d == 0.0, f"{kw}: el puente no se cerró o D quedó encendido")
        return r, mq, bus
    finally:
        pa.time, pa.puerto_libre = viejo, libre


(_r, _f), _m, _bus = _correr_a7()
check(_r is True and _f == [], f"pub_a7 bueno: {_r} {_f}")
check([v for _, v in _bus.d][-1] is None and len([1 for _, v in _bus.d if v == 0.0]) == 2, f"pub_a7: canal D {_bus.d}")
(_r, _f), _, _ = _correr_a7(casa=True)
check(_r is True and _f == [], f"pub_a7 con la casa ya cerrada: {_r} {_f}")
(_r, _f), _, _ = _correr_a7(viejo=("visibilidad",))
check(_r is True and len(_f) == 1 and "visibilidad retenido" in _f[0], f"visibilidad vieja debía fallar: {_r} {_f}")
(_r, _f), _, _ = _correr_a7(viejo=("fuga/3",))
check(_r is True and len(_f) == 1 and "fuga/3" in _f[0], f"fuga/3 vieja debía fallar: {_r} {_f}")
(_r, _f), _, _ = _correr_a7(reinicia=True)
check(_r is True and any("se reinició" in x for x in _f), f"reinicio sin ver: {_r} {_f}")
# la laptop se cae a mitad: el latido falla, el puente se cierra y el canal D queda apagado
_rel = Reloj()
_rel.ahora = 1000.0
_bus = _BusFP()
_bus.reloj = _rel
_viejo, _libre = pa.time, pa.puerto_libre
pa.time, pa.puerto_libre = types.SimpleNamespace(monotonic=_rel.monotonic, sleep=_rel.sleep), lambda p=0: True


def _sin_laptop(*x, **k):
    if _rel.ahora > 1060:
        raise BrokenPipeError


_mq = _MqttA7(_rel, _bus, llega=False)
pa.print = _sin_laptop
try:
    pa.prueba_pub_a7(pa.Banco(types.SimpleNamespace(base=_mq.base, dac_addr=pa.MCP4728_DIR, i2c="x", broker="x"), _PinesFP(_rel, _mq), _bus, _mq), _mq)
    check(False, "sin laptop la prueba siguió")
except BrokenPipeError:
    check(_mq.cerrado and _rel.ahora < 1070 and _bus.v_d is None, f"sin laptop el puente siguió abierto hasta {_rel.ahora}")
finally:
    pa.print = lambda *a, **k: None
    pa.time, pa.puerto_libre = _viejo, _libre
for _kw, _t in (({"llega": False}, "no llegó al puente"), ({"frena": False}, "no la frenó"), ({"sin_vis": True}, "visibilidad no dice"),
                ({"cable_d": False}, "columna 24")):
    (_r, _f), _, _ = _correr_a7(**_kw)
    check(_r is None and _t in _f[0], f"pub_a7 {_kw}: {_r} {_f}")
(_r, _f), _, _, _ = _correr_fp(con_bus=False)
check(_r is None and "MCP4728" in _f[0], f"sin DAC debía ser «no se pudo medir»: {_f}")
check(abs(pa.vbat_a_volts_a2(12.2) - 2.0333) < 1e-3 and 12.4 / 6 < pa.vbat_a_volts_a2(pa.VBAT_PRUEBA_V) < 3.2,
      "la tensión en A2 para la batería de prueba")

# MQTT real sobre un socket: bombear(0) sin datos pendientes no debe lanzar BlockingIOError (TC-VAL-B2, 18-dic:
# el script murió en el bucle de observación); con datos pendientes los lee
import socket as _sk
_a, _b = _sk.socketpair()
_cli = pa.MQTT.__new__(pa.MQTT)
_cli.s, _cli.buf, _cli.msgs, _cli.ping_cada, _cli.ultimo_envio = _a, b"", [], 1e9, pa.time.monotonic()
try:
    check(_cli._leer(0) == [], "_leer(0) sin datos debía dar []")
    _cli.bombear(0)
    _cli.bombear(0.05)
    _b.sendall(pa.mqtt_publish("b/z/n/evento", '{"tipo":"x"}'))
    _cli.bombear(0.5)
    check(any(m["topic"] == "b/z/n/evento" for m in _cli.msgs), "bombear no leyó el mensaje pendiente")
except BlockingIOError as e:
    check(False, f"bombear(0) sin datos lanzó BlockingIOError: {e}")
_a.close()
_b.close()

# Dos conexiones a la vez (retenidos_ahora en TC-PUB-A7 y consumo_despues, 27-dic): como mosquitto, este broker de mentira
# echa al cliente anterior si llega otro con su mismo client_id
import threading as _th


def _broker_que_echa(servidor, clientes):
    def atender(s):
        buf = b""
        while True:
            try:
                d = s.recv(4096)
            except OSError:
                return
            if not d:
                return
            pq, buf = pa.mqtt_paquetes(buf + d)
            for tipo, _flags, cuerpo in pq:
                if tipo == 1:                                             # CONNECT: protocolo (10 bytes) y client_id
                    cid = cuerpo[12:12 + int.from_bytes(cuerpo[10:12], "big")]
                    if cid in clientes:
                        clientes[cid].shutdown(_sk.SHUT_RDWR)
                    clientes[cid] = s
                    s.sendall(b"\x20\x02\x00\x00")
                elif tipo == 8:                                           # SUBSCRIBE
                    s.sendall(b"\x90\x03" + cuerpo[:2] + b"\x00" + pa.mqtt_publish("s/z/n/status", '{"v":1}', True))
    while True:
        try:
            s, _ = servidor.accept()
        except OSError:
            return
        _th.Thread(target=atender, args=(s,), daemon=True).start()


_srv = _sk.create_server(("127.0.0.1", 0))
_th.Thread(target=_broker_que_echa, args=(_srv, {}), daemon=True).start()
_conectar = pa.socket.create_connection
pa.socket.create_connection = lambda dir, timeout=None: _conectar(_srv.getsockname(), timeout)
try:
    _principal = pa.MQTT("broker")
    _principal.suscribir("s/z/n/#")
    _b2 = types.SimpleNamespace(a=types.SimpleNamespace(broker="broker"), base="s/z/n")
    check(pa.retenidos_ahora(_b2, 0.3) == {"status": {"v": 1}}, "retenidos_ahora no trajo el retenido")
    for _ in range(3):
        _principal.bombear(0.2)
    _principal.cerrar()
except (ConnectionError, OSError) as e:
    check(False, f"la segunda conexión tumbó la principal: {e}")
finally:
    pa.socket.create_connection = _conectar
    _srv.close()

# vbat_fija: pone el canal B de la batería de prueba y lo DEJA puesto; el reposo de las demás pruebas sí lo pone en 0 V
class _BusVF(_BusFP):
    pass


class _PinesVF:
    def __init__(self):
        self.reposos = 0

    def reposo(self):
        self.reposos += 1


def _args_vf(prueba, vbat_dac="B"):
    return types.SimpleNamespace(base=None, pin_contacto=16, vbat_dac=vbat_dac, vbat_v=12.8, dac_addr=pa.MCP4728_DIR,
                                 i2c="/dev/i2c-1", canal_dac="A", prueba=prueba, canal_vref="C", vref_v=3.2)


_bus = _BusVF()
_b = pa.Banco(_args_vf("vbat_fija"), _PinesVF(), _bus, None)
_r, _f = pa.prueba_vbat_fija(_b)
check(_r is True and _f == [] and abs(_bus.v_b - 12.8 / 6) < 0.002, f"vbat_fija no puso el canal B: {_r} {_f} {_bus.v_b}")
_p = _PinesVF()
pa.dejar_reposo(_p, _bus, _args_vf("vbat_fija"))
check(_p.reposos == 1 and abs(_bus.v_b - 12.8 / 6) < 0.002, f"vbat_fija debía dejar el canal B puesto: {_bus.v_b} V")
pa.dejar_reposo(_PinesVF(), _bus, _args_vf("final_perdido"))
check(_bus.v_b == 0.0, f"las demás pruebas deben dejar el canal B en 0 V: {_bus.v_b} V")
_r, _f = pa.prueba_vbat_fija(pa.Banco(_args_vf("vbat_fija", vbat_dac=None), _PinesVF(), _BusVF(), None))
check(_r is None and "--vbat-dac" in _f[0], f"sin --vbat-dac debía ser «no se pudo medir»: {_f}")
_r, _f = pa.prueba_vbat_fija(pa.Banco(_args_vf("vbat_fija"), _PinesVF(), None, None))
check(_r is None and "no responde" in _f[0], f"sin MCP4728 debía ser «no se pudo medir»: {_f}")


# nivel_fijo: pone el canal A (lazo de nivel) en un nivel válido y lo DEJA puesto; el resto de pruebas lo ponen en 0 V
class _BusNF(_BusFP):
    def __init__(self):
        super().__init__()
        self.v_a = 0.0

    def escribir(self, addr, datos):
        super().escribir(addr, datos)
        d = bytes(datos)
        if d[0] & 0xFE == 0x40:
            self.v_a = (((d[1] & 0x0F) << 8) | d[2]) * pa.MCP4728_FS_V * (2 if d[1] & 0x10 else 1) / 4096


def _args_nf(prueba, nivel_pct=50.0):
    a = _args_vf(prueba)
    a.nivel_pct = nivel_pct
    return a


_bus = _BusNF()
_b = pa.Banco(_args_nf("nivel_fijo"), _PinesVF(), _bus, None)
_r, _f = pa.prueba_nivel_fijo(_b)
_ma = _bus.v_a / pa.SHUNT_OHM * 1000
check(_r is True and _f == [] and abs(_ma - 7.2) < 0.05, f"nivel_fijo no puso 7,2 mA en el canal A: {_r} {_f} {_ma:.3f} mA")
check(3.8 <= _ma <= 20.5 and pa.nivel_pct_de_v(_bus.v_a) is not None, "el nivel_fijo debía ser un nivel válido para el nodo (3,8–20,5 mA)")
check(_bus.v_b == 0.0, f"nivel_fijo no debía tocar el canal B: {_bus.v_b} V")
_p = _PinesVF()
pa.dejar_reposo(_p, _bus, _args_nf("nivel_fijo"))
check(_p.reposos == 1 and abs(_bus.v_a - 1.08) < 0.01, f"nivel_fijo debía dejar el canal A puesto: {_bus.v_a} V")
pa.dejar_reposo(_PinesVF(), _bus, _args_nf("vbat_fija"))
check(_bus.v_a == 0.0, f"las demás pruebas (incluida vbat_fija) deben dejar el canal A en 0 V: {_bus.v_a} V")
for _pct in (0.0, 4.9, 95.1, 100.0):
    _r, _f = pa.prueba_nivel_fijo(pa.Banco(_args_nf("nivel_fijo", _pct), _PinesVF(), _BusNF(), None))
    check(_r is None and "--nivel-pct" in _f[0], f"--nivel-pct {_pct} debía rechazarse sin escribir: {_r} {_f}")
_bus = _BusNF()
_r, _f = pa.prueba_nivel_fijo(pa.Banco(_args_nf("nivel_fijo", 95.0), _PinesVF(), _bus, None))
check(_r is True and pa.nivel_pct_de_v(_bus.v_a) is not None and _bus.v_a <= 3.2, f"el 95 % debía caber en el MCP4728: {_r} {_f} {_bus.v_a} V")
_bus = _BusNF()
_r, _f = pa.prueba_nivel_fijo(pa.Banco(_args_nf("nivel_fijo", 5.0), _PinesVF(), _bus, None))
check(_r is True and pa.nivel_pct_de_v(_bus.v_a) is not None, f"el 5 % debía ser un nivel válido (≥ 3,8 mA): {_r} {_f} {_bus.v_a} V")
_r, _f = pa.prueba_nivel_fijo(pa.Banco(_args_nf("nivel_fijo"), _PinesVF(), None, None))
check(_r is None and "no responde" in _f[0], f"sin MCP4728 debía ser «no se pudo medir»: {_f}")
_bus = _BusNF()
_bus.responde = lambda addr: False
_r, _f = pa.prueba_nivel_fijo(pa.Banco(_args_nf("nivel_fijo"), _PinesVF(), _bus, None))
check(_r is None and _bus.escrituras == [], f"con el MCP4728 mudo no debía escribir nada: {_r} {_bus.escrituras}")

# leer_dac: lee de vuelta los 4 canales del MCP4728 (registro y EEPROM); no escribe nada y el reposo no toca nada
def _trio(canal, volts, pd=0):
    t = pa.mcp4728_trama(canal, volts)           # [0x40|ch<<1, 0x80|G|cod>>8, cod&0xFF]
    return bytes([(canal << 4) | 0x00, (t[1] & 0x9F) | (pd << 5), t[2]])


class _BusLeer:
    def __init__(self, reg, eep, largo=24):
        self.raw = b"".join(_trio(i, reg[i]) + _trio(i, eep[i]) for i in range(4))[:largo]
        self.escrituras = []
        self.lecturas = []

    def responde(self, addr):
        return addr == pa.MCP4728_DIR

    def escribir(self, addr, datos):
        self.escrituras.append(bytes(datos))

    def leer(self, addr, n):
        self.lecturas.append((addr, n))
        return self.raw


class _PinesLeer(_PinesVF):
    pass


def _banco_leer(bus, pines=None):
    return pa.Banco(_args_nf("leer_dac"), pines or _PinesLeer(), bus, None)


_bus = _BusLeer(reg=[1.08, 2.133, 0.0, 1.65], eep=[0.0, 0.0, 3.2, 0.5])
_b = _banco_leer(_bus)
_r, _f = pa.prueba_leer_dac(_b)
_c = pa.mcp4728_decodificar(_bus.raw)
check(_r is True and _f == [], f"leer_dac no leyó: {_r} {_f}")
check(_bus.lecturas == [(pa.MCP4728_DIR, 24)] and _bus.escrituras == [], f"leer_dac debía leer 24 bytes y no escribir: {_bus.lecturas} {_bus.escrituras}")
check([abs(x["reg"]["v"] - v) < 0.002 for x, v in zip(_c, (1.08, 2.133, 0.0, 1.65))] == [True] * 4, f"registro mal decodificado: {[x['reg']['v'] for x in _c]}")
check(abs(_c[2]["eeprom"]["v"] - 3.2) < 0.002 and _c[2]["eeprom"]["ganancia"] == 2, f"EEPROM del canal C (3,2 V, G×2) mal decodificada: {_c[2]['eeprom']}")
check([x["reg"]["canal_leido"] for x in _c] == [0, 1, 2, 3], "el número de canal de la trama no coincide con la posición")
_txt = "\n".join(_b.log) if isinstance(_b.log, list) else str(_b.log)
check("canal C" in _txt and "canal D" in _txt and "SOLO LECTURA" in _txt and "bytes crudos" in _txt, f"la nota debía listar los 4 canales y los bytes crudos: {_txt[:200]}")
_p = _PinesLeer()
_bus2 = _BusLeer(reg=[1.0] * 4, eep=[0.0] * 4)
pa.dejar_reposo(_p, _bus2, _args_nf("leer_dac"))
check(_p.reposos == 0 and _bus2.escrituras == [], f"el reposo de leer_dac no debía tocar pines ni DAC: {_p.reposos} {_bus2.escrituras}")
_bus3 = _BusLeer(reg=[0.0] * 4, eep=[0.0] * 4)
pa.dejar_reposo(_PinesLeer(), _bus3, _args_nf("salidas"))
check(len(_bus3.escrituras) >= 1, "el reposo de las demás pruebas sí debe poner el canal A en 0 V")
_bus4 = _BusLeer(reg=[0.0] * 4, eep=[0.0] * 4, largo=18)
_r, _f = pa.prueba_leer_dac(_banco_leer(_bus4))
check(_r is None and "18 bytes" in _f[0] and "bytes crudos" in _f[1] and _bus4.escrituras == [], f"con 18 bytes debía ser «no se pudo medir» con los bytes crudos: {_r} {_f}")
_r, _f = pa.prueba_leer_dac(_banco_leer(None))
check(_r is None and "no responde" in _f[0], f"sin bus debía ser «no se pudo medir»: {_f}")
_bus5 = _BusLeer(reg=[0.0] * 4, eep=[0.0] * 4)
_bus5.responde = lambda addr: False
_r, _f = pa.prueba_leer_dac(_banco_leer(_bus5))
check(_r is None and _bus5.lecturas == [] and _bus5.escrituras == [], f"con el MCP4728 mudo no debía leer ni escribir: {_r} {_bus5.lecturas}")

# vref_fija: canal C (seguidor MCP6002 → A3 del 0x4A) en 3,2 V y lo DEJA puesto; orden: vbat_fija, vref_fija, nivel_fijo ÚLTIMO
class _BusVR(_BusNF):
    def __init__(self):
        super().__init__()
        self.v_c = 0.0

    def escribir(self, addr, datos):
        super().escribir(addr, datos)
        d = bytes(datos)
        if d[0] & 0xFE == 0x44:
            self.v_c = (((d[1] & 0x0F) << 8) | d[2]) * pa.MCP4728_FS_V * (2 if d[1] & 0x10 else 1) / 4096


def _args_vr(prueba, vbat_dac=None, **kw):
    a = _args_vf(prueba, vbat_dac=vbat_dac)
    a.nivel_pct = 50.0
    for k, v in kw.items():
        setattr(a, k, v)
    return a


_bus = _BusVR()
_b = pa.Banco(_args_vr("vref_fija"), _PinesVF(), _bus, None)
_r, _f = pa.prueba_vref_fija(_b)
check(_r is True and _f == [] and abs(_bus.v_c - 3.2) < 0.002, f"vref_fija no puso 3,2 V en el canal C: {_r} {_f} {_bus.v_c}")
check(pa.VREF_MIN_V <= _bus.v_c <= pa.VREF_MAX_V, f"la referencia debía caer en el rango del firmware (3,0–3,6 V): {_bus.v_c}")
check(_bus.v_a == 0.0 and _bus.v_b == 0.0, f"vref_fija no debía tocar A ni B: A={_bus.v_a} B={_bus.v_b}")
_txt = "\n".join(_b.log) if isinstance(_b.log, list) else str(_b.log)
check("falla_vref" in _txt and "son: vref sin falla" in _txt and "QUEDA PUESTO" in _txt, f"la nota debía traer la firma esperada de A3: {_txt[:240]}")
# orden: vbat_fija → vref_fija → nivel_fijo ÚLTIMO; al final A, B y C puestos
_bus = _BusVR()
_p = _PinesVF()
_bus.escribir(pa.MCP4728_DIR, pa.mcp4728_trama("A", 1.5)); _bus.escribir(pa.MCP4728_DIR, pa.mcp4728_trama("C", 3.2))
pa.prueba_vbat_fija(pa.Banco(_args_vr("vbat_fija", vbat_dac="B"), _p, _bus, None))
pa.dejar_reposo(_p, _bus, _args_vr("vbat_fija", vbat_dac="B"))
check(abs(_bus.v_b - 12.8 / 6) < 0.002 and _bus.v_a == 0.0 and _bus.v_c == 0.0, f"vbat_fija debía dejar B y apagar A y C: A={_bus.v_a} B={_bus.v_b} C={_bus.v_c}")
pa.prueba_vref_fija(pa.Banco(_args_vr("vref_fija"), _p, _bus, None))
pa.dejar_reposo(_p, _bus, _args_vr("vref_fija"))
check(abs(_bus.v_b - 12.8 / 6) < 0.002 and abs(_bus.v_c - 3.2) < 0.002 and _bus.v_a == 0.0, f"vref_fija debía dejar B y C: A={_bus.v_a} B={_bus.v_b} C={_bus.v_c}")
pa.prueba_nivel_fijo(pa.Banco(_args_vr("nivel_fijo"), _p, _bus, None))
pa.dejar_reposo(_p, _bus, _args_vr("nivel_fijo"))
check(abs(_bus.v_b - 12.8 / 6) < 0.002 and abs(_bus.v_c - 3.2) < 0.002 and abs(_bus.v_a - 1.08) < 0.01,
      f"con vbat_fija, vref_fija y nivel_fijo ÚLTIMO debían quedar A, B y C puestos: A={_bus.v_a} B={_bus.v_b} C={_bus.v_c}")
# el orden inverso apaga el nivel (por eso nivel_fijo va último)
pa.prueba_vref_fija(pa.Banco(_args_vr("vref_fija"), _p, _bus, None))
pa.dejar_reposo(_p, _bus, _args_vr("vref_fija"))
check(_bus.v_a == 0.0, f"vref_fija después de nivel_fijo debía apagar el nivel: {_bus.v_a}")
# cualquier otra prueba apaga la referencia
for _pr in ("salidas", "final_perdido", "rearme"):
    pa.dejar_reposo(_PinesVF(), _bus, _args_vr(_pr))
    check(_bus.v_c == 0.0, f"{_pr} debía dejar la referencia en 0 V: {_bus.v_c}")
    pa.prueba_vref_fija(pa.Banco(_args_vr("vref_fija"), _PinesVF(), _bus, None))
# negativos: nada se escribe
for _kw, _txtmsg in (({"vref_v": 2.9}, "--vref-v"), ({"vref_v": 3.3}, "--vref-v"), ({"vref_v": 0.0}, "--vref-v"),
                     ({"canal_vref": "A"}, "choca"), ({"canal_vref": "B"}, "choca")):
    _bn = _BusVR()
    _a = _args_vr("vref_fija", vbat_dac="B", **_kw)
    _r, _f = pa.prueba_vref_fija(pa.Banco(_a, _PinesVF(), _bn, None))
    check(_r is None and _txtmsg in _f[0] and _bn.escrituras == [], f"{_kw} debía rechazarse sin escribir: {_r} {_f} {_bn.escrituras}")
_r, _f = pa.prueba_vref_fija(pa.Banco(_args_vr("vref_fija"), _PinesVF(), None, None))
check(_r is None and "no responde" in _f[0], f"sin MCP4728 debía ser «no se pudo medir»: {_f}")
_bn = _BusVR()
_bn.responde = lambda addr: False
_r, _f = pa.prueba_vref_fija(pa.Banco(_args_vr("vref_fija"), _PinesVF(), _bn, None))
check(_r is None and _bn.escrituras == [], f"con el MCP4728 mudo no debía escribir: {_r} {_bn.escrituras}")

# dac_cero: los 4 canales a 0 V y leídos de vuelta; no toca pines ni la EEPROM
class _BusDC(_BusLeer):
    def __init__(self, reg_ini=(1.08, 2.133, 1.65, 0.5), eep=(0.0, 0.0, 3.2, 0.5), sordo=None):
        super().__init__(reg=list(reg_ini), eep=list(eep))
        self.reg, self.eep, self.sordo = list(reg_ini), list(eep), sordo   # sordo: canal que ignora la escritura

    def escribir(self, addr, datos):
        super().escribir(addr, datos)
        d = bytes(datos)
        ch = (d[0] & 0x06) >> 1
        if ch != self.sordo:
            self.reg[ch] = (((d[1] & 0x0F) << 8) | d[2]) * pa.MCP4728_FS_V * (2 if d[1] & 0x10 else 1) / 4096

    def leer(self, addr, n):
        self.lecturas.append((addr, n))
        return b"".join(_trio(i, self.reg[i]) + _trio(i, self.eep[i]) for i in range(4))


def _banco_dc(bus, pines=None):
    return pa.Banco(_args_nf("dac_cero"), pines or _PinesLeer(), bus, None)


_bus = _BusDC()
_r, _f = pa.prueba_dac_cero(_banco_dc(_bus))
check(_r is True and _f == [], f"dac_cero con los 4 canales respondiendo debía pasar: {_r} {_f}")
check(len(_bus.escrituras) == 4 and sorted((d[0] & 0x06) >> 1 for d in _bus.escrituras) == [0, 1, 2, 3], f"debía escribir 1 trama por canal: {_bus.escrituras}")
check(_bus.reg == [0.0] * 4 and _bus.eep == [0.0, 0.0, 3.2, 0.5], f"registro a 0 V y EEPROM intacta: {_bus.reg} {_bus.eep}")
_p = _PinesLeer()
_bus2 = _BusDC()
pa.dejar_reposo(_p, _bus2, _args_nf("dac_cero"))
check(_p.reposos == 0 and _bus2.escrituras == [], f"el reposo de dac_cero no debía tocar pines ni escribir de nuevo: {_p.reposos} {_bus2.escrituras}")
_bus = _BusDC(sordo=1)
_r, _f = pa.prueba_dac_cero(_banco_dc(_bus))
check(_r is True and len(_f) == 1 and "canal B" in _f[0], f"un canal que no baja debía dar FALLA con el canal: {_r} {_f}")
_bus = _BusDC()
_bus.responde = lambda addr: False
_r, _f = pa.prueba_dac_cero(_banco_dc(_bus))
check(_r is None and "no responde" in _f[0] and _bus.escrituras == [], f"con el MCP4728 mudo: no se pudo medir, sin escribir: {_r} {_f}")
_r, _f = pa.prueba_dac_cero(_banco_dc(None))
check(_r is None and "no responde" in _f[0], f"sin bus: no se pudo medir: {_f}")


# ---- A-38: consumo_nivel y consumo_despues con un nodo falso (nivel por el canal A, mediana de 60 s) ----
class _NodoCon:
    base = "s/z/agua-x"

    def __init__(self, reloj, sin_filtro=False, no_corta=False, olvida=False, sin_a38=False, abre=False, solo_persona=False, sin_rearme=False):
        self.reloj, self.msgs, self.pend = reloj, [], []
        self.flot, self.bomba, self.sin_rearme = False, "flotador", sin_rearme      # bomba: None = permitida, o el motivo del corte
        self.sin_filtro, self.no_corta, self.olvida, self.sin_a38, self.abre, self.solo = sin_filtro, no_corta, olvida, sin_a38, abre, solo_persona
        self.cfg = {"casa_cerrada": 1, "cisterna_gal_por_cm": 0, "consumo_corte_gal": 50}
        self.bloqueo, self.estado, self.v_a, self.hist, self.ref, self.nacido = False, "desconocida", 0.0, [], None, reloj.ahora - 500
        self.ult = -1e9

    def _pub(self, sub, obj, retain=True):
        self.msgs.append({"t": self.reloj.ahora, "topic": f"{self.base}/{sub}", "payload": json.dumps(obj), "retain": retain})

    def estado_todo(self):
        v = {"estado": self.estado, "bloqueo_fuga": False, "cerrada_por": "consumo" if self.bloqueo else "ninguno"}
        if not self.sin_a38:
            v["bloqueo_consumo"] = self.bloqueo
        self._pub("valvula/state", v)
        self._pub("bomba/state", {"permiso": "cortada" if self.bomba else "permitida", "motivo": self.bomba})
        self._pub("config/state", dict(self.cfg, corte_consumo="activo" if self.cfg["cisterna_gal_por_cm"] else "sin_factor"))
        self._pub("nivel", {"valido": self.v_a > 0.5})
        self._pub("status", {"uptime_s": int(self.reloj.ahora - self.nacido)})

    def bombear(self, espera=0.0):
        self.reloj.ahora += max(espera, 0.2)
        if self.reloj.ahora - self.ult < 1:
            return
        self.ult = self.reloj.ahora
        self.hist = (self.hist + [self.v_a])[-(1 if self.sin_filtro else 60):]
        med = sorted(self.hist)[len(self.hist) // 2]
        if self.cfg["cisterna_gal_por_cm"]:
            self.ref = med if self.ref is None else self.ref
            if self.ref - med > 0.05 and not self.no_corta and not self.bloqueo:
                self.bloqueo, self.estado = True, "cerrada"
                self.bomba = self.bomba or "consumo"                  # B18: si ya estaba cortada, conserva el motivo
                self._pub("evento", {"tipo": "consumo_anormal", "motivo": "corte"}, False)
        else:
            self.ref = None
        self.estado_todo()

    def publicar(self, topic, payload):
        if rechazo_nodo(self, topic, payload):
            return
        sub, j = topic[len(self.base) + 1:], json.loads(payload)
        if sub == "config/set":
            self.cfg[j["param"]] = j["v"]
        elif sub == "bomba/set":
            if self.flot and not self.bloqueo and not self.sin_rearme:
                self.bomba = None
        elif sub == "medidor/set" and not self.solo:
            self.bloqueo, self.ref = False, None                  # como el nodo: la cuenta vuelve a cero
        elif sub == "valvula/set" and (self.abre or not self.bloqueo):
            self.estado = "abierta"
        self.estado_todo()

    def ultimo(self, topic, desde=0.0):
        m = [x for x in self.msgs if x["topic"] == topic and x["t"] >= desde]
        return json.loads(m[-1]["payload"]) if m else None

    def reiniciar(self):
        self.nacido, self.msgs[:] = self.reloj.ahora, [m for m in self.msgs if m["retain"]]
        if self.olvida:
            self.bloqueo, self.ref = False, None
        if self.olvida == "recorta":
            self.bloqueo = True
            self._pub("evento", {"tipo": "consumo_anormal", "motivo": "corte"}, False)
        self.estado_todo()


class _PinesCon:
    def __init__(self, nodo):
        self.nodo = nodo

    def flotador(self, con_agua):
        self.nodo.flot = con_agua
        if not con_agua:
            self.nodo.bomba = self.nodo.bomba or "flotador"

    def reposo(self):
        self.flotador(False)


class _BusCon:
    def __init__(self, nodo):
        self.nodo = nodo

    def responde(self, addr):
        return True

    def escribir(self, addr, datos):
        if (datos[0] >> 1) & 3 == 0:                                    # canal A: el nivel
            self.nodo.v_a = (((datos[1] & 0x0F) << 8) | datos[2]) * 2.048 * (2 if datos[1] & 0x10 else 1) / 4096


def _correr_con(**kw):
    rel = Reloj()
    rel.ahora = 1000.0
    viejo = pa.time
    pa.time = types.SimpleNamespace(monotonic=rel.monotonic, sleep=rel.sleep)
    try:
        n = _NodoCon(rel, **kw)
        a = types.SimpleNamespace(base=n.base, dac_addr=pa.MCP4728_DIR, i2c="x", broker="x", canal_dac="A", canal_vref="C", vref_v=3.2)
        b = pa.Banco(a, _PinesCon(n), _BusCon(n), n)
        r1 = pa.prueba_consumo_nivel(b)
        r2 = None
        if r1 == (True, []):
            n.reiniciar()
            r2 = pa.prueba_consumo_despues(b, retenidos=lambda _b: {m["topic"][len(n.base) + 1:]: json.loads(m["payload"]) for m in n.msgs if m["retain"]})
        return r1, r2, n
    finally:
        pa.time = viejo


_r1, _r2, _n = _correr_con()
check(_r1 == (True, []) and _r2 == (True, []), f"consumo bueno: {_r1} {_r2}")
check(not _n.bloqueo and _n.cfg["cisterna_gal_por_cm"] == 0 and _n.cfg["consumo_corte_gal"] == 50, f"consumo: no quedó de fábrica {_n.cfg}")
check(_n.flot, "consumo: el flotador debía seguir «con agua» hasta el reposo final del programa")
_r1, _, _n = _correr_con(sin_rearme=True)
check(_r1[0] is None and "no quedó permitida" in _r1[1][0] and not _n.flot, f"consumo con la bomba sin rearmar: {_r1}")
_r1, _, _n = _correr_con(no_corta=True)
check(not _n.flot, "consumo que falla: el flotador debía quedar en reposo")
for _kw, _que in (({"sin_filtro": True}, "un solo valor"), ({"no_corta": True}, "sin corte")):
    _r1, _, _n = _correr_con(**_kw)
    check(_r1[0] is True and _r1[1] and _que in _r1[1][0], f"consumo {_kw}: {_r1}")
    check(not _n.bloqueo and _n.cfg["consumo_corte_gal"] == 50, f"consumo {_kw}: quedó cortado o sin restaurar")
_r1, _, _n = _correr_con(sin_a38=True)
check(_r1[0] is None and "A-38" in _r1[1][0] and _n.cfg["cisterna_gal_por_cm"] == 0, f"consumo sin A-38: {_r1}")
_r1, _r2, _ = _correr_con(olvida="recorta")
check(_r2 is not None and any("volvió a cortar" in x for x in _r2[1]), f"consumo que recorta al arrancar: {_r2}")
for _kw, _que in (({"olvida": True}, "no quedó el corte"), ({"abre": True}, "movió la válvula"), ({"solo_persona": True}, "pulsación larga")):
    _r1, _r2, _ = _correr_con(**_kw)
    check(_r2 is not None and any(_que in x for x in _r2[1]), f"consumo {_kw}: {_r2}")

# ----------------------------------------------------------------- cinta_5v.sh: un paso, un Enter; un cable detiene
import subprocess  # noqa: E402

_CINTA = str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "bench" / "cinta_5v.sh")


def _cinta(modo, teclas):
    r = subprocess.run(["bash", _CINTA] + ([modo] if modo else []), input=teclas, capture_output=True, text=True, timeout=20)
    return r.returncode, r.stdout


for _modo, _teclas, _rc, _dice, _no_dice in (
        ("poner", "\n\n", 0, "Listo: los 5 V", "cable no está"),
        ("poner", "", 2, "Paso 1 de 2", "Paso 2"),                       # sin Enter no avanza
        ("poner", "\n", 2, "Paso 2 de 2", "Listo"),
        ("poner", "si\n", 2, "Responde solo con Enter", "Paso 2"),       # otra respuesta no vale por un Enter
        ("poner", "cable\n\n", 3, "La pasada NO empieza", "Paso 2"),
        ("poner", "\nCABLE\n", 3, "La pasada NO empieza", "Listo"),
        ("quitar", "\n\n", 0, "cinta quitada", "cable"),
        ("quitar", "cable\n\n\n", 0, "cinta quitada", "La pasada"),
        ("", "\n", 2, "", "Paso")):
    _c, _o = _cinta(_modo, _teclas)
    check(_c == _rc and _dice in _o and _no_dice not in _o, f"cinta {_modo} {_teclas!r}: {_c} {_o[-200:]!r}")

# La cinta está exenta del candado (config.json, lanzadores_exentos) solo mientras sea texto y Enter: cada orden que
# ejecute debe estar en esta lista, sin rutas, sustituciones ni redirecciones (salvo >&2), y no nombra .env.
import re  # noqa: E402

_ORDENES = {"set", "paso", "enter", "local", "shift", "printf", "echo", "while", "if", "then", "else", "fi", "do", "done",
            "case", "esac", "read", "return", "exit", "continue", "true", ":", "[", "modo=V"}


def _fuera_de_lista(texto):
    lineas = [x for x in texto.split("\n") if not x.lstrip().startswith("#")]
    codigo = "\n".join(lineas)
    malos = [x for x in (".env", "$(", "`") if x in codigo]
    codigo = re.sub(r"'[^'\n]*'|\"(?:\\.|[^\"\\\n])*\"", '""', codigo)        # el texto entre comillas no se ejecuta
    codigo = re.sub(r"(?m)\s+#.*$", "", codigo).replace(">&2", "")
    codigo = re.sub(r"\$\{[^}]*\}", "V", codigo)                               # expansiones de variables: no ejecutan
    malos += [x for x in ("/", "<", ">") if x in codigo]
    codigo = re.sub(r"\b(paso|enter)\(\)", "", codigo)                          # definiciones
    codigo = re.sub(r'(?m)^(\s*)(""|\*|cable|poner|quitar)\)', r"\1", codigo)   # etiquetas de case
    for trozo in re.split(r"[;&|{}\n]|\b(?:then|do|else)\b", codigo):
        p = trozo.split()
        while p and (p[0].startswith("IFS=") or p[0] in ("if", "while")):
            p = p[1:]
        if p and p[0] not in _ORDENES and not re.fullmatch(r'""', p[0]):
            malos.append(p[0])
    return malos


_TEXTO_CINTA = pathlib.Path(_CINTA).read_text(encoding="utf-8")
check(_fuera_de_lista(_TEXTO_CINTA) == [], f"cinta_5v.sh ya no es solo texto y Enter: {_fuera_de_lista(_TEXTO_CINTA)}")
for _extra in ("ssh pi ls", "scp a b", "curl x", "mosquitto_pub -t a", "esptool erase_flash", "python3 x.py", "bash otro.sh", "sudo ls",
               "scripts/bench/protoboard.sh todo", "./x", ". .env", "source x", "set -a; . ./.env", "eval \"ls\"", "exec ls",
               "x=$(ls)", "echo `ls`", "echo hola > archivo", "read -r x < .env", "command ssh", "paso 1 2; ssh pi", "true && curl x",
               "  *) ssh pi ;;", "if ssh pi; then echo; fi"):
    check(_fuera_de_lista(_TEXTO_CINTA + "\n" + _extra + "\n") != [], f"la prueba de la cinta deja pasar: {_extra}")
# y corre igual sin ningún programa externo a la vista
for _modo in ("poner", "quitar"):
    _r = subprocess.run(["/bin/bash", _CINTA, _modo], input="\n\n", capture_output=True, text=True, timeout=20, env={"PATH": "/nada"})
    check(_r.returncode == 0 and _r.stderr == "", f"cinta {_modo} sin PATH: {_r.returncode} {_r.stderr!r}")

check(_PARAMS.get("casa_cerrada", ("",))[0] == "BOOL" and "consumo_corte_gal" in _PARAMS, f"no leyó la tabla de configuracion.c: {len(_PARAMS)}")
check(not RECHAZADAS, f"órdenes que el nodo real rechazaría: {RECHAZADAS[:6]}")

if fallos:
    print("FALLA test_protoboard_agua:")
    for x in fallos:
        print("  -", x)
    sys.exit(1)
print("ok test_protoboard_agua")
