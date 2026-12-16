#!/usr/bin/env python3
"""A-34 · el checker de CI de los textos de las fallas (scripts/ci/textos_fallas_check.py): pasa con los
textos reales y FALLA con cada defecto (negativos), corriendo sobre una copia en un directorio temporal."""
import copy, os, pathlib, shutil, subprocess, sys, tempfile, unittest
import yaml

R = pathlib.Path(__file__).resolve().parents[2]
TEXTOS = yaml.safe_load(open(R / "diagnostico/textos_fallas.yaml", encoding="utf-8"))


def correr(textos):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        (d / "scripts/ci").mkdir(parents=True)
        (d / "diagnostico").mkdir()
        shutil.copy(R / "scripts/ci/textos_fallas_check.py", d / "scripts/ci/")
        shutil.copy(R / "diagnostico/historico_fallas.yaml", d / "diagnostico/")
        yaml.safe_dump(textos, open(d / "diagnostico/textos_fallas.yaml", "w", encoding="utf-8"), allow_unicode=True)
        p = subprocess.run([sys.executable, str(d / "scripts/ci/textos_fallas_check.py")], capture_output=True, text=True)
        return p.returncode, p.stdout


class TestTextosFallas(unittest.TestCase):
    def malo(self, cambio, esperado):
        t = copy.deepcopy(TEXTOS)
        cambio(t["textos"])
        rc, out = correr(t)
        self.assertEqual(rc, 1, out)
        self.assertIn(esperado, out)

    def test_los_textos_reales_pasan(self):
        rc, out = correr(TEXTOS)
        self.assertEqual(rc, 0, out)
        self.assertIn("12 fallas con texto", out)

    def test_falla_sin_textos(self):
        self.malo(lambda t: t.pop("AGU-SIN-05"), "AGU-SIN-05: la falla no tiene textos")

    def test_texto_de_falla_que_no_existe(self):
        self.malo(lambda t: t.update({"AGU-SIN-99": t["AGU-SIN-01"]}), "AGU-SIN-99: tiene textos pero no está")

    def test_sin_propietario(self):
        self.malo(lambda t: t["AGU-SIN-01"].pop("propietario"), "AGU-SIN-01: `propietario` debe ser exactamente 2")

    def test_propietario_con_3_lineas(self):
        self.malo(lambda t: t["AGU-SIN-02"]["propietario"].append("Una línea de más que no debe estar."), "AGU-SIN-02: `propietario`")

    def test_propietario_con_jerga(self):
        self.malo(lambda t: t["AGU-SIN-03"]["propietario"].__setitem__(0, "Falló el bus I²C del nodo, avise ya."), "jerga")

    def test_sin_tecnico(self):
        self.malo(lambda t: t["AGU-SIN-04"].pop("tecnico"), "AGU-SIN-04: falta `tecnico`")

    def test_tecnico_sin_pasos_herramienta_o_con_otro_tiempo(self):
        self.malo(lambda t: t["AGU-SIN-05"]["tecnico"].__setitem__("pasos", ["Uno solo."]), "al menos 2 pasos")
        self.malo(lambda t: t["AGU-SIN-06"]["tecnico"].__setitem__("herramienta", []), "herramienta")
        self.malo(lambda t: t["AGU-SIN-07"]["tecnico"].__setitem__("tiempo_min", [1, 2]), "no es el de la hoja")

    def test_unidad_prohibida_y_dato_de_casa(self):
        self.malo(lambda t: t["AGU-NIV-02"]["tecnico"]["pasos"].append("Presión de 2 bar. Qué debes ver: eso."), "unidad")
        self.malo(lambda t: t["AGU-NIV-03"]["tecnico"]["pasos"].append("Entre a " + ".".join(["10", "0", "0", "7"]) + " y mire."), "dato de la casa")


if __name__ == "__main__":
    unittest.main(verbosity=1)
