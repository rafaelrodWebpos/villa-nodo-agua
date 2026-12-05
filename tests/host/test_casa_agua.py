"""Nivel host de scripts/casa/casa_agua.py (D25: el archivo de una casa, sección nodo_agua).
Corre con `python3 tests/host/test_casa_agua.py` (necesita PyYAML, scripts/ci/requirements.txt)."""
import copy
import pathlib
import re
import sys
import unittest

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts" / "casa"))
import casa_agua as ca  # noqa: E402

EJEMPLO = yaml.safe_load((RAIZ / "casa/casa.ejemplo.yaml").read_text(encoding="utf-8"))


def con(**cambios):
    c = copy.deepcopy(EJEMPLO)
    for ruta, v in cambios.items():
        d = c
        *pre, ult = ruta.split("__")
        for k in pre:
            d = d[k]
        d[ult] = v
    return c


class TestSincronia(unittest.TestCase):
    def test_lee_los_19_parametros_del_firmware(self):
        h = (RAIZ / "components/configuracion/include/configuracion.h").read_text()
        n = len(re.findall(r"\bCFG_[A-Z_]+\b", re.search(r"typedef enum \{(.*?)\bCFG_N\b", h, re.S)[1]))
        p = ca.params_firmware()
        self.assertEqual(len(p), n)
        self.assertEqual(p["nivel_critico_pct"], ("ENTERO", 10, 5, 30))
        self.assertEqual(p["p_min_bar"][0], "DECIMAL")

    def test_rangos_del_portal_iguales_al_firmware(self):
        src = (RAIZ / "components/portal/portal_nodo.c").read_text()
        self.assertIn("entero(v[PORTAL_RANGO], 50, 1000", src)
        self.assertIn("entero(v[PORTAL_ALTURA], 50, 1000", src)
        self.assertIn("decimal(v[PORTAL_I_MARCHA], 0.2f, 10.0f", src)
        self.assertIn("decimal(s, 0.2f, 20.0f, &r.i_seco_a)", src)

    def test_campos_del_portal_existen(self):
        src = (RAIZ / "components/portal/portal_form.c").read_text()
        portal, _ = ca.mensajes(EJEMPLO)
        for k in portal:
            self.assertIn(f'"{k}"', src, k)


class TestEjemplo(unittest.TestCase):
    def test_ejemplo_valido(self):
        self.assertEqual(ca.validar(EJEMPLO), [])

    def test_ejemplo_generico(self):
        txt = (RAIZ / "casa/casa.ejemplo.yaml").read_text(encoding="utf-8").lower()
        for x in ("villa", "lago"):
            self.assertNotIn(x, txt)

    def test_mensajes(self):
        portal, cfg = ca.mensajes(con(nodo_agua__config={"t_seco_s": 20, "casa_cerrada": False}))
        self.assertEqual(portal["zona"], "z_tec")
        self.assertTrue(portal["sonda_activa_1"])
        self.assertFalse(portal["sonda_activa_8"])
        self.assertEqual(cfg, [{"param": "t_seco_s", "v": 20}, {"param": "casa_cerrada", "v": False}])


class TestErrores(unittest.TestCase):
    def falla(self, casa, texto):
        err = ca.validar(casa)
        self.assertTrue(any(texto in e for e in err), err)

    def test_sitio_y_zona(self):
        self.falla(con(sitio="Sitio 1"), "sitio")
        self.falla(con(nodo_agua__zona="otra"), "nodo_agua.zona")
        c = con()
        c["zonas"].append(dict(c["zonas"][0]))
        self.falla(c, "repetidos")

    def test_portal(self):
        self.falla(con(nodo_agua__portal__rango_transductor_cm=40), "rango_transductor_cm")
        self.falla(con(nodo_agua__portal__altura_util_cm=200.5), "altura_util_cm")
        self.falla(con(nodo_agua__portal__i_seco_a=0.4), "mayor que i_marcha_a")
        self.falla(con(nodo_agua__portal__i_seco_a=25), "i_seco_a")
        self.falla(con(nodo_agua__portal__wifi_pass="x"), "desconocidos")

    def test_sondas(self):
        c = con()
        c["nodo_agua"]["sondas"].pop()
        self.falla(c, "exactamente 1–8")
        c = con()
        c["nodo_agua"]["sondas"][0]["zona"] = "nada"
        self.falla(c, "sondas[1]")

    def test_config(self):
        self.falla(con(nodo_agua__config={"no_existe": 1}), "no es un parámetro")
        self.falla(con(nodo_agua__config={"t_seco_s": 2}), "t_seco_s")
        self.falla(con(nodo_agua__config={"t_seco_s": 10.5}), "entero")
        self.falla(con(nodo_agua__config={"casa_cerrada": 1}), "true/false")
        self.falla(con(nodo_agua__config={"nivel_critico_pct": 25}), "nivel_rearme_pct")
        self.assertEqual(ca.validar(con(nodo_agua__config={"p_min_bar": 1.5, "nivel_critico_pct": 20,
                                                           "nivel_rearme_pct": 30})), [])

    def test_portal_no_entra_por_config(self):
        self.falla(con(nodo_agua__config={"rango_transductor_cm": 300}), "no es un parámetro")


if __name__ == "__main__":
    unittest.main()
