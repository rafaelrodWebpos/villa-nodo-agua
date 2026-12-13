"""TC-CON-08/09/10 heredados del piloto (villa-nodo-clima-piloto @ ddf8016, FR-HER-01) —
gestor de conectividad con el AP y el broker reales del banco (clima §6.6, §9.5).
Adaptación de FR-HER-01 («el ciclo de medición sigue» → «la protección sigue»): mientras
no haya E/S, la observación de «una medida válida llega» es el status online de T11
(_ciclo); los datos de FR-PUB-02 se añaden con los drivers de E/S. Atómicos: cada uno graba la
imagen de la CI, aprovisiona contra un AP desechable nuevo y deja el AP y el broker
apagados al terminar."""
import contextlib
import json
import re
import time

import pytest

from benchlib import (Registro, _parse_flash_args, aprovisionar, case, suscriptor_mqtt,
                      ultimo_arranque)
from estimulos import broker_drop, dhcp

BROKER_BANCO = "192.168.4.1"                        # el broker del banco visto desde su AP
BACKOFF_S = [1, 2, 4, 8, 16, 32, 60, 60, 60, 60]    # FR-CON-02
TOLERANCIA = 0.10
T11_ESPERA_S = 60
LWT = '{"estado":"offline"}'
T11 = "con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)"


def _ms(texto):
    m = re.match(r"\s*\w \((\d+)\)", texto)
    return int(m.group(1)) if m else None


def _nodo(dut_mac):
    return "agua-" + dut_mac.replace(":", "").lower()[-6:]


def _ciclo(del_nodo, base):
    """Lo que hace de «medida válida» mientras no hay E/S: el primer status online tras la
    reconexión (lo publica T11, como el piloto publicaba ahí la última medida). La parte de
    los datos (todos los tópicos retain al entrar en OPERATIVO, FR-PUB-02) se verifica
    cuando lleguen los drivers de E/S."""
    return next((m for m in del_nodo if m["topic"] == f"{base}/status" and '"online"' in m["payload"]), None)


class Banco:
    """AP y broker que el test enciende; al salir, apaga solo lo que encendió."""

    def __init__(self, tb, ssid, clave):
        self.tb, self.ssid, self.clave = tb, ssid, clave
        self.ap = self.broker = False

    def ap_on(self, internet=False):
        """internet=True: el AP sale a Internet desde que se levanta (bench-ap-internet, fork
        villa-1; solo direcciones públicas). ap_stop la vuelve a apagar."""
        self.tb.ap_start(self.ssid, self.clave, channel=1, internet=internet); self.ap = True

    def ap_off(self):
        self.tb.ap_stop(); self.ap = False

    def broker_on(self):
        self.tb.mqtt_start(); self.broker = True

    def broker_off(self):
        self.tb.mqtt_stop(); self.broker = False

    def limpiar(self):
        if self.ap:
            self.ap_off()
        if self.broker:
            self.broker_off()


PUERTO_OCUPADO = "Could not exclusively lock port"
ESPERA_PUERTO_S = 15        # H-61


def grabar(tb, slot, firmware, c):
    """Graba la imagen de la CI. Si el banco tiene el puerto serie ocupado (CR-TB-13, tras un
    desenchufe y reenchufe del USB-C), espera 15 s y reintenta una vez; si sigue, not done."""
    args = _parse_flash_args(firmware["dir"] / "coldflash")
    res = tb.flash(slot, args, chip="esp32s3")
    if not res.get("ok") and PUERTO_OCUPADO in str(res.get("output", "")):
        c.note(f"- el banco tenía el puerto serie ocupado al grabar (CR-TB-13); reintento en {ESPERA_PUERTO_S} s")
        time.sleep(ESPERA_PUERTO_S)
        res = tb.flash(slot, args, chip="esp32s3")
        if not res.get("ok") and PUERTO_OCUPADO in str(res.get("output", "")):
            pytest.skip("not done: el banco mantiene ocupado el puerto serie tras reintentar (CR-TB-13)")
    assert res.get("ok") and res.get("returncode", 0) == 0, f"flash falló: {res.get('error') or res}"


@contextlib.contextmanager
def configurado(tb, slot, dut_mac, firmware, c, tmp_path, mqtt_user="", mqtt_pass="", portal=None):
    """Precondición: imagen de la CI grabada y DUT aprovisionado con el broker del banco;
    AP y broker apagados. Devuelve el Banco, que se limpia al salir."""
    c.note(f"- imagen: `{firmware['version']}` (variante {firmware['variant']}, run CI {firmware['ci_run']})",
           f"- broker del banco (abierto); tópicos bajo `sitio1/zona1/{_nodo(dut_mac)}/` y "
           f"`homeassistant/+/{_nodo(dut_mac)}/`", "")
    c.step(f"Precondiciones: grabar la imagen de la CI en {slot}")
    grabar(tb, slot, firmware, c)
    ssid, clave = aprovisionar(tb, slot, _nodo(dut_mac), c, tmp_path, mqtt_host=BROKER_BANCO,
                               mqtt_user=mqtt_user, mqtt_pass=mqtt_pass, portal=portal)
    assert not tb.mqtt_status().get("running"), "el broker del banco está activo: no es nuestro, no se toca"
    banco = Banco(tb, ssid, clave)
    try:
        yield banco
    finally:
        banco.limpiar()


def _suscribir(tb, nodo):
    base = f"sitio1/zona1/{nodo}"
    return suscriptor_mqtt(tb, [f"{base}/#", f"homeassistant/+/{nodo}/#"], limpiar=[f"{base}/status"])


def _a_operativo(tb, slot, banco, c, internet=False):
    """Broker ya arriba: reset y AP arriba (con salida a Internet si internet); espera T11.
    Devuelve (t0, Registro)."""
    c.step("Resetear el DUT y levantar el AP desechable (canal 1"
           + (", con salida a Internet" if internet else "") + "); esperar T11")
    t0 = time.time()
    reg = Registro(tb, slot, t0)
    tb.serial_reset(slot)
    banco.ap_on(internet=internet)
    if not reg.esperar(re.escape(T11), T11_ESPERA_S):
        pytest.fail(f"sin {T11} en {T11_ESPERA_S} s")
    return t0, reg


def _ultimo_arranque(reg):
    ent = reg.leer()
    ult = ultimo_arranque(ent)
    assert ult is not None, "la captura no contiene el inicio del arranque tras el reset"
    return ent[ult:]


def _guardar(c, ent, msgs, t0):
    c.save_log("serie", [e["text"] for e in ent])
    c.save_log("mqtt", [f"{m['t'] - t0:+.2f} s retain={int(m['retain'])} qos={m['qos']} {m['topic']} {m['payload']}"
                        for m in msgs])


def _del_nodo(msgs, nodo, desde):
    """Mensajes en vivo (retain = 0) del nodo o de su Discovery con payload, desde `desde`."""
    return [m for m in msgs if m["t"] >= desde and not m["retain"] and m["payload"]
            and (m["topic"].startswith(f"sitio1/zona1/{nodo}/") or m["topic"].startswith("homeassistant/") and f"/{nodo}/" in m["topic"])]


def _sin_reinicio(ent):
    e1 = [e["text"] for e in ent if "boot: " in e["text"] and " fw=" in e["text"]]
    assert len(e1) <= 1, f"el nodo se reinició: {e1}"


def test_tc_con_08_broker_outage(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CON-08 · T15, T12, T13, FR-CON-02 (fila MQTT), FR-CON-04, FR-MQTT-06 — en OPERATIVO se
    detiene el broker hasta 10 intervalos del backoff MQTT con el Wi-Fi activo y se vuelve a
    arrancar: T15, T12/T13 con 1, 2, 4 … 60 s ± 10 %, sin tocar el Wi-Fi ni reiniciar; al
    volver, el primer mensaje es status online y una medida válida llega en ≤ 75 s."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CON-08", "Corte del broker", run_dir, spec="TC-CON heredado (villa-nodo-clima-piloto)") as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            c.step("Detener el broker hasta «mqtt: intento 10» y su fallo (≈ 4 min)")
            t_stop = time.time()
            banco.broker_off()
            i10 = reg.esperar(r"mqtt: intento 10\b", sum(BACKOFF_S[:9]) + 90, desde_ts=t_stop)
            f10 = i10 and reg.esperar(r"-> CONECTANDO_BROKER \(mqtt_down\)", 30, desde_ts=i10["ts"])
            assert f10, "no se llegó a «mqtt: intento 10» y su fallo con el broker parado"
            c.step("Arrancar el broker (el siguiente intento llega a los 60 s)")
            t_start = time.time()
            banco.broker_on()
            # La captura serie del banco puede retener la última línea hasta que llega más
            # salida (T11 llegó 48 s tarde el 2026-11-07; por UDP, a su hora): 150 s cubren el
            # med: del ciclo siguiente. FR-CON-04 y FR-MQTT-06 se miden en el broker.
            vuelta = reg.esperar(re.escape(T11), 150, desde_ts=t_start)
            time.sleep(10)
            msgs = sub.mensajes()
            resus = [t for t in sub.conexiones if t >= t_start]
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        textos = [e["text"] for e in ent]
        t15 = [i for i, t in enumerate(textos) if "con: OPERATIVO -> CONECTANDO_BROKER (mqtt_down)" in t]
        assert len(t15) == 1, f"T15 aparece {len(t15)} veces"
        ventana = textos[t15[0]:]
        # FR-CON-02 (MQTT): de cada «-> CONECTANDO_BROKER (mqtt_down)» al siguiente «mqtt: intento»
        intervalos = []
        for i, t in enumerate(ventana):
            if "-> CONECTANDO_BROKER (mqtt_down)" in t and len(intervalos) < len(BACKOFF_S):
                sig = next((u for u in ventana[i + 1:] if "mqtt: intento " in u), None)
                if sig is None:
                    break
                intervalos.append(round((_ms(sig) - _ms(t)) / 1000, 2))
        t12 = sum("con: CONECTANDO_BROKER -> CONECTANDO_BROKER (mqtt_down)" in t for t in ventana)
        t13 = [i for i, t in enumerate(ventana) if "con: CONECTANDO_BROKER -> CONECTANDO_BROKER (backoff)" in t]
        # T13: el intento sale en el mismo instante que su línea (el firmware escribe E0 tras
        # ejecutar la acción, así que «mqtt: intento» va justo antes): el más cercano, ≤ 1 s;
        # nunca dos intentos sin un resultado entre ellos
        t13_ms = []
        ms_intentos = [_ms(t) for t in ventana if "mqtt: intento " in t]
        for i in t13:
            if ms_intentos:
                t13_ms.append(min(abs(m - _ms(ventana[i])) for m in ms_intentos))
        intentos = [i for i, t in enumerate(ventana) if "mqtt: intento " in t]
        solapes = [a for a, b in zip(intentos, intentos[1:])
                   if not any(("(mqtt_down)" in u or "(mqtt_up)" in u) for u in ventana[a:b])]
        wifi = [t for t in ventana if "wifi: intento" in t or "-> CONECTANDO_WIFI" in t]
        del_nodo = _del_nodo(msgs, nodo, t_start)
        primero = next((m for m in del_nodo if m["payload"] != LWT), None)
        medida = _ciclo(del_nodo, base)
        c.note("", "## Resultado", "",
               f"- T15: 1; T12: {t12}; T13: {len(t13)} (distancia máx. de T13 a su intento: {max(t13_ms, default=0)} ms)",
               *[f"- intervalo {k + 1}: {v} s (esperado {BACKOFF_S[k]} s ± 10 %)" for k, v in enumerate(intervalos)],
               f"- broker de vuelta: T11 {'sí' if vuelta else 'no'}; suscriptor resuscrito a "
               f"{(resus[0] - t_start) if resus else float('nan'):+.1f} s",
               f"- primer mensaje del nodo tras el arranque del broker: "
               f"{primero['topic'].replace(base, '<base>') if primero else '-'} a "
               f"{(primero['t'] - t_start) if primero else float('nan'):+.1f} s",
               f"- status online: {(medida['t'] - t_start) if medida else float('nan'):+.1f} s (límite 75 s)")
        assert len(intervalos) == len(BACKOFF_S), f"solo {len(intervalos)} intervalos medidos"
        for k, (v, e) in enumerate(zip(intervalos, BACKOFF_S)):
            assert v >= 0.9, f"intervalo {k + 1} en ráfaga: {v} s"
            assert abs(v - e) <= e * TOLERANCIA, f"intervalo {k + 1}: {v} s fuera de {e} s ± 10 %"
        assert t12 >= 10 and len(t13) >= 10, f"T12 {t12} / T13 {len(t13)}: menos de 10"
        assert len(t13_ms) == len(t13) and max(t13_ms, default=0) <= 1000, f"un T13 sin intento a ≤ 1 s: {t13_ms}"
        assert not solapes, "dos intentos MQTT sin un resultado entre ellos (T13)"
        assert not wifi, f"el Wi-Fi se tocó con el broker caído: {wifi[:2]}"
        _sin_reinicio(ent)
        assert vuelta, f"sin {T11} en 150 s tras arrancar el broker"
        if not resus or (primero and resus[0] > primero["t"]):
            pytest.skip("not done: el suscriptor no estaba resuscrito antes del primer mensaje del nodo")
        assert primero and primero["topic"] == f"{base}/status" and json.loads(primero["payload"]).get("estado") == "online", \
            f"el primer mensaje tras la reconexión no es status online (FR-MQTT-06): {primero}"
        assert medida and medida["t"] - t_start <= 75, "ningún status online en ≤ 75 s tras volver el broker (clima:FR-CON-04 por FR-HER-01)"
        c.passed(f"10 intervalos MQTT dentro de ±10 % {intervalos}; sin Wi-Fi ni reinicio; status primero y "
                 f"status online a {medida['t'] - t_start:.1f} s")


def test_tc_con_09_wifi_loss_connecting_broker(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CON-09 · T14 — con el broker parado, el DUT se une al AP tras ≥ 4 fallos (último intervalo
    ≥ 8 s), queda en CONECTANDO_BROKER y se apaga el AP: con: CONECTANDO_BROKER -> CONECTANDO_WIFI
    (wifi_down), el siguiente «wifi: intento» en ≤ 2 s (backoff reiniciado en T08), sin más
    intentos MQTT y sin reiniciar."""
    tb = testbench
    with case(tb, "TC-CON-09", "Pérdida del Wi-Fi esperando al broker", run_dir, spec="TC-CON heredado (villa-nodo-clima-piloto)") as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        c.step("Reset con el AP y el broker apagados; esperar «wifi: intento 5»")
        t0 = time.time()
        reg = Registro(tb, dut_slot, t0)
        tb.serial_reset(dut_slot)
        assert reg.esperar(r"wifi: intento 5\b", 60), "no llegó «wifi: intento 5» con el AP apagado"
        c.step("Levantar el AP (broker apagado); esperar T08 y dos intentos MQTT")
        banco.ap_on()
        t08 = reg.esperar(re.escape("con: CONECTANDO_WIFI -> CONECTANDO_BROKER (wifi_up)"), 60)
        assert t08, "sin T08 en 60 s con el AP arriba"
        assert reg.esperar(r"mqtt: intento 2\b", 30, desde_ts=t08["ts"]), "no hubo dos intentos MQTT"
        c.step("Apagar el AP; esperar T14 y observar 60 s")
        t_off = time.time()
        banco.ap_off()
        t14 = reg.esperar(re.escape("con: CONECTANDO_BROKER -> CONECTANDO_WIFI (wifi_down)"), 30, desde_ts=t_off)
        time.sleep(60)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, [], t0)
        textos = [e["text"] for e in ent]
        assert t14, "sin con: CONECTANDO_BROKER -> CONECTANDO_WIFI (wifi_down) en 30 s (T14)"
        i08 = next(i for i, t in enumerate(textos) if "-> CONECTANDO_BROKER (wifi_up)" in t)
        i14 = next(i for i, t in enumerate(textos) if "con: CONECTANDO_BROKER -> CONECTANDO_WIFI (wifi_down)" in t)
        # Intervalos de unión antes de T08 (del fallo al intento siguiente)
        antes = [_ms(t) for t in textos[:i08] if "wifi: intento " in t]
        previos = [round((b - a) / 1000, 1) for a, b in zip(antes, antes[1:])]
        sig = next((t for t in textos[i14 + 1:] if "wifi: intento " in t), None)
        dt = (_ms(sig) - _ms(textos[i14])) / 1000 if sig else None
        mqtt_tras = [t for t in textos[i14 + 1:] if "mqtt: intento" in t]
        c.note("", "## Resultado", "", f"- intentos de unión antes de T08: {len(antes)}; espacios entre intentos: {previos} s",
               f"- T14 a {(t14['ts'] - t_off):+.1f} s de apagar el AP; siguiente «wifi: intento» a "
               f"{dt if dt is not None else '-'} s de T14 (límite 2 s)",
               f"- intentos MQTT tras T14 en 60 s: {len(mqtt_tras)}")
        assert len(antes) >= 5, f"solo {len(antes)} intentos de unión antes de T08"
        assert max(previos[-2:]) >= 8, f"el último intervalo antes de T08 fue < 8 s: {previos}"
        assert dt is not None and dt <= 2.0, f"el siguiente «wifi: intento» llegó a {dt} s de T14 (backoff no reiniciado en T08)"
        assert not mqtt_tras, f"intentos MQTT tras T14: {mqtt_tras[:2]}"
        _sin_reinicio(ent)
        c.passed(f"T14; siguiente intento de unión a {dt} s; sin intentos MQTT ni reinicio")


def test_tc_con_10_wifi_loss_operativo(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CON-10 · T16, FR-CON-03, FR-MQTT-06 — en OPERATIVO se apaga el AP: con: OPERATIVO ->
    CONECTANDO_WIFI (wifi_down), siguiente «wifi: intento» en ≤ 2 s, sin reiniciar; al volver
    el AP, el primer mensaje del nodo es status online y una medida válida llega en ≤ 90 s."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CON-10", "Pérdida del Wi-Fi en OPERATIVO", run_dir, spec="TC-CON heredado (villa-nodo-clima-piloto)") as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            c.step("Apagar el AP 45 s")
            t_off = time.time()
            banco.ap_off()
            t16 = reg.esperar(re.escape("con: OPERATIVO -> CONECTANDO_WIFI (wifi_down)"), 30, desde_ts=t_off)
            time.sleep(max(0.0, t_off + 45 - time.time()))
            c.step("Levantar el AP; esperar T11 y la primera medida")
            t_on = time.time()
            banco.ap_on()
            vuelta = reg.esperar(re.escape(T11), 100, desde_ts=t_on)
            fin = t_on + 90
            while time.time() < fin and not _ciclo(_del_nodo(sub.mensajes(), nodo, t_on), base):
                time.sleep(1)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        textos = [e["text"] for e in ent]
        assert t16, "sin con: OPERATIVO -> CONECTANDO_WIFI (wifi_down) en 30 s (T16)"
        i16 = next(i for i, t in enumerate(textos) if "con: OPERATIVO -> CONECTANDO_WIFI (wifi_down)" in t)
        sig = next((t for t in textos[i16 + 1:] if "wifi: intento " in t), None)
        dt = (_ms(sig) - _ms(textos[i16])) / 1000 if sig else None
        t15 = [t for t in textos if "con: OPERATIVO -> CONECTANDO_BROKER" in t]
        del_nodo = _del_nodo(msgs, nodo, t_on)
        lwt = [m for m in del_nodo if m["payload"] == LWT]
        primero = next((m for m in del_nodo if m["payload"] != LWT), None)
        medida = _ciclo(del_nodo, base)
        c.note("", "## Resultado", "",
               f"- T16 a {(t16['ts'] - t_off):+.1f} s de apagar el AP; siguiente «wifi: intento» a "
               f"{dt if dt is not None else '-'} s (límite 2 s)",
               f"- AP de vuelta: T11 {'sí' if vuelta else 'no'}; primer mensaje del nodo: "
               f"{primero['topic'].replace(base, '<base>') if primero else '-'}; Last Will de la sesión "
               f"anterior publicado por el broker: {len(lwt)}",
               f"- status online: {(medida['t'] - t_on) if medida else float('nan'):+.1f} s (límite 90 s)")
        assert not t15, f"la pérdida del Wi-Fi pasó por T15: {t15[:1]}"
        assert dt is not None and dt <= 2.0, f"el siguiente «wifi: intento» llegó a {dt} s de T16"
        _sin_reinicio(ent)
        assert vuelta, f"sin {T11} en 100 s tras levantar el AP"
        assert primero and primero["topic"] == f"{base}/status" and json.loads(primero["payload"]).get("estado") == "online", \
            f"el primer mensaje tras la reconexión no es status online (FR-MQTT-06): {primero}"
        assert medida and medida["t"] - t_on <= 90, "ningún status online en ≤ 90 s tras volver el AP (clima:FR-CON-03 por FR-HER-01)"
        c.passed(f"T16; siguiente intento a {dt} s; status primero y status online a {medida['t'] - t_on:.1f} s del AP")


REASOCIAR = "con: reasociar (10 min sin broker)"
SIN_BROKER_S = 600            # P25: 10 min con el Wi-Fi asociado y el broker inalcanzable
TOL_REASOCIAR_S = 30
CORTE_A5_S = 25 * 60


def test_tc_con_a5_reasociar_sin_broker(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CON-A5 · FR-CON-A2 (P25), variante con lo que el banco ya tiene: en OPERATIVO se para
    el broker 25 min con el AP arriba (conexión rechazada, no DROP: eso es TC-CON-A4 con
    CR-TB-23). Se espera «con: reasociar» a 10 min y a 20 min ± 30 s de T15 (la segunda cuenta
    empieza al volver a CONECTANDO_BROKER tras la reasociación), ninguna antes de 10 min, sin
    reinicio, y OPERATIVO con status online ≤ 75 s tras arrancar el broker."""
    _reasociacion(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-CON-A5",
                  "Reasociación con el broker caído 25 min", "Parar el broker 25 min con el AP arriba",
                  "Arrancar el broker", lambda banco: banco.broker_off(), lambda banco: banco.broker_on())


SIN_IP = "con: 60 s asociado sin ip (wifi_down)"


@pytest.mark.necesita("bench-dhcp-off")
def test_tc_con_a3_asociado_sin_ip(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CON-A3 · FR-CON-A1 (P24) — en OPERATIVO, el banco apaga el DHCP (CR-TB-24) y reinicia el
    AP: el nodo se asocia sin IP y a los 60 s ± 2 s escribe «con: 60 s asociado sin ip (wifi_down)»;
    sigue intentando (no se queda mudo) y sin reiniciar; con el DHCP de vuelta, OPERATIVO y status
    online ≤ 90 s (clima:FR-CON-03). El banco no ve la asociación: se mide desde el «wifi: intento»
    anterior, con 3 s de margen arriba para asociarse."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CON-A3", "Asociado sin IP 60 s", run_dir, spec="FR-CON-A1 (H-95)") as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            c.step("Apagar el DHCP; apagar y encender el AP (el nodo vuelve a asociarse sin IP)")
            dhcp(tb, False)
            try:
                t_off = time.time()
                banco.ap_off()
                reg.esperar(re.escape("con: OPERATIVO -> CONECTANDO_WIFI (wifi_down)"), 30, desde_ts=t_off)
                banco.ap_on()
                sin_ip = reg.esperar(re.escape(SIN_IP), 150, desde_ts=t_off)
                time.sleep(180)
            finally:
                c.step("Encender el DHCP")
                t_on = time.time()
                dhcp(tb, True)
            vuelta = reg.esperar(re.escape(T11), 100, desde_ts=t_on)
            fin = t_on + 90
            while time.time() < fin and not _ciclo(_del_nodo(sub.mensajes(), nodo, t_on), base):
                time.sleep(1)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        textos = [e["text"] for e in ent]
        assert sin_ip, f"sin «{SIN_IP}» en 150 s con el DHCP apagado"
        i = next(i for i, t in enumerate(textos) if SIN_IP in t)
        intento = next((t for t in reversed(textos[:i]) if "wifi: intento " in t), None)
        d = (_ms(textos[i]) - _ms(intento)) / 1000 if intento else None
        despues = [t for t in textos[i + 1:] if "wifi: intento " in t]
        medida = _ciclo(_del_nodo(msgs, nodo, t_on), base)
        c.note("", "## Resultado", "",
               f"- «{SIN_IP}» a {d} s del «wifi: intento» anterior (límite 60 s ± 2 s más la asociación)",
               f"- intentos después, sin DHCP: {len(despues)}",
               f"- DHCP de vuelta: T11 {'sí' if vuelta else 'no'}; status online a "
               f"{(medida['t'] - t_on) if medida else float('nan'):+.1f} s (límite 90 s)")
        assert d is not None and 58 <= d <= 65, f"«{SIN_IP}» a {d} s del intento"
        assert despues, "el nodo quedó mudo tras el wifi_down sin IP"
        _sin_reinicio(ent)
        assert vuelta, f"sin {T11} en 100 s tras encender el DHCP"
        assert medida and medida["t"] - t_on <= 90, "ningún status online en ≤ 90 s tras volver el DHCP"
        c.passed(f"wifi_down a {d} s sin IP, {len(despues)} intentos después; status online a {medida['t'] - t_on:.1f} s")


@pytest.mark.necesita("bench-broker-blackhole")
def test_tc_con_a4_reasociar_broker_drop(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CON-A4 · FR-CON-A2 (P25) — como TC-CON-A5, pero el banco descarta el tráfico al broker
    (DROP, CR-TB-23) en vez de pararlo: reasociación a 10 y 20 min ± 30 s de T15, ninguna antes,
    sin reinicio, y OPERATIVO con status online ≤ 75 s tras quitar el DROP."""
    _reasociacion(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-CON-A4",
                  "Reasociación con el broker en DROP 25 min", "Poner el broker en DROP 25 min con el AP arriba",
                  "Quitar el DROP", lambda banco: broker_drop(banco.tb, True), lambda banco: broker_drop(banco.tb, False))


def _reasociacion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, tc, titulo, paso_corte, paso_vuelta,
                  cortar, devolver):
    """Cuerpo común de TC-CON-A4 y TC-CON-A5: `cortar(banco)` deja el broker inalcanzable 25 min
    en OPERATIVO y `devolver(banco)` lo trae de vuelta."""
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, tc, titulo, run_dir, spec="FR-CON-A2 (H-95)") as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            c.step(paso_corte)
            t_stop = time.time()
            cortar(banco)
            r1 = reg.esperar(re.escape(REASOCIAR), SIN_BROKER_S + 120, desde_ts=t_stop)
            r2 = r1 and reg.esperar(re.escape(REASOCIAR), SIN_BROKER_S + 180, desde_ts=r1["ts"] + 1)
            resto = CORTE_A5_S - (time.time() - t_stop)
            if resto > 0:
                time.sleep(resto)
            c.step(paso_vuelta)
            t_start = time.time()
            devolver(banco)
            vuelta = reg.esperar(re.escape(T11), 150, desde_ts=t_start)
            time.sleep(10)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        textos = [e["text"] for e in ent]
        t15 = [t for t in textos if "con: OPERATIVO -> CONECTANDO_BROKER (mqtt_down)" in t]
        reas = [t for t in textos if REASOCIAR in t]
        assert t15, "sin T15 al parar el broker"
        ms15 = _ms(t15[0])
        d = [round((_ms(t) - ms15) / 1000, 1) for t in reas]
        medida = _ciclo(_del_nodo(msgs, nodo, t_start), base)
        c.note("", "## Resultado", "",
               f"- reasociaciones desde T15: {d} s (esperadas {SIN_BROKER_S} y {2 * SIN_BROKER_S} s ± {TOL_REASOCIAR_S} s)",
               f"- broker de vuelta: T11 {'sí' if vuelta else 'no'}; status online a "
               f"{(medida['t'] - t_start) if medida else float('nan'):+.1f} s (límite 75 s)")
        _sin_reinicio(ent)
        assert r1 and r2 and len(d) == 2, f"se esperaban 2 reasociaciones en 25 min; hubo {len(d)}: {d}"
        assert abs(d[0] - SIN_BROKER_S) <= TOL_REASOCIAR_S, f"1.ª reasociación a {d[0]} s"
        assert abs(d[1] - 2 * SIN_BROKER_S) <= TOL_REASOCIAR_S, f"2.ª reasociación a {d[1]} s"
        assert vuelta, f"sin {T11} en 150 s tras arrancar el broker"
        assert medida and medida["t"] - t_start <= 75, "ningún status online en ≤ 75 s tras volver el broker"
        c.passed(f"reasociaciones a {d} s de T15, sin reinicio; status online a {medida['t'] - t_start:.1f} s")
