"""TC-CFG-B1 · FR-CFG-A1, §19 (P39, P41) (bench) — un nodo configurado conserva sus valores al
grabar encima una imagen nueva (decisión de Rafael del 13-dic, condición para unir el #114).

La imagen vieja (FW_VIEJO, de antes de `nivel_flotador_pct`: 19 parámetros) se graba con la NVS en
blanco, se aprovisiona y se le cambian `ejercicio_dias` (40) y `consumo_diario_l` (80, unidad anterior) por config/set.
Luego se graba encima la imagen nueva (--firmware-dir) sin borrar la NVS, como una actualización
real: config/state debe traer 40 y `consumo_diario_gal` = 21 (el 80 de la unidad anterior, migrado a galones, P-07 fase 2; no los de fábrica 35 y 13) y `nivel_flotador_pct` = 20. Después,
`nivel_flotador_pct` = 40 por config/set sobrevive a un reinicio. Al final la NVS se borra y la ES32-A
(SLOT2) queda en PORTAL, como estaba (decisión de Rafael del 13-dic).

    FW_VIEJO=.fw-run pytest tests/bench/test_conserva_config.py --firmware-dir .fw-run/<nueva>
"""
import json
import os
import pathlib
import time

import pytest

from benchlib import borrar_nvs, case
from test_mqtt import _a_operativo, _guardar, _nodo, _suscribir, configurado, grabar

T11_ESPERA_S = 90
ORDEN_S = 11                     # FR-ORD-05: una orden admitida cada 10 s


def _ultimo(msgs, topic, desde=0):
    ms = [m for m in msgs if m["topic"] == topic and m["t"] >= desde and m["payload"]]
    return json.loads(ms[-1]["payload"]) if ms else None


def _online(sub, base, version, desde, tope_s):
    """T11 visto por MQTT: status online con `fw` = version, publicado desde `desde`. La consola del banco no
    sirve aquí: tras grabar, el nodo arranca y llega a T11 antes de que se pueda leer (13-dic, 1.ª corrida)."""
    fin = time.time() + tope_s
    while True:
        st = [json.loads(m["payload"]) for m in sub.mensajes()
              if m["topic"] == f"{base}/status" and m["t"] >= desde and m["payload"]]
        hit = next((p for p in st if p.get("estado") == "online" and p.get("fw") == version), None)
        if hit or time.time() > fin:
            return hit
        time.sleep(1)


def _imagen(d):
    d = pathlib.Path(d).resolve()
    bins = sorted(d.glob("firmware_v*.bin"))
    assert len(bins) == 1 and (d / "coldflash" / "flash_args").is_file(), f"imagen incompleta en {d}"
    version = bins[0].stem[len("firmware_v"):]
    return {"dir": d, "version": version, "variant": "bench", "ci_run": None, "commit": None}


def test_tc_cfg_b1_conserva_config(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    if not os.environ.get("FW_VIEJO"):
        pytest.skip("not done: falta FW_VIEJO (la imagen de antes de nivel_flotador_pct)")
    tb = testbench
    viejo = _imagen(os.environ["FW_VIEJO"])
    assert viejo["version"] != firmware["version"], "la imagen vieja y la nueva son la misma"
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    top, estado = f"{base}/config/set", f"{base}/config/state"
    with case(tb, "TC-CFG-B1", "Configuración conservada al grabar encima", run_dir) as c:
        c.note(f"- imagen vieja: `{viejo['version']}`; imagen nueva: `{firmware['version']}`", "")
        try:
            c.step(f"NVS en blanco en {dut_slot}")
            borrar_nvs(tb, dut_slot, tmp_path)
            with configurado(tb, dut_slot, dut_mac, viejo, c, tmp_path) as banco:
                banco.broker_on()
                with _suscribir(tb, nodo) as sub:
                    t0, reg = _a_operativo(tb, dut_slot, banco, c)
                    time.sleep(5)
                    c.step("Imagen vieja: ejercicio_dias=40 y consumo_diario_l=80 (unidad anterior) por config/set")
                    t1 = time.time()
                    sub.publicar(top, '{"param":"ejercicio_dias","v":40}'); time.sleep(ORDEN_S)
                    sub.publicar(top, '{"param":"consumo_diario_l","v":80}'); time.sleep(3)
                    cfg_viejo = _ultimo(sub.mensajes(), estado, t1)

                    c.step("Grabar encima la imagen nueva, sin borrar la NVS; esperar T11")
                    t2 = time.time()
                    grabar(tb, dut_slot, firmware, c)      # el nodo arranca y puede llegar a T11 durante la grabación
                    tb.serial_reset(dut_slot)
                    ok2 = _online(sub, base, firmware["version"], time.time(), T11_ESPERA_S)
                    time.sleep(5)
                    cfg_nuevo = _ultimo(sub.mensajes(), estado, t2)

                    c.step("Imagen nueva: nivel_flotador_pct=40 por config/set; reiniciar y esperar T11")
                    t3 = time.time()
                    sub.publicar(top, '{"param":"nivel_flotador_pct","v":40}'); time.sleep(3)
                    t4 = time.time()
                    tb.serial_reset(dut_slot)
                    ok4 = _online(sub, base, firmware["version"], t4, T11_ESPERA_S)
                    time.sleep(5)
                    msgs = sub.mensajes()
                ent = reg.leer()
                _guardar(c, ent, msgs, t0)
        finally:
            c.step(f"Dejar la ES32-A como estaba: NVS en blanco y PORTAL ({dut_slot})")
            borrar_nvs(tb, dut_slot, tmp_path)
            tb.serial_reset(dut_slot)
        cfg_40 = _ultimo(msgs, estado, t3)
        cfg_tras = _ultimo(msgs, estado, t4)
        campos = ("ejercicio_dias", "consumo_diario_gal", "nivel_flotador_pct")
        ver = lambda p: {k: (p or {}).get(k) for k in campos}
        c.note("", "## Resultado", "",
               f"- imagen vieja tras config/set: {ver(cfg_viejo)}",
               f"- imagen nueva grabada encima: {ver(cfg_nuevo)} (status online con la versión nueva: {bool(ok2)})",
               f"- tras nivel_flotador_pct=40: {ver(cfg_40)}; tras reiniciar: {ver(cfg_tras)}")
        assert cfg_viejo and cfg_viejo.get("ejercicio_dias") == 40 and cfg_viejo.get("consumo_diario_l") == 80 \
            and "nivel_flotador_pct" not in cfg_viejo, f"imagen vieja: {cfg_viejo}"
        assert ok2, "la imagen nueva no publicó status online con su versión (T11) tras grabar encima"
        assert cfg_nuevo and ver(cfg_nuevo) == {"ejercicio_dias": 40, "consumo_diario_gal": 21, "nivel_flotador_pct": 20}, \
            f"la imagen nueva no conservó la configuración: {cfg_nuevo}"
        assert cfg_40 and cfg_40.get("nivel_flotador_pct") == 40, f"config/set nivel_flotador_pct=40: {cfg_40}"
        assert ok4 and cfg_tras and ver(cfg_tras) == {"ejercicio_dias": 40, "consumo_diario_gal": 21, "nivel_flotador_pct": 40}, \
            f"tras reiniciar: {cfg_tras}"
        c.passed("la imagen nueva conserva ejercicio_dias=40 y convierte consumo_diario_l=80 (unidad anterior) a consumo_diario_gal=21, toma nivel_flotador_pct=20 "
                 "de fábrica, y nivel_flotador_pct=40 sobrevive al reinicio; la ES32-A queda en PORTAL")
