"""Nivel de riesgo de cada prueba del plan (reglas 4.1 y 4.12). Necesita PyYAML (job test-plan de la CI).
Corre con `python3 tests/host/test_nivel.py`."""
import pathlib
import sys
import tempfile
import unittest

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tests" / "bench"))
import nivel  # noqa: E402

USA_BANCO = {"bench", "bench+", "target", "field", "manual"}   # lo que necesita el banco o al operador en él


class PlanReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tests = yaml.safe_load((RAIZ / "testing" / "test-plan.yaml").read_text(encoding="utf-8"))["tests"]

    def test_todas_las_pruebas_traen_un_nivel_valido(self):
        malas = [t["id"] for t in self.tests if t.get("nivel") not in nivel.NIVELES]
        self.assertEqual(malas, [], "sin nivel o con un valor que no es critico/importante/confort")

    def test_lo_que_usa_el_banco_no_es_confort(self):
        # CONFORT no usa el banco (4.1): la guardia lo rechazaría y la prueba no correría nunca
        malas = [t["id"] for t in self.tests if t.get("tier") in USA_BANCO and t.get("nivel") == "confort"]
        self.assertEqual(malas, [])

    def test_lo_que_solo_corre_en_ci_es_confort_o_critico(self):
        # CRÍTICO puede correr solo en CI (la lógica de la protección); «importante» solo en CI no existe
        malas = [t["id"] for t in self.tests if t.get("tier") not in USA_BANCO and t.get("nivel") == "importante"]
        self.assertEqual(malas, [], "una prueba solo de CI subió de nivel: justifícalo en el plan")

    def test_ids_unicos_y_cada_prueba_con_su_tier(self):
        ids = [t["id"] for t in self.tests]
        self.assertEqual(sorted({i for i in ids if ids.count(i) > 1}), [])
        self.assertEqual([t["id"] for t in self.tests if not t.get("tier")], [], "una prueba sin tier no se sabe si usa el banco")

    def test_el_nivel_se_lee_del_plan_real(self):
        self.assertEqual(nivel.nivel_del_plan("TC-VAL-B2"), "critico")      # cierre de la válvula (banco)
        self.assertEqual(nivel.nivel_del_plan("TC-PROT-A1"), "critico")     # protección (CI)
        self.assertEqual(nivel.nivel_del_plan("TC-NIV-B1"), "importante")   # sensor, usa el banco
        self.assertEqual(nivel.nivel_del_plan("TC-ID-01"), "confort")


class Lector(unittest.TestCase):
    def _plan(self, texto):
        d = tempfile.mkdtemp()
        p = pathlib.Path(d) / "plan.yaml"
        p.write_text(texto, encoding="utf-8")
        return p

    def test_prueba_inexistente_o_sin_nivel_da_none(self):
        p = self._plan("tests:\n- id: A\n  nivel: critico\n- id: B\n  tier: host\n")
        self.assertEqual(nivel.nivel_del_plan("A", p), "critico")
        self.assertIsNone(nivel.nivel_del_plan("B", p))
        self.assertIsNone(nivel.nivel_del_plan("Z", p))

    def test_plan_ilegible_da_none_y_no_revienta(self):
        self.assertIsNone(nivel.nivel_del_plan("A", RAIZ / "no-existe.yaml"))
        self.assertIsNone(nivel.nivel_del_plan("A", self._plan("tests: [: :")))


class SinPyYAML(unittest.TestCase):
    """La imagen del banco no trae PyYAML: el respaldo debe dar lo mismo que con él, y fallar cerrado."""

    def test_el_respaldo_coincide_con_pyyaml_en_todo_el_plan(self):
        texto = (RAIZ / "testing" / "test-plan.yaml").read_text(encoding="utf-8")
        for t in yaml.safe_load(texto)["tests"]:
            self.assertEqual(nivel._nivel_sin_yaml(texto, t["id"]), t["nivel"], t["id"])

    def test_el_respaldo_falla_cerrado(self):
        plan = "tests:\n  - id: A\n    tier: bench\n  - id: B\n    nivel: confort\n  - id: C\n    nivel: urgente\n"
        self.assertIsNone(nivel._nivel_sin_yaml(plan, "A"))      # sin nivel: no toma el del siguiente bloque
        self.assertEqual(nivel._nivel_sin_yaml(plan, "B"), "confort")
        self.assertIsNone(nivel._nivel_sin_yaml(plan, "C"))      # valor inválido
        self.assertIsNone(nivel._nivel_sin_yaml(plan, "Z"))      # id que no existe

    def test_sin_pyyaml_nivel_del_plan_usa_el_respaldo(self):
        import builtins
        real = builtins.__import__

        def sin_yaml(name, *a, **k):
            if name == "yaml":
                raise ImportError("sin yaml")
            return real(name, *a, **k)
        builtins.__import__ = sin_yaml
        try:
            self.assertEqual(nivel.nivel_del_plan("JRN-01.0"), "importante")
        finally:
            builtins.__import__ = real


class Benchlib(unittest.TestCase):
    def test_los_pasos_mandan_el_nivel_y_el_resultado_la_causa(self):
        src = (RAIZ / "tests" / "bench" / "benchlib.py").read_text(encoding="utf-8")
        self.assertIn("nivel_del_plan(tid)", src)
        self.assertIn('actual["nivel"] = self.nivel', src)
        self.assertIn('res["causa"] = c.causa', src)
        self.assertNotIn("self.tb.test_step(", src)       # ese camino no manda el nivel


if __name__ == "__main__":
    unittest.main()
