"""Estímulos y lecturas de E/S que el banco todavía no tiene (CR-TB-16 a 20, 22, 23, 24 y 27).

Las pruebas que los usan llevan la marca `necesita(...)` (conftest.py): mientras la capacidad
siga en `available: no` en el plan, quedan en xfail antes de tocar el banco. Cuando llegue el
hardware y su API, se cambia la capacidad a `yes` y se rellena aquí la llamada; hasta entonces,
si alguien la marca `yes` sin rellenar esto, la prueba falla con el motivo, no en silencio."""


def _pendiente(cr, que):
    raise NotImplementedError(f"{cr}: {que} — falta la API del banco; rellenar tests/bench/estimulos.py")


def mojar_sonda(tb, sonda):
    """Lazo `sonda` (1–8) en «mojada» (bench-lazos-fuga). Devuelve la hora del banco del cambio."""
    _pendiente("CR-TB-16", f"mojar la sonda {sonda}")


def secar_sondas(tb):
    """Todos los lazos en «seca» (bench-lazos-fuga)."""
    _pendiente("CR-TB-16", "secar los lazos")


def finales_valvula(tb, estado):
    """Simula los finales de carrera de la válvula real: «abierta», «cerrada» o «sigue»
    (los finales siguen al motor, como la válvula real; bench-finales-valvula)."""
    _pendiente("CR-TB-17", f"finales de la válvula en «{estado}»")


def leer_salidas(tb, desde, hasta):
    """Cambios de las salidas del DUT entre `desde` y `hasta` (hora del banco):
    [(t, salida, valor)], salida en «in1», «in2», «rele», «zumbador», «led_rojo», «led_verde»
    (bench-salidas-dut)."""
    _pendiente("CR-TB-22", "leer las salidas del DUT")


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
    _pendiente("CR-TB-16", f"abrir el lazo {sonda}")


def flotador(tb, con_agua):
    """Entrada del flotador con agua o sin agua (bench-entradas-digitales)."""
    _pendiente("CR-TB-18", f"flotador {'con' if con_agua else 'sin'} agua")


def pulsos(tb, n, cierre_ms=100, periodo_ms=200, rebotes=0, rebote_ms=0, esperar=True):
    """Tren de `n` cierres de contacto seco en GPIO18 del DUT (bench-pulsos-medidor), con
    `rebotes` rebotes de `rebote_ms` en cada flanco. Con esperar=False vuelve enseguida y el
    tren sigue; devuelve la hora (time.time()) en que el tren termina."""
    _pendiente("CR-TB-27", f"{n} pulsos de {cierre_ms} ms cada {periodo_ms} ms")


def red(tb, presente):
    """Entrada de red presente (GPIO5) en 1 o 0 (bench-entradas-digitales)."""
    _pendiente("CR-TB-18", f"red {'presente' if presente else 'ausente'}")


def vbat(tb, voltios):
    """Tensión en la entrada de Vbat equivalente a una batería de `voltios` (bench-tensiones; la
    conversión al divisor del nodo la hace la implementación de CR-TB-20)."""
    _pendiente("CR-TB-20", f"Vbat equivalente a {voltios} V")


def presion(tb, bar):
    """Tensión en la entrada de presión equivalente a `bar` (bench-tensiones)."""
    _pendiente("CR-TB-20", f"presión equivalente a {bar} bar")


def corriente_nivel(tb, ma):
    """Corriente del lazo de nivel en mA, 0–25 (bench-fuente-4-20ma)."""
    _pendiente("CR-TB-19", f"{ma} mA en la entrada de nivel")


def boton(tb, ms):
    """Pulsación del botón local de `ms` milisegundos; ≥ 3000 es la pulsación larga (bench-entradas-digitales)."""
    _pendiente("CR-TB-18", f"pulsación de {ms} ms del botón local")


def vref_lazos(tb, voltios):
    """Tensión de la referencia de los lazos (A3 del 0x4A, resistencias de 10 kΩ), 0–3,3 V con
    ≥ 3 mA (bench-vref-lazos: tercer canal de CR-TB-20). 3,3 V es la normal."""
    _pendiente("CR-TB-20", f"referencia de los lazos a {voltios} V")
