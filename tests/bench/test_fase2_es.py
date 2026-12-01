"""Pruebas de banco de la Fase 2 que necesitan E/S del banco que todavía no existe (lazos de fuga,
finales de la válvula y lectura de las salidas: CR-TB-16, CR-TB-17 y CR-TB-22). Llevan la marca
`necesita(...)`: quedan en xfail, sin tocar el banco, hasta que sus capacidades pasen a `yes` en el
plan. Los estímulos que faltan están en estimulos.py."""
import json
import re
import time

import pytest

from benchlib import Registro, aprovisionar, case
from estimulos import finales_valvula, leer_salidas, mojar_sonda, secar_sondas
from test_fase2 import _eventos, _ultimo
from test_mqtt import (BROKER_BANCO, Banco, _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir,
                       _ultimo_arranque, configurado, grabar)

NVS_OFFSET, NVS_TAM = "0x9000", 0x6000          # partitions.csv
FALLA_NVS = r"eve: falla_nvs motivo=(borrada|init)"
ARRANQUE = r"boot: .* fw="


def _nvs_a_ceros(tb, slot, c, tmp_path):
    """Escribe ceros en toda la partición nvs (FR-PER-04, fila de banco)."""
    f = tmp_path / "nvs_ceros.bin"
    f.write_bytes(bytes(NVS_TAM))
    c.step(f"Escribir ceros en toda la partición nvs ({NVS_OFFSET}, {NVS_TAM} bytes)")
    res = tb.flash(slot, {NVS_OFFSET: str(f)}, chip="esp32s3")
    assert res.get("ok") and res.get("returncode", 0) == 0, f"flash de la nvs falló: {res.get('error') or res}"


def _arranques(ent):
    return [e for e in ent if re.search(ARRANQUE, e.get("text", ""))]


def _patron(cambios, salida):
    """Instantes en que `salida` pasa a 1."""
    return [t for t, s, v in cambios if s == salida and v]


@pytest.mark.necesita("bench-lazos-fuga", "bench-finales-valvula", "bench-salidas-dut")
def test_tc_per_a5_nvs_en_ceros(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-PER-A5 · FR-PER-04 (bench) — ceros en toda la partición nvs y arranque → falla_nvs (borrada o init),
    permiso CORTADA, sin reinicios durante 2 min; con la válvula ABIERTA y la sonda 1 mojada, CERRANDO ≤ 1,5 s."""
    tb = testbench
    with case(tb, "TC-PER-A5", "Arranque con la NVS en ceros", run_dir) as c:
        c.step(f"Precondiciones: grabar la imagen de la CI en {dut_slot}; lazos secos; finales en «abierta»")
        grabar(tb, dut_slot, firmware, c)
        secar_sondas(tb)
        finales_valvula(tb, "abierta")
        _nvs_a_ceros(tb, dut_slot, c, tmp_path)
        t0 = time.time()
        reg = Registro(tb, dut_slot, t0)
        c.step("Resetear el DUT y observar 2 min")
        tb.serial_reset(dut_slot)
        falla = reg.esperar(FALLA_NVS, 30)
        assert falla, "sin «eve: falla_nvs motivo=borrada|init» en 30 s"
        time.sleep(120)
        ent = _ultimo_arranque(reg)
        _sin_reinicio(ent)
        cambios = leer_salidas(tb, t0, time.time())
        rele = [v for _, s, v in cambios if s == "rele"]
        c.step("Mojar la sonda 1 con la válvula ABIERTA")
        tm = mojar_sonda(tb, 1)
        cierra = reg.esperar(r"val: \S+ -> (CERRANDO|cerrando)", 10, desde_ts=tm)
        ent = _ultimo_arranque(reg)
        c.save_log("serie", [e["text"] for e in ent])
        dt = (cierra["ts"] - tm) if cierra else None
        c.note("", "## Resultado", "", f"- falla_nvs: `{falla['text'].strip()}`",
               f"- arranques en 2 min: {len(_arranques(ent))}", f"- relé de permiso (cambios): {rele}",
               f"- CERRANDO tras mojar: {dt if dt is None else f'{dt:.2f} s'}")
        assert rele and rele[-1] == 1, "el relé de permiso no quedó energizado: permiso no CORTADA (FR-BOM-01/02)"
        assert cierra and dt <= 1.5, f"sin CERRANDO ≤ 1,5 s tras mojar la sonda 1 ({dt})"
        secar_sondas(tb)
        c.passed("NVS en ceros: falla_nvs, permiso CORTADA, sin reinicios y cierre por fuga ≤ 1,5 s")


@pytest.mark.necesita("bench-finales-valvula")
def test_tc_ord_a7_limite_ordenes(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-ORD-A7 · FR-ORD-05, FR-ORD-06 (bench) — permitir a los 30 s de cortar rechazado (ocupado) y a los 61 s
    ejecutado; 2.º config/set a los 5 s rechazado y config/state con el 1.º; ciclos abrir → cerrar cada 25 s hasta
    agotar las 30 admitidas por hora: el abrir que lo excede rechazado (ocupado) y cada cerrar ejecutado."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-ORD-A7", "Límite de órdenes", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        finales_valvula(tb, "sigue")
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(15)
            admitidas = 0          # FR-ORD-05: cuentan las admitidas de la hora móvil (todas en < 1 h aquí)

            c.step("FR-ORD-06: cortar; a los 30 s, permitir; a los 61 s, permitir")
            t_cortar = time.time()
            sub.publicar(f"{base}/bomba/set", '{"accion":"cortar"}')
            time.sleep(30)
            t_p1 = time.time()
            sub.publicar(f"{base}/bomba/set", '{"accion":"permitir"}')
            time.sleep(61 - (time.time() - t_cortar))
            t_p2 = time.time()
            sub.publicar(f"{base}/bomba/set", '{"accion":"permitir"}')
            time.sleep(12)
            msgs = sub.mensajes()
            r1 = [p for t, p in _eventos(msgs, base, "orden_rechazada", t_p1) if t < t_p2]
            ok_p1 = any(p.get("orden") == "bomba/set" and p.get("motivo") == "ocupado" for p in r1)
            r2 = [p for t, p in _eventos(msgs, base, "orden_rechazada", t_p2)]
            bomba = _ultimo(msgs, f"{base}/bomba/state", t_p2) or {}
            ok_p2 = not r2 and bomba.get("permiso") != "cortada"
            admitidas += 1 if ok_p2 else 0

            c.step("FR-ORD-05: dos config/set válidos con 5 s entre ellos")
            t_c1 = time.time()
            sub.publicar(f"{base}/config/set", '{"zumbador_activo":false}')
            time.sleep(5)
            t_c2 = time.time()
            sub.publicar(f"{base}/config/set", '{"zumbador_activo":true}')
            time.sleep(8)
            msgs = sub.mensajes()
            rc = [p for t, p in _eventos(msgs, base, "orden_rechazada", t_c2)]
            cfg = _ultimo(msgs, f"{base}/config/state", t_c1) or {}
            ok_c = (any(p.get("orden") == "config/set" and p.get("motivo") == "ocupado" for p in rc)
                    and cfg.get("zumbador_activo") is False)
            admitidas += 1

            limite = 30 - admitidas + 1        # el abrir que excede las 30 de la hora
            c.step(f"FR-ORD-05: ciclos abrir → cerrar, un abrir cada 25 s; se espera el rechazo en el abrir n.º {limite}")
            ciclos = []
            for n in range(1, 32):
                ta = time.time()
                sub.publicar(f"{base}/valvula/set", '{"accion":"abrir","motivo":"manual"}')
                time.sleep(12)
                tc = time.time()
                sub.publicar(f"{base}/valvula/set", '{"accion":"cerrar","motivo":"manual"}')
                time.sleep(max(0.0, 25 - (time.time() - ta)))
                msgs = sub.mensajes()
                rech_a = [p for t, p in _eventos(msgs, base, "orden_rechazada", ta)
                          if t < tc and p.get("orden") == "valvula/set"]
                rech_c = [p for t, p in _eventos(msgs, base, "orden_rechazada", tc)
                          if p.get("orden") == "valvula/set" and p.get("accion") == "cerrar"]
                ciclos.append((n, bool(rech_a), bool(rech_c)))
                if rech_a:
                    break
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        primer_rech = next((n for n, ra, _ in ciclos if ra), None)
        cerrar_rech = [n for n, _, rc_ in ciclos if rc_]
        c.note("", "## Resultado", "", f"- permitir a los 30 s rechazado (ocupado): {ok_p1}",
               f"- permitir a los 61 s ejecutado: {ok_p2} (permiso {bomba.get('permiso')})",
               f"- 2.º config/set rechazado y config/state con el 1.º: {ok_c}",
               f"- primer abrir rechazado: n.º {primer_rech} (esperado {limite})",
               f"- cerrar rechazados: {cerrar_rech}")
        _sin_reinicio(ent)
        assert ok_p1, "el permitir a los 30 s de cortar no se rechazó con ocupado (FR-ORD-06)"
        assert ok_p2, "el permitir a los 61 s no se ejecutó (FR-ORD-06)"
        assert ok_c, "el 2.º config/set no se rechazó o config/state no quedó con el 1.º (FR-ORD-05)"
        assert primer_rech == limite, f"primer abrir rechazado en el n.º {primer_rech}, esperado {limite} (FR-ORD-05)"
        assert not cerrar_rech, f"cerrar rechazados: {cerrar_rech} (cerrar no tiene límite)"
        c.passed(f"FR-ORD-06 a los 30/61 s, 2.º config/set ocupado y abrir n.º {limite} ocupado; cerrar siempre ejecutado")


@pytest.mark.necesita("bench-salidas-dut")
def test_tc_loc_a3_aviso_nvs(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-LOC-A3 · FR-LOC-07 (bench) — ceros en toda la partición nvs y arranque → LED rojo 1 Hz y 3 pitidos cada
    10 min mientras sigue en PORTAL; tras aprovisionar y reiniciar con la NVS sana, sin la condición «NVS en falla»."""
    tb = testbench
    with case(tb, "TC-LOC-A3", "Aviso local de la NVS en falla", run_dir) as c:
        c.step(f"Precondiciones: grabar la imagen de la CI en {dut_slot}")
        grabar(tb, dut_slot, firmware, c)
        _nvs_a_ceros(tb, dut_slot, c, tmp_path)
        t0 = time.time()
        reg = Registro(tb, dut_slot, t0)
        c.step("Resetear el DUT y leer las salidas 11 min (en PORTAL)")
        tb.serial_reset(dut_slot)
        assert reg.esperar(FALLA_NVS, 30), "sin «eve: falla_nvs motivo=borrada|init» en 30 s"
        time.sleep(660)
        cambios = leer_salidas(tb, t0, time.time())
        rojo = _patron(cambios, "led_rojo")
        verde = _patron(cambios, "led_verde")
        pitidos = _patron(cambios, "zumbador")
        periodo = [b - a for a, b in zip(rojo, rojo[1:])]
        en_portal = not reg.esperar(r"OPERATIVO", 0)
        ent1 = _ultimo_arranque(reg)
        c.save_log("serie-nvs-ceros", [e["text"] for e in ent1])

        c.step("Aprovisionar (NVS sana) y reiniciar")
        aprovisionar(tb, dut_slot, _nodo(dut_mac), c, tmp_path, mqtt_host=BROKER_BANCO)
        t1 = time.time()
        reg2 = Registro(tb, dut_slot, t1)
        tb.serial_reset(dut_slot)
        time.sleep(60)
        ent2 = reg2.leer()
        c.save_log("serie-nvs-sana", [e["text"] for e in ent2])
        falla2 = [e["text"] for e in ent2 if "falla_nvs" in e["text"]]
        c.note("", "## Resultado", "", f"- LED rojo: {len(rojo)} encendidos en 11 min; periodo medio "
               f"{(sum(periodo) / len(periodo)) if periodo else 0:.2f} s", f"- LED verde encendido: {len(verde)} veces",
               f"- pitidos: {len(pitidos)}", f"- siguió en PORTAL: {en_portal}",
               f"- falla_nvs tras aprovisionar: {falla2}")
        assert en_portal, "el nodo salió de PORTAL con la NVS en ceros"
        assert periodo and all(0.9 <= p <= 1.1 for p in periodo), "el LED rojo no parpadea a 1 Hz ± 10 %"
        assert not verde, "LED verde con la NVS en falla"
        assert 3 <= len(pitidos) <= 6, f"pitidos en 11 min: {len(pitidos)} (3 cada 10 min)"
        assert not falla2, "falla_nvs con la NVS sana tras aprovisionar"
        c.passed("NVS en ceros: rojo 1 Hz y 3 pitidos cada 10 min en PORTAL; sin aviso con la NVS sana")
