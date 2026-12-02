"""JRN-03 — OTA, reutilizando el recorrido ya probado en el piloto (JRN-02.* de clima: cmd/ota
con la URL de una pre-release ota-test-*, status con ota = en_curso/ok y fw).

Dos condiciones las dejan en xfail: la capacidad (github-test-releases sin probar: publicar la
pre-release es acto del propietario; JRN-03.3 además necesita los lazos y la E/S montada) y la
función (la OTA de la Fase 3 todavía no está en el firmware: xfail estricto, el XPASS avisa que
llegó). El tag y las versiones se fijan aquí al publicar la pre-release."""

import json
import re
import time

import pytest

from benchlib import case
from estimulos import mojar_sonda, secar_sondas
from test_mqtt import _a_operativo, _nodo, _suscribir, configurado

pytestmark = [pytest.mark.journey, pytest.mark.xfail(strict=True, reason="OTA de la Fase 3 sin implementar en el firmware (FSD §OTA)")]

TAG = "ota-test-1"                                   # pre-release de este repo (acto del propietario)
REL = f"https://github.com/rafaelrodWebpos/villa-nodo-agua/releases/download/{TAG}/"
B = "0.0.1-ota-test.1.1"                             # versión de firmware_b.bin
BOOT = re.compile(r"boot: \S+ fw=(\S+) reset=(\w+) part=(\w+) img=(\w+)")


def _status(sub, base, desde):
    for m in sub.mensajes():
        if m["topic"] == f"{base}/status" and not m["retain"] and m["t"] >= desde and m["payload"]:
            try:
                yield m["t"], json.loads(m["payload"])
            except ValueError:
                continue


def _esperar(sub, base, desde, cond, plazo):
    fin = time.time() + plazo
    while time.time() < fin:
        hit = next(((t, s) for t, s in _status(sub, base, desde) if cond(s)), None)
        if hit:
            return hit
        time.sleep(1)
    return None


def _ota(sub, base, asset):
    t = time.time()
    sub.publicar(f"{base}/cmd/ota", json.dumps({"url": REL + asset}))      # sin retain (clima:FR-OTA-02)
    return t


def _bloqueos(sub, base):
    """FR-PER-02: lo que la imagen nueva tiene que restaurar (bloqueo_fuga y permiso)."""
    out = {}
    for m in sub.mensajes():
        if m["topic"] in (f"{base}/valvula/state", f"{base}/bomba/state") and m["payload"]:
            p = json.loads(m["payload"])
            out[m["topic"]] = (p.get("bloqueo_fuga"), p.get("estado") if m["topic"].endswith("bomba/state") else None)
    return out


@pytest.mark.necesita("bench-ap-internet", "github-test-releases")
def test_jrn_03_1_ota_a_b(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """JRN-03.1 · clima:T17, T19, clima:FR-OTA-02/06, FR-PER-02 — orden OTA (sin retain) con la URL de
    la versión B: status pasa por ota = en_curso y ota = ok, fw = B ≤ 120 s del ok; los bloqueos de
    NVS siguen iguales tras el reinicio."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "JRN-03.1", "OTA a la versión B", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            _, reg = _a_operativo(tb, dut_slot, banco, c, internet=True)
            time.sleep(10)
            antes = _bloqueos(sub, base)
            c.step(f"cmd/ota → {TAG}/firmware_b.bin")
            t = _ota(sub, base, "firmware_b.bin")
            en = _esperar(sub, base, t, lambda s: s.get("ota") == "en_curso", 10)
            ok = _esperar(sub, base, t, lambda s: s.get("ota") == "ok", 240)
            nuevo = ok and _esperar(sub, base, ok[0], lambda s: s.get("fw") == B, 180)
            boot = reg.esperar(re.escape(f"fw={B}"), 30, desde_ts=t)
            time.sleep(15)
            despues = _bloqueos(sub, base)                # el último valor de cada tópico
        c.note("", "## Resultado", "", f"- en_curso {bool(en)}, ok {bool(ok)}, fw = B {bool(nuevo)}",
               f"- bloqueos antes {antes}, después {despues}")
        assert en and ok, "status no pasó por ota = en_curso y ota = ok"
        assert nuevo and nuevo[0] - ok[0] <= 120, "fw = B no llegó ≤ 120 s tras ota = ok"
        assert boot and BOOT.search(boot["text"]).group(4) == "pendiente", "boot de B sin img=pendiente"
        assert antes == despues, f"los bloqueos de NVS cambiaron con la OTA: {antes} → {despues}"
        c.passed(f"OTA a {B} en {nuevo[0] - ok[0]:.0f} s del ok; bloqueos iguales")


@pytest.mark.necesita("bench-ap-internet", "github-test-releases")
def test_jrn_03_2_rollback(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """JRN-03.2 · clima:FR-OTA-07, FR-OTA-A2 — OTA con una imagen ota-test-* que no alcanza OPERATIVO:
    boot con img=pendiente, «ota: rollback» y vuelta a la versión de partida ≤ 300 s."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    a = firmware["version"]
    with case(tb, "JRN-03.2", "Rollback de una imagen que no llega a OPERATIVO", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            _, reg = _a_operativo(tb, dut_slot, banco, c, internet=True)
            t = _ota(sub, base, "firmware_sin_mqtt.bin")
            assert _esperar(sub, base, t, lambda s: s.get("ota") == "ok", 240), "sin ota = ok"
            b = reg.esperar(r"fw=\S+ .*img=pendiente", 60, desde_ts=t)
            assert b, "sin boot de la imagen nueva con img=pendiente"
            rb = reg.esperar(re.escape("ota: rollback"), 330, desde_ts=b["ts"])
            ba = rb and reg.esperar(re.escape(f"fw={a} "), 60, desde_ts=rb["ts"])
        c.note("", "## Resultado", "", f"- rollback a {rb['ts'] - b['ts'] if rb else None} s del boot pendiente")
        assert rb and rb["ts"] - b["ts"] <= 300, "sin «ota: rollback» ≤ 300 s"
        assert ba, f"no volvió a arrancar {a}"
        c.passed(f"rollback a {rb['ts'] - b['ts']:.0f} s; de vuelta en {a}")


@pytest.mark.necesita("bench-ap-internet", "bench-lazos-fuga", "nodo-io-montaje")
def test_jrn_03_3_ota_rechazada_con_fuga(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """JRN-03.3 · FR-OTA-A1 — con la sonda 1 mojada, una orden OTA se rechaza con
    ota = rechazado:ocupado y no empieza la descarga."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "JRN-03.3", "OTA rechazada con una sonda mojada", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        try:
            mojar_sonda(tb, 1)
            with _suscribir(tb, nodo) as sub:
                _, reg = _a_operativo(tb, dut_slot, banco, c, internet=True)
                time.sleep(10)
                t = _ota(sub, base, "firmware_b.bin")
                rech = _esperar(sub, base, t, lambda s: s.get("ota") == "rechazado:ocupado", 30)
                time.sleep(20)
                en = _esperar(sub, base, t, lambda s: s.get("ota") == "en_curso", 1)
                desc = [e["text"] for e in reg.leer() if e.get("ts", 0) >= t and re.search(r"ota: \d+ %", e["text"])]
        finally:
            secar_sondas(tb)
        assert rech, "sin ota = rechazado:ocupado con la sonda mojada"
        assert not en and not desc, "la descarga empezó con la sonda mojada"
        c.passed("OTA rechazada (ocupado) sin descarga")
