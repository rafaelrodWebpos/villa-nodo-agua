"""JRN-02 — protección local sin red (propietario, 2026-11-14): un solo recorrido sobre el DUT
con la E/S montada y la válvula real; cada paso es una prueba del plan que lee su parte.

Mientras falte alguna capacidad (lazos, salidas, montaje de E/S, válvula real), las tres quedan
en xfail en el setup, antes de tocar el banco (marca `necesita`, conftest.py)."""

import json
import re
import time

import pytest

from benchlib import case
from estimulos import finales_valvula, leer_salidas, mojar_sonda, secar_sondas
from test_fase2 import _ultimo
from test_mqtt import T11, _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado

pytestmark = [pytest.mark.journey,
              pytest.mark.necesita("bench-lazos-fuga", "bench-salidas-dut", "bench-finales-valvula",
                                   "nodo-io-montaje", "valvula-real")]

ABIERTA = r"val: \S+ -> abierta"
CERRADA = r"val: \S+ -> cerrada"
SALIDA_OP = "con: OPERATIVO -> CONECTANDO_WIFI (wifi_down)"
VALVULA_S = 60            # recorrido de la válvula de bola con margen
SONDA = 3


@pytest.fixture(scope="module")
def recorrido(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path_factory):
    """Recorre JRN-02 una vez: OPERATIVO con la válvula abierta → sin AP ni broker → sonda 3
    mojada → AP y broker de vuelta. Devuelve lo observado en cada paso."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    r = {"base": base}
    with case(tb, "JRN-02", "Protección local sin red", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path_factory.mktemp("jrn02")) as banco:
        finales_valvula(tb, "sigue")
        secar_sondas(tb)
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            c.step("JRN-02.0: abrir la válvula; apagar el AP y el broker")
            t_abrir = time.time()
            sub.publicar(f"{base}/valvula/set", '{"accion":"abrir"}')
            r["abierta"] = reg.esperar(ABIERTA, VALVULA_S, desde_ts=t_abrir) or \
                (_ultimo(sub.mensajes(), f"{base}/valvula/state") or {}).get("estado") == "abierta"   # ya lo estaba
            t_off = time.time()
            banco.ap_off()
            banco.broker_off()
            r["salida_op"] = reg.esperar(re.escape(SALIDA_OP), 30, desde_ts=t_off)

            c.step(f"JRN-02.1: sin red, mojar la sonda {SONDA}")
            time.sleep(10)
            r["t_moja"] = time.time()
            mojar_sonda(tb, SONDA)
            r["fuga"] = reg.esperar(rf"eve: fuga s{SONDA}\b", 10, desde_ts=r["t_moja"])
            r["cerrada"] = reg.esperar(CERRADA, VALVULA_S, desde_ts=r["t_moja"])
            r["salidas"] = leer_salidas(tb, r["t_moja"] - 1, time.time())

            c.step("JRN-02.2: levantar el AP y el broker; leer los retenidos")
            t_on = time.time()
            banco.broker_on()
            banco.ap_on()
            r["vuelta"] = reg.esperar(re.escape(T11), 100, desde_ts=t_on)
            time.sleep(10)
            msgs = sub.mensajes()
        with _suscribir(tb, nodo) as sub2:          # suscripción nueva: solo llegan los retenidos
            time.sleep(5)
            r["retenidos"] = {m["topic"]: m for m in sub2.mensajes() if m["retain"]}
        secar_sondas(tb)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        r["textos"] = [e["text"] for e in ent]
        r["ent"] = ent
        c.passed("recorrido completo; cada paso lo juzga su prueba (JRN-02.0, 02.1 y 02.2)")
    return r


def test_jrn_02_0_salida_de_operativo(recorrido):
    """JRN-02.0 · FR-HER-02 — en OPERATIVO con la válvula abierta, el banco apaga el broker y el
    AP: el log muestra OPERATIVO → CONECTANDO_WIFI."""
    assert recorrido["abierta"], f"la válvula no llegó a «abierta» en {VALVULA_S} s"
    assert recorrido["salida_op"], f"sin «{SALIDA_OP}» en 30 s tras apagar el AP y el broker"


def test_jrn_02_1_fuga_sin_red(recorrido):
    """JRN-02.1 · FR-FUG-02, FR-HER-02 — sin Wi-Fi ni broker, la sonda 3 mojada: IN1 en alto
    ≤ 1,5 s y la válvula llega a «cerrada», sin reinicio."""
    t = recorrido["t_moja"]
    in1 = [ts for ts, s, v in recorrido["salidas"] if s == "in1" and v and ts >= t]
    assert recorrido["fuga"], f"sin «eve: fuga s{SONDA}» en 10 s"
    assert in1 and in1[0] - t <= 1.5, f"IN1 en alto a {in1[0] - t if in1 else None} s (límite 1,5 s)"
    assert recorrido["cerrada"], f"la válvula no llegó a «cerrada» en {VALVULA_S} s"
    _sin_reinicio(recorrido["ent"])


def test_jrn_02_2_retenidos_al_volver(recorrido):
    """JRN-02.2 · FR-PUB-02, FR-PER-01 — con el AP y el broker de vuelta, OPERATIVO y retenidos
    valvula/state = cerrada con bloqueo_fuga = true y fuga/3 = mojada, sin intervención."""
    base, ret = recorrido["base"], recorrido["retenidos"]
    assert recorrido["vuelta"], f"sin {T11} en 100 s tras devolver el AP y el broker"
    val = ret.get(f"{base}/valvula/state")
    sonda = ret.get(f"{base}/fuga/{SONDA}")
    assert val, "sin valvula/state retenido"
    v = json.loads(val["payload"])
    assert v.get("estado") == "cerrada" and v.get("bloqueo_fuga") is True, f"valvula/state retenido: {v}"
    assert sonda and json.loads(sonda["payload"]).get("estado") == "mojada", f"fuga/{SONDA} retenido: {sonda}"
