#!/usr/bin/env python3
"""A-34 · pruebas de host del motor de revisiones sugeridas (diagnostico/revisiones.py): un caso por cada
una de las 12 fallas de la hoja, los desempates, los datos que faltan y el «no sé»."""
import copy
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "diagnostico"))

import revisiones as rv  # noqa: E402

FALLAS = rv.cargar_hoja()

# código → (aviso, lecturas que lo describen). Cada caso debe dar ESA falla primera.
CASOS = {
    "AGU-SIN-01": ("nivel_invalido", {"nivel_ma": 0.0, "nivel_intermitente": False, "adc_0x4a": "ok"}),
    "AGU-NIV-02": ("nivel_invalido", {"nivel_ma": 0.0, "nivel_intermitente": True, "adc_0x4a": "ok"}),
    "AGU-NIV-03": ("nivel_invalido", {"nivel_ma": 21.4, "nivel_intermitente": False, "adc_0x4a": "ok"}),
    "AGU-NIV-04": ("falla_adc", {"adc_0x4a": "falla", "i2c_direcciones_de_mas": False}),
    "AGU-NIV-05": ("nivel_atascado", {"nivel_cambio_cm_24h": 0.4, "medidor_gal_24h": 92}),
    "AGU-NIV-06": ("nivel_deriva", {"deriva_cm_dia": 0.8, "medidor_gal_24h": 3}),
    "AGU-SIN-02": ("presion_invalida", {"presion_valida": False}),
    "AGU-SIN-03": ("falla_sonda", {"sondas_en_falla": 1}),
    "AGU-SIN-04": ("falla_valvula", {"valvula_estado": "falla", "finales_con_senal": False}),
    "AGU-SIN-05": ("flotador_falla", {"flotador_estado": "sin_agua"}),
    "AGU-SIN-06": ("medidor_falla", {"medidor_pulsos_10min": 0, "nivel_sube_cm": 14}),
    "AGU-SIN-07": ("falla_adc", {"adc_0x4a": "falla", "i2c_direcciones_de_mas": True}),
}


class TestRevisiones(unittest.TestCase):
    def test_hay_12_fallas_y_un_caso_por_cada_una(self):
        self.assertEqual(len(FALLAS), 12)
        self.assertEqual({f["codigo"] for f in FALLAS}, set(CASOS))

    def test_un_caso_por_falla_da_esa_falla_primero(self):
        for codigo, (evento, lect) in CASOS.items():
            with self.subTest(codigo):
                r = rv.sugerir(evento, lect)
                self.assertTrue(r["conocido"])
                self.assertEqual(r["sugerencias"][0]["codigo"], codigo)
                self.assertGreater(r["sugerencias"][0]["puntos"], 0)

    def test_cada_sugerencia_trae_su_primera_revision_y_tiempo(self):
        for codigo, (evento, lect) in CASOS.items():
            s = rv.sugerir(evento, lect)["sugerencias"][0]
            self.assertTrue(s["primera_revision"].strip(), codigo)
            self.assertEqual(len(s["tiempo_solucion_min"]), 2, codigo)
            self.assertTrue(s["lado_seguro"].strip(), codigo)

    def test_la_lista_esta_ordenada_por_puntos(self):
        r = rv.sugerir("nivel_invalido", {"nivel_ma": 0.0, "nivel_intermitente": False, "adc_0x4a": "ok"})
        pts = [s["puntos"] for s in r["sugerencias"]]
        self.assertEqual(pts, sorted(pts, reverse=True))
        self.assertEqual(r["sugerencias"][0]["codigo"], "AGU-SIN-01")
        self.assertEqual({s["codigo"] for s in r["sugerencias"]}, {"AGU-SIN-01", "AGU-NIV-02", "AGU-NIV-03", "AGU-NIV-04"})

    def test_convertidor_caido_gana_a_los_cables_del_lazo(self):
        r = rv.sugerir("nivel_invalido", {"adc_0x4a": "falla", "i2c_direcciones_de_mas": False})
        self.assertEqual(r["sugerencias"][0]["codigo"], "AGU-NIV-04")

    def test_sin_lecturas_no_descarta_nada_y_desempata_por_reparacion_mas_corta(self):
        r = rv.sugerir("nivel_invalido", {})
        self.assertTrue(all(s["puntos"] == 0 for s in r["sugerencias"]))
        mins = [s["tiempo_solucion_min"][0] for s in r["sugerencias"]]
        self.assertEqual(mins, sorted(mins))

    def test_lectura_en_none_cuenta_como_que_falta(self):
        a = rv.sugerir("falla_sonda", {"sondas_en_falla": None})
        self.assertEqual(a["sugerencias"][0]["puntos"], 0)

    def test_una_lectura_contraria_baja_la_falla_pero_no_la_quita(self):
        r = rv.sugerir("falla_sonda", {"sondas_en_falla": 0})
        self.assertEqual(r["sugerencias"][0]["codigo"], "AGU-SIN-03")
        self.assertEqual(r["sugerencias"][0]["puntos"], -1)
        self.assertEqual(r["sugerencias"][0]["en_contra"], ["sondas_en_falla"])

    def test_lectura_de_tipo_raro_no_rompe(self):
        r = rv.sugerir("falla_sonda", {"sondas_en_falla": "mucho"})
        self.assertEqual(r["sugerencias"][0]["puntos"], 0)

    def test_presion_valida_descarta_y_presion_invalida_confirma(self):
        self.assertEqual(rv.sugerir("presion_invalida", {"presion_valida": True})["sugerencias"][0]["puntos"], -1)
        self.assertEqual(rv.sugerir("presion_invalida", {"presion_valida": False})["sugerencias"][0]["puntos"], 1)

    def test_operador_fuera_y_en(self):
        self.assertTrue(rv._cumple(4.9, "fuera", [0.3, 4.7]))
        self.assertFalse(rv._cumple(2.5, "fuera", [0.3, 4.7]))
        self.assertTrue(rv._cumple("falla", "en", ["falla", "pegado"]))
        self.assertFalse(rv._cumple("ok", "en", ["falla"]))

    def test_no_se_cuando_el_aviso_no_coincide_con_nada(self):
        for evento in ("aviso_inventado", "", "fuga", "bateria_baja", None):
            with self.subTest(evento):
                r = rv.sugerir(evento, {"nivel_ma": 0.0})
                self.assertFalse(r["conocido"])
                self.assertEqual(r["sugerencias"], [])

    def test_no_se_aunque_las_lecturas_se_parezcan_a_una_falla(self):
        r = rv.sugerir("aviso_inventado", CASOS["AGU-SIN-01"][1])
        self.assertFalse(r["conocido"])

    def test_no_modifica_la_hoja_ni_las_lecturas(self):
        f0, l0 = copy.deepcopy(FALLAS), {"nivel_ma": 0.0}
        rv.sugerir("nivel_invalido", l0, FALLAS)
        self.assertEqual(FALLAS, f0)
        self.assertEqual(l0, {"nivel_ma": 0.0})

    def test_la_hoja_pasa_su_validacion_y_los_negativos_fallan(self):
        eventos = {"falla_adc", "falla_sonda", "falla_valvula", "movimiento_manual", "flotador_falla",
                   "flotador_pegado", "medidor_falla"}
        self.assertEqual(rv.validar_hoja(FALLAS, eventos), [])
        malas = copy.deepcopy(FALLAS)
        malas[0]["eventos"] = ["inventado"]
        malas[1]["indicios"] = [{"lectura": "x", "op": "~", "valor": 1}]
        malas[2].pop("eventos")
        malas[3]["indicios"] = [{"lectura": "x", "op": "fuera", "valor": 3}]
        self.assertEqual(len(rv.validar_hoja(malas, eventos)), 4)

    def test_sin_datos_de_casa_en_la_hoja(self):
        import re
        with open(rv.HOJA, encoding="utf-8") as f:
            txt = f.read()
        self.assertIsNone(re.search(r"\d+\.\d+\.\d+\.\d+|([0-9a-f]{2}:){5}[0-9a-f]{2}", txt, re.I))


if __name__ == "__main__":
    unittest.main(verbosity=1)
