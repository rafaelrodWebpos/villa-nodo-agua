"""TC-IO-A7 y TC-CIC-A2 — pruebas manuales de la pinza (CR-TB-21 retirada: el operador pasa por la
pinza la carga conocida de 9 V CA y la mide con el multímetro). Quedan en xfail por la marca
`necesita` hasta que la E/S del nodo esté montada y la carga de la pinza esté lista."""
import json
import re
import time

import pytest

from benchlib import case
from estimulos import leer_salidas
from test_mqtt import _a_operativo, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado

N_VUELTAS, I_CARGA = 10, 1.0          # N·I = 10 A, dentro de 5–25 A (TC-IO-A7)
VALVULA_S = 60


def _corrientes(msgs, base, desde):
    out = []
    for m in msgs:
        if m["topic"] == f"{base}/corriente_bomba" and m["t"] >= desde and m["payload"]:
            try:
                out.append(json.loads(m["payload"]).get("v"))
            except ValueError:
                continue
    return [v for v in out if v is not None]


def _operador(tb, msg):
    if not tb.human_interaction(msg, timeout=600):
        pytest.skip("not done: el operador no confirmó el acto físico")


@pytest.mark.necesita("bench-operator-prompt", "nodo-io-montaje", "manual-pinza")
def test_tc_io_a7_corriente_pinza(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-IO-A7 · FR-IO-04 (manual) — el operador pasa por la pinza N vueltas de la carga conocida de
    60 Hz con I medida en el multímetro (N·I = 10 A) → corriente_bomba publicada = N·I ± 1,5 A."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    esperada = N_VUELTAS * I_CARGA
    with case(tb, "TC-IO-A7", "Corriente de la pinza", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            _, reg = _a_operativo(tb, dut_slot, banco, c)
            c.step(f"El operador pasa {N_VUELTAS} vueltas de la carga de {I_CARGA} A por la pinza")
            try:
                _operador(tb, f"Pase {N_VUELTAS} vueltas del cable de la carga conocida por la pinza, enciéndala "
                              f"y ajústela hasta que el multímetro marque {I_CARGA} A; confirme")
                t = time.time() + 5
                time.sleep(35)
                msgs = sub.mensajes()
            finally:
                tb.human_interaction("Apague la carga de la pinza; confirme", timeout=600)
        val = _corrientes(msgs, base, t)
        c.note("", "## Resultado", "", f"- esperada {esperada} A; publicadas {val}")
        assert val, "sin corriente_bomba publicada con la carga en la pinza"
        assert all(abs(v - esperada) <= 1.5 for v in val), f"corriente fuera de {esperada} ± 1,5 A: {val}"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed(f"corriente_bomba {min(val):.1f}–{max(val):.1f} A con N·I = {esperada} A")


@pytest.mark.necesita("bench-operator-prompt", "bench-salidas-dut", "nodo-io-montaje", "manual-pinza")
def test_tc_cic_a2_ciclado_valvula_cerrada(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CIC-A2 · FR-CIC-02, FR-CIC-03 (manual) — válvula CERRADA; el operador conecta y desconecta 6
    veces la carga conocida (0,8 A > i_marcha_a = 0,5 A de fábrica) que pasa por la pinza →
    ciclado_anormal con valvula=cerrada, una vez; ni la válvula ni el permiso cambian."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CIC-A2", "Ciclado anormal con la válvula cerrada", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            _, reg = _a_operativo(tb, dut_slot, banco, c)
            c.step("Cerrar la válvula (valvula/set) y esperar CERRADA")
            t = time.time()
            sub.publicar(f"{base}/valvula/set", '{"accion":"cerrar"}')
            reg.esperar(r"val: \w+ -> cerrada", VALVULA_S, desde_ts=t)
            time.sleep(5)
            t0 = time.time()
            for i in range(1, 7):
                c.step(f"Arranque {i} de 6")
                _operador(tb, f"Arranque {i} de 6: conecte la carga de 0,8 A que pasa por la pinza, espere 5 s, "
                              "desconéctela y confirme")
                time.sleep(3)
            time.sleep(10)
            msgs = sub.mensajes()
        lin = [e["text"] for e in _ultimo_arranque(reg) if e.get("ts", 0) >= t0 and "ciclado_anormal" in e["text"]]
        ev = [json.loads(m["payload"]) for m in msgs if m["topic"] == f"{base}/evento" and m["t"] >= t0
              and json.loads(m["payload"]).get("tipo") == "ciclado_anormal"]
        cambios = [m for m in msgs if m["t"] >= t0 and m["topic"] in (f"{base}/valvula/state", f"{base}/bomba/state")]
        mov = [x for x in leer_salidas(tb, t0, time.time()) if x[1] in ("in1", "in2", "rele") and x[2]]
        c.note("", "## Resultado", "", f"- registro: {lin}", f"- eventos: {ev}",
               f"- cambios de válvula o bomba: {len(cambios)}; salidas movidas: {mov}")
        assert len(ev) == 1, f"ciclado_anormal publicados: {len(ev)} (uno)"
        assert lin and re.search(r"n=6 valvula=cerrada", lin[0]), f"línea de ciclado: {lin}"
        assert not cambios and not mov, "el ciclado cambió la válvula o el permiso (FR-CIC-03)"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed("ciclado_anormal con valvula=cerrada, una vez; válvula y permiso sin cambios")
