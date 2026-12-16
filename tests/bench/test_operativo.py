"""TC-BANCO-OP1 — deja la ES32-A (SLOT2) en OPERATIVO con el AP y el broker del banco encendidos
(scripts/bench/dejar_operativo.sh). Herramienta de banco, no prueba del nodo: la lógica está en
operativo.py y se prueba en la CI con un banco falso (tests/host/test_operativo.py)."""
import pytest
from benchlib import aprovisionar, case, esperar_lineas, suscriptor_mqtt
from operativo import apagar_banco, dejar_operativo

pytestmark = pytest.mark.journey


def test_dejar_operativo(testbench, dut_slot, dut_mac, run_dir, tmp_path):
    tb = testbench
    nodo = "agua-" + dut_mac.replace(":", "").lower()[-6:]
    with case(tb, "TC-BANCO-OP1", "ES32-A en OPERATIVO con AP y broker del banco", run_dir) as c:
        dejar_operativo(tb, dut_slot, nodo, c, tmp_path, aprovisionar, esperar_lineas, suscriptor_mqtt)
        c.passed("ES32-A en OPERATIVO (T11), status online retenido; AP y broker del banco encendidos")


def test_apagar(testbench):
    """Solo con --apagar: cierra el AP y el broker del banco (los deja como los encontró la regresión)."""
    apagar_banco(testbench)
