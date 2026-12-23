"""Criterio de scripts/bench/medir_falla_adc.py: ≥ 3 rondas concluyentes (cota ≤ 2 s) y ninguna sin aviso."""
import os
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(RAIZ, "scripts/bench"))
os.environ.setdefault("TESTBENCH_URL", "http://banco.invalid")
import medir_falla_adc as m  # noqa: E402


def r(*cotas):
    return [{"cota_s": c, "valida": c is not None and c >= m.MANO_MIN_S} for c in cotas]


class Criterio(unittest.TestCase):
    def test_datos_del_22_dic(self):
        v, buenas, lentas = m.veredicto_de(r(0.534, 0.476, 0.306, 10.146, 9.266))
        self.assertEqual((v, len(buenas), len(lentas)), ("PASA", 3, 2))

    def test_menos_de_tres_concluyentes(self):
        self.assertEqual(m.veredicto_de(r(0.5, 0.4, 9.0, 9.0, 9.0))[0], "NO CONCLUYENTE")

    def test_una_ronda_sin_aviso(self):
        self.assertEqual(m.veredicto_de(r(0.5, 0.4, 0.3, None))[0], "NO CONCLUYENTE")

    def test_soltar_antes_del_enter_no_cuenta(self):
        self.assertEqual(m.veredicto_de(r(0.01, 0.02, 0.5, 0.4))[0], "NO CONCLUYENTE")


if __name__ == "__main__":
    unittest.main()
