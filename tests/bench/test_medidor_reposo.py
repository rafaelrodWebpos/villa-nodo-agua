"""TC-MED-B1 — medidor en reposo con la pull-up de 10 kΩ del GPIO 18 (C-HW-32) en la ES32-A (SLOT2).

Rafael la colocó el 13-dic (resistencia entre una columna libre y la línea + = 3V3 de la Pi; cable de
esa columna al pin «18», 12.º desde G). Solo lee la consola: no resetea, no graba, no mueve pines.
Se corre ANTES de JRN-01.0, con el firmware que ya tiene la placa (scripts/bench/tc_diag_a2.sh).

Qué prueba y qué no: el firmware no publica el nivel del pin, solo los pulsos (línea «med:» cada 60 s).
Que el contador no cambie en dos lecturas seguidas descarta un pin al aire que rebota, pero no
distingue «1 estable» de «0 estable» (un cable a GND también daría 0 pulsos). El nivel 1 se
confirma aparte (ver la nota del informe).
"""
import re
import time

import pytest

from benchlib import Registro, case

RE_MED = re.compile(r"med: pulsos=(\d+) total_gal=([0-9.]+)")
PERIODO_S = 60                   # ANA_MS del firmware: una línea «med:» por minuto
LECTURAS = 2
ESPERA_S = 3 * PERIODO_S * LECTURAS   # §7: ≥ 3 × el peor caso (2 líneas = 120 s)


def test_tc_med_b1_medidor_reposo(testbench, dut_slot, run_dir):
    tb = testbench
    with case(tb, "TC-MED-B1", "Medidor en reposo con pull-up en GPIO 18", run_dir) as c:
        c.step("Precondiciones: slot presente")
        if not tb.get_slot(dut_slot).get("present"):
            pytest.skip(f"not done: {dut_slot} no presente")
        c.step(f"Lectura de {LECTURAS} líneas «med:» seguidas, sin reset (tope {ESPERA_S} s)")
        t0 = time.time()
        reg = Registro(tb, dut_slot, t0)
        vistas = []
        while time.time() - t0 < ESPERA_S and len(vistas) < LECTURAS:
            hit = reg.esperar(RE_MED.pattern, ESPERA_S - (time.time() - t0),
                              desde_ts=(vistas[-1]["ts"] + 0.5) if vistas else t0)
            if hit is None:
                break
            vistas.append(hit)
        c.save_log("serie", [e.get("text", "") for e in reg.entradas])
        pulsos = [int(RE_MED.search(v["text"]).group(1)) for v in vistas]
        c.note(*[f"- `{v['text'].strip()}`" for v in vistas],
               "- el nivel del pin no lo publica el firmware: 0 pulsos estables descartan un pin al aire, "
               "no un cable a GND")
        assert len(vistas) == LECTURAS, f"solo {len(vistas)} línea(s) «med:» en {ESPERA_S} s (anillo serie, #89)"
        assert len(set(pulsos)) == 1, f"el contador cambió en reposo: {pulsos} (¿pin 18 al aire o rebotando?)"
        assert pulsos[0] == 0, f"pulsos={pulsos[0]} (se esperaba 0)"
        c.passed(f"{LECTURAS} lecturas a {PERIODO_S} s: pulsos=0 sin cambios")
