"""TC-SON-A4 y TC-SON-A5 — referencia de los lazos en falla (FR-SON-04) y cierre preventivo con la
casa cerrada (FR-SON-05, V24, V25). Necesitan la referencia programable (tercer canal de CR-TB-20),
los lazos (CR-TB-16), el botón (CR-TB-18), los finales (CR-TB-17) y la lectura de salidas (CR-TB-22):
quedan en xfail por la marca `necesita` hasta que esas capacidades pasen a `yes`."""
import json
import re
import time

import pytest

from benchlib import case
from estimulos import abrir_lazo, boton, finales_valvula, leer_salidas, secar_sondas, vref_lazos
from test_fase2_es import _patron
from test_mqtt import _a_operativo, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado

VREF_OK, VREF_FALLA = 3.3, 2.5
VALVULA_S = 60


@pytest.mark.necesita("bench-vref-lazos", "bench-salidas-dut", "nodo-io-montaje")
def test_tc_son_a4_falla_vref(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-SON-A4 · FR-SON-04, FR-LOC-04 — A3 a 2,5 V durante 6 s y de vuelta a 3,3 V: un solo
    falla_vref a 5 s ± 1 s, línea «son: vref nominal», LED rojo a 1 Hz; sin repetidos ni reinicio."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-SON-A4", "Referencia de los lazos en falla", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        vref_lazos(tb, VREF_OK)
        try:
            with _suscribir(tb, nodo) as sub:
                _, reg = _a_operativo(tb, dut_slot, banco, c)
                time.sleep(10)
                c.step(f"Bajar A3 a {VREF_FALLA} V durante 6 s y devolverla a {VREF_OK} V")
                t = time.time()
                vref_lazos(tb, VREF_FALLA)
                time.sleep(6)
                vref_lazos(tb, VREF_OK)
                t_vuelta = time.time()
                time.sleep(20)
                msgs = sub.mensajes()
        finally:
            vref_lazos(tb, VREF_OK)
        ent = [e for e in _ultimo_arranque(reg) if e.get("ts", 0) >= t]
        fallas = [e["ts"] - t for e in ent if "eve: falla_vref" in e["text"]]
        nominal = [e for e in ent if "son: vref nominal" in e["text"]]
        ev = [m for m in msgs if m["topic"] == f"{base}/evento" and m["t"] >= t
              and json.loads(m["payload"]).get("tipo") == "falla_vref"]
        rojo = [x for x in _patron(leer_salidas(tb, t, t_vuelta), "led_rojo") if x >= t + 5]
        periodo = [b - a for a, b in zip(rojo, rojo[1:])]
        c.note("", "## Resultado", "", f"- falla_vref en el registro a {[round(x, 1) for x in fallas]} s",
               f"- eventos falla_vref: {len(ev)}; «son: vref nominal»: {len(nominal)}",
               f"- LED rojo tras la falla: {len(rojo)} encendidos, periodos {[round(p, 2) for p in periodo]}")
        assert len(fallas) == 1 and 4 <= fallas[0] <= 6, f"falla_vref fuera de 5 s ± 1 s o repetido: {fallas}"
        assert len(ev) == 1, f"eventos falla_vref publicados: {len(ev)} (uno)"
        assert nominal, "sin «son: vref nominal» con la referencia en falla"
        assert len(rojo) >= 1 and all(0.9 <= p <= 1.1 for p in periodo), "LED rojo no parpadea a 1 Hz"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed(f"falla_vref a {fallas[0]:.1f} s, una vez; vref nominal y LED rojo 1 Hz")


def _cierre(tb, reg, desde, t_estimulo):
    """Instante de IN1 en alto (cierre) desde `desde` y la línea del cambio de la válvula."""
    lin = reg.esperar(r"val: abierta -> cerrando \(sondas\)", 15, desde_ts=desde)
    time.sleep(VALVULA_S / 6)
    sal = leer_salidas(tb, desde, time.time())
    in1 = next((x for x in _patron(sal, "in1") if x >= desde), None)
    return lin, (in1 - t_estimulo) if in1 else None


def _abrir(sub, base, reg, c):
    c.step("Abrir la válvula (valvula/set) y esperar ABIERTA")
    t = time.time()
    sub.publicar(f"{base}/valvula/set", '{"accion":"abrir"}')
    assert reg.esperar(r"val: \w+ -> abierta", VALVULA_S, desde_ts=t), "la válvula no llegó a ABIERTA"


@pytest.mark.necesita("bench-lazos-fuga", "bench-vref-lazos", "bench-entradas-digitales", "bench-salidas-dut",
                      "bench-finales-valvula", "valvula-real", "nodo-io-montaje")
def test_tc_son_a5_cierre_casa_cerrada(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-SON-A5 · FR-SON-05, V24, V25 — válvula ABIERTA, broker y Wi-Fi caídos, casa_cerrada=true:
    lazos 2 y 7 abiertos → IN1 en alto a 5 s + 500 ms del segundo lazo, cierre por `sondas`,
    bloqueo_fuga sin cambio; pulsación larga rechazada (sondas_en_falla); sin reapertura al secar.
    Lo mismo con la referencia en falla. Con casa_cerrada=false, solo falla_sonda, sin movimiento.
    Los lazos siguen abiertos más de 6 s, hasta después de la pulsación (la válvula tarda en cerrar)."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    res = {}
    with case(tb, "TC-SON-A5", "Cierre preventivo con la casa cerrada", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        secar_sondas(tb)
        vref_lazos(tb, VREF_OK)
        finales_valvula(tb, "sigue")
        try:
            with _suscribir(tb, nodo) as sub:
                _, reg = _a_operativo(tb, dut_slot, banco, c)
                for caso, cortar in (("lazos", lambda: (abrir_lazo(tb, 2), abrir_lazo(tb, 7))),
                                     ("vref", lambda: vref_lazos(tb, VREF_FALLA))):
                    sub.publicar(f"{base}/config/set", json.dumps({"param": "casa_cerrada", "v": True}))
                    time.sleep(3)
                    _abrir(sub, base, reg, c)
                    c.step(f"[{caso}] Apagar broker y AP; provocar la condición")
                    banco.broker_off()
                    banco.ap_off()
                    time.sleep(5)
                    t = time.time()
                    cortar()
                    t_est = time.time()
                    lin, dt = _cierre(tb, reg, t, t_est)
                    assert reg.esperar(r"val: cerrando -> cerrada", VALVULA_S, desde_ts=t), f"[{caso}] no llegó a CERRADA"
                    c.step(f"[{caso}] Pulsación larga con la condición presente")
                    t_p = time.time()
                    boton(tb, 3500)
                    rech = reg.esperar(r"sondas_en_falla", 10, desde_ts=t_p)
                    secar_sondas(tb)
                    vref_lazos(tb, VREF_OK)
                    t_s = time.time()
                    time.sleep(30)
                    reab = [x for x in _patron(leer_salidas(tb, t_p, time.time()), "in2")]
                    res[caso] = {"linea": bool(lin), "dt": dt, "rechazo": bool(rech), "in2": reab, "t_s": t_s}
                    c.step(f"[{caso}] Devolver AP y broker; leer valvula/state")
                    banco.ap_on()
                    banco.broker_on()
                    assert reg.esperar(r"OPERATIVO", 90, desde_ts=t_s), f"[{caso}] no volvió a OPERATIVO"
                    time.sleep(10)
                    est = [json.loads(m["payload"]) for m in sub.mensajes()
                           if m["topic"] == f"{base}/valvula/state" and m["t"] >= t_s and m["payload"]]
                    res[caso]["state"] = est[-1] if est else None

                c.step("casa_cerrada=false (como la imagen de banco); lazos 2 y 7 abiertos 6 s")
                sub.publicar(f"{base}/config/set", json.dumps({"param": "casa_cerrada", "v": False}))
                time.sleep(3)
                _abrir(sub, base, reg, c)
                banco.broker_off()
                banco.ap_off()
                time.sleep(5)
                t = time.time()
                abrir_lazo(tb, 2)
                abrir_lazo(tb, 7)
                time.sleep(6)
                secar_sondas(tb)
                time.sleep(10)
                mov = [x for x in leer_salidas(tb, t, time.time()) if x[1] in ("in1", "in2") and x[2]]
                falla_s = reg.esperar(r"eve: falla_sonda", 0, desde_ts=t)
        finally:
            secar_sondas(tb)
            vref_lazos(tb, VREF_OK)
        c.note("", "## Resultado", "", *(f"- {k}: {v}" for k, v in res.items()),
               f"- casa_cerrada=false: movimientos {mov}, falla_sonda {bool(falla_s)}")
        for caso, r in res.items():
            assert r["linea"], f"[{caso}] sin «val: abierta -> cerrando (sondas)»"
            assert r["dt"] is not None and 4.5 <= r["dt"] <= 5.5, f"[{caso}] IN1 a {r['dt']} s (5 s + 500 ms)"
            assert r["rechazo"], f"[{caso}] pulsación larga sin rechazo sondas_en_falla (V25)"
            assert not r["in2"], f"[{caso}] la válvula se volvió a abrir: {r['in2']}"
            st = r["state"] or {}
            assert st.get("cerrada_por") == "sondas" and not st.get("bloqueo_fuga"), f"[{caso}] valvula/state {st}"
        assert falla_s and not mov, "con casa_cerrada=false: sin falla_sonda o con movimiento de la válvula"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed("cierre por sondas con lazos y con la referencia; pulsación rechazada; sin cierre con casa_cerrada=false")


@pytest.mark.necesita("bench-ads-desconexion", "bench-salidas-dut", "nodo-io-montaje")
def test_tc_io_a6_ads_desconectado(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-IO-A6 · FR-IO-06, FR-SON-05 — el operador desconecta el ADS1115 0x49 en marcha (acto físico):
    falla_adc y sondas 5–8 en falla ≤ 2 s, sin pánico. Con casa_cerrada=false, sin cierre; con
    casa_cerrada=true, cierre por V24 (cerrada_por=sondas). No debe: reinicio."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    res = {}
    with case(tb, "TC-IO-A6", "ADS1115 0x49 desconectado en marcha", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        secar_sondas(tb)
        try:
            with _suscribir(tb, nodo) as sub:
                _, reg = _a_operativo(tb, dut_slot, banco, c)
                for casa in (False, True):
                    sub.publicar(f"{base}/config/set", json.dumps({"param": "casa_cerrada", "v": casa}))
                    time.sleep(3)
                    _abrir(sub, base, reg, c)
                    c.step(f"casa_cerrada={casa}: el operador desconecta el ADS1115 0x49")
                    tb.human_interaction("Desconecta el ADS1115 0x49 (sondas 5–8) del bus I²C y pulsa Hecho", 300)
                    t = time.time()
                    adc = reg.esperar(r"eve: falla_adc 0x49", 10, desde_ts=t - 5)
                    sondas = {int(m) for e in reg.leer() if e.get("ts", 0) >= t - 5
                              for m in re.findall(r"son: s([5-8]) falla", e["text"])}
                    time.sleep(VALVULA_S / 6)
                    mov = [x for x in leer_salidas(tb, t - 5, time.time()) if x[1] == "in1" and x[2]]
                    cierre = reg.esperar(r"val: abierta -> cerrando \(sondas\)", 0, desde_ts=t - 5)
                    res[casa] = {"adc": adc and adc["ts"] - (t - 5), "sondas": sorted(sondas), "in1": bool(mov),
                                 "cierre": bool(cierre)}
                    tb.human_interaction("Vuelve a conectar el ADS1115 0x49 y pulsa Hecho", 300)
                    time.sleep(75)          # A-40 (P59): `falla_adc` no se repite hasta 60 s después de la falla anterior
        finally:
            secar_sondas(tb)
        c.note("", "## Resultado", "", *(f"- casa_cerrada={k}: {v}" for k, v in res.items()))
        for casa, r in res.items():
            assert r["adc"] is not None, f"[{casa}] sin «eve: falla_adc 0x49»"
            assert r["sondas"] == [5, 6, 7, 8], f"[{casa}] sondas en falla: {r['sondas']} (5–8)"
        assert not res[False]["in1"] and not res[False]["cierre"], "cierre con casa_cerrada=false"
        assert res[True]["in1"] and res[True]["cierre"], "sin cierre por V24 con casa_cerrada=true"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed("falla_adc y sondas 5–8 en falla; cierre solo con casa_cerrada=true; sin reinicio")
