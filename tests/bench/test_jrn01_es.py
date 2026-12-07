"""JRN-01.4–01.8 — el recorrido normal con la E/S montada (propietario, 2026-11-14).

01.4–01.6 son un solo recorrido (fixture de módulo) sobre la válvula real: estado inicial,
fuga en la sonda 1 y reapertura. 01.7 (seco con la pinza, manual) y 01.8 (energía) van aparte.
Mientras falte alguna capacidad, quedan en xfail en el setup, antes de tocar el banco (marca
`necesita`, conftest.py). Las horas de las salidas (CR-TB-22) y las del registro serie son del
banco: el «motor parado ≤ 100 ms» compara las dos."""

import json
import re
import time

import pytest

from benchlib import case
from estimulos import (corriente_nivel, finales_valvula, flotador, leer_salidas, mojar_sonda, presion, red,
                       secar_sondas, vbat)
from test_fase2 import _eventos, _ultimo
from test_mqtt import _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado

pytestmark = pytest.mark.journey
VALVULA_S = 60
CERRADA = r"val: \S+ -> cerrada"
ABIERTA = r"val: \S+ -> abierta"
ES = ("bench-lazos-fuga", "bench-salidas-dut", "bench-finales-valvula", "bench-entradas-digitales",
      "nodo-io-montaje", "valvula-real")


def _estado(msgs, base, tema, desde=0):
    return (_ultimo(msgs, f"{base}/{tema}", desde) or {}).get("estado")


@pytest.fixture(scope="module")
def recorrido(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path_factory):
    """JRN-01.4 → 01.5 → 01.6 una vez; devuelve lo observado en cada paso."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    r = {"base": base}
    with case(tb, "JRN-01.4-6", "Estado inicial, fuga y reapertura", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path_factory.mktemp("jrn01")) as banco:
        finales_valvula(tb, "sigue")
        secar_sondas(tb)
        flotador(tb, True)
        red(tb, True)
        banco.broker_on()
        try:
            with _suscribir(tb, nodo) as sub:
                t0, reg = _a_operativo(tb, dut_slot, banco, c)
                c.step("JRN-01.4: estado inicial")
                sub.publicar(f"{base}/valvula/set", '{"accion":"abrir"}')     # abierta desde un arranque en frío
                reg.esperar(ABIERTA, VALVULA_S, desde_ts=t0)
                time.sleep(10)
                with _suscribir(tb, nodo) as ret:                               # solo retenidos
                    time.sleep(5)
                    r["retenidos"] = {m["topic"]: m for m in ret.mensajes() if m["retain"]}
                r["t_ini"] = time.time()
                r["salidas_ini"] = leer_salidas(tb, t0, r["t_ini"])

                c.step("JRN-01.5: mojar la sonda 1")
                r["t_moja"] = time.time()
                mojar_sonda(tb, 1)
                r["cerrada"] = reg.esperar(CERRADA, VALVULA_S, desde_ts=r["t_moja"])
                time.sleep(3)
                r["salidas_fuga"] = leer_salidas(tb, r["t_moja"] - 1, time.time())

                c.step("JRN-01.6: abrir con la sonda mojada; secar; abrir")
                r["t_abrir1"] = time.time()
                sub.publicar(f"{base}/valvula/set", '{"accion":"abrir"}')
                time.sleep(12)
                r["salidas_rechazo"] = leer_salidas(tb, r["t_abrir1"], time.time())
                secar_sondas(tb)
                time.sleep(5)
                r["t_abrir2"] = time.time()
                sub.publicar(f"{base}/valvula/set", '{"accion":"abrir"}')
                r["abierta"] = reg.esperar(ABIERTA, VALVULA_S, desde_ts=r["t_abrir2"])
                time.sleep(3)
                r["msgs"] = sub.mensajes()
        finally:
            secar_sondas(tb)
        r["ent"] = _ultimo_arranque(reg)
        _guardar(c, r["ent"], r["msgs"], t0)
        c.passed("recorrido completo; cada paso lo juzga su prueba (JRN-01.4, 01.5 y 01.6)")
    return r


@pytest.mark.necesita(*ES)
def test_jrn_01_4_estado_inicial(recorrido):
    """JRN-01.4 · FR-PUB-02, FR-VAL-06, FR-BOM-01 — retenidos: valvula/state = abierta, bomba/state =
    permitida, fuga/1..8 = seca, flotador = agua, red = presente; IN1 = IN2 = 0 y relé (GPIO14) en 0."""
    base, ret = recorrido["base"], recorrido["retenidos"]

    def est(tema):
        m = ret.get(f"{base}/{tema}")
        return json.loads(m["payload"]).get("estado") if m and m["payload"] else None
    mal = {t: est(t) for t, v in [("valvula/state", "abierta"), ("bomba/state", "permitida"), ("flotador", "agua"),
                                  ("red", "presente"), *((f"fuga/{n}", "seca") for n in range(1, 9))] if est(t) != v}
    assert not mal, f"retenidos distintos del estado inicial: {mal}"
    ultimo = {}
    for _, s, v in sorted(recorrido["salidas_ini"]):
        ultimo[s] = v
    assert ultimo.get("in1", 0) == 0 and ultimo.get("in2", 0) == 0 and ultimo.get("rele", 0) == 0, f"salidas: {ultimo}"


@pytest.mark.necesita(*ES)
def test_jrn_01_5_fuga_cierra(recorrido):
    """JRN-01.5 · FR-FUG-01, FR-FUG-02, FR-VAL-05, FR-PUB-01 — sonda 1 mojada: IN1 en alto ≤ 1,5 s,
    la válvula llega a «cerrada» y el motor se para ≤ 100 ms; evento fuga (sonda 1) y valvula/state =
    cerrada con bloqueo_fuga = true ≤ 1 s."""
    base, t = recorrido["base"], recorrido["t_moja"]
    sal = sorted(recorrido["salidas_fuga"])
    on = next((ts for ts, s, v in sal if s == "in1" and v and ts >= t), None)
    off = next((ts for ts, s, v in sal if s == "in1" and not v and on and ts > on), None)
    assert on and on - t <= 1.5, f"IN1 en alto a {on - t if on else None} s (límite 1,5 s)"
    assert recorrido["cerrada"], f"la válvula no llegó a «cerrada» en {VALVULA_S} s"
    assert off and abs(off - recorrido["cerrada"]["ts"]) <= 0.1, "el motor no se paró ≤ 100 ms tras «cerrada»"
    msgs = recorrido["msgs"]
    fuga = [(tt, p) for tt, p in _eventos(msgs, base, "fuga", t) if p.get("sonda") == 1]
    vs = next((m for m in msgs if m["topic"] == f"{base}/valvula/state" and m["t"] >= recorrido["cerrada"]["ts"] - 1
               and json.loads(m["payload"] or "{}").get("estado") == "cerrada"), None)
    assert fuga, "sin evento fuga de la sonda 1"
    assert vs and json.loads(vs["payload"]).get("bloqueo_fuga") is True, f"valvula/state: {vs}"
    assert vs["t"] - recorrido["cerrada"]["ts"] <= 1.0, f"valvula/state a {vs['t'] - recorrido['cerrada']['ts']:.2f} s"


@pytest.mark.necesita(*ES)
def test_jrn_01_6_reapertura(recorrido):
    """JRN-01.6 · FR-VAL-07, FR-ORD-01 — con la sonda 1 mojada, abrir se rechaza (fuga_activa) sin
    movimiento; seca, abrir abre: valvula/state = abierta, bloqueo_fuga = false; sin reinicio."""
    base, msgs = recorrido["base"], recorrido["msgs"]
    rech = [p for tt, p in _eventos(msgs, base, "orden_rechazada", recorrido["t_abrir1"]) if tt < recorrido["t_abrir2"]]
    mov = [x for x in recorrido["salidas_rechazo"] if x[1] in ("in1", "in2") and x[2]]
    assert rech and rech[0].get("motivo") == "fuga_activa", f"abrir con la sonda mojada: {rech}"
    assert not mov, f"movimiento con la orden rechazada: {mov[:2]}"
    assert recorrido["abierta"], f"la válvula no abrió en {VALVULA_S} s tras secar"
    v = _ultimo(msgs, f"{base}/valvula/state", recorrido["t_abrir2"]) or {}
    assert v.get("estado") == "abierta" and v.get("bloqueo_fuga") is False, f"valvula/state: {v}"
    _sin_reinicio(recorrido["ent"])


@pytest.mark.necesita("manual-pinza", "bench-tensiones", "bench-fuente-4-20ma", "bench-entradas-digitales",
                      "bench-salidas-dut", "nodo-io-montaje")
def test_jrn_01_7_seco_y_rearme(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """JRN-01.7 · FR-BOM-03, FR-BOM-05 (manual) — t_seco_s=3 y t_rearme_min=2 por config/set; el
    operador pasa por la pinza 0,8 A de la carga conocida y el banco pone presión baja: bomba/state =
    cortada (seco) y relé en 1; luego nivel lleno (20 mA) y flotador con agua 2 min: permitida.
    i_seco_a es el calibrado en el portal al aprovisionar (parámetro del portal, FR-CFG-A3)."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "JRN-01.7", "Seco y rearme", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        corriente_nivel(tb, 20)
        flotador(tb, True)
        presion(tb, 30.0)
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            for p, v in (("t_seco_s", 3), ("t_rearme_min", 2)):
                sub.publicar(f"{base}/config/set", json.dumps({"param": p, "v": v}))
                time.sleep(11)
            try:
                if not tb.human_interaction("Pase el cable de la carga conocida por la pinza (0,8 A) y enciéndala; "
                                            "confirme cuando el multímetro marque 0,8 A", timeout=600):
                    pytest.skip("not done: el operador no confirmó la carga en la pinza")
                c.step("Presión baja con 0,8 A en la pinza")
                t_s = time.time()
                presion(tb, 0.0)
                seco = reg.esperar(r"bom: \S+ -> CORTADA", 30, desde_ts=t_s)
                tb.human_interaction("Apague la carga conocida; confirme", timeout=300)
                c.step("Presión normal, nivel lleno y flotador con agua 2 min")
                presion(tb, 30.0)
                t_r = time.time()
                rearme = reg.esperar(r"bom: \S+ -> PERMITIDA", 200, desde_ts=t_r)
                msgs = sub.mensajes()
                sal = leer_salidas(tb, t_s, time.time())
            finally:
                for p, v in (("t_seco_s", 10), ("t_rearme_min", 10)):
                    sub.publicar(f"{base}/config/set", json.dumps({"param": p, "v": v}))
                    time.sleep(11)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        assert seco, "sin corte por seco con 0,8 A y presión baja"
        cortada = [m for m in msgs if m["topic"] == f"{base}/bomba/state" and t_s <= m["t"] < t_r
                   and json.loads(m["payload"] or "{}").get("estado") == "cortada"]
        assert cortada, "bomba/state no publicó cortada"
        assert any(s == "rele" and v for _, s, v in sal), "el relé no pasó a 1 con el corte por seco"
        assert rearme and rearme["ts"] - t_r >= 115, f"rearme a {rearme['ts'] - t_r if rearme else None} s (2 min)"
        assert _estado(msgs, base, "bomba/state", rearme["ts"]) == "permitida", "bomba/state no volvió a permitida"
        c.passed("corte por seco y rearme a los 2 min")


@pytest.mark.necesita("bench-entradas-digitales", "bench-tensiones", "nodo-io-montaje")
def test_jrn_01_8_sin_red_y_bateria_baja(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """JRN-01.8 · FR-ENE-01, FR-ENE-02, FR-ENE-03 — red presente a 0: el nodo sigue y publica red =
    ausente ≤ 1 s; Vbat de 13,0 a 12,2 V: bateria.estado = baja y un solo evento bateria_baja."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "JRN-01.8", "Sin red y batería baja", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        red(tb, True)
        vbat(tb, 13.0)
        banco.broker_on()
        try:
            with _suscribir(tb, nodo) as sub:
                t0, reg = _a_operativo(tb, dut_slot, banco, c)
                time.sleep(10)
                c.step("Red ausente")
                t_r = time.time()
                red(tb, False)
                time.sleep(5)
                c.step("Vbat a 12,2 V")
                t_b = time.time()
                vbat(tb, 12.2)
                time.sleep(130)                     # dos ciclos de medidas
                msgs = sub.mensajes()
        finally:
            red(tb, True)
            vbat(tb, 13.0)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        aus = next((m for m in msgs if m["topic"] == f"{base}/red" and m["t"] >= t_r
                    and json.loads(m["payload"] or "{}").get("estado") == "ausente"), None)
        baja = [p for _, p in _eventos(msgs, base, "bateria_baja", t_b)]
        assert aus and aus["t"] - t_r <= 1.0, f"red = ausente a {aus['t'] - t_r if aus else None} s (≤ 1 s)"
        assert _estado(msgs, base, "bateria", t_b) == "baja", "bateria.estado no pasó a baja"
        assert len(baja) == 1, f"bateria_baja: {len(baja)} eventos (uno por cambio)"
        _sin_reinicio(ent)
        c.passed("red ausente ≤ 1 s; batería baja con un evento; sin reinicio")
