"""Regresión de unidades (FSD 0.8.21, regla del propietario 2026-12-06: la presión va siempre en psi).
Comprueba en vivo, sin estímulos de E/S: el tópico `presion` lleva "u":"psi"; el Discovery de HA de la
presión anuncia psi; config/state trae p_min_psi = 7 y ningún p_min_bar; config/set acepta
p_min_psi = 10,5 (config/state con 10,5), rechaza 2 y 76 sin cambio (rango 3–75) y vuelve a 7."""
import json
import time

from benchlib import case
from test_fase2 import _eventos, _ultimo
from test_mqtt import _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado


def _payloads(msgs, topic, desde=0):
    out = []
    for m in msgs:
        if m["topic"] == topic and m["payload"] and m["t"] >= desde:
            try:
                out.append(json.loads(m["payload"]))
            except ValueError:
                pass
    return out


def test_psi_presion_y_p_min(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-PRE-A2 · FR-PRE-01, §9 (tópico presion), §14 (HA), §19 (p_min_psi) — regresión del cambio de unidades."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    top = f"{base}/config/set"
    with case(tb, "TC-PRE-A2", "Presión en psi y p_min_psi", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            c.step("Esperar una publicación de presion (cada 60 s) y el Discovery")
            fin = time.time() + 75
            while time.time() < fin and not _payloads(sub.mensajes(), f"{base}/presion", t0):
                time.sleep(2)
            c.step("config/set p_min_psi = 10,5; luego 2 y 76 (fuera de rango); luego 7")
            t1 = time.time()
            sub.publicar(top, '{"param":"p_min_psi","v":10.5}'); time.sleep(2)
            t2 = time.time()
            for v in (2, 76):
                sub.publicar(top, f'{{"param":"p_min_psi","v":{v}}}'); time.sleep(2)
            time.sleep(max(0.0, t1 + 11 - time.time()))   # FR-ORD-05: una admitida cada 10 s
            t3 = time.time()
            sub.publicar(top, '{"param":"p_min_psi","v":7}'); time.sleep(3)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        pres = _payloads(msgs, f"{base}/presion", t0)
        disc = _payloads(msgs, f"homeassistant/sensor/{nodo}/presion/config")
        cfg_ini = next(iter(_payloads(msgs, f"{base}/config/state", 0)), None)
        cfg105 = _ultimo([m for m in msgs if m["t"] < t2], f"{base}/config/state", t1)
        rech = _eventos(msgs, base, "orden_rechazada", t2)
        estados_malos = [m for m in msgs if m["topic"] == f"{base}/config/state" and t2 <= m["t"] < t3]
        cfg7 = _ultimo(msgs, f"{base}/config/state", t3)
        a4 = [e["text"].strip() for e in ent if "ana: " in e["text"]][-1:]
        c.note("", "## Resultado", "",
               f"- presion: {len(pres)} publicaciones; última: {json.dumps(pres[-1]) if pres else None}",
               f"- Discovery de la presión: unit_of_measurement = {disc[-1].get('unit_of_measurement') if disc else None}",
               f"- config/state inicial: p_min_psi = {cfg_ini.get('p_min_psi') if cfg_ini else None}; "
               f"p_min_bar presente: {('p_min_bar' in cfg_ini) if cfg_ini else None}",
               f"- tras p_min_psi=10,5: {cfg105.get('p_min_psi') if cfg105 else None}; rechazos de 2 y 76: {len(rech)}; "
               f"config/state con los rechazos: {len(estados_malos)}; tras volver a 7: {cfg7.get('p_min_psi') if cfg7 else None}",
               f"- consola A4: {a4}")
        assert pres and all(p.get("u") == "psi" for p in pres), f"presion sin psi: {pres[-3:]}"
        assert disc and disc[-1].get("unit_of_measurement") == "psi", f"Discovery de la presión: {disc[-1:] }"
        assert cfg_ini and cfg_ini.get("p_min_psi") == 7 and "p_min_bar" not in cfg_ini, f"config/state inicial: {cfg_ini}"
        assert cfg105 and cfg105.get("p_min_psi") == 10.5, f"tras p_min_psi=10,5: {cfg105}"
        assert len(rech) == 2 and not estados_malos, f"rechazos {len(rech)}/2; config/state {len(estados_malos)}"
        assert cfg7 and cfg7.get("p_min_psi") == 7, f"tras volver a 7: {cfg7}"
        _sin_reinicio(ent)
        c.passed(f"presion en psi ({len(pres)} publicaciones), HA en psi, p_min_psi 7 → 10,5 → 7, 2 y 76 rechazados")
