"""Pruebas de banco del medidor testigo (FSD §6.7) que necesitan el generador de pulsos en GPIO18
(CR-TB-27). Llevan la marca `necesita(...)`: quedan en xfail, sin tocar el banco, hasta que
bench-pulsos-medidor pase a `yes` en el plan."""
import json
import re
import time

import pytest

from benchlib import case
from estimulos import finales_valvula, pulsos, verificar_tren
from test_fase2 import _eventos, _ultimo
from test_mqtt import T11, _a_operativo, _guardar, _nodo, _suscribir, _ultimo_arranque, configurado

GAL_PULSO = 1.0                 # galones_por_pulso = 1,0 de fábrica (§19); P-07: el total va en galones
MED = r"med: pulsos=(\d+) total_gal=[\d.]+ caudal_gph=\d+ nvs=(\d)"
ARRANQUE = "Init complete"
MED_ESPERA_S = 75              # la línea A8 sale una vez por ciclo de 60 s


def _med(reg, desde, espera=MED_ESPERA_S):
    """(pulsos, nvs) de la primera línea A8 después de `desde`."""
    e = reg.esperar(MED, espera, desde_ts=desde)
    assert e, f"sin línea A8 «med:» en {espera} s"
    m = re.search(MED, e["text"])
    return int(m[1]), int(m[2])


def _config(sub, base, param, v):
    sub.publicar(f"{base}/config/set", json.dumps({"param": param, "v": v}))
    time.sleep(11)                                   # FR-ORD-05: una admitida cada 10 s


def _reiniciar(tb, slot, reg):
    """Reinicio con el comando serie `reiniciar` (E13, imagen de banco); espera el arranque."""
    t = time.time()
    r = tb.serial_write(slot, text="reiniciar\n")
    assert r.get("ok", True), f"serial_write falló: {r}"
    assert reg.esperar(re.escape(ARRANQUE), 30, desde_ts=t), "sin arranque tras «reiniciar»"
    return t


def _consumo(msgs, base, desde):
    return [p for _, p in _eventos(msgs, base, "consumo_casa_cerrada", desde)]


@pytest.mark.necesita("bench-pulsos-medidor", "bench-operator-prompt")
def test_tc_med_a4_conteo_y_persistencia(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-A4 · FR-MED-01, FR-MED-03 — 1000 cierres de 100 ms cada 200 ms con 3 rebotes de 2 ms
    por flanco y el AP apagado a la mitad → +1000 pulsos; 300 más y `reiniciar` → +300 tras el
    reinicio; 300 más, 90 s y corte de alimentación (el operador desenchufa y enchufa) → +600 y
    nvs=1 en la línea A8. Cuenta diferencias: la NVS puede traer pulsos de pruebas anteriores."""
    tb = testbench
    with case(tb, "TC-MED-A4", "Conteo de pulsos y persistencia", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        t0, reg = _a_operativo(tb, dut_slot, banco, c)
        p0, _ = _med(reg, t0)
        c.step("1000 cierres con rebotes; AP apagado a la mitad")
        fin = pulsos(tb, 1000, 100, 200, rebotes=3, rebote_ms=2, esperar=False)
        time.sleep(100)
        banco.ap_off()
        time.sleep(max(0.0, fin - time.time()) + 2)
        verificar_tren(tb, 1000)
        p1, _ = _med(reg, time.time())
        banco.ap_on()
        c.step("300 pulsos y «reiniciar»")
        pulsos(tb, 300, 100, 200)
        t_r = _reiniciar(tb, dut_slot, reg)
        p2, _ = _med(reg, t_r)
        c.step("300 pulsos, 90 s y corte de alimentación")
        pulsos(tb, 300, 100, 200)
        time.sleep(90)
        t_c = time.time()
        if not tb.human_interaction(f"Desenchufe el USB-C de {dut_slot} 5 s y vuelva a enchufarlo; confirme al terminar",
                                    timeout=300):
            pytest.skip("not done: el operador no confirmó el corte de alimentación")
        p3, nvs = _med(reg, t_c, 150)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, [], t0)
        c.note("", "## Resultado", "", f"- pulsos: inicio {p0}, tras 1000 {p1}, tras reiniciar {p2}, tras el corte {p3} (nvs={nvs})")
        assert p1 - p0 == 1000, f"1000 cierres contaron {p1 - p0} (FR-MED-01)"
        assert p2 - p1 == 300, f"tras «reiniciar»: {p2 - p1} de 300 (FR-MED-03)"
        assert p3 - p1 == 600 and nvs == 1, f"tras el corte: {p3 - p1} de 600, nvs={nvs} (FR-MED-03)"
        c.passed("1000 exactos con rebotes y sin Wi-Fi; 300 tras reiniciar; 600 tras el corte con nvs=1")


@pytest.mark.necesita("bench-pulsos-medidor", "bench-finales-valvula")
def test_tc_med_a5_caudal_periodo_y_sin_efecto(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-A5 · FR-MED-04, FR-MED-06, FR-MED-07 — con casa_cerrada=false, 5 min con un pulso cada
    6 s → 5 ± 1 `medidor`, caudal_gph ≈ 600 ± 5 %, total_gal creciente; con casa_cerrada=true y
    permitir_consumo 30 min, 7 gal a los 10 min → sin evento; tras `reiniciar` (sin periodo), con la
    válvula abierta y el permiso PERMITIDA, 7 gal → consumo_casa_cerrada y ni la válvula ni el
    permiso cambian (FR-MED-07)."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-MED-A5", "Caudal, periodo permitido y aviso sin efecto", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        finales_valvula(tb, "sigue")
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            _config(sub, base, "casa_cerrada", False)
            c.step("FR-MED-04: 5 min con un pulso cada 6 s")
            t_q = time.time()
            pulsos(tb, 50, 100, 6000)
            time.sleep(5)
            med = [json.loads(m["payload"]) for m in sub.mensajes() if m["topic"] == f"{base}/medidor"
                   and t_q < m["t"] and m["payload"]]
            c.step("FR-MED-06: permitir_consumo 30 min; casa_cerrada=true; 7 gal a los 10 min")
            t_p = time.time()                          # el periodo antes que casa_cerrada: los 50 gal de
            sub.publicar(f"{base}/medidor/set", json.dumps({"accion": "permitir_consumo", "min": 30}))
            time.sleep(2)                              # FR-MED-04 no deben disparar el aviso
            _config(sub, base, "casa_cerrada", True)
            time.sleep(max(0.0, t_p + 600 - time.time()))
            pulsos(tb, 7, 100, 2000)
            time.sleep(70)
            en_periodo = _consumo(sub.mensajes(), base, t_p)
            c.step("FR-MED-07: reiniciar (sin periodo); abrir la válvula; 7 gal")
            t_r = _reiniciar(tb, dut_slot, reg)
            assert reg.esperar(re.escape(T11), 60, desde_ts=t_r), "sin OPERATIVO tras «reiniciar»"
            time.sleep(5)
            sub.publicar(f"{base}/valvula/set", '{"accion":"abrir"}')
            time.sleep(60)
            antes_v = _ultimo(sub.mensajes(), f"{base}/valvula/state")
            antes_b = _ultimo(sub.mensajes(), f"{base}/bomba/state")
            t_c = time.time()
            pulsos(tb, 7, 100, 2000)
            time.sleep(70)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        totales = [m.get("total_gal") for m in med]
        caudal = med[-1].get("caudal_gph") if med else None
        provocado = _consumo(msgs, base, t_c)
        mov = [m for m in msgs if m["t"] > t_c and m["topic"] in (f"{base}/valvula/state", f"{base}/bomba/state")]
        mov_log = [e["text"] for e in ent if e.get("ts", 0) > t_c and re.search(r"(val|bom): \S+ -> ", e["text"])]
        c.note("", "## Resultado", "",
               f"- medidor en 5 min: {len(med)}; total_gal {totales}; caudal_gph final {caudal}",
               f"- dentro del periodo: {len(en_periodo)} eventos; fuera: {len(provocado)}",
               f"- válvula antes {antes_v and antes_v.get('estado')}, permiso antes {antes_b and antes_b.get('estado')}; "
               f"cambios después: {len(mov)} mensajes, {len(mov_log)} líneas")
        assert 4 <= len(med) <= 6, f"{len(med)} publicaciones de medidor en 5 min (5 ± 1)"
        assert totales == sorted(totales), f"total_gal que baja: {totales}"
        assert caudal and abs(caudal - 600) <= 0.05 * 600, f"caudal_gph {caudal} (600 ± 5 %)"
        assert not en_periodo, f"consumo_casa_cerrada dentro del periodo permitido: {en_periodo}"
        assert antes_v and antes_v.get("estado") == "abierta", f"la válvula no quedó abierta: {antes_v}"
        assert len(provocado) == 1, f"consumo_casa_cerrada provocado: {provocado}"
        assert not mov and not mov_log, f"el aviso movió la válvula o el permiso: {mov[:1] or mov_log[:1]}"
        c.passed("caudal y publicaciones en rango; sin aviso en el periodo; aviso fuera de él sin efecto")


@pytest.mark.necesita("bench-pulsos-medidor")
def test_tc_med_a6_aviso_desde_la_cola(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-A6 · FR-MED-05 — casa_cerrada=true; broker parado; 7 gal en 10 min; broker arrancado
    3 min después → un solo consumo_casa_cerrada desde la cola, con edad_s."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-MED-A6", "Aviso de consumo desde la cola", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            _config(sub, base, "casa_cerrada", True)
            c.step("Parar el broker; 7 pulsos (7 gal) en 10 min")
            banco.broker_off()
            t_q = time.time()
            pulsos(tb, 7, 100, 85_000)
            linea = reg.esperar(r"eve: consumo_casa_cerrada motivo=hora", 60, desde_ts=t_q)
            time.sleep(180)
            c.step("Arrancar el broker; esperar 75 s")
            t_on = time.time()
            banco.broker_on()
            time.sleep(75)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        ev = _consumo(msgs, base, t_on)
        c.note("", "## Resultado", "", f"- eventos tras volver el broker: {ev}")
        assert linea, "el nodo no generó consumo_casa_cerrada sin broker"
        assert len(ev) == 1, f"se esperaba uno solo desde la cola: {ev}"
        assert ev[0].get("motivo") == "hora" and ev[0].get("edad_s", 0) >= 150, f"sin edad_s de la cola: {ev[0]}"
        c.passed(f"un consumo_casa_cerrada desde la cola con edad_s={ev[0].get('edad_s')}")


@pytest.mark.necesita("bench-pulsos-medidor")
def test_tc_med_a7_ordenes_invalidas(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-A7 · FR-MED-06 — permitir_consumo 30 min; luego min=0, min=721, {"accion":5} y 300 bytes
    → cada una con orden_rechazada; el periodo no cambia (7 gal después: sin evento ni nuevo
    consumo_permitido) y uptime_s sigue creciendo."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    malas = [json.dumps({"accion": "permitir_consumo", "min": 0}), json.dumps({"accion": "permitir_consumo", "min": 721}),
             '{"accion":5}', json.dumps({"accion": "permitir_consumo", "min": 30, "x": "y" * 260})]
    with case(tb, "TC-MED-A7", "Órdenes inválidas del medidor", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            _config(sub, base, "casa_cerrada", True)
            sub.publicar(f"{base}/medidor/set", json.dumps({"accion": "permitir_consumo", "min": 30}))
            time.sleep(5)
            t_m = time.time()
            for p in malas:
                c.step(f"medidor/set {p[:60]}")
                sub.publicar(f"{base}/medidor/set", p)
                time.sleep(3)
            pulsos(tb, 7, 100, 2000)
            time.sleep(70)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        rech = _eventos(msgs, base, "orden_rechazada", t_m)
        perm = _eventos(msgs, base, "consumo_permitido", t_m)
        uptime = [json.loads(m["payload"]).get("uptime_s") for m in msgs
                  if m["topic"] == f"{base}/status" and m["payload"] and "uptime_s" in m["payload"]]
        c.note("", "## Resultado", "", f"- rechazos: {len(rech)}; consumo_permitido nuevos: {len(perm)}; "
               f"consumo_casa_cerrada: {len(_consumo(msgs, base, t_m))}; uptime_s: {uptime[-3:]}")
        assert len(rech) == len(malas), f"{len(rech)} rechazos de {len(malas)}: {rech}"
        assert not perm, f"una orden inválida movió el periodo: {perm}"
        assert not _consumo(msgs, base, t_m), "consumo_casa_cerrada dentro del periodo (periodo cambiado)"
        assert len(uptime) >= 2 and uptime == sorted(uptime), f"uptime_s no crece: {uptime}"
        c.passed("las cuatro inválidas rechazadas; periodo intacto; uptime creciente")


@pytest.mark.necesita("bench-pulsos-medidor")
def test_tc_med_a8_aviso_diario(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-A8 · FR-MED-09 — casa_cerrada=true, consumo_alerta_gal=250, consumo_diario_gal=3;
    4 pulsos (4 gal a 1,0 gal por pulso) → un consumo_casa_cerrada con motivo=diario, ninguno con motivo=hora."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-MED-A8", "Aviso de consumo diario", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(5)
            for p, v in (("casa_cerrada", True), ("consumo_corte_gal", 1000), ("consumo_alerta_gal", 250), ("consumo_diario_gal", 3)):
                _config(sub, base, p, v)
            t_p = time.time()
            pulsos(tb, 4, 100, 2000)
            time.sleep(70)
            msgs = sub.mensajes()
            c.step("Restaurar consumo_alerta_gal, consumo_corte_gal y consumo_diario_gal de fábrica")
            _config(sub, base, "consumo_alerta_gal", 5)       # antes que el corte: siempre alerta < corte (P58)
            _config(sub, base, "consumo_corte_gal", 50)
            _config(sub, base, "consumo_diario_gal", 13)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        ev = _consumo(msgs, base, t_p)
        c.note("", "## Resultado", "", f"- eventos: {ev}")
        assert [e.get("motivo") for e in ev] == ["diario"], f"se esperaba un solo motivo=diario: {ev}"
        c.passed("un consumo_casa_cerrada motivo=diario con 4 gal")


@pytest.mark.necesita("bench-pulsos-medidor")
def test_tc_med_a12_umbral_y_rebotes(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-A12 · FR-MED-01 en el banco (su contrato de host, con el hilo real) — tres trenes:
    200 cierres de 60 ms con 60 ms abiertos → +200; 200 de 40 ms (bajo el umbral de 50 ms) → +0;
    100 cierres de 150 ms con 5 rebotes de 3 ms en cada flanco cada 300 ms (90 ms cerrados seguidos) → +100. PASS: los tres
    conteos exactos, `total_gal` = pulsos × 1,0 gal (± 0,01 gal) y ningún reinicio."""
    tb = testbench
    with case(tb, "TC-MED-A12", "Medidor: umbral de 50 ms y rebotes", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        t0, reg = _a_operativo(tb, dut_slot, banco, c)
        cuentas = [_med(reg, t0)[0]]
        for paso, (n, cierre, periodo, reb, reb_ms) in enumerate(
                [(200, 60, 120, 0, 0), (200, 40, 120, 0, 0), (100, 150, 300, 5, 3)], 1):
            c.step(f"Tren {paso}: {n} cierres de {cierre} ms cada {periodo} ms, {reb} rebotes de {reb_ms} ms")
            pulsos(tb, n, cierre, periodo, rebotes=reb, rebote_ms=reb_ms)
            cuentas.append(_med(reg, time.time())[0])
        e = reg.esperar(r"med: pulsos=\d+ total_gal=([\d.]+)", MED_ESPERA_S, desde_ts=time.time())
        total = float(re.search(r"total_gal=([\d.]+)", e["text"])[1]) if e else None
        d = [b - a for a, b in zip(cuentas, cuentas[1:])]
        c.note("", "## Resultado", "", f"- pulsos por tren: {d} (esperado [200, 0, 100])",
               f"- total_gal: {total}; pulsos: {cuentas[-1]} → {cuentas[-1] * GAL_PULSO:.2f} gal")
        assert d == [200, 0, 100], f"conteos {d}, esperado [200, 0, 100] (FR-MED-01)"
        assert total is not None and abs(total - cuentas[-1] * GAL_PULSO) <= 0.01, f"total_gal {total} ≠ pulsos × 1,0 gal"
        sin = [x["text"] for x in _ultimo_arranque(reg) if "boot: " in x["text"] and " fw=" in x["text"]]
        assert len(sin) <= 1, f"el nodo se reinició: {sin}"
        c.passed(f"umbral y rebotes: {d}; total_gal {total}")
