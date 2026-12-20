"""scripts/ci/fsd_pending_check.py: el plan real pasa y cada tipo de entrada mala se rechaza (negativos)."""
import copy
import datetime
import pathlib
import subprocess
import sys
import unittest

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts/ci"))
import fsd_pending_check as fp  # noqa: E402

BUENA = {"date": datetime.date(2026, 12, 19), "origen": "FSD 0.8.33, A-19", "nota": "una nota con contenido suficiente para entenderse sola"}


def plan(*entradas):
    return {"fsd_pending": list(entradas)}


class FsdPending(unittest.TestCase):
    def test_el_plan_real_pasa(self):
        r = subprocess.run([sys.executable, str(RAIZ / "scripts/ci/fsd_pending_check.py"), str(RAIZ / "testing/test-plan.yaml")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_entrada_buena_sin_problemas(self):
        self.assertEqual(fp.revisar(plan(BUENA)), [])

    def mala(self, cambio, texto):
        e = copy.deepcopy(BUENA)
        e.update(cambio)
        errores = fp.revisar(plan(e))
        self.assertTrue(any(texto in x for x in errores), errores)

    def test_negativos(self):
        self.mala({"date": "ayer"}, "no es una fecha")
        self.mala({"origen": "  "}, "vacío")
        self.mala({"nota": "corta"}, "sin contenido")
        self.mala({"extra": 1}, "claves no permitidas")
        self.mala({"nota": "esto menciona " + "lit" + "ros" + " en una nota larga que sí tiene contenido"}, "prohibida")
        self.mala({"nota": "falta el número H-?? en una nota larga que sí tiene contenido suficiente"}, "número sin asignar")
        self.mala({"nota": "falta CR-TB-?? en una nota larga que sí tiene contenido suficiente para el chequeo"}, "número sin asignar")

    def test_numero_sin_asignar_bien_escrito_pasa(self):
        e = dict(BUENA, nota="el número es H-?? (pendiente de número) y la nota tiene contenido suficiente")
        self.assertEqual(fp.revisar(plan(e)), [])

    def test_faltan_claves_y_repetidas(self):
        self.assertTrue(any("faltan" in x for x in fp.revisar(plan({"date": BUENA["date"], "origen": "x"}))))
        self.assertTrue(any("repite" in x for x in fp.revisar(plan(BUENA, dict(BUENA)))))

    def test_no_es_lista(self):
        self.assertTrue(fp.revisar({"fsd_pending": {}}))


if __name__ == "__main__":
    unittest.main()
