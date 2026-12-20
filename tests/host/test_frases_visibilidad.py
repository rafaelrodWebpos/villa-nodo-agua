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


CERRADA = ("config/state", {"casa_cerrada": True})          # el valor vigente llega retenido (FR-CFG-A5)
ABIERTA = ("config/state", {"casa_cerrada": False})


def sonda(n, e):
    return (f"fuga/{n}", {"estado": e})


def publica(e, previo=None, hasta=None):
    """Primera salida del hub con el estado quieto, llamándolo con el reloj cada segundo."""
    for t in range(0, (hasta or fv.ESTABILIZACION_S + 2)):
        out, previo = fv.evaluar(e, previo, t)
        if out:
            return out
    return None


def sale(*mensajes):
    """Número de fila que manda con esos mensajes (y comprueba que la frase es la del yaml)."""
    out = publica(estado(*mensajes))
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

    def test_arranque_solo_con_retenidos_sin_ningun_evento(self):       # A1 (U-09)
        retenidos = [("config/state", {"casa_cerrada": True}), ("valvula/state", {"cerrada_por": "sondas"}),
                     sonda(1, "abierta"), sonda(2, "abierta")]
        self.assertEqual(sale(*retenidos), 1)                            # casa CERRADA conocida: «mantengo el agua cerrada»
        self.assertEqual(sale(("config/state", {"casa_cerrada": True}), ("valvula/state", {"cerrada_por": "sondas"}),
                              ("evento", {"tipo": "falla_vref"})), 3)
        self.assertEqual(sale(("config/state", {"casa_cerrada": True}), ("valvula/state", {"cerrada_por": "sondas"}),
                              ("evento", {"tipo": "falla_adc"})), 5)

    def test_ciego_implica_casa_cerrada(self):                          # A1
        self.assertEqual(sale(sonda(1, "abierta"), sonda(2, "abierta"), ("evento", {"tipo": "ciego"})), 1)

    def test_la_casa_abierta_se_aprende_del_estado(self):
        self.assertEqual(sale(CERRADA, ABIERTA, sonda(1, "abierta"), sonda(2, "abierta")), 2)

    def test_fila_7_necesita_las_dos_cosas(self):                        # B1 (U-09)
        self.assertIsNone(sale(("valvula/state", {"bloqueo_fuga": True, "cerrada_por": "orden"})))
        self.assertEqual(sale(("valvula/state", {"bloqueo_fuga": True, "cerrada_por": "fuga"})), 7)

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
    def corre(self, pasos, fin=None):
        """Línea de tiempo de 1 s: pasos [(t, tema, payload)]; `evaluar` se llama cada segundo. Devuelve las salidas."""
        e, prev, out = fv.vacio(), None, []
        for t in range(0, (fin or max(p[0] for p in pasos) + fv.TOPE_S + 5)):
            for tt, tema, p in pasos:
                if tt == t:
                    e = fv.aplicar(e, tema, p)
            s, prev = fv.evaluar(e, prev, t)
            if s:
                out.append(s)
        return out

    def test_rafaga_de_reconexion_da_una_sola_frase_la_mas_grave(self):     # A2
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (101, "evento", {"tipo": "falla_adc"}),
                          (102, *sonda(2, "abierta")), (102, "evento", {"tipo": "ciego"})])
        self.assertEqual([s["id"] for s in out], [1])

    def test_llega_en_menos_de_un_minuto(self):
        out = self.corre([(100, *CERRADA), (200, *sonda(1, "abierta")), (200, *sonda(2, "abierta"))])
        self.assertEqual(out[-1]["id"], 1)
        self.assertLessEqual(out[-1]["t"] - 200, 60)
        self.assertGreaterEqual(out[-1]["t"] - 200, fv.ESTABILIZACION_S)

    def test_el_episodio_nunca_se_repite(self):                            # A2
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (200, *sonda(2, "abierta")),
                          (300, *sonda(1, "seca")), (300, *sonda(2, "seca")), (400, *sonda(1, "abierta"))])
        eps = [s["episodio"] for s in out]
        self.assertEqual(len(eps), len(set(eps)))
        self.assertEqual(eps, sorted(eps))
        _, prev = fv.evaluar(fv.vacio(), {"id": 3, "episodio": 5_000_000}, 1)
        o, _ = fv.evaluar(estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta")),
                          {"id": None, "episodio": 99_999_999_999_999, "candidato": 1, "desde": 0, "t0": 0}, 100)
        self.assertEqual(o["episodio"], 100_000_000_000_000)             # aunque el reloj vaya atrás: estrictamente creciente

    def test_la_hora_del_nodo_no_cuenta(self):
        e = estado(CERRADA, ("fuga/1", {"estado": "abierta", "ts": 5}), ("fuga/2", {"estado": "abierta", "ts": 9}))
        out = publica(e, None)
        self.assertEqual(out["t"], fv.ESTABILIZACION_S)                    # reloj del hub, no el `ts` del nodo

    def test_una_sola_frase_por_episodio_y_el_retenido_no_repite(self):
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (102, *sonda(2, "abierta")),
                          (160, *sonda(1, "abierta")), (161, *sonda(2, "abierta")),      # el broker reentrega el retenido
                          (220, "valvula/state", {"cerrada_por": "sondas"})])
        self.assertEqual([s["id"] for s in out], [1])

    def test_la_causa_nueva_reemplaza_a_la_anterior(self):
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (200, *sonda(2, "abierta"))])
        self.assertEqual([s["id"] for s in out], [2, 1])

    def test_fin_de_ciego_por_sondas_y_episodio_nuevo(self):
        out = self.corre([(100, *CERRADA), (101, *sonda(1, "abierta")), (102, *sonda(2, "abierta")),
                          (103, "evento", {"tipo": "ciego"}),
                          (200, *sonda(1, "seca")), (201, *sonda(2, "mojada")),
                          (900, *sonda(1, "abierta")), (901, *sonda(2, "abierta"))])
        self.assertEqual([s["id"] for s in out], [1, None, 1])
        self.assertEqual(out[1]["frase"], "")
        self.assertGreater(out[2]["episodio"], out[0]["episodio"])

    def test_la_referencia_no_termina_con_la_republicacion_de_las_sondas(self):     # A3
        pasos = [(100, *CERRADA), (101, "valvula/state", {"cerrada_por": "sondas"}),
                 (102, "evento", {"tipo": "falla_vref"}), (103, "evento", {"tipo": "ciego"})]
        # corte de Wi-Fi: al reconectar el nodo republica todas las `fuga/<n>` (con la referencia caída siguen `seca`)
        pasos += [(300, *sonda(n, "seca")) for n in range(1, 9)]
        out = self.corre(pasos)
        self.assertEqual([s["id"] for s in out], [3])                  # la frase se mantiene; no hay «fin» falso

    def test_la_referencia_termina_con_una_senal_real_el_nodo_reabrio(self):
        pasos = [(100, *CERRADA), (101, "valvula/state", {"cerrada_por": "sondas"}), (102, "evento", {"tipo": "falla_vref"}),
                 (300, "valvula/state", {"cerrada_por": "ninguno"})]
        self.assertEqual([s["id"] for s in self.corre(pasos)], [3, None])

    def test_la_referencia_con_la_casa_abierta_no_se_borra_sola(self):
        out = self.corre([(100, *ABIERTA), (102, "evento", {"tipo": "falla_vref"}), (300, *sonda(1, "seca"))])
        self.assertEqual([s["id"] for s in out], [4])

    def test_fin_del_lector_con_el_nivel_valido(self):
        out = self.corre([(100, *ABIERTA), (101, "evento", {"tipo": "falla_adc"}), (110, "nivel", {"valido": False}),
                          (200, "nivel", {"valido": True})])
        self.assertEqual([s["id"] for s in out], [6, None])

    def test_una_causa_que_oscila_se_publica_a_los_45_s(self):
        pasos = []
        for k in range(0, 40):                                          # abierta/seca cada 5 s: nunca está 12 s quieta
            pasos.append((100 + 5 * k, *sonda(1, "abierta" if k % 2 == 0 else "seca")))
        out = self.corre(pasos[:30], fin=100 + fv.TOPE_S + 15)
        self.assertTrue(out)
        self.assertLessEqual(out[0]["t"] - 100, 60)

    def test_un_parpadeo_viejo_no_acorta_la_ventana_de_la_causa_nueva(self):
        out = self.corre([(100, *sonda(1, "abierta")), (101, *sonda(1, "seca")), (500, *sonda(1, "abierta"))])
        self.assertEqual([s["id"] for s in out], [2])
        self.assertGreaterEqual(out[0]["t"], 500 + fv.ESTABILIZACION_S)

    def test_arranque_con_el_retenido_de_la_frase_no_repite_ni_deja_una_vieja(self):     # M2 (condición de instalación)
        retenido = {"id": 1, "causa": "x", "frase": "y", "episodio": 1_800_000_000_000, "t": 1_800_000_000}
        prev = fv.previo_desde_retenido(retenido)
        self.assertEqual(prev["id"], 1)
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"))     # la causa sigue: no repite
        self.assertIsNone(publica(e, prev, hasta=60))
                                                                          # la causa terminó con el hub caído: hay que decirlo
        fin = publica(fv.vacio(), prev, hasta=60)
        self.assertEqual(fin["id"], None)
        self.assertGreater(fin["episodio"], retenido["episodio"] - 1)
        self.assertIsNone(fv.previo_desde_retenido("basura"))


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
        self.assertIsNone(out)
        out, prev = fv.evaluar(e, prev, 5 + fv.ESTABILIZACION_S)
        self.assertEqual(set(out), {"id", "causa", "frase", "episodio", "t"})
        self.assertEqual(set(prev), {"id", "episodio", "candidato", "desde", "t0", "igual"})


if __name__ == "__main__":
    unittest.main()
