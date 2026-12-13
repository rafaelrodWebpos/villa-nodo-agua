"""TC-DIAG-A2 — línea «autoprueba» de la ES32-A (SLOT2) en el banco (decisión de Rafael del 12-dic,
punto 11; formato v=1 común con el piloto). Solo lee la consola: no mueve pines de la Pi ni el DAC.

Montaje esperado: el del rearme (las 3 azules en el I²C de la ES32-A (SLOT2), sin fines de carrera
cableados). El flotador lo da IO26 de la Pi y este test no lo toca: vale cualquier estado válido
(ok:agua / ok:sin_agua) y se anota cuál salió.
Se corre después de JRN-01.0 (la imagen de la CI del commit bajo prueba ya grabada):
  scripts/bench/tc_diag_a2.sh
"""
import re
import time

import pytest

from benchlib import Registro, case, ultimo_arranque

# El regex del lector común (hw-salud.sh), acordado con HARNESS el 13-dic
RE_LECTOR = re.compile(r"^.*autoprueba: v=1 motivo=(arranque|hora) res=(ok|falla)"
                       r"( [a-z0-9_]+=(ok|falla|na)(:[A-Za-z0-9_.+-]+)?)*$")
RE_ARRANQUE = r"autoprueba: v=1 motivo=arranque"
TOPE_FW_S = 60           # DIAG_AP_ESPERA_ARR_MS: la línea sale como mucho a los 60 s del arranque
ESPERA_S = 3 * TOPE_FW_S  # §7: espera del lado del banco ≥ 3 × el peor caso del firmware
OTRA_S = 10              # tras la primera, se mira 10 s más que no salga una segunda de arranque
INTENTOS = 2             # el anillo serie del banco puede perder líneas tras un reset (upstream #89)


def _piezas(texto):
    cuerpo = texto.split("autoprueba: ", 1)[1].strip()
    return dict(p.split("=", 1) for p in cuerpo.split(" "))


def test_tc_diag_a2_autoprueba_arranque(testbench, dut_slot, run_dir):
    """TC-DIAG-A2 — una línea «autoprueba motivo=arranque» en ≤ 60 s, con el formato del lector."""
    tb = testbench
    with case(tb, "TC-DIAG-A2", "Línea autoprueba al arrancar", run_dir, requires="JRN-01.0") as c:
        c.step("Precondiciones: slot presente")
        if not tb.get_slot(dut_slot).get("present"):
            pytest.skip(f"not done: {dut_slot} no presente")
        hit, reg, t_reset = None, None, 0.0
        for intento in range(1, INTENTOS + 1):
            c.step(f"Reset de la ES32-A ({dut_slot}) y espera de la autoprueba (intento {intento})")
            t_reset = time.time()
            tb.serial_reset(dut_slot)
            reg = Registro(tb, dut_slot, t_reset - 1.0)
            hit = reg.esperar(RE_ARRANQUE, ESPERA_S, desde_ts=t_reset - 1.0)
            if hit:
                break
            c.note(f"- intento {intento}: sin la línea en {ESPERA_S} s (posible línea perdida del anillo serie, #89)")
        if hit is None:
            c.save_log("serie", [e.get("text", "") for e in (reg.entradas if reg else [])])
            raise AssertionError(f"sin «{RE_ARRANQUE}» en {INTENTOS} arranques de {ESPERA_S} s")
        time.sleep(OTRA_S)
        entradas = reg.leer()
        c.save_log("serie", [e.get("text", "") for e in entradas])
        # Solo el último arranque: la ventana de lectura (y su solape de 2 s) puede traer el arranque
        # anterior, el de JRN-01.0 (pasó el 13-dic, 8:08 a. m.: dos arranques, una línea en cada uno)
        i0 = ultimo_arranque(entradas)
        ultimo = entradas[i0:] if i0 is not None else entradas
        arranques = [e for e in ultimo if re.search(RE_ARRANQUE, e.get("text", ""))]
        if arranques:
            hit = arranques[0]
        texto = hit["text"].strip()
        boot = next((e for e in ultimo if "nodo: boot: " in e.get("text", "")), None)
        demora = hit.get("ts", 0) - (boot.get("ts", 0) if boot else t_reset)
        scan = next((e["text"].strip() for e in ultimo if "i2c: scan" in e.get("text", "")), None)
        c.note(f"- línea: `{texto}`",
               f"- a {demora:.1f} s de «nodo: boot:» (tope del firmware {TOPE_FW_S} s)",
               f"- líneas de arranque en el último arranque: {len(arranques)}",
               f"- escaneo del I²C: `{scan}`" if scan else "- escaneo del I²C: no visto (anillo serie, #89)")
        assert RE_LECTOR.match(texto), f"no casa con el regex del lector: {texto}"
        assert len(arranques) == 1, f"{len(arranques)} líneas de arranque en el último arranque"
        assert demora <= TOPE_FW_S + 5, f"la línea salió a {demora:.1f} s (tope {TOPE_FW_S} s)"
        p = _piezas(texto)
        for ads in ("ads48", "ads49", "ads4a"):
            assert p.get(ads) == "ok", f"{ads}={p.get(ads)} con las 3 azules en el I²C de la ES32"
        assert p.get("flotador") in ("ok:agua", "ok:sin_agua"), f"flotador={p.get('flotador')}"
        assert p.get("fin") == "ok:ninguna", f"fin={p.get('fin')} sin fines de carrera cableados"
        assert p.get("res") == "ok", f"res={p.get('res')}"
        if scan:
            assert "ack=0x48,0x49,0x4a" in scan, f"el escaneo no coincide con la autoprueba: {scan}"
        c.passed(f"autoprueba de arranque a {demora:.1f} s: ads 48/49/4a ok, flotador {p['flotador']}, fin ninguna")
