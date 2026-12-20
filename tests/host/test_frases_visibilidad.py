"""TC-VIG-A8 · FR-VIG-09 · el hub elige la frase de visibilidad (diagnostico/frases_visibilidad.py), solo host.

Cada caso de la tabla del FSD con lo que el nodo ya publica; dos causas a la vez (gana la menor); una sola frase
por episodio y otra en el episodio siguiente; la causa que cambia reemplaza; el fin de `ciego` se infiere;
solo devuelve frases (ninguna orden); la frase es SIEMPRE la del yaml (fuente única)."""
import pathlib
import sys
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from diagnostico import frases_visibilidad as fv  # noqa: E402

TABLA = fv.frases()


def estado(*mensajes):
    e = fv.vacio()
    for tema, p in mensajes:
        e = fv.aplicar(e, tema, p)
    return e


CERRADA = ("evento", {"tipo": "casa_cerrada", "v": True})
ABIERTA = ("evento", {"tipo": "casa_cerrada", "v": False})


def sonda(n, e):
    return (f"fuga/{n}", {"estado": e})


def sale(*mensajes):
    """Número de fila que manda con esos mensajes (y comprueba que la frase es la del yaml)."""
    e = estado(*mensajes)
    out, _ = fv.evaluar(e, None, 1000)
    if out is None:
        return None
    assert out["frase"] == TABLA[out["id"]]["frase"] and out["causa"] == TABLA[out["id"]]["causa"]
    return out["id"]


class CasosDeLaTabla(unittest.TestCase):
    def test_10_causas(self):
        self.assertEqual(sale(CERRADA, sonda(1, "abierta"), sonda(2, "corto")), 1)
        self.assertEqual(sale(CERRADA, sonda(1, "abierta"), sonda(2, "seca")), 2)
        self.assertEqual(sale(ABIERTA, sonda(3, "indeterminada")), 2)
        # casa abierta con 2 o más sondas: el FSD no tiene frase propia (fsd_pending); sale la 2, nunca la 1 (agua cerrada)
        self.assertEqual(sale(ABIERTA, sonda(1, "abierta"), sonda(2, "abierta")), 2)
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "falla_vref"})), 3)
        self.assertEqual(sale(ABIERTA, ("evento", {"tipo": "falla_vref"})), 4)
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "falla_adc"})), 5)
        self.assertEqual(sale(ABIERTA, ("evento", {"tipo": "falla_adc"})), 6)
        self.assertEqual(sale(("valvula/state", {"estado": "cerrada", "bloqueo_fuga": True, "cerrada_por": "fuga"})), 7)
        self.assertEqual(sale(("bateria", {"estado": "critica"}), ("red", {"estado": "ausente"}),
                              ("valvula/state", {"cerrada_por": "bateria"})), 8)
        self.assertEqual(sale(("nivel_invalido", {"v": True})), 9)
        self.assertEqual(sale(("valvula/state", {"cerrada_por": "sondas"})), 10)

    def test_ciego_solo_con_el_evento_no_se_queda_callado(self):
        # el evento llegó pero el hub aún no conoce las sondas: nunca silencio ante una pérdida de visibilidad
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "ciego"})), 10)

    def test_dos_causas_sale_la_menor(self):
        self.assertEqual(sale(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), ("evento", {"tipo": "falla_adc"}),
                              ("nivel_invalido", {"v": True})), 1)
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "falla_adc"}), ("nivel_invalido", {"v": True})), 5)
        self.assertEqual(sale(("nivel_invalido", {"v": True}), ("valvula/state", {"cerrada_por": "sondas"})), 9)

    def test_negativos_sin_causa(self):
        self.assertIsNone(sale())                                                    # sin datos no se inventa nada
        self.assertIsNone(sale(CERRADA, sonda(1, "seca"), sonda(2, "mojada")))       # sondas con lectura
        self.assertIsNone(sale(CERRADA, sonda(1, "inactiva"), sonda(2, "inactiva")))  # inactivas no cuentan
        self.assertIsNone(sale(("valvula/state", {"cerrada_por": "orden"})))         # cierre por orden: no es pérdida
        self.assertIsNone(sale(("valvula/state", {"cerrada_por": "ejercicio"})))
        self.assertIsNone(sale(("bateria", {"estado": "critica"}), ("red", {"estado": "presente"})))  # con luz de la red
        self.assertIsNone(sale(("bateria", {"estado": "baja"}), ("red", {"estado": "ausente"})))
        self.assertIsNone(sale(("valvula/state", {"bloqueo_fuga": False, "cerrada_por": "ninguno"})))

    def test_mensajes_raros_se_ignoran(self):
        e = estado(CERRADA)
        for tema, p in (("fuga/x", {"estado": "abierta"}), ("fuga/1", {"estado": 5}), ("fuga/1", "texto"),
                        ("evento", {"tipo": 7}), ("valvula/state", {"cerrada_por": 3}), ("otro", {"a": 1}),
                        ("fuga/1", None)):
            self.assertEqual(fv.aplicar(e, tema, p), e, (tema, p))
        self.assertIsNone(fv.causa(e))

    def test_no_modifica_el_estado_de_entrada(self):
        e = estado(CERRADA)
        fv.aplicar(e, "fuga/1", {"estado": "abierta"})
        self.assertEqual(e["sondas"], {})


class Episodios(unittest.TestCase):
    def corre(self, pasos):
        """pasos: [(t, tema, payload)]; devuelve las salidas en orden."""
        e, prev, out = fv.vacio(), None, []
        for t, tema, p in pasos:
            e = fv.aplicar(e, tema, p)
            s, prev = fv.evaluar(e, prev, t)
            if s:
                out.append(s)
        return out

    def test_una_sola_frase_por_episodio(self):
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (102, *sonda(2, "abierta")),
                          (103, "evento", {"tipo": "ciego"}), (104, *sonda(2, "abierta")),
                          (160, "valvula/state", {"cerrada_por": "sondas"}), (220, *sonda(1, "abierta"))])
        frases = [s for s in out if s["id"] is not None]
        self.assertEqual([s["id"] for s in frases], [2, 1])          # 2 al caer la primera sonda; 1 al caer la segunda
        self.assertEqual(len({s["episodio"] for s in frases}), 2)    # cada frase nueva con su propio `episodio`

    def test_llega_en_menos_de_un_minuto(self):
        out = self.corre([(100, *CERRADA), (200, *sonda(1, "abierta")), (200, *sonda(2, "abierta"))])
        self.assertEqual(out[-1]["id"], 1)
        self.assertLessEqual(out[-1]["t"] - 200, 60)       # `t` es la hora de llegada del mensaje al hub

    def test_la_hora_del_nodo_no_cuenta(self):
        e = estado(CERRADA, ("fuga/1", {"estado": "abierta", "ts": 5}), ("fuga/2", {"estado": "abierta", "ts": 9}))
        out, _ = fv.evaluar(e, None, 777)
        self.assertEqual(out["t"], 777)

    def test_fin_de_ciego_se_infiere_y_el_episodio_nuevo_avisa(self):
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (102, *sonda(2, "abierta")),
                          (103, "evento", {"tipo": "ciego"}),
                          (200, *sonda(1, "seca")), (201, *sonda(2, "mojada")),
                          (900, *sonda(1, "abierta")), (901, *sonda(2, "abierta"))])
        ids = [s["id"] for s in out]
        self.assertEqual(ids, [2, 1, 2, None, 2, 1])      # 1 sonda, 2 sondas, vuelve 1 (reemplaza), fin, episodio nuevo
        self.assertIn(None, ids)                                       # el fin del episodio se publica (frase vacía)
        fin = [s for s in out if s["id"] is None][0]
        self.assertEqual(fin["frase"], "")
        self.assertEqual(out[-1]["id"], 1)                             # episodio nuevo: frase nueva
        self.assertGreater(out[-1]["episodio"], out[0]["episodio"])

    def test_fin_de_la_referencia_con_lecturas_de_las_sondas(self):
        out = self.corre([(100, *CERRADA), (101, "evento", {"tipo": "falla_vref"}), (102, "evento", {"tipo": "ciego"}),
                          (200, *sonda(1, "seca")), (201, *sonda(2, "seca"))])
        self.assertEqual([s["id"] for s in out], [3, None])

    def test_fin_del_lector_con_el_nivel_valido(self):
        out = self.corre([(100, "evento", {"tipo": "falla_adc"}), (110, "nivel", {"valido": False}),
                          (160, "nivel", {"valido": True})])
        self.assertEqual([s["id"] for s in out], [6, None])

    def test_la_causa_nueva_reemplaza_a_la_anterior(self):
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (102, "evento", {"tipo": "falla_adc"}),
                          (103, *sonda(2, "abierta"))])
        self.assertEqual([s["id"] for s in out], [2, 1])

    def test_reentrega_del_retenido_no_repite(self):
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"))
        s1, prev = fv.evaluar(e, None, 100)
        e = fv.aplicar(e, "fuga/1", {"estado": "abierta"})     # el broker reentrega el mismo estado retenido
        s2, prev = fv.evaluar(e, prev, 400)
        self.assertIsNotNone(s1)
        self.assertIsNone(s2)


class SoloFrases(unittest.TestCase):
    def test_sin_ordenes_ni_red(self):
        fuente = (RAIZ / "diagnostico/frases_visibilidad.py").read_text(encoding="utf-8")
        codigo = "\n".join(l for l in fuente.splitlines() if not l.lstrip().startswith("#"))
        for prohibido in ("valvula/set", "bomba/set", "cmd/ota", "config/set", "medidor/set", "import socket",
                          "paho", "requests", "subprocess", "urllib", ".publish("):
            self.assertNotIn(prohibido, codigo, prohibido)

    def test_el_modulo_no_lleva_texto_de_frases(self):
        fuente = (RAIZ / "diagnostico/frases_visibilidad.py").read_text(encoding="utf-8")
        for ini in ("No tengo visibilidad de las", "No tengo visibilidad del", "No tengo visibilidad de si"):
            self.assertNotIn(ini, fuente)

    def test_las_10_frases_son_las_del_yaml(self):
        self.assertEqual(sorted(TABLA), list(range(1, 11)))
        for f in TABLA.values():
            self.assertTrue(f["frase"].startswith("No tengo visibilidad de"))

    def test_la_salida_es_solo_texto_y_numeros(self):
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"))
        out, prev = fv.evaluar(e, None, 5)
        self.assertEqual(set(out), {"id", "causa", "frase", "episodio", "t"})
        self.assertEqual(set(prev), {"id", "episodio"})


if __name__ == "__main__":
    unittest.main()
