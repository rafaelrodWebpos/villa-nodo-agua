"""Estímulos y lecturas de E/S que el banco todavía no tiene (CR-TB-19, 23, 24 y 27; las CR-TB-16, 17, 18, 20 y 22 ya con su API).

Las pruebas que los usan llevan la marca `necesita(...)` (conftest.py): mientras la capacidad
siga en `available: no` en el plan, quedan en xfail antes de tocar el banco. Cuando llegue el
hardware y su API, se cambia la capacidad a `yes` y se rellena aquí la llamada; hasta entonces,
si alguien la marca `yes` sin rellenar esto, la prueba falla con el motivo, no en silencio."""
import time


# CR-TB-16, 17, 18 (stim_switches) y 22 (dut_outputs) del fork, villa-2 (c24881a). Traducciones
# sacadas del FSD (tabla de pines): finales «contacto a GND, cerrado = activo» → válvula abierta =
# final «abierta» activo y «cerrada» cortado (y al revés); «sigue» = los dos pasan el contacto real.
# Flotador «cerrado = hay agua»; red «nivel alto = presente» → interruptor cerrado = presente;
# botón «a GND»: pulse lo cierra `ms` desde su reposo abierto.
FINALES = {"abierta": {"abierta": "activo", "cerrada": "cortado"},
           "cerrada": {"abierta": "cortado", "cerrada": "activo"},
           "sigue": {"abierta": "real", "cerrada": "real"}}


def _lazo(tb, n, estado):
    if not 1 <= int(n) <= 8:
        raise ValueError(f"CR-TB-16: lazo {n} fuera de 1–8")
    tb._api_post("/api/stim/loop", {"loop": int(n), "state": estado})
    return time.time()


def estimulos_reposo(tb):
    """Lazos en seca, finales en real y entradas en su reposo (limpieza al final de una prueba)."""
    tb._api_post("/api/stim/reset", {})


def _pendiente(cr, que):
    raise NotImplementedError(f"{cr}: {que} — falta la API del banco; rellenar tests/bench/estimulos.py")


def mojar_sonda(tb, sonda):
    """Lazo `sonda` (1–8) en «mojada» (bench-lazos-fuga). Devuelve la hora del banco del cambio."""
    return _lazo(tb, sonda, "mojada")


def secar_sondas(tb):
    """Todos los lazos en «seca» (bench-lazos-fuga)."""
    for n in range(1, 9):
        _lazo(tb, n, "seca")


def finales_valvula(tb, estado):
    """Simula los finales de carrera de la válvula real: «abierta», «cerrada» o «sigue»
    (los finales siguen al motor, como la válvula real; bench-finales-valvula)."""
    if estado not in FINALES:
        raise ValueError(f"CR-TB-17: estado de los finales desconocido: {estado!r}")
    for final, st in FINALES[estado].items():
        tb._api_post("/api/stim/limit", {"limit": final, "state": st})


def leer_salidas(tb, desde, hasta):
    """Cambios de las salidas del DUT entre `desde` y `hasta` (hora del banco):
    [(t, salida, valor)], salida en «in1», «in2», «rele», «zumbador», «led_rojo», «led_verde»
    (bench-salidas-dut)."""
    r = tb._api_get(f"/api/dut_outputs/changes?since={desde}&until={hasta}")
    if r.get("dropped") and r.get("oldest") is not None and r["oldest"] > desde:
        raise RuntimeError(f"CR-TB-22: el registro de salidas ya no cubre desde {desde} "
                           f"(el más viejo es {r['oldest']}; {r['dropped']} cambios descartados)")
    return [(c["t"], c["output"], c["value"]) for c in r.get("changes", [])]


def dhcp(tb, encendido):
    """Servidor DHCP del AP del banco encendido o apagado, con el AP arriba (bench-dhcp-off)."""
    _pendiente("CR-TB-24", f"DHCP del AP {'encendido' if encendido else 'apagado'}")


def broker_drop(tb, activo):
    """Tráfico al broker del banco descartado sin respuesta (DROP), con el AP y el broker arriba
    (bench-broker-blackhole)."""
    _pendiente("CR-TB-23", f"DROP del broker {'puesto' if activo else 'quitado'}")


def abrir_lazo(tb, sonda):
    """Lazo `sonda` (1–8) abierto, como un cable cortado (bench-lazos-fuga); se cierra con
    secar_sondas()."""
    return _lazo(tb, sonda, "abierta")


def flotador(tb, con_agua):
    """Entrada del flotador con agua o sin agua (bench-entradas-digitales)."""
    tb._api_post("/api/stim/input", {"input": "flotador", "state": "cerrado" if con_agua else "abierto"})


# CR-TB-27 en el fork (PR #8, instalado desactivado en 3dded9e): límites de POST /api/stim/meter
PULSOS_MAX = 1000
CIERRE_MS = (3, 1000)
PERIODO_MAX_MS = 60000          # el banco no acepta más; por encima, un tren de 1 por cierre
REBOTES_MAX = 5
REBOTE_MS = (2, 5)
TREN_MAX_S = 3600


class BancoPulsosError(RuntimeError):
    """El tren no salió como se pidió (flancos tarde, escrituras fallidas o cierres de menos):
    la culpa es del banco, no del nodo; la prueba no puede concluir nada del conteo."""


def _tren(tb, n, cierre_ms, periodo_ms, rebotes, rebote_ms):
    r = tb._api_post("/api/stim/meter", {"count": n, "close_ms": cierre_ms, "period_ms": periodo_ms,
                                         "bounces": rebotes, "bounce_ms": rebote_ms})
    return float(r.get("duration_s", n * periodo_ms / 1000))


def _esperar_tren(tb, fin):
    while True:
        st = tb._api_get("/api/stim/meter")
        if not st.get("running"):
            return st
        if time.time() > fin + 30:
            raise TimeoutError(f"CR-TB-27: el tren no terminó {fin - time.time() + 30:.0f} s después de lo previsto")
        time.sleep(min(5.0, max(0.5, fin - time.time())))


def verificar_tren(tb, n, st=None):
    """Estado del último tren (GET /api/stim/meter): exige `sent == n`, `late == 0` y
    `errors == 0`; si no, BancoPulsosError. Devuelve el estado."""
    st = st if st is not None else tb._api_get("/api/stim/meter")
    if st.get("running"):
        raise BancoPulsosError("CR-TB-27: el tren sigue corriendo")
    malo = [f"{k}={st.get(k)}" for k, ok in (("sent", st.get("sent") == n), ("late", st.get("late") == 0),
                                             ("errors", st.get("errors") == 0)) if not ok]
    if malo:
        raise BancoPulsosError(f"CR-TB-27: tren de {n} con {', '.join(malo)} "
                               f"(max_error_ms={st.get('max_error_ms')}): fallo del banco, no del nodo")
    return st


def pulsos(tb, n, cierre_ms=100, periodo_ms=200, rebotes=0, rebote_ms=0, esperar=True):
    """Tren de `n` cierres de contacto seco en GPIO18 del DUT (bench-pulsos-medidor), con
    `rebotes` rebotes de `rebote_ms` en cada flanco. Con esperar=True espera al final y verifica
    el tren (verificar_tren); con esperar=False vuelve enseguida y el tren sigue: el que llama
    espera hasta la hora devuelta (time.time() del final) y llama a verificar_tren(tb, n).

    API del fork (CR-TB-27, PR #8): POST /api/stim/meter {"count", "close_ms", "period_ms",
    "bounces", "bounce_ms"} → {"duration_s", ...}; GET /api/stim/meter → {"running", "count",
    "sent", "max_error_ms", "late", "errors", "tolerance_ms"}; uno a la vez (409). Un rebote es
    una apertura de `bounce_ms` seguida de un cierre de `bounce_ms`, al principio y al final de
    cada cierre, dentro de `close_ms`. `duration_s` es un tope (el último cierre acaba
    periodo − cierre antes). Con periodo_ms > 60000 (límite del banco) cada cierre va como un tren
    de 1 y la separación la pone el host: solo con esperar=True."""
    n, cierre_ms, periodo_ms = int(n), int(cierre_ms), int(periodo_ms)
    rebotes, rebote_ms = int(rebotes), int(rebote_ms)
    if not 1 <= n <= PULSOS_MAX or not CIERRE_MS[0] <= cierre_ms <= CIERRE_MS[1] or not cierre_ms < periodo_ms:
        raise ValueError(f"CR-TB-27: tren imposible: {n} × {cierre_ms}/{periodo_ms} ms")
    if not 0 <= rebotes <= REBOTES_MAX or (rebotes and not REBOTE_MS[0] <= rebote_ms <= REBOTE_MS[1]):
        raise ValueError(f"CR-TB-27: rebotes {rebotes} × {rebote_ms} ms fuera de 0–5 × 2–5 ms")
    if 4 * rebotes * rebote_ms >= cierre_ms:
        raise ValueError(f"CR-TB-27: {rebotes} × {rebote_ms} ms de rebote no caben en {cierre_ms} ms")
    if rebotes and (cierre_ms - 4 * rebotes * rebote_ms < 60 or periodo_ms - cierre_ms < 60):
        # con rebotes, el tren quiere contar: tiene que quedar un cierre seguido y una apertura
        # de ≥ 60 ms (umbral de 50 ms de FR-MED-01 + margen); si no, cuenta 0 y la culpa no es del nodo
        raise ValueError(f"CR-TB-27: con {rebotes}×{rebote_ms} ms de rebote, {cierre_ms}/{periodo_ms} ms no deja "
                         "60 ms cerrados y 60 ms abiertos seguidos")
    if n * periodo_ms > TREN_MAX_S * 1000:
        raise ValueError(f"CR-TB-27: tren de más de {TREN_MAX_S} s")
    if periodo_ms > PERIODO_MAX_MS:
        if not esperar:
            raise ValueError("CR-TB-27: con periodo > 60 s el host separa los cierres: solo con esperar=True")
        t0 = time.time()
        for i in range(n):
            time.sleep(max(0.0, t0 + i * periodo_ms / 1000 - time.time()))
            fin = time.time() + _tren(tb, 1, cierre_ms, cierre_ms + 60, rebotes, rebote_ms)
            verificar_tren(tb, 1, _esperar_tren(tb, fin))
        return time.time()
    fin = time.time() + _tren(tb, n, cierre_ms, periodo_ms, rebotes, rebote_ms)
    if esperar:
        verificar_tren(tb, n, _esperar_tren(tb, fin))
    return fin


def red(tb, presente):
    """Entrada de red presente (GPIO5) en 1 o 0 (bench-entradas-digitales)."""
    tb._api_post("/api/stim/input", {"input": "red", "state": "cerrado" if presente else "abierto"})


# CR-TB-20 (fork, villa-2, merge 13a4036): DAC MCP4728 en el bus 1, 0x60. API: GET /api/dac/status,
# POST /api/dac/set {"channel", "volts"}, POST /api/dac/reset. Canales de /etc/rfc2217/dac.json:
# 0 = presión (0–5 V, al conector del sensor, antes del divisor 2:3 del nodo); 1 = Vbat (≤ 3,3 V,
# la tensión que el divisor 1:6 del nodo daría en A2 del 0x4A); 2 = referencia de los lazos (≤ 3,3 V,
# por el seguidor MCP6002 hacia A3). La conversión física va aquí, no en el fork.
DAC_PRESION, DAC_VBAT, DAC_VREF = 0, 1, 2
DIV_VBAT = 6.0                       # P5: Vbat = V(A2) × 6 (es_vbat_v)


PRE_FONDO_PSI = 145.038      # C-HW-28: fondo de escala 1 MPa (10 bar) en psi; la presión va siempre en psi


def presion_a_voltios(psi):
    """C-HW-28 / FR-PRE-01: sensor ratiométrico 0,5–4,5 V para 0–145,04 psi → V = 0,5 + 4,0 × psi / 145,038."""
    return 0.5 + 4.0 * psi / PRE_FONDO_PSI


def vbat_a_voltios(voltios):
    """P5: tensión que el divisor 1:6 del nodo daría en A2 para una batería de `voltios`."""
    return voltios / DIV_VBAT


def dac_volts(tb, canal, volts):
    """Pone `volts` en un canal del DAC de CR-TB-20. Antes de escribir comprueba, con el estado
    del banco, que el canal está configurado y que 0 ≤ volts ≤ max_v; si no, ValueError y no
    escribe nada (el fork también lo rechaza; aquí se rechaza antes y con el motivo)."""
    est = tb._api_get("/api/dac/status")
    ch = next((c for c in est.get("channels", []) if c.get("channel") == canal), None)
    if not ch or not ch.get("configured"):
        raise ValueError(f"CR-TB-20: canal {canal} del DAC sin configurar en dac.json")
    v = round(float(volts), 4)
    if not 0.0 <= v <= float(ch["max_v"]):
        raise ValueError(f"CR-TB-20: {v} V fuera de 0–{ch['max_v']} V en el canal {canal} ({ch.get('label', '')})")
    tb._api_post("/api/dac/set", {"channel": canal, "volts": v})
    return v


def dac_reposo(tb):
    """Devuelve el DAC a los default_v de dac.json (limpieza al final de una prueba)."""
    tb._api_post("/api/dac/reset", {})


def vbat(tb, voltios):
    """Tensión en A2 equivalente a una batería de `voltios` (bench-tensiones, canal 1)."""
    return dac_volts(tb, DAC_VBAT, vbat_a_voltios(voltios))


def presion(tb, psi):
    """Tensión del sensor de presión equivalente a `psi` (bench-tensiones, canal 0)."""
    return dac_volts(tb, DAC_PRESION, presion_a_voltios(psi))


def corriente_nivel(tb, ma):
    """Corriente del lazo de nivel en mA, 0–25 (bench-fuente-4-20ma; DAC Gravity GP8302, pendiente de
    pieza: ficha testing/fichas-piezas-en-camino.md §3)."""
    _pendiente("CR-TB-19", f"{ma} mA en la entrada de nivel")


def corriente_nivel_medida(tb):
    """Corriente del lazo de nivel en mA medida por el INA226 del banco, independiente del DAC
    (bench-fuente-4-20ma; pendiente de pieza, ficha §3)."""
    _pendiente("CR-TB-19", "lectura del INA226 del lazo de nivel")


def boton(tb, ms, esperar=True):
    """Pulsación del botón local de `ms` milisegundos; ≥ 3000 es la pulsación larga (bench-entradas-digitales).
    El banco responde al momento; con esperar=True vuelve cuando el botón ya se soltó."""
    tb._api_post("/api/stim/pulse", {"input": "boton", "ms": int(ms)})
    if esperar:
        time.sleep(ms / 1000 + 0.1)


def vref_lazos(tb, voltios):
    """Tensión de la referencia de los lazos (A3 del 0x4A, resistencias de 10 kΩ), 0–3,3 V con
    ≥ 3 mA (bench-vref-lazos: tercer canal de CR-TB-20). 3,3 V es la normal."""
    return dac_volts(tb, DAC_VREF, voltios)
