"""Puesta en marcha de las piezas del banco que llegan en diciembre (docs/Method/project/llegada-piezas.md).
Son comprobaciones de la agenda de depuración (testing/debugging-agenda.md, fila 4), no casos del plan:
prueban el montaje propio hacia este DUT, no un requisito. Quedan en xfail por la marca `necesita`
hasta que sus capacidades pasen a `yes`; el instrumento es el propio nodo (sus decisiones y su consola),
nunca una lectura a ojo.

MCP6002 (§2 de llegada-piezas): seguidor de tensión del canal 2 del DAC de CR-TB-20 hacia A3 del 0x4A.
El nodo no publica la tensión de A3; sí decide «falla_vref» fuera de 3,0–3,6 V (FR-SON-04, 5 s). Se usa
esa ventana como comparador: con los 8 lazos cargando el seguidor, se baja la entrada en pasos de 10 mV
desde 3,10 V hasta que el nodo declara la falla; la entrada a la que cruza menos 3,0 V es el desvío del
seguidor con carga (± 10 mV del paso + el error del ADS1115, ≈ 3 mV).

Medidor (§7 de llegada-piezas, CR-TB-27): el canal CD4066 del 0x23 pin 7 cierra GPIO18 del DUT a
GND. El instrumento es el contador del nodo (línea A8 «med: pulsos=») y el error de flanco que mide
el propio banco (GET /api/stim/meter: late, max_error_ms)."""
import time

import pytest

from benchlib import case
from estimulos import DAC_VREF, pulsos, secar_sondas, verificar_tren, vref_lazos
from test_med_pulsos import _med
from test_mqtt import _a_operativo, _sin_reinicio, _ultimo_arranque, configurado

UMBRAL_V = 3.0                      # FR-SON-04: borde inferior de la ventana válida de A3
BARRIDO = [round(3.10 - 0.01 * i, 2) for i in range(21)]   # 3,10 → 2,90 V
PASO_S = 7                          # la falla se declara a los 5 s (FR-SON-04) + margen
DESVIO_MAX_V = 0.05                 # §2.5: con la carga de los 8 lazos, ± 50 mV


def _cuenta(reg, texto):
    """Líneas con `texto` desde el último arranque. Se comparan cuentas antes y después de cada
    paso, no horas: `ts` es del reloj de la Pi y el paso, del de esta máquina."""
    return sum(1 for e in _ultimo_arranque(reg) if texto in e["text"])


@pytest.mark.necesita("bench-vref-lazos", "bench-lazos-fuga", "nodo-io-montaje")
def test_montaje_mcp6002_seguidor(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """MCP6002 · llegada-piezas §2, pasos 3–5. PASS si: (a) el canal de A3 tiene tope ≤ 3,3 V y el
    banco rechaza 5 V; (b) con 3,3 V y los 8 lazos, ningún falla_vref en 60 s (salida en 3,0–3,6 V);
    (c) el cruce a 3,0 V del barrido está en 3,0 V ± 50 mV; (d) al volver a 3,3 V, «son: vref sin
    falla» y ningún reinicio."""
    tb = testbench
    with case(tb, "MONTAJE-MCP6002", "Seguidor MCP6002 del canal A3", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        c.step("Tope del canal de A3 en el banco (CR-TB-20, dac.json)")
        canal = next((x for x in tb._api_get("/api/dac/status").get("channels", [])
                      if x.get("channel") == DAC_VREF), None)
        assert canal and canal.get("configured"), "canal de A3 sin configurar en dac.json (pedido a HARNESS)"
        assert float(canal["max_v"]) <= 3.3, f"tope del canal de A3 = {canal['max_v']} V: debe ser ≤ 3,3 V"
        rechazado = False
        try:          # el tope es ≤ 3,3 V (comprobado arriba): el banco debe rechazarlo sin escribir
            tb._api_post("/api/dac/set", {"channel": DAC_VREF, "volts": 5.0})
        except Exception as exc:   # el driver eleva el error HTTP del rechazo
            # un corte o un timeout no es un rechazo: el banco tiene que seguir respondiendo
            caida = any(x in type(exc).__name__ for x in ("Timeout", "Connection"))
            tb._api_get("/api/dac/status")
            rechazado = not caida
            c.note(f"- 5 V al canal de A3: {type(exc).__name__}: {str(exc)[:120]}")
        assert rechazado, "el banco aceptó 5 V en el canal de A3"

        banco.broker_on()
        vref_lazos(tb, 3.3)
        secar_sondas(tb)                  # los 8 lazos cargan el seguidor (≈ 1,3 kΩ, ≈ 2,6 mA)
        cruce = None
        try:
            _, reg = _a_operativo(tb, dut_slot, banco, c)
            c.step("3,3 V con los 8 lazos durante 60 s")
            n0 = _cuenta(reg, "eve: falla_vref")
            time.sleep(60)
            assert _cuenta(reg, "eve: falla_vref") == n0, "falla_vref con 3,3 V: la salida cae bajo 3,0 V con carga"
            c.step(f"Barrido {BARRIDO[0]} → {BARRIDO[-1]} V, {PASO_S} s por paso")
            for v in BARRIDO:
                vref_lazos(tb, v)
                time.sleep(PASO_S)
                if _cuenta(reg, "eve: falla_vref") > n0:
                    cruce = v
                    break
            m0 = _cuenta(reg, "son: vref sin falla")
        finally:
            vref_lazos(tb, 3.3)
        time.sleep(10)
        sin_falla = _cuenta(reg, "son: vref sin falla") > m0
        c.note("", "## Resultado", "",
               f"- cruce a 3,0 V con la entrada en: {cruce} V"
               + ("" if cruce is None else f" (desvío del seguidor con carga: {UMBRAL_V - cruce:+.3f} V)"),
               f"- «son: vref sin falla» al volver a 3,3 V: {'sí' if sin_falla else 'no'}")
        assert cruce is not None, f"ninguna falla_vref en el barrido hasta {BARRIDO[-1]} V"
        assert abs(UMBRAL_V - cruce) <= DESVIO_MAX_V, f"desvío del seguidor {UMBRAL_V - cruce:+.3f} V > ± 50 mV"
        assert sin_falla, "la falla no se cerró al volver a 3,3 V"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed(f"tope ≤ 3,3 V y 5 V rechazado; cruce en {cruce} V (desvío {UMBRAL_V - cruce:+.3f} V)")


MEDIDOR_TRENES = [(20, 100, 200), (200, 60, 120)]   # holgado, y en el borde (60 ms, 10 ms sobre el umbral)


@pytest.mark.necesita("bench-pulsos-medidor", "nodo-io-montaje")
def test_montaje_medidor_pulsos(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """Medidor · llegada-piezas §7 (CR-TB-27). PASS si: (a) en reposo el contacto está abierto y
    no corre ningún tren; (b) cada tren de MEDIDOR_TRENES suma exactamente sus cierres en el
    contador del nodo; (c) el banco da cada tren con sent == n, late == 0 y errors == 0 (si no,
    el fallo es del banco: BancoPulsosError); (d) al final el contacto queda abierto y el nodo no
    se reinicia. Dura unos 5 min."""
    tb = testbench
    with case(tb, "MONTAJE-MEDIDOR", "Contacto del medidor en GPIO18 (CR-TB-27)", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        c.step("Reposo: contacto abierto, sin tren")
        ent = {x["input"]: x["state"] for x in tb._api_get("/api/stim/inputs").get("inputs", [])}
        assert ent.get("medidor") == "abierto", f"medidor en reposo = {ent.get('medidor')}: debe ser abierto"
        assert tb._api_get("/api/stim/meter").get("running") is False, "un tren ya corría antes de empezar"
        banco.broker_on()
        t0, reg = _a_operativo(tb, dut_slot, banco, c)
        antes, _ = _med(reg, t0)
        sumas, errores = [], []
        for n, cierre, periodo in MEDIDOR_TRENES:
            c.step(f"Tren de {n} cierres de {cierre} ms cada {periodo} ms")
            pulsos(tb, n, cierre, periodo)                 # espera y exige sent, late == 0, errors == 0
            st = verificar_tren(tb, n)
            errores.append(st.get("max_error_ms"))
            despues, _ = _med(reg, time.time())
            sumas.append(despues - antes)
            antes = despues
        c.step("Final: contacto abierto, sin reinicio")
        ent = {x["input"]: x["state"] for x in tb._api_get("/api/stim/inputs").get("inputs", [])}
        c.note("", "## Resultado", "",
               f"- sumas por tren: {sumas} (esperado {[n for n, _, _ in MEDIDOR_TRENES]})",
               f"- error máximo de flanco por tren (ms): {errores} (tolerancia 2 ms)")
        assert sumas == [n for n, _, _ in MEDIDOR_TRENES], f"el nodo contó {sumas}"
        assert ent.get("medidor") == "abierto", f"medidor al final = {ent.get('medidor')}"
        _sin_reinicio(_ultimo_arranque(reg))
        c.passed(f"medidor: {sumas} cierres contados; error de flanco ≤ {max(errores)} ms")
