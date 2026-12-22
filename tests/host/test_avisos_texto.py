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

    # A-19 (TC-VIG-A6): las 11 frases = la tabla del FSD, con su patrón y sin códigos
    def test_frases_de_visibilidad_reales_pasan_y_son_trece(self):
        rc, out = correr()
        self.assertEqual(rc, 0, out)
        self.assertIn("13 frases de visibilidad", out)

    def test_solo_la_frase_11_dice_que_la_lectura_volvio(self):      # P48
        for i, frase in ((10, "No tengo visibilidad de las sondas; por seguridad cierro hasta que vuelva."),
                         (1, "Ya puedo leer la sonda; por seguridad cierro hasta que vuelva.")):
            def cambio(doc, i=i, frase=frase):
                doc["frases_visibilidad"][i]["frase"] = frase
            rc, out = correr(cambio)
            self.assertEqual(rc, 1, out)
            self.assertIn(f"frase {i + 1}: debe empezar con", out)

    def test_falta_la_frase_11_falla(self):
        rc, out = correr(lambda doc: doc["frases_visibilidad"].pop())
        self.assertEqual(rc, 1, out)
        self.assertIn("1 a 13", out)

    def test_frase_distinta_de_la_tabla_del_fsd_falla(self):
        def cambio(doc):
            doc["frases_visibilidad"][6]["frase"] = doc["frases_visibilidad"][6]["frase"].replace("revisen", "revise").replace("mantengo", "dejo")
        rc, out = correr(cambio)
        self.assertEqual(rc, 1, out)
        self.assertIn("no es igual a la fila 7", out)

    def test_frase_con_codigo_numero_litros_o_dos_frases_falla(self):
        malas = {"codigo": "No tengo visibilidad de la sonda 0x49; por seguridad cierro hasta que vuelva.",
                 "voltios": "No tengo visibilidad de la sonda; por seguridad cierro con 3 voltios hasta que vuelva.",
                 "litros": "No tengo visibilidad del nivel; por seguridad cierro litros hasta que vuelva.",
                 "dos frases": "No tengo visibilidad de la sonda; por seguridad cierro hasta que vuelva. Llame ya.",
                 "otro patron": "La sonda falló; por seguridad cierro hasta que vuelva.",
                 "no se si": "No sé si la sonda lee bien; por seguridad cierro hasta que vuelva."}
        for nombre, frase in malas.items():
            with self.subTest(nombre):
                def cambio(doc, frase=frase):
                    doc["frases_visibilidad"][1]["frase"] = frase
                rc, out = correr(cambio)
                self.assertEqual(rc, 1, out)
                self.assertIn("frase 2:", out)

    def test_frase_de_agua_abierta_distinta_o_que_falta_falla(self):          # P50
        for cambio in (lambda f: f[6].pop("frase_agua_abierta"),
                       lambda f: f[0].update(frase_agua_abierta="No tengo visibilidad de las sondas de fuga; mantengo el agua cerrada."),
                       lambda f: f[8].update(frase_agua_abierta=f[0]["frase_agua_abierta"])):
            rc, out = correr(lambda doc, cambio=cambio: cambio(doc["frases_visibilidad"]))
            self.assertEqual(rc, 1, out)
            self.assertIn("agua abierta", out)

    def test_faltan_o_sobran_frases_falla(self):
        rc, out = correr(lambda doc: doc["frases_visibilidad"].pop())
        self.assertEqual(rc, 1, out)
        self.assertIn("números 1 a 13", out)
        rc, out = correr(lambda doc: doc.pop("frases_visibilidad"))
        self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
