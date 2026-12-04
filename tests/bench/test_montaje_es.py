"""Puesta en marcha del cableado de los simuladores (MCP23017 + CD4066 de CR-TB-16/17/18 y la lectura
de salidas de CR-TB-22) hasta los pines de este DUT: fila 4 de testing/debugging-agenda.md. No es un
caso del plan: prueba el montaje propio, no un requisito. El instrumento es el nodo (sus líneas de
consola) y la API del banco; nada se lee a ojo. Queda en xfail por `necesita` hasta el montaje.

Lo que se comprueba:
  1. los tres MCP23017 de los 4066 (0x20, 0x21 y 0x23 en el stim.json del fork) y el de CR-TB-22
     responden: GET /api/stim/loops, /limits, /inputs y /api/dut_outputs/changes sin error;
  2. cada lazo n (1–8), en seca → mojada → abierta → corto → seca, da la línea «son: sn <clase>» del
     nodo con esa misma clase en ≤ 15 s (un lazo cruzado con otro, o un 4066 con Ron alta en
     «corto», sale aquí con el número del lazo);
  3. la entrada de red, en abierto y cerrado, cambia `red=` en la línea «ana:» del ciclo siguiente.
El mojado dispara el cierre por fuga en el nodo (sin válvula conectada termina en falla_valvula):
es esperado, y `configurado` deja el nodo limpio en la prueba siguiente."""
import re
import time

import pytest

from benchlib import case
from estimulos import _lazo, estimulos_reposo, red
from test_mqtt import _a_operativo, _ultimo_arranque, configurado

CLASES = ("mojada", "abierta", "corto", "seca")      # desde «seca», y de vuelta a «seca»
ESPERA_S = 15


def _nuevas(reg, regex, antes):
    """Espera hasta ESPERA_S a que haya más líneas que `antes` casando con regex (se cuentan, no
    se comparan horas: ts es del reloj de la Pi). Devuelve (cuenta, última línea)."""
    fin = time.time() + ESPERA_S
    while True:
        hits = [e["text"] for e in _ultimo_arranque(reg) if re.search(regex, e["text"])]
        if len(hits) > antes or time.time() > fin:
            return len(hits), (hits[-1] if hits else None)
        time.sleep(1)


def _cuenta(reg, regex):
    return sum(1 for e in _ultimo_arranque(reg) if re.search(regex, e["text"]))


@pytest.mark.necesita("bench-lazos-fuga", "bench-entradas-digitales", "bench-salidas-dut", "nodo-io-montaje")
def test_montaje_simuladores_hasta_el_dut(testbench, dut_slot, dut_mac, firmware, run_dir, tmp_path):
    """PASS si: los cuatro MCP23017 responden por la API; los 8 lazos dan cada una de sus 4 clases
    en su propio número de sonda (32 de 32); `red=` sigue a la entrada de red (2 de 2)."""
    tb = testbench
    with case(tb, "MONTAJE-ES", "Cableado de los simuladores hasta el DUT", run_dir) as c, \
            configurado(tb, dut_slot, dut_mac, firmware, c, tmp_path) as banco:
        c.step("Los MCP23017 de los 4066 y el de CR-TB-22 responden")
        for ruta in ("/api/stim/loops", "/api/stim/limits", "/api/stim/inputs"):
            tb._api_get(ruta)
        t = time.time()
        tb._api_get(f"/api/dut_outputs/changes?since={t - 5}&until={t}")
        banco.broker_on()
        malos = []
        try:
            estimulos_reposo(tb)
            _, reg = _a_operativo(tb, dut_slot, banco, c)
            for n in range(1, 9):
                c.step(f"Lazo {n}: {' → '.join(CLASES)}")
                for clase in CLASES:
                    rx = rf"son: s{n} {clase}\b"
                    antes = _cuenta(reg, rx)
                    _lazo(tb, n, clase)
                    cuenta, _ = _nuevas(reg, rx, antes)
                    if cuenta <= antes:
                        malos.append(f"lazo {n} {clase}")
            c.step("Entrada de red: abierto y cerrado")
            for presente in (False, True):
                rx = rf"ana: .* red={int(presente)}\b"
                antes = _cuenta(reg, rx)
                red(tb, presente)
                time.sleep(65)                        # «ana:» sale una vez por ciclo de 60 s
                if _nuevas(reg, rx, antes)[0] <= antes:
                    malos.append(f"red {'presente' if presente else 'ausente'}")
        finally:
            estimulos_reposo(tb)
        c.note("", "## Resultado", "", f"- fallos de cableado: {malos or 'ninguno'} (de 34 comprobaciones)")
        assert not malos, f"cableado de los simuladores: {malos}"
        c.passed("32/32 clases de lazo en su sonda; red sigue a la entrada")
