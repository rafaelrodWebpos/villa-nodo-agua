"""TC-FLO-B1, TC-FLO-B2 y TC-NIV-B1 — interfaz eléctrica con la pieza real, una vez por tipo de señal (§4.10).

**Pendientes de pieza** (13-dic-2026): el flotador ES7510 y el DAC Gravity 4–20 mA (GP8302) con el
INA226 vienen en camino. Las dos quedan en xfail por la marca `necesita` (capacidades `flotador-real`
y `bench-fuente-4-20ma` en `available: no`) antes de grabar o tocar el banco. El día que llegue la
pieza: paso físico según `testing/fichas-piezas-en-camino.md`, la capacidad a `yes` y, para el
nivel, la API del fork en `estimulos.corriente_nivel` y `corriente_nivel_medida` (CR-TB-19).
TC-FLO-B2 (optoacoplador a 12 V con el cable real, C-HW-34) queda en xfail por `flotador-opto`: sus
piezas se compran cerca de instalar la cisterna (2027, decisión de Rafael del 13-dic-2026); ficha §1b.

La lógica (B02, FR-NIV-01/02) ya está probada en la CI y, con el flotador simulado por IO26, en el
banco (JRN-01.4 a 01.8). Aquí se prueba que la señal real llega bien al nodo."""
import json
import re
import time

import pytest

from benchlib import case
from estimulos import corriente_nivel, corriente_nivel_medida, flotador, leer_salidas
from test_mqtt import _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado

ESPERA_S = 3                  # tras cada acto: FR-PUB-01 publica en ≤ 1 s; ×3 (§7.1)
TOPE_OPERADOR_S = 600


def _operador(tb, msg):
    if not tb.human_interaction(msg, timeout=TOPE_OPERADOR_S):
        pytest.skip("not done: el operador no confirmó el acto físico")


def _json(m):
    try:
        return json.loads(m["payload"])
    except ValueError:
        return {}


def _de(msgs, base, sub, desde, hasta=float("inf")):
    """[(t, payload)] del tópico `base/sub` con payload, en [desde, hasta)."""
    return [(m["t"], _json(m)) for m in msgs
            if m["topic"] == f"{base}/{sub}" and m["payload"] and desde <= m["t"] < hasta]


# ---------------------------------------------------------------------------------------------
# TC-FLO-B1 — flotador ES7510 real en el GPIO 10 de la ES32-A (ficha §1)
# ---------------------------------------------------------------------------------------------

@pytest.mark.necesita("flotador-real", "bench-operator-prompt", "bench-salidas-dut")
def test_tc_flo_b1_flotador_real(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-FLO-B1 · FR-BOM-04 (bench, sensor real) — flotador arriba → `agua`; abajo → `sin_agua` y el
    permiso CORTADA(flotador) con el relé a 1; un hilo suelto con el flotador arriba → `sin_agua`
    (cable cortado = lado seguro). El instante del acto físico no se mide (lo hace una persona): el
    ≤ 1 s se comprueba entre lo que el nodo ve y lo que hace (línea `bom:` → relé, mismo reloj del
    banco; `flotador` → `bomba/state` en MQTT). El ≤ 1 s desde la entrada ya lo prueban las filas con
    IO26."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-FLO-B1", "Flotador real", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            c.step("El operador confirma el montaje de la ficha §1 con el flotador ARRIBA")
            _operador(tb, "Ficha §1 (testing/fichas-piezas-en-camino.md): un hilo del flotador en el GPIO 10 de la "
                          "ES32-A (7.º pin desde G, borde del USB-C) y el otro en la línea − del protoboard; el cable "
                          "verde de IO26 NO está en el GPIO 10. Deje el flotador ARRIBA (flotando) y confirme")
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(ESPERA_S)

            c.step("Precondición: permiso PERMITIDA (si no, bomba/set permitir)")
            bom = _de(sub.mensajes(), base, "bomba/state", t0)
            if not bom or bom[-1][1].get("permiso") != "permitida":
                sub.publicar(f"{base}/bomba/set", '{"accion":"permitir"}')
                time.sleep(ESPERA_S)
                bom = _de(sub.mensajes(), base, "bomba/state", t0)
            if not bom or bom[-1][1].get("permiso") != "permitida":
                pytest.skip(f"not done: el permiso no está en PERMITIDA antes de bajar el flotador: "
                            f"{bom[-1][1] if bom else 'sin bomba/state'}")

            t_abajo = time.time()
            c.step("Flotador ABAJO")
            _operador(tb, "Baje el flotador: que cuelgue, como con la cisterna vacía. Confirme")
            time.sleep(ESPERA_S)
            t_arriba = time.time()
            c.step("Flotador ARRIBA otra vez")
            _operador(tb, "Suba el flotador otra vez (flotando) y confirme")
            time.sleep(ESPERA_S)
            t_hilo = time.time()
            c.step("Hilo suelto con el flotador ARRIBA")
            try:
                _operador(tb, "Con el flotador ARRIBA, saque del protoboard el hilo del flotador que va a la línea − "
                              "(el del GPIO 10 se queda) y confirme")
                time.sleep(ESPERA_S)
            finally:
                t_vuelta = time.time()
                tb.human_interaction("Vuelva a poner ese hilo en la línea − del protoboard y confirme",
                                     timeout=TOPE_OPERADOR_S)
                time.sleep(ESPERA_S)
            t_fin = time.time()
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        flo = {k: [p.get("estado") for _, p in _de(msgs, base, "flotador", a, b)]
               for k, (a, b) in {"arranque": (t0, t_abajo), "abajo": (t_abajo, t_arriba), "arriba": (t_arriba, t_hilo),
                                 "hilo suelto": (t_hilo, t_vuelta), "hilo puesto": (t_vuelta, t_fin)}.items()}
        auto = [e["text"] for e in ent if "autoprueba" in e["text"] and "motivo=arranque" in e["text"]]
        corte_mqtt = [(t, p) for t, p in _de(msgs, base, "bomba/state", t_abajo, t_arriba)
                      if p.get("permiso") == "cortada" and p.get("motivo") == "flotador"]
        sin_agua_t = next((t for t, p in _de(msgs, base, "flotador", t_abajo, t_arriba)
                           if p.get("estado") == "sin_agua"), None)
        bom_lin = [e for e in ent if re.search(r"bom: PERMITIDA -> CORTADA \(flotador_sin_agua\)", e["text"])]
        rele = [(t, v) for t, s, v in leer_salidas(tb, t_abajo - 1, t_arriba) if s == "rele" and v]
        c.note("", "## Resultado", "", *[f"- flotador {k}: {v}" for k, v in flo.items()],
               f"- autoprueba de arranque: {auto[:1]}", f"- bomba/state CORTADA(flotador): {[p for _, p in corte_mqtt]}",
               f"- línea bom: {[e['text'] for e in bom_lin]}", f"- relé a 1: {rele}")
        _sin_reinicio(ent)
        assert auto and "flotador=ok:agua" in auto[0], f"autoprueba de arranque con el flotador arriba: {auto[:1]}"
        for k, esperado in (("arranque", "agua"), ("abajo", "sin_agua"), ("arriba", "agua"),
                            ("hilo suelto", "sin_agua"), ("hilo puesto", "agua")):
            # un rebote del contacto puede dar un cambio de más (§7.2): cuenta el estado final de la ventana
            assert flo[k] and flo[k][-1] == esperado, f"flotador {k}: {flo[k]} (esperado terminar en {esperado})"
        assert corte_mqtt and sin_agua_t is not None, "sin bomba/state CORTADA(flotador) con el flotador abajo"
        assert corte_mqtt[0][0] - sin_agua_t <= 1.0, \
            f"bomba/state a {corte_mqtt[0][0] - sin_agua_t:.2f} s del flotador sin_agua (límite 1 s)"
        assert len(bom_lin) == 1, f"líneas bom: con el flotador abajo: {[e['text'] for e in bom_lin]}"
        assert rele and abs(rele[0][0] - bom_lin[0]["ts"]) <= 1.0, \
            f"relé a 1 respecto de la línea bom: {rele} / {bom_lin[0]['ts']} (límite 1 s)"
        c.passed("arriba = agua, abajo = sin_agua con CORTADA(flotador) y relé a 1, hilo suelto = sin_agua")


# ---------------------------------------------------------------------------------------------
# TC-FLO-B2 — flotador por optoacoplador a 12 V con el cable real (C-HW-34, P38; ficha §1b)
# ---------------------------------------------------------------------------------------------

def _flotador_por_actos(tb, sub, base, c, actos):
    """Ejecuta [(nombre, aviso al operador)] y devuelve {nombre: [estados de `flotador`]} por ventana."""
    ventanas = []
    for nombre, aviso in actos:
        t = time.time()
        c.step(nombre)
        _operador(tb, aviso)
        time.sleep(ESPERA_S)
        ventanas.append((nombre, t))
    fin = time.time()
    msgs = sub.mensajes()
    return {n: [p.get("estado") for _, p in _de(msgs, base, "flotador", t, (ventanas[i + 1][1] if i + 1 < len(ventanas) else fin))]
            for i, (n, t) in enumerate(ventanas)}, msgs


@pytest.mark.necesita("flotador-opto", "bench-operator-prompt")
def test_tc_flo_b2_flotador_opto_cable_real(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-FLO-B2 · C-HW-34, FR-BOM-04 (bench, sensor real por la interfaz de la villa) — el flotador ES7510 al
    final del cable real (≥ 10 m, 2 hilos) cierra los 12 V del eliminador hacia el LED del optoacoplador; la
    salida del opto va al GPIO 10 con pull-up de 10 kΩ y 100 nF (ficha §1b). Arriba → `agua` (y la autoprueba
    de arranque `flotador=ok:agua`); abajo → `sin_agua` con `bomba/state` CORTADA(flotador); un hilo suelto en
    la bornera → `sin_agua`; el hilo de 12 V del cable tocando GND (cable a tierra, P38: la 1 kΩ limita a
    ~12 mA) → `sin_agua`, sin reinicio del nodo; al reponer → `agua`. Una vez por tipo de señal con la pieza
    real (§4.10); la prueba en la villa con el cable de la obra es C-HW-34 (field). La lógica (B02, FR-BOM-11)
    ya está en la CI."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-FLO-B2", "Flotador por optoacoplador con el cable real", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            c.step("El operador confirma el montaje de la ficha §1b con el flotador ARRIBA")
            _operador(tb, "Ficha §1b (testing/fichas-piezas-en-camino.md): optoacoplador, TVS, 1 kΩ ½ W, diodo, "
                          "10 kΩ y 100 nF como dice la ficha; eliminador de 12 V conectado; el flotador al final del "
                          "cable de ≥ 10 m; el cable verde de IO26 NO está en el GPIO 10 de la ES32-A. Deje el "
                          "flotador ARRIBA (flotando) y confirme")
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            time.sleep(ESPERA_S)
            c.step("Precondición: permiso PERMITIDA (si no, bomba/set permitir)")
            sub.publicar(f"{base}/bomba/set", '{"accion":"permitir"}')
            time.sleep(ESPERA_S)
            t1 = time.time()
            flo, msgs = _flotador_por_actos(tb, sub, base, c, [
                ("abajo", "Baje el flotador: que cuelgue, como con la cisterna vacía. Confirme"),
                ("arriba", "Suba el flotador otra vez (flotando) y confirme"),
                ("hilo suelto", "Con el flotador ARRIBA, saque de la bornera del nodo el hilo del cable que va al "
                                "LED del opto (ficha §1b) y confirme"),
                ("hilo puesto", "Vuelva a poner ese hilo en la bornera y confirme"),
                ("cable a tierra", "Con el flotador ARRIBA, toque con el hilo de 12 V del cable (lado del flotador, "
                                   "ficha §1b) el borne de GND durante 5 s, suéltelo y confirme"),
                ("final", "Deje el flotador ARRIBA y todo como al principio. Confirme")])
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        auto = [e["text"] for e in ent if "autoprueba" in e["text"] and "motivo=arranque" in e["text"]]
        arranque = [p.get("estado") for _, p in _de(msgs, base, "flotador", t0, t1)]
        corte = [p for _, p in _de(msgs, base, "bomba/state", t1)
                 if p.get("permiso") == "cortada" and p.get("motivo") == "flotador"]
        c.note("", "## Resultado", "", f"- flotador al arrancar: {arranque}",
               *[f"- flotador {k}: {v}" for k, v in flo.items()],
               f"- autoprueba de arranque: {auto[:1]}", f"- bomba/state CORTADA(flotador): {corte[:1]}")
        _sin_reinicio(ent)
        assert auto and "flotador=ok:agua" in auto[0], f"autoprueba de arranque con el flotador arriba: {auto[:1]}"
        assert not arranque or arranque[-1] == "agua", f"flotador al arrancar: {arranque}"
        # en «cable a tierra» el operador suelta el hilo antes de confirmar: la ventana termina en agua y
        # tiene que haber pasado por sin_agua
        for k, esperado in (("abajo", "sin_agua"), ("arriba", "agua"), ("hilo suelto", "sin_agua"),
                            ("hilo puesto", "agua"), ("final", "agua")):
            assert flo[k] and flo[k][-1] == esperado or (k == "final" and not flo[k]), \
                f"flotador {k}: {flo[k]} (esperado terminar en {esperado})"
        assert "sin_agua" in flo["cable a tierra"] and flo["cable a tierra"][-1] == "agua", \
            f"cable a tierra: {flo['cable a tierra']} (esperado sin_agua y luego agua)"
        assert corte, "sin bomba/state CORTADA(flotador) con el flotador abajo"
        c.passed("por el opto y el cable real: arriba = agua, abajo = sin_agua con CORTADA(flotador), hilo suelto "
                 "y cable a tierra = sin_agua, sin reinicio")


# ---------------------------------------------------------------------------------------------
# TC-NIV-B1 — DAC Gravity 4–20 mA + INA226 sobre el shunt de 150 Ω al A0 del 0x4A (ficha §3)
# ---------------------------------------------------------------------------------------------

RANGO_CM, ALTURA_CM = 500, 400          # como TC-NIV-A1 (host); por el portal (§19)
PASOS_MA = (4.0, 8.0, 12.0, 16.0, 20.0, 3.5, 21.0, 12.0)   # el último: vuelve solo a válido
FALLA_MA = (3.8, 20.5)                  # P18, FR-NIV-02
TOL_CM = 0.02 * RANGO_CM                # FR-NIV-01 bench: ± 2 % del rango
TOL_INA_MA = 0.2
ASIENTO_S = 3                           # el lazo y el ADS1115 se asientan (≥ 2 ticks; §7.1)
TOPE_PUB_S = 60 * 1.5 + ASIENTO_S       # FR-PUB-03: una medida cada 60 s; tope con margen
FALLA_S = 2.0                           # FR-NIV-02: falla en ≤ 2 s (límite del FSD, no se estrecha)


def nivel_esperado(ma):
    """FR-NIV-01: cm = (I − 4) / 16 × rango; % de la altura útil, saturado a 100."""
    cm = (ma - 4.0) / 16.0 * RANGO_CM
    return cm, min(100.0, cm / ALTURA_CM * 100.0)


def es_falla(ma):
    return ma < FALLA_MA[0] or ma > FALLA_MA[1]


@pytest.mark.necesita("bench-fuente-4-20ma", "bench-operator-prompt")
def test_tc_niv_b1_lazo_4_20(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-NIV-B1 · FR-NIV-01, FR-NIV-02 (bench) — rango 500 cm y altura útil 400 cm por el portal;
    4 / 8 / 12 / 16 / 20 mA → `nivel` (cm y %) según FR-NIV-01 ± 2 % del rango, y el INA226 ± 0,2 mA;
    3,5 y 21 mA → `nivel` con valido=false y sin `v`, y la línea A4 `niv=falla`; 12 mA al final → válido
    otra vez. El «falla en ≤ 2 s» (FR-NIV-02) se mide con la línea `niv: valido -> falla` de la consola
    (TC-NIV-A2, decisión de Rafael del 13-dic): ≤ 2 s desde el paso; además, ninguna publicación desde
    2 s después del paso trae un nivel válido."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-NIV-B1", "Lazo 4–20 mA de nivel", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path,
                        portal={"rango_transductor_cm": RANGO_CM, "altura_util_cm": ALTURA_CM}) as banco:
        banco.broker_on()
        pasos = []
        with _suscribir(tb, nodo) as sub:
            c.step("El operador confirma el montaje de la ficha §3")
            _operador(tb, "Ficha §3 (testing/fichas-piezas-en-camino.md): el lazo del DAC Gravity pasa por el INA226 "
                          "y por la resistencia de 150 Ω de la entrada de nivel, y su tensión llega al A0 de la azul "
                          "0x4A; ninguna otra fuente en ese A0. Confirme")
            corriente_nivel(tb, 12.0)
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            try:
                for ma in PASOS_MA:
                    c.step(f"{ma} mA en el lazo de nivel")
                    t = time.time()
                    corriente_nivel(tb, ma)
                    time.sleep(ASIENTO_S)
                    ina = corriente_nivel_medida(tb)
                    pub = None
                    while time.time() < t + TOPE_PUB_S and pub is None:
                        pub = next(iter(_de(sub.mensajes(), base, "nivel", t + ASIENTO_S)), None)
                        if pub is None:
                            time.sleep(1)
                    pasos.append((ma, t, ina, pub))
            finally:
                corriente_nivel(tb, 12.0)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        cfg = [p for _, p in _de(msgs, base, "config/state", t0)]
        c.note("", "## Resultado", "", f"- config/state: rango {cfg[-1].get('rango_transductor_cm') if cfg else None}, "
                                       f"altura {cfg[-1].get('altura_util_cm') if cfg else None}",
               *[f"- {ma} mA: INA226 {ina} mA; nivel {p[1] if p else None}" for ma, _, ina, p in pasos])
        _sin_reinicio(ent)
        assert cfg and cfg[-1].get("rango_transductor_cm") == RANGO_CM and cfg[-1].get("altura_util_cm") == ALTURA_CM, \
            f"config/state no trae rango {RANGO_CM} y altura {ALTURA_CM}: {cfg[-1:]}"
        for k, (ma, t, ina, pub) in enumerate(pasos):
            assert pub is not None, f"{ma} mA: sin publicación de nivel en {TOPE_PUB_S:.0f} s"
            assert abs(ina - ma) <= TOL_INA_MA, f"{ma} mA: el INA226 mide {ina} mA (± {TOL_INA_MA}); el banco no da lo pedido"
            p = pub[1]
            hasta = pasos[k + 1][1] if k + 1 < len(pasos) else float("inf")
            todas = [q for _, q in _de(msgs, base, "nivel", t + 2.0, hasta)]
            a4 = next((e["text"] for e in ent if t + ASIENTO_S <= e.get("ts", 0) < hasta and "ana: niv=" in e["text"]), None)
            if es_falla(ma):
                assert p.get("valido") is False and "v" not in p, f"{ma} mA: nivel {p} (esperado valido=false, sin v)"
                assert all(q.get("valido") is False for q in todas), f"{ma} mA: nivel válido desde 2 s: {todas}"
                assert a4 is None or "niv=falla" in a4, f"{ma} mA: línea A4 {a4!r}"
                if k and not es_falla(pasos[k - 1][0]):          # paso de válido a falla
                    niv = next((e for e in ent if t <= e.get("ts", 0) < hasta and "niv: valido -> falla" in e["text"]), None)
                    assert niv is not None, f"{ma} mA: sin línea «niv: valido -> falla»"
                    assert niv["ts"] - t <= FALLA_S, f"{ma} mA: falla a {niv['ts'] - t:.2f} s del paso (límite {FALLA_S} s)"
            else:
                cm, pct = nivel_esperado(ma)
                assert p.get("valido") is True, f"{ma} mA: nivel {p} (esperado válido)"
                assert abs(p.get("v", -1e9) - cm) <= TOL_CM, f"{ma} mA: {p.get('v')} cm (esperado {cm:.1f} ± {TOL_CM:.0f})"
                assert abs(p.get("pct", -1e9) - pct) <= TOL_CM / ALTURA_CM * 100 and p["pct"] <= 100, \
                    f"{ma} mA: {p.get('pct')} % (esperado {pct:.1f})"
        c.passed("4–20 mA en 5 pasos dentro de ± 2 % del rango; 3,5 y 21 mA en falla; vuelve solo a válido")


PEGADO_MA = 4.50                         # (0,5 / 16) × 500 cm = 15,6 cm → 3,9 % de 400 cm: < 20 − 10 (P39)
PEGADO_S, PEGADO_TOL_S = 600.0, 10.0     # FR-BOM-11: 10 min ± 10 s


@pytest.mark.necesita("bench-fuente-4-20ma", "bench-entradas-digitales", "bench-operator-prompt")
def test_tc_bom_b3_flotador_pegado(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-BOM-B3 · FR-BOM-11 (bench) — flotador «con agua» (IO26 del banco) y el lazo de nivel a 4,50 mA
    (3,9 % con altura útil 400 cm; `nivel_flotador_pct` = 20 de fábrica) durante 10 min: la línea A9
    `eve: flotador_pegado` a los 10 min ± 10 s y el evento MQTT `flotador_pegado`, uno solo. El relé lo
    corta B03 (nivel < `nivel_critico_pct`), no el evento. Ficha: testing/fichas-piezas-en-camino.md §3."""
    tb = testbench
    nodo = _nodo(dut_mac)
    base = f"sitio1/zona1/{nodo}"
    with case(tb, "TC-BOM-B3", "Flotador pegado (FR-BOM-11)", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path,
                        portal={"rango_transductor_cm": RANGO_CM, "altura_util_cm": ALTURA_CM}) as banco:
        banco.broker_on()
        with _suscribir(tb, nodo) as sub:
            c.step("El operador confirma el montaje de la ficha §3")
            _operador(tb, "Ficha §3 (testing/fichas-piezas-en-camino.md): el lazo del DAC Gravity pasa por el INA226 "
                          "y por la resistencia de 150 Ω de la entrada de nivel de la ES32-A; el flotador lo da el "
                          "banco (IO26). Confirme")
            flotador(tb, True)
            corriente_nivel(tb, 12.0)
            t0, reg = _a_operativo(tb, dut_slot, banco, c)
            try:
                c.step(f"{PEGADO_MA} mA con el flotador «con agua» durante {PEGADO_S + 60:.0f} s")
                t = time.time()
                corriente_nivel(tb, PEGADO_MA)
                time.sleep(PEGADO_S + 60)
            finally:
                corriente_nivel(tb, 12.0)
            msgs = sub.mensajes()
        ent = _ultimo_arranque(reg)
        _guardar(c, ent, msgs, t0)
        a9 = [e for e in ent if e.get("ts", 0) >= t and "eve: flotador_pegado" in e["text"]]
        ev = [q for _, q in _de(msgs, base, "evento", t) if q.get("tipo") == "flotador_pegado"]
        c.note("", "## Resultado", "", f"- A9: {[round(e['ts'] - t, 1) for e in a9]} s desde el paso",
               f"- eventos MQTT flotador_pegado: {len(ev)}")
        _sin_reinicio(ent)
        assert len(a9) == 1, f"líneas «eve: flotador_pegado»: {len(a9)} (esperada 1)"
        dt = a9[0]["ts"] - t
        assert abs(dt - PEGADO_S) <= PEGADO_TOL_S, f"flotador_pegado a {dt:.1f} s (esperado {PEGADO_S:.0f} ± {PEGADO_TOL_S:.0f})"
        assert len(ev) == 1, f"eventos MQTT flotador_pegado: {len(ev)} (esperado 1)"
        c.passed(f"flotador_pegado a {dt:.1f} s, uno solo, con el evento MQTT")
