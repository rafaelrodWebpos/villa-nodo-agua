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


def pulsos(tb, n, cierre_ms=100, periodo_ms=200, rebotes=0, rebote_ms=0, esperar=True):
    """Tren de `n` cierres de contacto seco en GPIO18 del DUT (bench-pulsos-medidor), con
    `rebotes` rebotes de `rebote_ms` en cada flanco. Con esperar=False vuelve enseguida y el
    tren sigue; devuelve la hora (time.time()) en que el tren termina.

    API PROPUESTA a HARNESS para CR-TB-27 (llegada-piezas.md §7; si el fork elige otra forma, se
    cambia solo aquí): POST /api/stim/meter {"count", "close_ms", "period_ms", "bounces",
    "bounce_ms"} → {"duration_s"}; GET /api/stim/meter → {"running", "sent"}. Un rebote es una
    apertura de `bounce_ms` seguida de un cierre de `bounce_ms`, al principio y al final de cada
    cierre, dentro de `close_ms`. Mientras la capacidad siga en `available: no`, la prueba no llega aquí."""
    n, cierre_ms, periodo_ms = int(n), int(cierre_ms), int(periodo_ms)
    if n < 1 or not 0 < cierre_ms < periodo_ms or 2 * 2 * rebotes * rebote_ms >= cierre_ms:
        raise ValueError(f"CR-TB-27: tren imposible: {n} × {cierre_ms}/{periodo_ms} ms, {rebotes}×{rebote_ms} ms")
    if rebotes and (cierre_ms - 4 * rebotes * rebote_ms < 60 or periodo_ms - cierre_ms < 60):
        # con rebotes, el tren quiere contar: tiene que quedar un cierre seguido y una apertura
        # de ≥ 60 ms (umbral de 50 ms de FR-MED-01 + margen); si no, cuenta 0 y la culpa no es del nodo
        raise ValueError(f"CR-TB-27: con {rebotes}×{rebote_ms} ms de rebote, {cierre_ms}/{periodo_ms} ms no deja "
                         "60 ms cerrados y 60 ms abiertos seguidos")
    r = tb._api_post("/api/stim/meter", {"count": n, "close_ms": cierre_ms, "period_ms": periodo_ms,
                                         "bounces": int(rebotes), "bounce_ms": int(rebote_ms)})
    fin = time.time() + float(r.get("duration_s", n * periodo_ms / 1000))
    if esperar:
        while time.time() < fin + 30:
            time.sleep(min(5.0, max(0.5, fin - time.time())))
            if not tb._api_get("/api/stim/meter").get("running"):
                break
        else:
            raise TimeoutError(f"CR-TB-27: el tren de {n} pulsos no terminó en {fin - time.time() + 30:.0f} s")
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


def presion_a_voltios(bar):
    """C-HW-28 / FR-PRE-01: sensor ratiométrico 0,5–4,5 V para 0–10 bar → V = 0,5 + 0,4 × bar."""
    return 0.5 + 0.4 * bar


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


def presion(tb, bar):
    """Tensión del sensor de presión equivalente a `bar` (bench-tensiones, canal 0)."""
    return dac_volts(tb, DAC_PRESION, presion_a_voltios(bar))


def corriente_nivel(tb, ma):
    """Corriente del lazo de nivel en mA, 0–25 (bench-fuente-4-20ma)."""
    _pendiente("CR-TB-19", f"{ma} mA en la entrada de nivel")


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
