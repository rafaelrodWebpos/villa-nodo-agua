"""Interfaz eléctrica con la pieza REAL y el cable real del montaje, una vez por tipo de señal (regla 4.10;
catálogo de largos de cable del propietario, 13-dic-2026). Complementa test_piezas_reales.py (flotador
directo y por opto, lazo 4–20 mA con el DAC). La lógica, la seguridad y los modos de falla ya están en la
CI y en el banco con simuladores; aquí solo se prueba que la señal de la pieza real, con su cable, llega
bien al nodo.

Cada prueba queda en xfail por su capacidad (`necesita`) hasta que la pieza y el cable estén en el banco;
el montaje de cada una está en testing/fichas-piezas-en-camino.md §5 (las líneas del protoboard se fijan con
una foto el día del montaje, regla 4.9). Los pasos físicos los hace el operador cuando el panel lo pide;
lo que solo una persona puede ver (un manómetro, una cinta métrica, un clic) se le pregunta en el panel:
«Hecho» = sí, «Cancelar» = no.

| Prueba | Señal | Pieza y cable |
|---|---|---|
| TC-SON-B1 | lazo supervisado (ADS1115) | sonda real + 2 × 10 kΩ (C-HW-26), 20 m de 22 AWG |
| TC-PRE-B1 | 0,5–4,5 V (presión) | transductor 0–1 MPa (C-HW-28), 8 m apantallado |
| TC-NIV-B2 | 4–20 mA a 24 V (nivel) | transductor sumergible (C-HW-27/31), 10 m |
| TC-VAL-B1 | potencia de 12 V + finales | válvula motorizada real, 10 m de 16 AWG |
| TC-MED-B2 | contacto seco (GPIO 18) | medidor DAE AS200U-75P (C-HW-32/33), su cable |
| TC-BOM-B4 | salida a relé (GPIO 14) | relé de 12 V real (JESSINIE SRD-12VDC) |
"""
import json
import statistics
import time

import pytest

from benchlib import case
from test_mqtt import _a_operativo, _guardar, _nodo, _sin_reinicio, _suscribir, _ultimo_arranque, configurado

ESPERA_S = 3                  # FR-PUB-01 publica un cambio en ≤ 1 s; × 3 (regla 7.1)
TOPE_OPERADOR_S = 600
PUB_MEDIDA_S = 60 * 1.5 + ESPERA_S   # FR-PUB-03: nivel, presión y medidor cada 60 s; tope con margen


def _operador(tb, msg):
    if not tb.human_interaction(msg, timeout=TOPE_OPERADOR_S):
        pytest.skip("not done: el operador no confirmó el acto físico")


def _pregunta(tb, msg):
    """Lo que solo ve una persona: «Hecho» = sí; «Cancelar» o sin respuesta = no (la prueba falla)."""
    return tb.human_interaction(msg + " — «Hecho» = SÍ, «Cancelar» = NO", timeout=TOPE_OPERADOR_S)


def _json(m):
    try:
        return json.loads(m["payload"])
    except ValueError:
        return {}


def _de(msgs, base, sub, desde, hasta=float("inf")):
    return [(m["t"], _json(m)) for m in msgs
            if m["topic"] == f"{base}/{sub}" and m["payload"] and desde <= m["t"] < hasta]


def _esperar(sub, base, topic, desde, cond, tope_s):
    """Primer payload de `topic` publicado desde `desde` que cumple cond, o None al vencer el tope."""
    fin = time.time() + tope_s
    while True:
        hit = next((p for _, p in _de(sub.mensajes(), base, topic, desde) if cond(p)), None)
        if hit is not None or time.time() > fin:
            return hit
        time.sleep(1)


def _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, tid, nombre, montaje, portal=None):
    """Context de una prueba: case + nodo configurado + broker + suscriptor + OPERATIVO, tras confirmar el montaje."""
    import contextlib

    @contextlib.contextmanager
    def _cm():
        nodo = _nodo(dut_mac)
        base = f"sitio1/zona1/{nodo}"
        with case(tb, tid, nombre, run_dir) as c, \
                configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path, portal=portal) as banco:
            banco.broker_on()
            with _suscribir(tb, nodo) as sub:
                c.step(f"El operador confirma el montaje de la ficha §5 ({tid})")
                _operador(tb, montaje)
                t0, reg = _a_operativo(tb, dut_slot, banco, c)
                time.sleep(ESPERA_S)
                try:
                    yield c, sub, base, t0, reg
                finally:
                    _guardar(c, _ultimo_arranque(reg), sub.mensajes(), t0)
    return _cm()


def _sin_reiniciar(reg):
    _sin_reinicio(_ultimo_arranque(reg))


# ---------------------------------------------------------------------------------------------
# TC-SON-B1 — sonda de fuga real por lazo supervisado con 20 m de 22 AWG (C-HW-26, P4)
# ---------------------------------------------------------------------------------------------

@pytest.mark.necesita("sonda-real", "bench-operator-prompt")
def test_tc_son_b1_sonda_real_cable_20m(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-SON-B1 · FR-SON-01, FR-SON-02, C-HW-26 (bench, sensor real) — sonda 1 al final de 20 m de 22 AWG
    (0,053 Ω/m por hilo: 2,1 Ω frente a 10 kΩ, catálogo): seca → `fuga/1` seca; mojada con agua de la
    llave → mojada (y la válvula cerrada por fuga); hilo cortado en la bornera → abierta y `falla_sonda`;
    los dos hilos puenteados → corto. Las bandas de P4 ya están en la CI; aquí, que la sonda y el cable
    reales caen en la banda correcta."""
    tb = testbench
    with _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-SON-B1", "Sonda real con cable de 20 m",
                 "Ficha §5.1: la sonda real al final de los 20 m de 22 AWG, en la entrada de la sonda 1 (0x48 A0) "
                 "con su 10 kΩ de polarización y su 10 kΩ de fin de línea; las sondas 2–8 como en el banco. "
                 "La sonda SECA. Confirme") as (c, sub, base, t0, reg):
        def paso(nombre, aviso, esperado, tope=ESPERA_S + 6):   # FR-FUG-01: 4 muestras; tope × 3
            c.step(nombre)
            t = time.time()
            _operador(tb, aviso)
            return t, _esperar(sub, base, "fuga/1", t, lambda p: p.get("estado") == esperado, tope)

        inicial = _esperar(sub, base, "fuga/1", t0, lambda p: "estado" in p, ESPERA_S)
        t_moj, moj = paso("Mojada", "Moje la sonda con agua de la llave (un trapo mojado encima) y confirme", "mojada")
        valv = _esperar(sub, base, "valvula/state", t_moj, lambda p: p.get("cerrada_por") == "fuga", 60)
        _, seca = paso("Seca", "Seque bien la sonda y confirme", "seca", 30)
        t_ab, abierta = paso("Hilo cortado", "Saque de la bornera un hilo del cable de la sonda 1 y confirme",
                             "abierta")
        falla = _esperar(sub, base, "evento", t_ab, lambda p: p.get("tipo") == "falla_sonda", 5 * 3)
        _operador(tb, "Vuelva a poner ese hilo y confirme")
        _, corto = paso("Puenteado", "Puentee los dos hilos del cable del lado de la sonda y confirme", "corto")
        _operador(tb, "Quite el puente, deje la sonda seca y confirme")
        c.note("", "## Resultado", "", f"- al arrancar: {inicial}", f"- mojada: {moj}; válvula: {valv}",
               f"- seca: {seca}", f"- hilo cortado: {abierta}; falla_sonda: {falla}", f"- puenteado: {corto}")
        assert inicial and inicial.get("estado") == "seca", f"sonda seca al arrancar: {inicial}"
        assert moj and valv, f"mojada: {moj}; válvula cerrada por fuga: {valv}"
        assert seca and abierta and falla and corto, f"seca {seca}, abierta {abierta}, falla {falla}, corto {corto}"
        _sin_reiniciar(reg)
        c.passed("sonda real con 20 m: seca, mojada (válvula cerrada), abierta con falla_sonda y corto")


# ---------------------------------------------------------------------------------------------
# TC-PRE-B1 — transductor de presión real 0,5–4,5 V con 8 m de cable apantallado (C-HW-28, P9)
# ---------------------------------------------------------------------------------------------

TOL_PSI = 0.02 * 145.04       # ± 2 % del rango (exactitud típica del transductor, con margen)
RUIDO_PSI = 1.0               # dispersión de 5 medidas seguidas en reposo; catálogo: ~0,05 psi por tierra


@pytest.mark.necesita("presion-real", "bench-operator-prompt")
def test_tc_pre_b1_presion_real_cable_8m(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-PRE-B1 · FR-PRE-01, C-HW-28 (bench, sensor real) — transductor 0–1 MPa (0–145 psi) al final de 8 m
    de cable apantallado (malla a GND solo del lado del nodo): al aire → 0 ± 2,9 psi; con la presión de la
    llave de la casa → lo mismo que el manómetro ± 2,9 psi (lo confirma el operador); 5 medidas seguidas
    con la presión quieta → dispersión ≤ 1 psi; hilo de señal suelto → `presion` con valido=false (FR-PRE-01:
    < 0,3 V)."""
    tb = testbench
    with _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-PRE-B1", "Presión real con cable de 8 m",
                 "Ficha §5.2: el transductor de presión al final de los 8 m de cable apantallado, a 5 V y al divisor "
                 "2:3 del A1 de la azul 0x4A (malla a GND solo en el nodo); el transductor AL AIRE (sin agua). "
                 "Confirme") as (c, sub, base, t0, reg):
        c.step("Al aire")
        aire = _esperar(sub, base, "presion", t0, lambda p: p.get("valido") is True, PUB_MEDIDA_S)
        c.step("Con la presión de la llave")
        _operador(tb, "Conecte el transductor y el manómetro a la llave (mismo tramo), abra la llave, espere "
                      "que la aguja quede quieta y confirme")
        t1 = time.time()
        time.sleep(5 * 60 + 30)                          # 5 medidas (FR-PUB-03)
        medidas = [p["v"] for _, p in _de(sub.mensajes(), base, "presion", t1) if p.get("valido") and "v" in p]
        coincide = bool(medidas) and _pregunta(
            tb, f"El nodo lee {statistics.median(medidas):.1f} psi. ¿El manómetro marca "
                f"{statistics.median(medidas):.1f} ± {TOL_PSI:.1f} psi?")
        c.step("Hilo de señal suelto")
        _operador(tb, "Cierre la llave. Saque de la bornera el hilo de SEÑAL del transductor y confirme")
        t2 = time.time()
        suelto = _esperar(sub, base, "presion", t2, lambda p: p.get("valido") is False, PUB_MEDIDA_S)
        _operador(tb, "Vuelva a poner el hilo de señal y confirme")
        c.note("", "## Resultado", "", f"- al aire: {aire}", f"- con la llave: {medidas} (manómetro coincide: {coincide})",
               f"- hilo suelto: {suelto}")
        assert aire and abs(aire["v"]) <= TOL_PSI, f"al aire: {aire} (esperado 0 ± {TOL_PSI:.1f} psi)"
        assert len(medidas) >= 4 and max(medidas) - min(medidas) <= RUIDO_PSI, f"5 medidas quietas: {medidas}"
        assert coincide, "el operador dijo que el manómetro no coincide (o no contestó)"
        assert suelto, "con el hilo de señal suelto, presion no pasó a valido=false"
        _sin_reiniciar(reg)
        c.passed("transductor real con 8 m: 0 al aire, igual al manómetro, estable, y falla con el hilo suelto")


# ---------------------------------------------------------------------------------------------
# TC-NIV-B2 — transductor de nivel real 4–20 mA a 24 V con 10 m de cable (C-HW-27, C-HW-31)
# ---------------------------------------------------------------------------------------------

RANGO_CM, ALTURA_CM = 500, 200      # rango del transductor (casa.ejemplo.yaml) y altura útil
TOL_CM = 0.02 * RANGO_CM            # FR-NIV-01 bench: ± 2 % del rango
FALLA_S = 2.0 * 3                   # FR-NIV-02: falla en ≤ 2 s; aquí por MQTT (FR-PUB-01, ≤ 1 s) y × 3


@pytest.mark.necesita("nivel-real", "bench-operator-prompt")
def test_tc_niv_b2_nivel_real_cable_10m(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-NIV-B2 · FR-NIV-01, FR-NIV-02, C-HW-27, C-HW-31 (bench, sensor real) — transductor sumergible al final
    de 10 m, alimentado a 24 V por el elevador del nodo y leído sobre los 150 Ω: al aire → 0 ± 10 cm; sumergido
    en un tubo con H cm de agua medidos con cinta → H ± 10 cm (lo confirma el operador); lazo cortado →
    `nivel` con valido=false (FR-NIV-02, tras 3 lecturas: P40). El lazo con el DAC (TC-NIV-B1) prueba la
    conversión; aquí, el transductor y el cable reales."""
    tb = testbench
    with _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-NIV-B2", "Nivel real con cable de 10 m",
                 "Ficha §5.3: el transductor sumergible al final de los 10 m, con los 24 V del elevador y la de 150 Ω "
                 "al A0 de la azul 0x4A; el transductor AL AIRE. Confirme",
                 portal={"rango_transductor_cm": RANGO_CM, "altura_util_cm": ALTURA_CM}) as (c, sub, base, t0, reg):
        aire = _esperar(sub, base, "nivel", t0, lambda p: p.get("valido") is True, PUB_MEDIDA_S)
        c.step("Sumergido a una profundidad medida")
        _operador(tb, "Meta el transductor al fondo de un tubo o cubeta con al menos 50 cm de agua, mida con la "
                      "cinta del fondo del transductor a la superficie y confirme")
        t1 = time.time()
        sumergido = _esperar(sub, base, "nivel", t1 + 5, lambda p: p.get("valido") is True, PUB_MEDIDA_S)
        coincide = bool(sumergido) and _pregunta(
            tb, f"El nodo lee {sumergido['v']:.0f} cm. ¿La cinta marca {sumergido['v']:.0f} ± {TOL_CM:.0f} cm?")
        c.step("Lazo cortado")
        _operador(tb, "Saque el transductor del agua. Saque de la bornera un hilo del lazo y confirme")
        t2 = time.time()
        cortado = _esperar(sub, base, "nivel", t2, lambda p: p.get("valido") is False, PUB_MEDIDA_S)
        _operador(tb, "Vuelva a poner el hilo y confirme")
        c.note("", "## Resultado", "", f"- al aire: {aire}", f"- sumergido: {sumergido} (cinta coincide: {coincide})",
               f"- lazo cortado: {cortado}")
        assert aire and abs(aire["v"]) <= TOL_CM, f"al aire: {aire} (esperado 0 ± {TOL_CM:.0f} cm)"
        assert sumergido and sumergido["v"] >= 50 - TOL_CM and coincide, \
            f"sumergido: {sumergido}; el operador confirmó la cinta: {coincide}"
        assert cortado, "con el lazo cortado, nivel no pasó a valido=false"
        _sin_reiniciar(reg)
        c.passed("transductor real con 10 m: 0 al aire, igual a la cinta sumergido, y falla con el lazo cortado")


# ---------------------------------------------------------------------------------------------
# TC-VAL-B1 — válvula motorizada real con 10 m de 16 AWG y sus finales de carrera
# ---------------------------------------------------------------------------------------------

@pytest.mark.necesita("valvula-real", "bench-operator-prompt")
def test_tc_val_b1_valvula_real_cable_10m(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-VAL-B1 · FR-VAL-04, FR-VAL-05, C-HW-35, V-table (bench, actuador real) — válvula motorizada real con
    el motor al final de 10 m de 16 AWG (caída ≤ 5 %, catálogo) y sus finales de carrera con el cable del
    montaje, cada uno por su optoacoplador a 12 V (FSD 0.8.25, P42; montaje de la ficha §1b):
    `valvula/set` cerrar → `cerrada` con `t_cierre_ms` dentro de `t_carrera_max_s` y la válvula cerrada de
    verdad (lo confirma el operador); abrir → `abierta` con `t_apertura_ms`; la tensión en los bornes de la
    válvula con el motor andando ≥ 95 % de la de la fuente (el operador la mide)."""
    tb = testbench
    with _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-VAL-B1", "Válvula real con cable de 10 m",
                 "Ficha §5.4: la válvula motorizada real con el motor al final de los 10 m de 16 AWG en la salida "
                 "del puente H y sus dos finales, cada uno por su optoacoplador a 12 V (montaje de la ficha §1b), "
                 "al GPIO 6 («abierta») y al GPIO 7 («cerrada») con el cable del montaje; la válvula ABIERTA. "
                 "Confirme") as (c, sub, base, t0, reg):
        top = f"{base}/valvula/set"
        ini = _esperar(sub, base, "valvula/state", t0, lambda p: "estado" in p, ESPERA_S)
        if not ini or ini.get("estado") != "abierta":
            pytest.skip(f"not done: la válvula no está ABIERTA al empezar (sondas del banco o falla): {ini}")
        c.step("Cerrar")
        t1 = time.time()
        sub.publicar(top, '{"accion":"cerrar","motivo":"manual"}')
        cerrada = _esperar(sub, base, "valvula/state", t1, lambda p: p.get("estado") == "cerrada", 120 + 10)
        de_verdad = bool(cerrada) and _pregunta(tb, "¿La válvula está CERRADA (indicador o palanca) y el motor parado?")
        c.step("Abrir, midiendo la tensión en la válvula")
        _operador(tb, "Al confirmar, la válvula se abre: ponga el multímetro en los bornes de la VÁLVULA (no de la "
                      "fuente) y mire la lectura mientras el motor anda. Confirme cuando esté listo")
        t2 = time.time()
        sub.publicar(top, '{"accion":"abrir","motivo":"manual"}')
        caida = _pregunta(tb, "¿Con el motor andando marcó al menos el 95 % de la tensión de la fuente "
                              "(≥ 11,4 V con 12 V)?")
        abierta = _esperar(sub, base, "valvula/state", t2, lambda p: p.get("estado") == "abierta", 120 + 10)
        c.note("", "## Resultado", "", f"- cerrar: {cerrada} (cerrada de verdad: {de_verdad})",
               f"- abrir: {abierta}", f"- tensión en la válvula ≥ 95 %: {caida}")
        assert cerrada and cerrada.get("t_cierre_ms"), f"cerrar: {cerrada}"
        assert de_verdad, "el operador no vio la válvula cerrada con el motor parado"
        assert abierta and abierta.get("t_apertura_ms"), f"abrir: {abierta}"
        assert caida, "la tensión en la válvula quedó por debajo del 95 % (o no se midió)"
        _sin_reiniciar(reg)
        c.passed("válvula real con 10 m: cierra y abre por sus finales, con caída ≤ 5 %")


# ---------------------------------------------------------------------------------------------
# TC-MED-B2 — medidor DAE AS200U-75P real con su cable (C-HW-32, C-HW-33)
# ---------------------------------------------------------------------------------------------

GAL_CUBETA = 5.0                   # 5 galones US (P-07: el total va en galones)
TOL_MED = 0.02 * GAL_CUBETA * 3      # C-INS-03 pide ± 2 % tras el ajuste; en el banco, sin ajustar, × 3


@pytest.mark.necesita("medidor-real", "bench-operator-prompt")
def test_tc_med_b2_medidor_real(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-MED-B2 · FR-MED-01, FR-MED-02, C-HW-32, C-HW-35 (bench, sensor real) — medidor DAE con su cable de
    pulsos por un optoacoplador a 12 V al GPIO 18 (FSD 0.8.25, P42; montaje de la ficha §1b): sin agua, ningún pulso en 2 min; una cubeta de 5 galones
    (5 gal) por el medidor → `total_gal` sube 5 ± 0,3 gal; al terminar, ningún pulso más en 2 min. La
    calibración fina es C-INS-03 (field)."""
    tb = testbench
    with _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-MED-B2", "Medidor DAE real",
                 "Ficha §5.5: el medidor DAE con su cable de pulsos por el optoacoplador a 12 V (montaje de la "
                 "ficha §1b) al GPIO 18 de la ES32-A, conectado a la manguera, la llave CERRADA. Confirme") as (c, sub, base, t0, reg):
        antes = _esperar(sub, base, "medidor", t0, lambda p: "total_gal" in p, PUB_MEDIDA_S)
        time.sleep(120)
        reposo = [p.get("pulsos") for _, p in _de(sub.mensajes(), base, "medidor", t0)]
        c.step("Una cubeta de 5 galones por el medidor")
        _operador(tb, "Abra la llave y llene la cubeta de 5 galones hasta la marca; cierre la llave y confirme")
        t1 = time.time()
        despues = _esperar(sub, base, "medidor", t1, lambda p: "total_gal" in p, PUB_MEDIDA_S)
        time.sleep(120)
        final = [p.get("pulsos") for _, p in _de(sub.mensajes(), base, "medidor", t1)]
        delta = (despues["total_gal"] - antes["total_gal"]) if antes and despues else None
        c.note("", "## Resultado", "", f"- antes: {antes}", f"- pulsos en reposo: {reposo}",
               f"- después: {despues}; total_gal + {delta}", f"- pulsos al final: {final}")
        assert antes and len(set(reposo)) == 1, f"pulsos sin agua: {reposo}"
        assert delta is not None and abs(delta - GAL_CUBETA) <= TOL_MED, \
            f"total_gal + {delta} gal (esperado {GAL_CUBETA} ± {TOL_MED:.1f})"
        assert len(set(final)) == 1, f"pulsos tras cerrar la llave: {final}"
        _sin_reiniciar(reg)
        c.passed(f"medidor real: sin pulsos en reposo, + {delta:.2f} gal con la cubeta de 5 gal")


# ---------------------------------------------------------------------------------------------
# TC-BOM-B4 — relé real de permiso de la bomba (GPIO 14; JESSINIE SRD-12VDC, en casa)
# ---------------------------------------------------------------------------------------------

@pytest.mark.necesita("rele-real", "bench-operator-prompt")
def test_tc_bom_b4_rele_real(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """TC-BOM-B4 · FR-BOM-04 (bench, actuador real) — el GPIO 14 mueve el relé real de 12 V: permiso
    PERMITIDA → relé en reposo y el contacto NC cerrado (continuidad con el tester, la bomba tendría tensión);
    `bomba/set` cortar → relé energizado (clic) y el NC abierto; permitir → vuelve; ES32-A sin alimentación
    no aplica aquí (C-HW-23 es de la puesta en marcha)."""
    tb = testbench
    with _sesion(tb, dut_slot, dut_mac, firmware, run_dir, tmp_path, "TC-BOM-B4", "Relé real de la bomba",
                 "Ficha §5.6: el módulo de relé de 12 V con su entrada en el GPIO 14 de la ES32-A, los 12 V del "
                 "eliminador en su bobina y el tester en continuidad entre COM y NC. Confirme") as (c, sub, base, t0, reg):
        top = f"{base}/bomba/set"
        sub.publicar(top, '{"accion":"permitir"}')
        permitida = _esperar(sub, base, "bomba/state", t0, lambda p: p.get("permiso") == "permitida", ESPERA_S * 3)
        if not permitida:
            pytest.skip("not done: el permiso no llega a PERMITIDA (flotador o nivel del banco); ver la ficha §5.6")
        nc_cerrado = bool(permitida) and _pregunta(tb, "Permiso PERMITIDO: ¿el tester pita (COM–NC cerrado)?")
        c.step("Cortar")
        t1 = time.time()
        sub.publicar(top, '{"accion":"cortar"}')
        cortada = _esperar(sub, base, "bomba/state", t1, lambda p: p.get("permiso") == "cortada", ESPERA_S * 3)
        nc_abierto = bool(cortada) and _pregunta(tb, "Permiso CORTADO: ¿se oyó el clic y el tester ya NO pita?")
        c.step("Permitir otra vez")
        time.sleep(11)                                    # FR-ORD-05: una orden admitida cada 10 s
        t2 = time.time()
        sub.publicar(top, '{"accion":"permitir"}')
        otra = _esperar(sub, base, "bomba/state", t2, lambda p: p.get("permiso") == "permitida", ESPERA_S * 3)
        vuelve = bool(otra) and _pregunta(tb, "Permiso PERMITIDO otra vez: ¿el tester pita de nuevo?")
        c.note("", "## Resultado", "", f"- permitida: {permitida} (NC cerrado: {nc_cerrado})",
               f"- cortada: {cortada} (NC abierto: {nc_abierto})", f"- permitida otra vez: {otra} (NC cerrado: {vuelve})")
        assert permitida and nc_cerrado, f"permitida: {permitida}; NC cerrado: {nc_cerrado}"
        assert cortada and nc_abierto, f"cortada: {cortada}; NC abierto: {nc_abierto}"
        assert otra and vuelve, f"permitida otra vez: {otra}; NC cerrado: {vuelve}"
        _sin_reiniciar(reg)
        c.passed("relé real: NC cerrado con permiso, abierto al cortar, y vuelve")
