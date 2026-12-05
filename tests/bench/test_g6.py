"""Ronda G2/G6 (FSD 0.8.20) en el banco: caídas sin reinicio en `status` (FR-CAI-A1…A4) y hora con
la Pi primero y pool.ntp.org de respaldo (FR-TIME-A1…A3). Atómicos: cada uno graba la imagen de la
CI, aprovisiona contra un AP desechable nuevo con el broker del banco (192.168.4.1, que no sirve NTP
hasta CR-TB-33) y deja el AP, el broker y la salida a Internet apagados al terminar.

TC-CAI-A2 · bench: sin Internet (sin hora); AP apagado 90 s y broker parado 60 s.
TC-CAI-A3 · bench⁺: con hora válida; AP apagado 120 s y broker parado 120 s; `inicio` con la hora.
TC-CAI-A4 · bench: «reiniciar» por la consola → contadores a 0 y `ultima_caida` null.
TC-TIME-A4 · bench⁺: la Pi no contesta NTP; el respaldo sincroniza ≤ 75 s desde wifi_up.
TC-TIME-A6 · bench: sin Internet ni NTP 10 min: alterna, no sale a otro destino, sigue igual sin hora."""
import json
import re
import time

from benchlib import Registro, case
from test_bench_plus import _apagar_fork, _sntp_block
from test_mqtt import BROKER_BANCO, T11, _a_operativo, _guardar, _ms, _nodo, _sin_reinicio, _suscribir, \
    _ultimo_arranque, configurado

WIFI_UP = "con: CONECTANDO_WIFI -> CONECTANDO_BROKER (wifi_up)"
SINC = re.compile(r"sntp: sincronizado ts=(\d+)")
INICIO = re.compile(r"sntp: inicio (\S+)")
BOOT = re.compile(r"nodo: boot: \S+ fw=\S+ reset=(\w+)")
RESPALDO = "pool.ntp.org"
MEDIDAS = ("nivel", "presion", "corriente_bomba", "medidor")
UPTIME_T11_S = 30           # status en T11 (~2–12 s) y cada 60 s: uptime ≤ 30 s solo es del arranque nuevo
T11_VUELTA_S = 150          # reasociación + DHCP + backoff de MQTT (≤ 60 s) con margen


def _status(msgs, base, desde=0.0):
    """Status online en vivo desde `desde`: lista de (mensaje, payload)."""
    out = []
    for m in msgs:
        if m["t"] >= desde and not m["retain"] and m["topic"] == f"{base}/status" and m["payload"]:
            try:
                p = json.loads(m["payload"])
            except ValueError:
                continue
            if p.get("estado") == "online":
                out.append((m, p))
    return out


def _esperar_status(sub, base, desde, cond, timeout):
    fin = time.time() + timeout
    while time.time() < fin:
        for m, p in _status(sub.mensajes(), base, desde):
            if cond(p):
                return m, p
        time.sleep(1)
    return None, None


def _corte(c, reg, sub, base, nombre, apagar, encender, segundos):
    """Apaga, espera `segundos`, enciende y espera el status de T11 posterior. Devuelve
    (t_apagado, t_status, payload)."""
    c.step(f"{nombre}: apagado {segundos} s")
    t_off = time.time()
    apagar()
    time.sleep(segundos)
    encender()
    assert reg.esperar(re.escape(T11), T11_VUELTA_S, desde_ts=t_off + segundos), f"sin T11 tras volver {nombre}"
    m, p = _esperar_status(sub, base, t_off + segundos, lambda p: True, 30)
    assert p, f"sin status tras volver {nombre}"
    return t_off, m["t"], p


def test_tc_cai_a2_caidas_sin_hora(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CAI-A2 · FR-CAI-A1, FR-CAI-A2, FR-CAI-A4 (bench) — sin Internet: AP apagado 90 s →
    caidas_red 1, ultima_caida red, inicio null, 60 ≤ duracion_s ≤ tiempo del banco + 2; broker parado
    60 s → caidas_broker 1, caidas_red 1, ultima_caida broker ≥ 58 s; los status de los ciclos
    siguientes repiten los mismos valores; sin reinicio."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CAI-A2", "Caídas sin reinicio, sin hora", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            _, p0 = _esperar_status(sub, base, t0, lambda p: True, 30)
            assert p0 and p0.get("caidas_red") == 0 and p0.get("caidas_broker") == 0 and p0.get("ultima_caida") is None, \
                f"precondición: el primer status no está a cero: {p0}"
            t_red, t_red_st, p_red = _corte(c, reg, sub, base, "AP", banco.ap_off, banco.ap_on, 90)
            t_br, t_br_st, p_br = _corte(c, reg, sub, base, "broker", banco.broker_off, banco.broker_on, 60)
            c.step("Dos ciclos de status más (130 s)")
            time.sleep(130)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        banco_red = t_red_st - t_red
        u_red, u_br = p_red.get("ultima_caida") or {}, p_br.get("ultima_caida") or {}
        ciclos = [p for _, p in _status(msgs, base, t_br_st + 1)]
        c.note("", "## Resultado", "",
               f"- tras el AP: caidas_red={p_red.get('caidas_red')}, caidas_broker={p_red.get('caidas_broker')}, "
               f"ultima_caida={u_red} (tiempo del banco {banco_red:.1f} s)",
               f"- tras el broker: caidas_red={p_br.get('caidas_red')}, caidas_broker={p_br.get('caidas_broker')}, "
               f"ultima_caida={u_br} (tiempo del banco {t_br_st - t_br:.1f} s)",
               f"- status de los ciclos siguientes: {len(ciclos)}; "
               + "; ".join(f"{p.get('caidas_red')}/{p.get('caidas_broker')}/{p.get('ultima_caida')}" for p in ciclos))
        _sin_reinicio(ent)
        assert p_red.get("caidas_red") == 1 and p_red.get("caidas_broker") == 0, f"contadores tras el AP: {p_red}"
        assert u_red.get("tipo") == "red" and u_red.get("inicio") is None, f"ultima_caida tras el AP: {u_red}"
        assert 60 <= u_red.get("duracion_s", -1) <= banco_red + 2, f"duracion_s red {u_red.get('duracion_s')} (banco {banco_red:.1f} s)"
        assert p_br.get("caidas_red") == 1 and p_br.get("caidas_broker") == 1, f"contadores tras el broker: {p_br}"
        assert u_br.get("tipo") == "broker" and u_br.get("duracion_s", -1) >= 58, f"ultima_caida tras el broker: {u_br}"
        assert len(ciclos) >= 2, f"solo {len(ciclos)} status tras la vuelta del broker"
        for p in ciclos:
            assert (p.get("caidas_red"), p.get("caidas_broker"), p.get("ultima_caida")) == (1, 1, u_br), f"un ciclo cambia: {p}"
        c.passed(f"red {u_red['duracion_s']} s y broker {u_br['duracion_s']} s; {len(ciclos)} ciclos con los mismos valores")


def test_tc_cai_a3_caidas_con_hora(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CAI-A3 · FR-CAI-A2, FR-CAI-A4 (bench⁺) — con hora válida (respaldo pool.ntp.org por la salida a
    Internet del AP): AP apagado 120 s → ultima_caida red con duracion_s 110–210; broker parado 120 s →
    broker con 110–195; |inicio − instante del corte| ≤ 15 s (el reloj de esta máquina va por NTP);
    ningún inicio anterior al arranque de la prueba (y por tanto al build)."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CAI-A3", "Caídas con la hora del nodo", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        try:
            with _suscribir(tb, nodo) as sub:
                t0, reg = _a_operativo(tb, dut_slot, banco, c, internet=True)
                c.step("Esperar hora_valida = true (≤ 150 s)")
                _, ph = _esperar_status(sub, base, t0, lambda p: p.get("hora_valida") is True, 150)
                assert ph, "precondición: el nodo no tuvo hora válida en 150 s"
                t_red, _, p_red = _corte(c, reg, sub, base, "AP", banco.ap_off,
                                         lambda: banco.ap_on(internet=True), 120)
                t_br, _, p_br = _corte(c, reg, sub, base, "broker", banco.broker_off, banco.broker_on, 120)
                msgs = sub.mensajes()
        finally:
            _apagar_fork()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        u_red, u_br = p_red.get("ultima_caida") or {}, p_br.get("ultima_caida") or {}
        d_red = None if u_red.get("inicio") is None else u_red["inicio"] - t_red
        d_br = None if u_br.get("inicio") is None else u_br["inicio"] - t_br
        c.note("", "## Resultado", "",
               f"- red: {u_red}; inicio − corte = {d_red if d_red is None else round(d_red, 1)} s",
               f"- broker: {u_br}; inicio − corte = {d_br if d_br is None else round(d_br, 1)} s",
               f"- contadores al final: caidas_red={p_br.get('caidas_red')}, caidas_broker={p_br.get('caidas_broker')}")
        _sin_reinicio(ent)
        assert u_red.get("tipo") == "red" and 110 <= u_red.get("duracion_s", -1) <= 210, f"caída de red: {u_red}"
        assert u_br.get("tipo") == "broker" and 110 <= u_br.get("duracion_s", -1) <= 195, f"caída del broker: {u_br}"
        assert d_red is not None and abs(d_red) <= 15, f"inicio de la caída de red a {d_red} s del corte"
        assert d_br is not None and abs(d_br) <= 15, f"inicio de la caída del broker a {d_br} s del corte"
        assert min(u_red["inicio"], u_br["inicio"]) >= t0 - 3600, "un inicio anterior al arranque de la prueba"
        c.passed(f"red {u_red['duracion_s']} s (inicio {d_red:+.1f} s), broker {u_br['duracion_s']} s (inicio {d_br:+.1f} s)")


def test_tc_cai_a4_reinicio_a_cero(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-CAI-A4 · FR-CAI-A3 (bench) — con una caída contada, «reiniciar» por la consola (clima E13) →
    el primer status del arranque nuevo trae 0, 0, null y reset=sw; AP apagado 30 s → caidas_red = 1."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-CAI-A4", "Contadores a cero tras un reinicio", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            _, p1 = _corte(c, reg, sub, base, "AP (precondición)", banco.ap_off, banco.ap_on, 30)[1:]
            assert p1.get("caidas_red") == 1, f"precondición: caidas_red tras el corte = {p1.get('caidas_red')}"
            c.step("«reiniciar» por la consola (USB-Serial/JTAG)")
            t_r = time.time()
            r = tb.serial_write(dut_slot, text="reiniciar\n")
            assert r.get("ok", True), f"serial_write falló: {r}"
            boot = reg.esperar(BOOT.pattern, 60, desde_ts=t_r)
            assert boot, "sin línea boot: tras «reiniciar»"
            assert reg.esperar(re.escape(T11), T11_VUELTA_S, desde_ts=t_r), "sin T11 tras el reinicio"
            _, p2 = _esperar_status(sub, base, t_r, lambda p: True, 30)
            _, p3 = _corte(c, reg, sub, base, "AP", banco.ap_off, banco.ap_on, 30)[1:]
            msgs = sub.mensajes()
        ent = [e for e in reg.leer() if e.get("ts", 0) >= t0]
        _guardar(c, ent, msgs, t0)
        reset = BOOT.search(boot["text"]).group(1)
        c.note("", "## Resultado", "", f"- antes del reinicio: caidas_red={p1.get('caidas_red')}",
               f"- boot: reset={reset}",
               f"- primer status tras el reinicio: caidas_red={p2 and p2.get('caidas_red')}, "
               f"caidas_broker={p2 and p2.get('caidas_broker')}, ultima_caida={p2 and p2.get('ultima_caida')}, "
               f"reset={p2 and p2.get('reset')}",
               f"- tras otro corte de 30 s: caidas_red={p3.get('caidas_red')}")
        assert reset == "sw", f"reset={reset}, esperado sw"
        assert p2 and (p2.get("caidas_red"), p2.get("caidas_broker"), p2.get("ultima_caida")) == (0, 0, None), \
            f"primer status tras el reinicio: {p2}"
        assert p2.get("reset") == "sw", f"status reset={p2.get('reset')}"
        assert p3.get("caidas_red") == 1, f"caidas_red tras el corte nuevo = {p3.get('caidas_red')}"
        c.passed("0, 0, null y reset=sw tras «reiniciar»; un corte nuevo cuenta 1")


def test_tc_time_a4_respaldo(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-TIME-A4 · FR-TIME-A1, FR-TIME-A2 (bench⁺) — sntp_host vacío; la Pi del banco no contesta NTP
    (hasta CR-TB-33) y el AP sale a Internet: «sntp: inicio <mqtt_host>», «sntp: fallo», «sntp: inicio
    pool.ntp.org» y «sntp: sincronizado» ≤ 75 s desde wifi_up (marcas del DUT); sin reinicio."""
    tb = testbench
    nodo = _nodo(dut_mac)
    with case(tb, "TC-TIME-A4", "Hora por el respaldo con la Pi sin NTP", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        try:
            with _suscribir(tb, nodo):
                t0, reg = _a_operativo(tb, dut_slot, banco, c, internet=True)
                c.step("Esperar «sntp: sincronizado» (≤ 120 s)")
                reg.esperar(SINC.pattern, 120, desde_ts=t0)
                time.sleep(2)
        finally:
            _apagar_fork()
        ent = _ultimo_arranque(reg)
        c.save_log("serie", [e["text"] for e in ent])
        textos = [e["text"].strip() for e in ent]
        up = next((t for t in textos if WIFI_UP in t), None)
        assert up, f"sin {WIFI_UP} en el último arranque"
        tras = [t for t in textos if (_ms(t) or 0) >= (_ms(up) or 0)]
        sec = [("inicio", INICIO.search(t).group(1), t) if INICIO.search(t) else ("fallo", None, t) if "sntp: fallo" in t
               else ("sinc", None, t) for t in tras if INICIO.search(t) or "sntp: fallo" in t or SINC.search(t)]
        resumen = [k if s is None else f"{k} {s}" for k, s, _ in sec]
        sinc = next((t for k, _, t in sec if k == "sinc"), None)
        dt = (_ms(sinc) - _ms(up)) / 1000 if sinc else None
        c.note("", "## Resultado", "", f"- secuencia desde wifi_up: {resumen[:12]}",
               f"- sincronizado a {dt} s de wifi_up (≤ 75 s)")
        _sin_reinicio(ent)
        primeros = [s for k, s, _ in sec if k == "inicio"][:1]
        assert primeros == [BROKER_BANCO], f"el primer intento no fue a mqtt_host: {resumen[:4]}"
        i_sinc = next((i for i, (k, _, _) in enumerate(sec) if k == "sinc"), None)
        assert i_sinc is not None, "no sincronizó en 120 s"
        antes = [x for x in sec[:i_sinc]]
        assert any(k == "fallo" for k, _, _ in antes), \
            "sincronizó sin ningún fallo previo: ¿la Pi ya sirve NTP? (precondición de CR-TB-33 cambiada)"
        ult = [s for k, s, _ in antes if k == "inicio"][-1]
        assert ult == RESPALDO, f"sincronizó en un intento a {ult}, no al respaldo"
        assert dt <= 75, f"sincronizó a {dt} s de wifi_up"
        c.passed(f"principal {BROKER_BANCO}, fallo, respaldo {RESPALDO}; sincronizado a {dt} s")


CAPTURA_S = 600


def test_tc_time_a6_sin_ningun_servidor(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-TIME-A6 · FR-TIME-A2, FR-TIME-A3 (bench) — sin Internet ni NTP, sntp_host vacío, 10 min con la
    captura en marcha: «sntp: inicio» alterna entre mqtt_host y pool.ntp.org por intentos (cambia solo
    tras un «sntp: fallo»), ≤ 15 s entre peticiones; el DUT solo manda unicast a 192.168.4.1 (y
    broadcast de DHCP); sin reinicio ni transición de conectividad tras T11; hora_valida = false en
    todo status; nivel, presion, corriente_bomba y medidor cada 60 s con ts nulo."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-TIME-A6", "Sin ningún servidor de hora", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            c.step(f"AP arriba, captura del tráfico del DUT {CAPTURA_S} s y reset; esperar T11")
            banco.ap_on()                                # el banco solo captura con su AP arriba
            tb.capture_start(dut_mac.lower(), CAPTURA_S)
            t0 = time.time()
            reg = Registro(tb, dut_slot, t0 - 60)            # ts de la Pi: puede ir detrás de esta máquina
            tb.serial_reset(dut_slot)
            # T11 por MQTT: el anillo serie del banco pierde líneas tras un reset (upstream #89)
            m11, p11 = _esperar_status(sub, base, t0, lambda p: p.get("uptime_s", 1e9) <= UPTIME_T11_S, 150)
            assert p11, f"sin status de T11 (uptime_s ≤ {UPTIME_T11_S}) en 150 s tras el reset"
            fin = time.time() + CAPTURA_S + 60
            res = {}
            while time.time() < fin:
                res = tb.capture_result()
                if res.get("state") == "done":
                    break
                time.sleep(10)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        assert res.get("state") == "done", f"la captura no terminó: {res.get('state')}"
        flujos = res.get("flows") or []
        textos = [e["text"].strip() for e in ent]
        t11 = next((t for t in textos if T11 in t), None)
        # si el anillo serie perdió la línea de T11 (upstream #89), vale el uptime del status de T11
        t11_ms = _ms(t11) if t11 else p11["uptime_s"] * 1000
        # uptime_s va en segundos enteros: T11 cae en [t11_ms, t11_fin]; lo de antes de t11_fin puede ser previo
        t11_fin = _ms(t11) if t11 else t11_ms + 999
        c.note(f"- T11: {'línea serie' if t11 else 'status MQTT'} a {t11_ms} ms del arranque")
        fin_ms = t11_ms + (CAPTURA_S - 60) * 1000          # ventana de 9 min tras T11, dentro de la captura
        ev = [(_ms(t), "fallo" if "sntp: fallo" in t else INICIO.search(t).group(1)) for t in textos
              if (_ms(t) or 0) >= t11_ms and _ms(t) <= fin_ms and ("sntp: fallo" in t or INICIO.search(t))]
        inicios = [(ms, s) for ms, s in ev if s != "fallo"]
        huecos = [round((b[0] - a[0]) / 1000, 1) for a, b in zip(inicios, inicios[1:])]
        cambios_sin_fallo, servidor, hubo_fallo, rachas = 0, None, False, []
        for ms, s in ev:
            if s == "fallo":
                hubo_fallo = True
                continue
            if s != servidor:
                if servidor is not None and not hubo_fallo:
                    cambios_sin_fallo += 1
                rachas.append(s)
                servidor = s
            hubo_fallo = False
        alterna = all(a != b for a, b in zip(rachas, rachas[1:])) and set(rachas) == {BROKER_BANCO, RESPALDO}
        transiciones = [t for t in textos if " -> " in t and "con: " in t and (_ms(t) or 0) > t11_fin]
        st = [p for _, p in _status(msgs, base, t0)]
        cuenta = {m: [x for x in msgs if x["topic"] == f"{base}/{m}" and not x["retain"] and x["payload"]
                      and x["t"] >= t0 + 60] for m in MEDIDAS}
        ts_no_nulo = [(m, x["payload"][:80]) for m, xs in cuenta.items() for x in xs
                      if json.loads(x["payload"]).get("ts") is not None]   # §9: ts ausente sin hora válida
        unicast_otros = [f for f in flujos if f.get("kind") == "unicast" and f.get("dst") != BROKER_BANCO]
        bcast_otros = [f for f in flujos if f.get("kind") != "unicast" and f.get("dport") not in (67, 68)]
        c.note("", "## Flujos del DUT (captura de cabeceras)", "",
               *[f"- {f['proto']} → {f['dst']}:{f['dport']} ({f['kind']}): {f['packets']}" for f in flujos])
        c.note("", "## Resultado", "",
               f"- «sntp: inicio» en 9 min: {len(inicios)}; hueco máximo {max(huecos) if huecos else '-'} s",
               f"- rachas por servidor: {len(rachas)} ({' → '.join(rachas[:6])}…); cambios sin fallo previo: {cambios_sin_fallo}",
               f"- transiciones de conectividad tras T11: {transiciones}",
               f"- status: {len(st)}, hora_valida = {sorted({str(p.get('hora_valida')) for p in st})}",
               f"- medidas desde t0 + 60 s: { {m: len(xs) for m, xs in cuenta.items()} }; con ts no nulo: {ts_no_nulo[:4]}")
        _sin_reinicio(ent)
        assert any(f.get("dst") == BROKER_BANCO and f.get("dport") == 123 for f in flujos), \
            "control positivo: no se ve NTP hacia mqtt_host en la captura"
        assert not unicast_otros, f"destinos unicast fuera del banco: {unicast_otros}"
        assert not bcast_otros, f"broadcast o multicast que no es DHCP: {bcast_otros}"
        assert alterna and len(rachas) >= 10, f"no alterna entre {BROKER_BANCO} y {RESPALDO}: {rachas}"
        assert cambios_sin_fallo == 0, f"{cambios_sin_fallo} cambios de servidor sin un fallo antes"
        assert huecos and max(huecos) <= 15, f"hueco entre peticiones > 15 s: {max(huecos) if huecos else None}"
        assert not transiciones, f"transiciones de conectividad sin causa: {transiciones}"
        assert st and all(p.get("hora_valida") is False for p in st), "algún status con hora_valida distinta de false"
        for m, xs in cuenta.items():
            n_esp = int((CAPTURA_S - 60) / 60)
            assert n_esp - 1 <= len(xs) <= n_esp + 2, f"{m}: {len(xs)} publicaciones (≈ {n_esp})"
        assert not ts_no_nulo, f"medidas con ts no nulo sin hora: {ts_no_nulo[:4]}"
        c.passed(f"{len(rachas)} rachas alternas, hueco máx {max(huecos)} s; solo destinos del banco; ts nulo")
