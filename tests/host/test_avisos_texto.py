#!/usr/bin/env python3
"""A-06 · scripts/ci/avisos_texto_check.py: pasa con los textos reales y FALLA con una unidad prohibida (bar, bares,
kPa, MPa, °F, UTC) en cualquier texto, de eventos o de avisos de lectura; «barra» y «barato» no son «bar».
Corre sobre una copia en un directorio temporal."""
import pathlib, shutil, subprocess, sys, tempfile, unittest
import yaml

R = pathlib.Path(__file__).resolve().parents[2]


def correr(modifica=None):
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        for rel in ("scripts/ci/avisos_texto_check.py", "docs/Functionality/FSD-nodo-agua.md",
                    "diagnostico/revisiones.py"):
            (d / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(R / rel, d / rel)
        (d / "ha").mkdir()
        doc = yaml.safe_load(open(R / "ha/avisos_texto.yaml", encoding="utf-8"))
        if modifica:
            modifica(doc)
        yaml.safe_dump(doc, open(d / "ha/avisos_texto.yaml", "w", encoding="utf-8"), allow_unicode=True)
        p = subprocess.run([sys.executable, str(d / "scripts/ci/avisos_texto_check.py")], capture_output=True, text=True)
        return p.returncode, p.stdout


class TestAvisosTexto(unittest.TestCase):
    def test_los_textos_reales_pasan(self):
        rc, out = correr()
        self.assertEqual(rc, 0, out)

    def test_unidad_prohibida_en_un_evento_y_en_un_aviso_de_lectura(self):
        for unidad in ("2 bar", "2 bares", "3 BAR.", "100 kPa", "0,1 MPa", "50 °F", "a las 5 UTC"):
            for donde in ("eventos", "avisos_lectura"):
                with self.subTest(unidad=unidad, donde=donde):
                    def cambio(doc, unidad=unidad, donde=donde):
                        k = next(iter(doc[donde]))
                        doc[donde][k]["que_hacer"] += f" Presión de {unidad}."
                    rc, out = correr(cambio)
                    self.assertEqual(rc, 1, out)
                    self.assertIn("unidad o zona prohibida", out)

    def test_barra_y_barato_no_son_bar(self):
        def cambio(doc):
            k = next(iter(doc["eventos"]))
            doc["eventos"][k]["que_hacer"] += " Mire la barra y el barato."
        rc, out = correr(cambio)
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
