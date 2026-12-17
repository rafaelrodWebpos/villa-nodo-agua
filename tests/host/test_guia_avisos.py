#!/usr/bin/env python3
"""A-10 · la guía del propietario (docs/UserDocumentation/Guia-avisos-agua.md) sale de ha/avisos_texto.yaml:
coincide con el generador, trae todos los avisos (eventos y de lectura) y ninguna unidad prohibida; si el yaml
cambia sin regenerar la guía, el chequeo falla (negativo). Corre sobre una copia en un directorio temporal."""
import pathlib, re, shutil, subprocess, sys, tempfile, unittest
import yaml

R = pathlib.Path(__file__).resolve().parents[2]
GEN = "scripts/guias/generar_guia_avisos.py"


def copia(d):
    for rel in (GEN, "ha/avisos_texto.yaml", "docs/UserDocumentation/Guia-avisos-agua.md"):
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(R / rel, d / rel)


def comprobar(d):
    p = subprocess.run([sys.executable, str(d / GEN), "--comprobar"], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


class TestGuiaAvisos(unittest.TestCase):
    def test_la_guia_del_repo_coincide_con_el_yaml(self):
        rc, out = comprobar(R)
        self.assertEqual(rc, 0, out)

    def test_trae_todos_los_avisos_y_ninguna_unidad_prohibida(self):
        guia = (R / "docs/UserDocumentation/Guia-avisos-agua.md").read_text(encoding="utf-8")
        d = yaml.safe_load((R / "ha/avisos_texto.yaml").read_text(encoding="utf-8"))
        n = len(d["eventos"]) + len(d["avisos_lectura"])
        filas = [l for l in guia.splitlines() if l.startswith("| ") and "**" in l]
        self.assertGreaterEqual(len(filas), n)
        self.assertEqual(guia.count("🔴"), sum(1 for s in ("eventos", "avisos_lectura") for v in d[s].values() if v["urgencia"] == "hoy") + 2)   # filas + título + «los marcados con 🔴»
        self.assertIsNone(re.search(r"\bbar(es)?\b|\bkpa\b|\bmpa\b|°F|\butc\b", guia, re.I))
        self.assertIsNone(re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", guia))
        self.assertNotIn("{", guia)                           # ningún marcador sin cambiar

    def test_cambiar_el_yaml_sin_regenerar_la_guia_falla(self):
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            copia(d)
            y = d / "ha/avisos_texto.yaml"
            y.write_text(y.read_text(encoding="utf-8").replace("La bomba arranca y para demasiadas veces",
                                                                 "La bomba arranca y para muchas veces", 1), encoding="utf-8")
            rc, out = comprobar(d)
            self.assertEqual(rc, 1, out)
            self.assertIn("no coincide", out)

    def test_aviso_sin_nombre_en_el_generador_falla(self):
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            copia(d)
            y = d / "ha/avisos_texto.yaml"
            doc = yaml.safe_load(y.read_text(encoding="utf-8"))
            doc["eventos"]["aviso_nuevo"] = dict(doc["eventos"]["fuga"])
            y.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf-8")
            rc, out = comprobar(d)
            self.assertNotEqual(rc, 0)
            self.assertIn("aviso_nuevo", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
