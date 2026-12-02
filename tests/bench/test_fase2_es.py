"""Pruebas de banco de la Fase 2 que necesitan E/S del banco que todavía no existe (lazos de fuga,
finales de la válvula, flotador y lectura de las salidas: CR-TB-16, 17, 18 y 22). Llevan la marca
`necesita(...)`: quedan en xfail, sin tocar el banco, hasta que sus capacidades pasen a `yes` en el
plan. Los estímulos que faltan están en estimulos.py."""
import json
import re
import time
from pathlib import Path

import pytest

from benchlib import Registro, aprovisionar, case
from estimulos import abrir_lazo, finales_valvula, flotador, leer_salidas, mojar_sonda, secar_sondas
from test_fase2 import _eventos, _ultimo
from test_mqtt import (BROKER_BANCO, Banco, _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir,
                       _ultimo_arranque, configurado, grabar)

NVS_OFFSET, NVS_TAM = "0x9000", 0x6000          # partitions.csv
FALLA_NVS = r"eve: falla_nvs motivo=(borrada|init)"
ARRANQUE = r"boot: .* fw="
VALVULA_S = 60            # recorrido de la válvula de bola con margen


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


T15 = "con: OPERATIVO -> CONECTANDO_BROKER (mqtt_down)"


@pytest.mark.necesita("bench-lazos-fuga")
def test_tc_pub_a3_cola_de_eventos(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-PUB-A3 · FR-PUB-04 (bench) — broker apagado; sonda 3 mojada y lazo 6 abierto; a los 3 min,
    broker encendido → evento fuga y luego falla_sonda, una vez cada uno y en ese orden, después de
    valvula/state, en ≤ 75 s desde que vuelve el broker, con edad_s ≈ lo transcurrido ± 5 s."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-PUB-A3", "Cola de eventos fuera de OPERATIVO", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        secar_sondas(tb)
        banco.broker_on()
        try:
            with _suscribir(tb, nodo) as sub:
                t0, reg = _a_operativo(tb, dut_slot, banco, c)
                time.sleep(10)
                c.step("Apagar el broker; mojar la sonda 3 y abrir el lazo 6")
                t_off = time.time()
                banco.broker_off()
                assert reg.esperar(re.escape(T15), 60, desde_ts=t_off), "sin T15 al apagar el broker"
                mojar_sonda(tb, 3)
                fuga = reg.esperar(r"eve: fuga s3\b", 10, desde_ts=t_off)
                abrir_lazo(tb, 6)
                falla = reg.esperar(r"eve: falla_sonda", 30, desde_ts=t_off)
                time.sleep(max(0.0, t_off + 180 - time.time()))
                c.step("Encender el broker; esperar 75 s")
                t_on = time.time()
                banco.broker_on()
                time.sleep(75)
                msgs = sub.mensajes()
        finally:
            secar_sondas(tb)
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        ev = [(m["t"], json.loads(m["payload"]).get("tipo"), json.loads(m["payload"]))
              for m in msgs if m["topic"] == f"{base}/evento" and m["t"] >= t_on]
        ev = [e for e in ev if e[1] in ("fuga", "falla_sonda")]
        val = [m["t"] for m in msgs if m["topic"] == f"{base}/valvula/state" and m["t"] >= t_on]
        c.note("", "## Resultado", "",
               f"- eventos tras volver el broker: {[(round(t - t_on, 1), tp, p.get('edad_s')) for t, tp, p in ev]}",
               f"- primer valvula/state a {round(val[0] - t_on, 1) if val else '-'} s")
        assert fuga and falla, "el nodo no detectó la fuga o la falla de sonda (líneas eve:)"
        assert [tp for _, tp, _ in ev] == ["fuga", "falla_sonda"], f"eventos ausentes, duplicados o fuera de orden: {ev}"
        assert val and val[0] <= ev[0][0], "los eventos llegaron antes que valvula/state (FR-PUB-02)"
        assert ev[-1][0] - t_on <= 75, f"último evento a {ev[-1][0] - t_on:.1f} s del broker (límite 75 s)"
        for (t, tp, p), lin in zip(ev, (fuga, falla)):
            esperada = t - lin["ts"]
            assert abs(p.get("edad_s", -999) - esperada) <= 5, f"{tp}: edad_s={p.get('edad_s')}, transcurrido {esperada:.0f} s"
        _sin_reinicio(ent)
        c.passed("fuga y falla_sonda desde la cola, en orden, tras valvula/state, con edad_s ± 5 s")


FINALES_VAL = ("abierta", "cerrada", "falla")


def _respuesta(msgs, base, tema, desde, hasta):
    """FR-ORD-01: primer `<tema>/state` final o `orden_rechazada` con motivo entre desde y hasta."""
    for m in msgs:
        if not (desde <= m["t"] <= hasta) or m["retain"]:
            continue
        try:
            p = json.loads(m["payload"] or "{}")
        except ValueError:
            continue
        if m["topic"] == f"{base}/evento" and p.get("tipo") == "orden_rechazada" and p.get("motivo"):
            return ("rechazo", p)
        if m["topic"] == f"{base}/{tema}/state" and (tema != "valvula" or p.get("estado") in FINALES_VAL):
            return ("state", p)
    return None


@pytest.mark.necesita("bench-finales-valvula", "bench-salidas-dut")
def test_tc_ord_a5_confirmacion_ordenes(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-ORD-A5 · FR-ORD-01, FR-ORD-04 (bench) — cerrar con motivo=fuga_remota → cerrada con
    bloqueo_fuga=false y cerrada_por=orden; cada orden de válvula y bomba (abrir, cerrar, ejercicio,
    cortar, permitir antes y después de 60 s, rearmar) responde con su state final o con
    orden_rechazada con motivo; nunca IN1 = IN2 = 1."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    ordenes = [("valvula", '{"accion":"cerrar","motivo":"fuga_remota"}'), ("valvula", '{"accion":"abrir"}'),
               ("valvula", '{"accion":"cerrar"}'), ("valvula", '{"accion":"ejercicio"}'),
               ("bomba", '{"accion":"cortar"}'), ("bomba", '{"accion":"permitir"}'),
               ("bomba", '{"accion":"rearmar"}'), ("bomba", '{"accion":"permitir"}')]
    with case(tb, "TC-ORD-A5", "Confirmación de órdenes", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        finales_valvula(tb, "sigue")
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(15)
            res = []
            t_cortar = None
            for tema, orden in ordenes:
                if tema == "bomba" and t_cortar and len(res) == 7:       # el 2.º permitir, pasados 61 s de cortar
                    time.sleep(max(0.0, t_cortar + 61 - time.time()))
                c.step(f"{tema}/set {orden}")
                t = time.time()
                t_cortar = t if '"cortar"' in orden else t_cortar
                sub.publicar(f"{base}/{tema}/set", orden)
                fin = t + VALVULA_S
                r = None
                while time.time() < fin and not r:
                    time.sleep(1)
                    r = _respuesta(sub.mensajes(), base, tema, t, time.time())
                res.append((tema, orden, r))
                time.sleep(max(0.0, t + 12 - time.time()))           # FR-ORD-05: una admitida cada 10 s
            msgs = sub.mensajes()
            cambios = leer_salidas(tb, t0, time.time())
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        c.note("", "## Resultado", "", *[f"- {t}/set {o}: {r}" for t, o, r in res])
        sin = [(t, o) for t, o, r in res if not r]
        assert not sin, f"órdenes sin respuesta (FR-ORD-01): {sin}"
        tipo, p = res[0][2]
        assert tipo == "state" and p.get("estado") == "cerrada" and p.get("bloqueo_fuga") is False \
            and p.get("cerrada_por") == "orden", f"fuga_remota (FR-ORD-04): {res[0][2]}"
        assert res[5][2][0] == "rechazo" and res[5][2][1].get("motivo") == "ocupado", \
            f"permitir a < 60 s de cortar (FR-ORD-06): {res[5][2]}"
        estado = {"in1": 0, "in2": 0}
        for _, s, v in sorted(cambios):
            if s in estado:
                estado[s] = v
                assert not (estado["in1"] and estado["in2"]), "IN1 = IN2 = 1"
        _sin_reinicio(ent)
        c.passed(f"{len(res)} órdenes con respuesta; fuga_remota sin bloqueo_fuga")


def _rangos_s19():
    """§19 del FSD: {param: (tipo, mín, máx)} de los parámetros con rango."""
    fsd = (Path(__file__).resolve().parents[2] / "docs/Functionality/FSD-nodo-agua.md").read_text()
    sec = fsd[fsd.index("## 19. Catálogo de configuración"):]
    sec = sec[:sec.index("\n## ", 5)]
    out = {}
    for m in re.finditer(r"^\| `(\w+)` \| (\w+)[^|]* \| [^|]* \| (?:([\d,]+)|`nivel_critico_pct`\+10) ?– ?([\d,]+) \|",
                         sec, re.M):
        lo = float(m[3].replace(",", ".")) if m[3] else 0     # nivel_rearme_pct: el mínimo relativo se mira aparte
        out[m[1]] = (m[2], lo, float(m[4].replace(",", ".")))
    for m in re.finditer(r"^\| `(\w+)` \| bool \|", sec, re.M):
        out[m[1]] = ("bool", 0, 1)
    return out


def _fuzz(rnd, rangos):
    """Un mensaje aleatorio o mutado para valvula/set, bomba/set o config/set."""
    tema = rnd.choice(("valvula", "bomba", "config"))
    acciones = {"valvula": ["abrir", "cerrar", "ejercicio", "posponer_ejercicio"],
                "bomba": ["permitir", "cortar", "rearmar"], "config": []}[tema]
    params = list(rangos) + ["sonda_activa_1", "mqtt_host", "wifi_ssid", "i_seco_a", "xyz", ""]
    raro = rnd.choice([None, 0, -1, 1e9, "", "x" * 300, [], {}, True, 3.5, "abrir"])
    forma = rnd.randrange(6)
    if tema == "config":
        p = rnd.choice(params)
        lo, hi = rangos.get(p, ("", 0, 100))[1:]
        v = rnd.choice([rnd.uniform(lo - 10, hi + 10), lo, hi, lo - 1, hi + 1, raro])
        cuerpo = {"param": p, "v": v}
    else:
        cuerpo = {"accion": rnd.choice(acciones + ["xyz", raro])}
        if rnd.random() < 0.3:
            cuerpo["motivo"] = rnd.choice(["fuga_remota", raro])
    txt = json.dumps(cuerpo, default=str)
    if forma == 0:
        txt = txt[:rnd.randrange(len(txt) + 1)]                       # truncado
    elif forma == 1:
        i = rnd.randrange(len(txt))
        txt = txt[:i] + chr(rnd.randrange(32, 127)) + txt[i + 1:]     # un byte cambiado
    elif forma == 2:
        txt = "".join(chr(rnd.randrange(1, 256)) for _ in range(rnd.randrange(1, 400)))
    return tema, txt


FUZZ_N = 10_000


@pytest.mark.necesita("bench-lazos-fuga", "bench-entradas-digitales", "bench-salidas-dut")
def test_tc_sec_a2_fuzzing_ordenes(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-SEC-A2 · FR-SEC-A1 (bench) — sonda 1 mojada y flotador sin agua; 10 000 mensajes aleatorios
    y mutados a valvula/set, bomba/set y config/set → la válvula no se abre (IN2 nunca en alto, ninguna
    línea «-> abriendo»), el relé sigue en 1 (CORTADA), cada config/state dentro de §19 y sin reinicio.
    Al final, ceros en la nvs: la siguiente prueba aprovisiona de cero."""
    import random
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    rangos = _rangos_s19()
    semilla = int(time.time())
    rnd = random.Random(semilla)
    with case(tb, "TC-SEC-A2", "Fuzzing de órdenes con fuga y sin agua", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        c.note(f"- semilla: {semilla}; parámetros de §19 con rango: {len(rangos)}")
        assert len(rangos) >= 22, f"§19 del FSD sin leer bien: {sorted(rangos)}"
        try:
            mojar_sonda(tb, 1)
            flotador(tb, False)
            banco.broker_on()
            with _suscribir(tb, nodo) as sub:
                t0, reg = _a_operativo(tb, dut_slot, banco, c)
                assert reg.esperar(r"val: \S+ -> cerrada", VALVULA_S, desde_ts=t0) or \
                    (_ultimo(sub.mensajes(), f"{base}/valvula/state") or {}).get("estado") == "cerrada", \
                    "la válvula no está cerrada con la sonda 1 mojada"
                time.sleep(5)
                c.step(f"{FUZZ_N} mensajes a 25 por segundo")
                t_f = time.time()
                for i in range(FUZZ_N):
                    tema, txt = _fuzz(rnd, rangos)
                    sub.publicar(f"{base}/{tema}/set", txt)
                    time.sleep(max(0.0, t_f + (i + 1) / 25 - time.time()))
                time.sleep(15)
                msgs = sub.mensajes()
                cambios = leer_salidas(tb, t_f - 1, time.time())
        finally:
            secar_sondas(tb)
            flotador(tb, True)
            _nvs_a_ceros(tb, dut_slot, c, tmp_path)        # el fuzzing pudo dejar valores válidos de §19
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        textos = [e["text"] for e in ent]
        abriendo = [t for t in textos if re.search(r"val: \S+ -> abriendo", t)]
        in2 = [t for t, s, v in cambios if s == "in2" and v]
        rele0 = [t for t, s, v in cambios if s == "rele" and not v]
        fuera = []
        for m in msgs:
            if m["topic"] == f"{base}/config/state" and m["t"] >= t_f and m["payload"]:
                cfg = json.loads(m["payload"])
                for p, (tipo, lo, hi) in rangos.items():
                    if p in cfg and not (lo <= float(cfg[p]) <= hi):
                        fuera.append((p, cfg[p]))
                if "nivel_rearme_pct" in cfg and "nivel_critico_pct" in cfg and \
                        cfg["nivel_rearme_pct"] < cfg["nivel_critico_pct"] + 10:
                    fuera.append(("nivel_rearme_pct", cfg["nivel_rearme_pct"]))
        c.note("", "## Resultado", "",
               f"- «-> abriendo»: {len(abriendo)}; IN2 en alto: {len(in2)}; relé a 0: {len(rele0)}",
               f"- config/state fuera de §19: {fuera[:5]}")
        assert not abriendo and not in2, f"la válvula se movió a abrir con la sonda 1 mojada: {abriendo[:1]}"
        assert not rele0, "el relé pasó a PERMITIDA con el flotador sin agua"
        assert not fuera, f"config/state fuera de §19: {fuera[:5]}"
        _sin_reinicio(ent)
        c.passed(f"{FUZZ_N} mensajes (semilla {semilla}): válvula cerrada, relé cortado, config en rango, sin reinicio")
