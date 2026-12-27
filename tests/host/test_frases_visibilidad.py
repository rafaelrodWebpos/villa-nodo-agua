"""TC-VIG-A8 · FR-VIG-09 · el hub elige la frase de visibilidad (diagnostico/frases_visibilidad.py), solo host.

Cada caso de la tabla del FSD con lo que el nodo ya publica; dos causas a la vez (gana la fuga y luego la menor); una sola frase
por episodio y otra en el episodio siguiente; la causa que cambia reemplaza; el fin de `ciego` se infiere;
solo devuelve frases (ninguna orden); la frase es SIEMPRE la del yaml (fuente única)."""
import json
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
    """Primera FRASE nueva del hub (episodio nuevo) con el estado quieto, llamándolo con el reloj cada segundo."""
    ep = (previo or {}).get("episodio", 0)
    for t in range(0, (hasta or fv.LECTURA_S + 2)):
        out, previo = fv.evaluar(e, previo, t)
        if out and out["episodio"] != ep:
            return out
    return None


def sale(*mensajes):
    """Número de fila que manda con esos mensajes (y comprueba que la frase es la del yaml)."""
    e = estado(*mensajes)
    out = publica(e)
    if out is None:
        return None
    abierta = out["id"] in (1, 3, 5, 7, 8) and e["valvula"] not in ("cerrada", "cerrando")       # P50
    assert out["agua_abierta"] is abierta and out["causa"] == TABLA[out["id"]]["causa"]
    assert out["frase"] == TABLA[out["id"]]["abierta" if abierta else "frase"]
    return out["id"]


class CasosDeLaTabla(unittest.TestCase):
    def test_10_causas(self):
        self.assertEqual(sale(CERRADA, sonda(1, "abierta"), sonda(2, "corto")), 1)
        self.assertEqual(sale(CERRADA, sonda(1, "abierta"), sonda(2, "seca")), 2)
        self.assertEqual(sale(ABIERTA, sonda(3, "indeterminada")), 2)
        # decisión del 22-dic: casa abierta con 2 o más sondas tiene frase propia; una sola con el agua cerrada por sondas, también
        self.assertEqual(sale(ABIERTA, sonda(1, "abierta"), sonda(2, "abierta")), 12)
        cerrada = valv("cerrada", "sondas")
        self.assertEqual(sale(CERRADA, cerrada, sonda(1, "abierta"), sonda(2, "seca")), 13)
        self.assertEqual(sale(ABIERTA, cerrada, sonda(1, "abierta")), 13)
        self.assertEqual(sale(CERRADA, valv("cerrada", "orden"), sonda(1, "abierta")), 2)
        self.assertEqual(sale(ABIERTA, valv("abierta", "ninguno"), sonda(1, "abierta")), 2)
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "falla_vref"})), 3)
        self.assertEqual(sale(ABIERTA, ("evento", {"tipo": "falla_vref"})), 4)
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "falla_adc"})), 5)
        self.assertEqual(sale(ABIERTA, ("evento", {"tipo": "falla_adc"})), 6)
        self.assertEqual(sale(("valvula/state", {"estado": "cerrada", "bloqueo_fuga": True, "cerrada_por": "fuga"})), 7)
        self.assertEqual(sale(("bateria", {"estado": "critica"}), ("red", {"estado": "ausente"}),
                              ("valvula/state", {"cerrada_por": "bateria"})), 8)
        self.assertEqual(sale(("nivel_invalido", {"v": True})), 9)
        self.assertEqual(sale(("valvula/state", {"estado": "cerrada", "cerrada_por": "sondas"})), 10)

    def test_ciego_solo_con_el_evento_no_se_queda_callado(self):
        # el evento llegó pero el hub aún no conoce las sondas: nunca silencio ante una pérdida de visibilidad
        self.assertEqual(sale(CERRADA, valv("cerrada", "orden"), ("evento", {"tipo": "ciego"})), 10)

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
        self.assertEqual(sale(CERRADA, ABIERTA, sonda(1, "abierta"), sonda(2, "abierta")), 12)

    def test_fila_7_con_cualquier_cerrada_por(self):                     # P50; antes pedía cerrada_por=fuga
        for por in ("ninguno", "fuga", "orden", "bateria", "ejercicio", "sondas"):
            self.assertEqual(sale(valv("cerrada", por, bloqueo_fuga=True)), 7, por)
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
        """Línea de tiempo de 1 s: pasos [(t, tema, payload)]; `evaluar` se llama cada segundo. Devuelve las FRASES nuevas."""
        todas, ep, frases = self.publicado(pasos, fin), 0, []
        for s in todas:
            if s["episodio"] != ep:
                frases.append(s)
            ep = s["episodio"]
        return frases

    def publicado(self, pasos, fin=None):
        """Todo lo que el hub publica en `hub/frase`, también cuando solo cambian las `activas` (mismo episodio)."""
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
                          {"id": None, "episodio": 8_999_999_999_999, "candidato": 1, "desde": 0, "t0": 0}, 100)
        self.assertEqual(o["episodio"], 9_000_000_000_000)             # aunque el reloj vaya atrás: estrictamente creciente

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

    def test_arranque_con_el_retenido_de_la_frase_no_repite_y_no_borra_la_causa(self):     # M2 y N2 (U-17)
        def arranca(id_, *retenidos):
            retenido = {"id": id_, "causa": "x", "frase": "y", "episodio": 1_800_000_000_000, "t": 1_800_000_000}
            e = fv.estado_desde_retenido(estado(*retenidos), retenido)
            return e, fv.previo_desde_retenido(retenido)

        casos = {
            "E2a referencia, agua cerrada por sondas": (3, CERRADA, valv("cerrada", "sondas")),
            "E2b referencia, agua cerrada por orden": (3, CERRADA, valv("cerrada", "orden")),
            "E2c referencia con la casa abierta": (4, ABIERTA),
            "E3b lector caído, solo el retenido hub/frase (los eventos se perdieron)": (5, CERRADA, valv("cerrada", "sondas")),
            "E3 lector caído (nivel y presión inválidos retenidos)": (5, CERRADA, valv("cerrada", "sondas"), ("nivel", {"valido": False}),
                                                                     ("presion", {"valido": False})),
        }
        for nombre, (i, *ret) in casos.items():
            e, prev = arranca(i, *ret)
            self.assertIsNone(publica(e, prev, hasta=90), nombre)          # ni fin ni otra frase: la causa se mantiene
            self.assertEqual(fv.causa(e), i, nombre)

    def test_sin_sembrar_el_estado_el_reinicio_borraba_la_causa(self):                  # el fallo que corrige N2
        retenido = {"id": 3, "episodio": 1_800_000_000_000}
        e = estado(CERRADA, ("valvula/state", {"cerrada_por": "orden"}))
        self.assertIsNone(fv.causa(e))                                      # sin sembrar el estado no hay causa
        fin = publica(e, fv.previo_desde_retenido(retenido), hasta=60)
        self.assertIsNone(fin["id"])                                        # (esto es lo que NO debe pasar en el hub)

    def test_las_lecturas_invalidas_no_empiezan_la_causa_del_lector(self):              # U18-1
        malas = [("nivel", {"valido": False}), ("presion", {"valido": False})]
        for casa in (CERRADA, ABIERTA):
            self.assertIsNone(sale(casa, *malas))                          # antes: «por seguridad cierro el agua» con el agua abierta
            self.assertIsNone(sale(casa, *malas * 5))                       # tampoco aunque se repitan cada 60 s
            self.assertEqual(sale(casa, *malas, ("nivel_invalido", {"v": True})), 9)      # la que toca es la de HA
        self.assertEqual(sale(CERRADA, ("evento", {"tipo": "falla_adc"}), *malas), 5)       # sí la mantienen
        self.assertEqual(sale(ABIERTA, *malas, ("evento", {"tipo": "falla_adc"})), 6)       # el evento llega tarde

    def test_con_evidencia_de_fin_el_arranque_si_publica_el_fin(self):
        retenido = {"id": 1, "episodio": 1_800_000_000_000}
        e = fv.estado_desde_retenido(estado(CERRADA, sonda(1, "seca"), sonda(2, "seca")), retenido)
        e = fv.aplicar(e, "fuga/1", {"estado": "seca"})                     # las sondas dan lectura: fin de `ciego`
        fin = publica(e, fv.previo_desde_retenido(retenido), hasta=60)
        self.assertIsNone(fin["id"])
        self.assertIsNone(fv.previo_desde_retenido("basura"))

    def test_la_casa_que_pasa_de_abierta_a_cerrada_no_dice_agua_cerrada(self):       # N1, E7; regla (i): la 4 es de casa abierta
        out = self.corre([(100, *ABIERTA), (100, *valv("abierta", "ninguno")), (101, "evento", {"tipo": "falla_vref"}), (500, *CERRADA)])
        self.assertEqual([(s["id"], s["agua_abierta"]) for s in out], [(4, False), (3, True)])

    def test_un_ciego_nuevo_con_la_referencia_caida_vuelve_la_fila_3(self):
        self.assertEqual(sale(ABIERTA, ("evento", {"tipo": "falla_vref"}), ("evento", {"tipo": "ciego"})), 3)

    def test_abrir_con_la_casa_abierta_no_termina_la_referencia(self):                 # N3, E8
        out = self.corre([(100, *CERRADA), (101, "valvula/state", {"cerrada_por": "sondas"}),
                          (102, "evento", {"tipo": "falla_vref"}), (103, "evento", {"tipo": "ciego"}),
                          (200, *ABIERTA), (201, "valvula/state", {"cerrada_por": "ninguno"})])
        self.assertEqual([s["id"] for s in out], [3, 4])                    # sigue: ahora como aviso (casa abierta)

    def test_la_palanca_no_termina_la_referencia(self):                                  # N3, E10
        base = [(100, *CERRADA), (101, "valvula/state", {"cerrada_por": "sondas"}), (102, "evento", {"tipo": "falla_vref"})]
        antes = base + [(200, "evento", {"tipo": "movimiento_manual"}), (201, "valvula/state", {"cerrada_por": "ninguno"})]
        despues = base + [(200, "valvula/state", {"cerrada_por": "ninguno"}), (201, "evento", {"tipo": "movimiento_manual"})]
        for pasos in (antes, despues):
            self.assertEqual([s["id"] for s in self.corre(pasos)], [3])

    def test_la_republicacion_del_estado_con_orden_no_termina_la_referencia(self):     # B7
        out = self.corre([(100, *CERRADA), (101, "valvula/state", {"cerrada_por": "orden"}),
                          (102, "evento", {"tipo": "falla_vref"}), (300, "valvula/state", {"cerrada_por": "orden"}),
                          (400, "evento", {"tipo": "falla_vref"})])                 # ni un evento QoS 1 repetido
        self.assertEqual([s["id"] for s in out], [3])

    def test_la_ventana_usa_el_reloj_monotonico_y_no_se_rompe_con_un_salto_del_reloj_de_pared(self):   # B9
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"))
        prev, out = None, None
        for mono, pared in ((0, 1000), (5, 1005), (6, 10), (11, 15), (12, 16), (13, 17)):   # la pared salta atrás en 6
            out, prev = fv.evaluar(e, prev, pared, mono=mono)
            if out:
                break
        self.assertEqual(mono, 12)                                         # a los 12 s de reloj monotónico
        self.assertEqual(out["episodio"], 16_000)


def valv(estado_, por, **mas):
    return ("valvula/state", {"estado": estado_, "cerrada_por": por, **mas})


VREF, MANUAL = ("evento", {"tipo": "falla_vref"}), ("evento", {"tipo": "movimiento_manual"})


class Reinicio:
    """Hub que se apaga y arranca con lo que quedó retenido en el broker (`hub/frase` y los estados del nodo)."""
    def __init__(self):
        self.t, self.e, self.prev, self.ret, self.frase, self.salidas = 0, fv.vacio(), None, {}, None, []

    def pasa(self, segundos):
        for _ in range(segundos):
            s, self.prev = fv.evaluar(self.e, self.prev, self.t)
            if s:
                self.frase = json.loads(json.dumps(s))                       # como lo guarda el broker
                self.salidas.append(s)
            self.t += 1

    def llega(self, *mensajes, segundos=1):
        for tema, p in mensajes:
            self.e = fv.aplicar(self.e, tema, p)
            if tema != "evento":
                self.ret[tema] = p                                          # los eventos no se retienen
        self.pasa(segundos)

    def reinicia(self, siembra_primero=True, orden=1):
        e, ret = fv.vacio(), list(self.ret.items())[::orden]
        if siembra_primero:
            e = fv.estado_desde_retenido(e, self.frase)
        for tema, p in ret:
            e = fv.aplicar(e, tema, p)
        if not siembra_primero:
            e = fv.estado_desde_retenido(e, self.frase)
        self.e, self.prev = e, fv.previo_desde_retenido(self.frase)

    def ids(self):
        out, ep = [], 0
        for s in self.salidas:
            if s["episodio"] != ep:
                out.append(s["id"])
            ep = s["episodio"]
        return out


class FinDeLaReferencia(unittest.TestCase):
    def test_con_la_casa_cerrada_cualquier_paso_a_ninguno_termina(self):               # U18-3
        for por in ("orden", "ejercicio", "bateria", "sondas", "fuga"):
            for abre in ("abriendo", "abierta"):
                h = Reinicio()
                h.llega(CERRADA, valv("cerrada", por), VREF, segundos=60)
                self.assertEqual(h.ids(), [3], por)
                h.llega(valv("cerrada", por), segundos=60)                   # republicación al reconectar: no termina
                self.assertEqual(h.ids(), [3], por)
                h.llega(valv(abre, "ninguno"), segundos=60)
                self.assertEqual(h.ids(), [3, None], (por, abre))

    def test_abrir_desde_cerrada_ninguno_tambien_termina(self):                        # M1 de la revisión del #221
        for manual in ([], [MANUAL]):                                      # la palanca la dejó cerrada (V15), con o sin su evento
            h = Reinicio()
            h.llega(CERRADA, valv("cerrada", "ninguno"), *manual, VREF, segundos=60)
            h.llega(valv("abriendo", "ninguno"), valv("abierta", "ninguno"), segundos=60)
            self.assertEqual(h.ids(), [3, None], manual)
        e = estado(CERRADA, VREF, valv("abriendo", "ninguno"))              # sin saber de dónde venía no hay prueba
        self.assertTrue(e["vref"])
        e = estado(CERRADA, valv("cerrada", "orden"), VREF, valv("abriendo", "ninguno"), MANUAL)
        self.assertFalse(e["vref"])                                        # abrió el motor: el evento atrasado no lo deshace

    def test_un_abriendo_repetido_no_prueba_nada(self):                    # la referencia cayó con la válvula ya en marcha
        e = estado(CERRADA, valv("cerrada", "ninguno"), valv("abriendo", "ninguno"), VREF, valv("abriendo", "ninguno"))
        self.assertTrue(e["vref"])

    def test_la_carrera_de_config_state_con_visibilidad(self):             # 28 (a): el nodo dice que sigue caída
        e = estado(ABIERTA, valv("cerrada", "orden"), vis("falla", "ok"), CERRADA, valv("abriendo", "ninguno"))
        self.assertTrue(e["vref"])

    def test_un_manual_atrasado_no_revive_un_ciego_terminado(self):                    # M3
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), ("evento", {"tipo": "ciego"}), valv("cerrada", "sondas"),
                   valv("abierta", "ninguno"), sonda(1, "seca"), sonda(2, "seca"), MANUAL)
        self.assertFalse(e["ciego"])
        self.assertIsNone(fv.causa(e))
        e = estado(CERRADA, sonda(1, "seca"), valv("cerrada", "sondas"), VREF, ("evento", {"tipo": "ciego"}), valv("abierta", "ninguno"), MANUAL)
        self.assertTrue(e["ciego"] and e["vref"])                           # con la referencia caída sí se repone

    def test_un_convertidor_de_sondas_no_es_el_lector(self):                           # M5
        for ads, fila in (("0x48", None), ("0x49", None), ("0x4a", 6)):
            self.assertEqual(sale(ABIERTA, ("evento", {"tipo": "falla_adc", "ads": ads})), fila, ads)

    def test_un_estado_de_sonda_desconocido_se_ignora(self):                           # B3
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "corto"), sonda(1, "zzz"))
        self.assertEqual(fv.causa(e), 1)
        self.assertIsNone(fv.causa(estado(CERRADA, sonda(1, "abierta"), sonda(1, "inactiva"))))

    def test_limites_que_faltaban(self):
        ciego = ("evento", {"tipo": "ciego"})
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), ciego, sonda(2, "seca"))
        self.assertFalse(e["ciego"])                                       # menos de 2, no menos de 1
        self.assertTrue(estado(CERRADA, VREF, ciego, sonda(1, "seca"))["ciego"])    # con la referencia caída no termina
        self.assertIsNone(sale(CERRADA, ("bateria", {"estado": "critica"})))        # sin saber de la red no hay causa
        self.assertNotEqual(sale(CERRADA, valv("cerrada", "fuga", bloqueo_fuga=False)), 7)
        self.assertEqual(sale(VREF, CERRADA), 3)                            # casa desconocida al empezar
        self.assertLessEqual(fv.TOPE_S + 5, 50)                             # más el reloj de 5 s, dentro del minuto

    def test_negativos_no_terminan(self):
        casos = {
            "casa abierta": (ABIERTA, "orden", [valv("abriendo", "ninguno")]),
            "casa desconocida": (None, "orden", [valv("abriendo", "ninguno")]),
            "la palanca llegó a cerrada (V15)": (CERRADA, "sondas", [valv("cerrada", "ninguno")]),
            "a medio camino": (CERRADA, "sondas", [valv("desconocida", "ninguno")]),
            "de sondas a orden desde falla (V16)": (CERRADA, "sondas", [valv("cerrando", "orden")]),
            "de sondas a bateria": (CERRADA, "sondas", [valv("cerrando", "bateria")]),
            "ninguno de siempre": (CERRADA, "ninguno", [valv("abierta", "ninguno"), valv("abriendo", "ninguno")]),
        }
        for nombre, (casa, por, pasos) in casos.items():
            e = estado(*([casa] if casa else []), valv("cerrada", por), VREF, *pasos)
            self.assertTrue(e["vref"], nombre)

    def test_el_paso_a_fuga_no_termina(self):                                          # U18-5, V17
        h = Reinicio()
        h.llega(CERRADA, valv("cerrada", "sondas", bloqueo_fuga=False), VREF, ("evento", {"tipo": "ciego"}), segundos=60)
        h.llega(sonda(1, "mojada"), valv("cerrada", "fuga", bloqueo_fuga=True), segundos=60)
        h.llega(valv("cerrada", "fuga", bloqueo_fuga=False), segundos=60)
        self.assertEqual(h.ids(), [3, 7, 3])                                # la fuga primero (P50) y la referencia sigue caída

    def test_de_cerrada_por_sondas_a_abierta_por_fuga_no_termina_la_referencia(self):   # revisión del 22-dic, N4
        e = estado(CERRADA, valv("cerrada", "sondas"), VREF, valv("abierta", "fuga"))
        self.assertTrue(e["vref"])

    def test_la_palanca_con_una_republicacion_en_medio(self):                         # B13 y B15
        for repeticiones in (0, 1, 3):                                     # sin red el estado llega ya en «abierta»
            pasos = [CERRADA, valv("cerrada", "sondas"), VREF, valv("abierta", "ninguno")]
            e = estado(*pasos, *[valv("abierta", "ninguno")] * repeticiones)
            self.assertFalse(e["vref"])
            e = fv.aplicar(e, *MANUAL)                                      # el evento llega tarde: era la palanca
            self.assertEqual((e["vref"], fv.causa(e)), (True, 3), repeticiones)

    def test_al_deshacer_el_fin_vuelve_tambien_el_ciego(self):                        # B15
        e = estado(CERRADA, valv("cerrada", "sondas"), ("evento", {"tipo": "ciego"}), valv("abierta", "ninguno"))
        self.assertIsNone(fv.causa(e))
        self.assertTrue(fv.aplicar(e, *MANUAL)["ciego"])

    def test_la_palanca_de_dias_despues_no_revive_una_referencia_ya_terminada(self):
        e = estado(CERRADA, valv("cerrada", "sondas"), VREF, valv("abriendo", "ninguno"), valv("abierta", "ninguno"),
                   valv("abierta", "ninguno"), valv("desconocida", "ninguno"), MANUAL)
        self.assertFalse(e["vref"])
        e = estado(CERRADA, valv("cerrada", "sondas"), VREF, valv("abierta", "ninguno"), valv("desconocida", "ninguno"), MANUAL)
        self.assertFalse(e["vref"])                                        # sin haber visto `abriendo`

    def test_la_marca_de_la_palanca_solo_vale_para_el_estado_siguiente(self):        # B14, M15
        e = estado(CERRADA, valv("cerrada", "sondas"), VREF, MANUAL, valv("desconocida", "sondas"),
                   valv("cerrada", "sondas"))
        for abre in ("abriendo", "abierta"):
            self.assertFalse(fv.aplicar(e, *valv(abre, "ninguno"))["vref"], abre)


class CausasTapadas(unittest.TestCase):
    def test_la_referencia_tapada_no_se_pierde_al_reiniciar(self):                    # U18-4
        h = Reinicio()
        h.llega(ABIERTA, sonda(1, "abierta"), VREF, segundos=60)
        self.assertEqual(h.ids(), [2])                                      # gana la de número menor
        h.reinicia()
        h.llega(sonda(1, "seca"), segundos=60)
        self.assertEqual(h.ids(), [2, 4])                                   # antes: el fin, con la referencia caída

    def test_la_causa_que_llega_ya_tapada_se_publica_con_el_mismo_episodio(self):
        h = Reinicio()
        h.llega(ABIERTA, sonda(1, "abierta"), segundos=60)
        antes = h.frase
        h.llega(VREF, segundos=60)                                          # tapada: ninguna frase nueva
        self.assertEqual(h.ids(), [2])
        self.assertEqual({k: h.frase[k] for k in ("id", "frase", "episodio")}, {k: antes[k] for k in ("id", "frase", "episodio")})
        self.assertEqual(h.frase["activas"], {"vref": True, "adc": False, "lector_manda": False})
        n = len(h.salidas)
        h.pasa(600)
        self.assertEqual(len(h.salidas), n)                                 # quieto: no vuelve a publicar

    def test_reinicio_dentro_de_la_ventana_de_estabilizacion(self):
        for s in (1, 5, fv.ESTABILIZACION_S - 1):
            h = Reinicio()
            h.llega(CERRADA, valv("cerrada", "orden"), VREF, segundos=s)     # aún no salió ninguna frase
            self.assertEqual(h.ids(), [])
            h.reinicia()
            h.pasa(60)
            self.assertEqual(h.ids(), [3], s)

    def test_un_reinicio_sin_cambios_no_publica_nada(self):
        h = Reinicio()
        h.llega(CERRADA, valv("cerrada", "orden"), VREF, segundos=60)
        n = len(h.salidas)
        for _ in range(3):
            h.reinicia()
            h.pasa(60)
        self.assertEqual(len(h.salidas), n)

    def test_referencia_intermitente_tapada_por_una_sonda(self):
        h = Reinicio()
        h.llega(CERRADA, valv("cerrada", "orden"), sonda(1, "abierta"), segundos=60)
        for _ in range(6):                                                  # va y viene cada pocos segundos
            h.llega(VREF, segundos=4)
            h.llega(valv("abriendo", "ninguno"), valv("cerrada", "orden"), segundos=4)
            h.reinicia()
        self.assertEqual(h.ids(), [2])                                      # ninguna frase de más
        h.llega(VREF, segundos=2)
        h.reinicia()
        h.llega(sonda(1, "seca"), segundos=60)
        self.assertEqual(h.ids(), [2, 3])

    def test_el_reloj_que_salta_no_afecta_a_las_activas(self):
        e, prev = estado(CERRADA, VREF), None
        out, prev = fv.evaluar(e, prev, 1_800_000_000, mono=5)
        self.assertEqual((out["id"], out["episodio"], out["activas"]["vref"]), (None, 0, True))
        out, prev = fv.evaluar(e, prev, 1_000, mono=6)                      # la Pi arranca con la hora vieja
        self.assertIsNone(out)
        out, prev = fv.evaluar(e, prev, 1_800_000_020, mono=17)
        self.assertEqual(out["id"], 3)


class OrdenDeLosRetenidos(unittest.TestCase):
    CASOS = {
        "ciego por sondas ya arreglado": ([CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), ("evento", {"tipo": "ciego"})],
                                          [ABIERTA, sonda(1, "seca"), sonda(2, "seca"), valv("abierta", "ninguno")], None),
        "ciego ya arreglado, agua cerrada por orden": (                  # U18-6 desde P50 (revisión del 22-dic, N2)
            [CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), ("evento", {"tipo": "ciego"})],
            [ABIERTA, sonda(1, "seca"), sonda(2, "seca"), valv("cerrada", "orden")], None),
        "ciego por sondas vigente": ([CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), ("evento", {"tipo": "ciego"})], [], 1),
        "referencia, casa cerrada": ([CERRADA, valv("cerrada", "sondas"), VREF], [], 3),
        "referencia, casa abierta": ([ABIERTA, VREF], [], 4),
        "referencia de casa abierta que luego se cierra": ([ABIERTA, VREF], [CERRADA], 3),
        "lector caído": ([CERRADA, ("evento", {"tipo": "falla_adc"}), ("nivel", {"valido": False})], [], 5),
        "lector que volvió con el hub apagado": ([CERRADA, ("evento", {"tipo": "falla_adc"}), ("nivel", {"valido": False})],
                                                  [("nivel", {"valido": True})], None),
    }

    def test_la_causa_es_la_misma_en_cualquier_orden(self):                            # U18-6
        for nombre, (antes, apagado, espera) in self.CASOS.items():
            for primero in (True, False):
                for orden in (1, -1):
                    h = Reinicio()
                    h.llega(*antes, segundos=60)
                    for tema, p in apagado:                                 # el nodo publica con el hub apagado
                        h.ret[tema] = p
                    h.reinicia(primero, orden)
                    self.assertEqual(fv.causa(h.e), espera, (nombre, primero, orden))

    def test_la_siembra_de_la_referencia(self):                                       # B14, M2
        for id_ in (3, 4):
            for ret in ({"id": id_, "episodio": 7},                          # retenido de una versión anterior, con y sin activas
                        {"id": id_, "episodio": 7, "activas": {"vref": True, "vref_cerrada": id_ == 3, "adc": False}}):
                e = fv.estado_desde_retenido(fv.vacio(), ret)
                self.assertTrue(e["vref"])
                self.assertEqual((fv.causa(fv.aplicar(e, *CERRADA)), fv.causa(fv.aplicar(e, *ABIERTA))), (3, 4))

    def test_la_siembra_no_pisa_un_evento_que_ya_llego(self):
        e = fv.estado_desde_retenido(estado(CERRADA, VREF), {"id": None, "episodio": 7, "activas": {
            "vref": False, "adc": False}})
        self.assertEqual(fv.causa(e), 3)
        e = fv.estado_desde_retenido(estado(CERRADA, VREF), {"id": 4, "episodio": 7})
        self.assertEqual(fv.causa(e), 3)

    def test_retenido_roto(self):
        rotos = [None, "x", 5, [], {}, {"id": 99, "episodio": 7}, {"id": True, "episodio": 7}, {"id": "3", "episodio": 7},
                 {"id": 0, "episodio": 7, "activas": "x"}, {"id": None, "episodio": 7, "activas": {"vref": 1, "adc": 0}}]
        for x in rotos:
            e = fv.estado_desde_retenido(fv.vacio(), x)
            self.assertEqual(e, fv.vacio(), x)
            self.assertIsNone(publica(e, fv.previo_desde_retenido(x), hasta=60), x)      # ni excepción ni frase

    def test_retenido_de_la_version_anterior_se_actualiza_sin_frase_nueva(self):
        viejo = {"id": 3, "causa": "x", "frase": "y", "episodio": 1_800_000_000_000, "t": 1}
        e, prev = fv.estado_desde_retenido(estado(CERRADA), viejo), fv.previo_desde_retenido(viejo)
        out, prev = fv.evaluar(e, prev, 1_800_000_100)
        self.assertEqual((out["id"], out["episodio"], out["activas"]["vref"]), (3, viejo["episodio"], True))
        self.assertIsNone(fv.evaluar(e, prev, 1_800_000_101)[0])


def vis(vref="ok", lector="ok", ciego=False):
    return ("visibilidad", {"vref": vref, "lector": lector, "ciego": ciego, "ts": 1_800_000_000})


def ev(tipo, edad=0, **mas):
    return ("evento", {"tipo": tipo, **mas, "edad_s": edad})


ADC = ev("falla_adc", ads="0x4a")


class TopicoVisibilidad(unittest.TestCase):
    """A-22: el nodo publica `visibilidad` retenido y el hub lo toma como verdad."""
    def test_el_fin_llega_con_la_casa_abierta_o_cerrada(self):
        for casa, ciego, fila in ((CERRADA, True, 3), (ABIERTA, False, 4)):
            h = Reinicio()
            h.llega(casa, vis(), segundos=60)
            h.llega(vis("falla", ciego=ciego), ev("falla_vref"), segundos=60)
            h.llega(vis("falla"), segundos=15)                              # ya lee bien, faltan los 15 s
            h.llega(vis(), segundos=60)
            self.assertEqual(h.ids(), [fila, None])
            self.assertEqual(h.salidas[-1]["activas"], {"vref": False, "adc": False, "lector_manda": False})

    def test_el_estado_basta_aunque_se_pierda_el_evento(self):
        self.assertEqual(sale(CERRADA, vis("falla", ciego=True)), 3)
        self.assertEqual(sale(ABIERTA, vis("falla")), 4)
        self.assertEqual(sale(CERRADA, vis(lector="falla")), 5)
        self.assertEqual(sale(ABIERTA, vis(lector="falla")), 6)
        self.assertIsNone(sale(CERRADA, vis()))

    def test_sin_dato_no_empieza_ni_termina_nada(self):                    # el nodo se reinicia con la falla
        self.assertIsNone(sale(CERRADA, vis("sin_dato", "sin_dato")))
        for antes, despues, ids in (("falla", "falla", [3]), ("falla", "ok", [3, None])):
            h = Reinicio()
            h.llega(CERRADA, vis(antes, ciego=True), segundos=60)
            h.llega(vis("sin_dato", "sin_dato"), segundos=60)
            self.assertEqual(h.ids(), [3])
            h.llega(vis(despues, ciego=despues == "falla"), segundos=60)
            self.assertEqual(h.ids(), ids)
        self.assertEqual(sale(ABIERTA, vis(lector="falla"), vis("sin_dato", "sin_dato")), 6)

    def test_mientras_diga_falla_ninguna_inferencia_la_termina(self):
        e = estado(CERRADA, valv("cerrada", "sondas"), vis("falla", ciego=True), vis("falla"), valv("abierta", "ninguno"))
        self.assertEqual(fv.causa(e), 3)                                    # abrieron antes de los 15 s
        self.assertEqual(fv.causa(fv.aplicar(e, *vis())), None)
        e = estado(ABIERTA, vis(lector="falla"), ("nivel", {"valido": True}))
        self.assertEqual(fv.causa(e), 6)
        self.assertIsNone(fv.causa(fv.aplicar(e, *vis())))

    def test_un_cable_flojo_da_una_sola_frase(self):
        h = Reinicio()
        h.llega(CERRADA, vis(), segundos=60)
        h.llega(vis("falla", ciego=True), ev("falla_vref"), ev("ciego"), segundos=6)
        for _ in range(30):                                                 # `vref` sigue en falla; solo cambia `ciego`
            h.llega(vis("falla"), segundos=3)
            h.llega(vis("falla", ciego=True), ev("falla_vref"), ev("ciego"), segundos=6)
        self.assertEqual(h.ids(), [3])
        h.llega(vis(), segundos=60)
        self.assertEqual(h.ids(), [3, None])

    def test_un_evento_viejo_de_la_cola_no_revive_lo_que_ya_termino(self):  # sin red: falla y vuelve; al reconectar, estado y cola
        self.assertIsNone(sale(CERRADA, vis(), ev("falla_vref", 300), ev("falla_adc", 300, ads="0x4a"), ev("ciego", 300)))
        self.assertIsNone(sale(CERRADA, vis(), ev("falla_vref", fv.COLA_S), ev("falla_adc", fv.COLA_S, ads="0x4a")))
        self.assertEqual(sale(CERRADA, vis("falla", ciego=True), ev("falla_vref", 300)), 3)       # si sigue, sigue

    def test_un_evento_de_la_cola_con_sin_dato_si_cuenta(self):             # es de este arranque: la cola no sobrevive a otro
        self.assertEqual(sale(CERRADA, vis("sin_dato", "sin_dato"), ev("falla_vref", 300)), 3)
        self.assertEqual(sale(CERRADA, vis("sin_dato", "sin_dato"), ev("falla_adc", 300, ads="0x4a")), 5)

    def test_un_evento_nuevo_empieza_aunque_el_retenido_diga_ok(self):       # el evento gana la carrera, o firmware anterior
        self.assertEqual(sale(CERRADA, vis(), ev("falla_vref", 1)), 3)
        self.assertEqual(sale(CERRADA, vis(), ("evento", {"tipo": "falla_vref"})), 3)
        self.assertEqual(sale(CERRADA, vis(), ev("falla_adc", 1, ads="0x4a")), 5)
        e = estado(CERRADA, vis(), ev("falla_vref", 1), valv("cerrada", "sondas"), valv("abierta", "ninguno"))
        self.assertIsNone(fv.causa(e))                                      # y con `ok` viejo la inferencia sigue sirviendo
        self.assertIsNone(sale(ABIERTA, vis(), ev("falla_adc", 1, ads="0x4a"), ("nivel", {"valido": True})))
        for edad in ("300", None, True, [300]):                             # edad rara: se toma como nuevo (lado seguro)
            self.assertEqual(sale(CERRADA, vis(), ("evento", {"tipo": "falla_vref", "edad_s": edad})), 3, edad)

    def test_los_convertidores_de_las_sondas_no_son_el_lector(self):
        for ads in ("0x48", "0x49"):
            self.assertIsNone(sale(ABIERTA, vis(), ev("falla_adc", ads=ads)), ads)
            self.assertIsNone(sale(ABIERTA, ev("falla_adc", ads=ads)), ads)     # tampoco sin el tópico (M5)
        self.assertEqual(sale(ABIERTA, vis("sin_dato", "sin_dato"), ADC), 6)

    def test_el_evento_ciego_no_deja_nada_pegado(self):
        e = estado(CERRADA, vis(), ev("ciego", 1))
        self.assertIsNone(fv.causa(e))                                      # `visibilidad` dirá ciego=true en el mismo segundo
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), vis(ciego=True), ev("ciego"))
        self.assertEqual(fv.causa(e), 1)
        self.assertEqual(fv.activas(e), fv.activas(fv.vacio()))             # ciego por sondas no es la referencia
        for m in (sonda(1, "seca"), sonda(2, "seca"), vis()):
            e = fv.aplicar(e, *m)
        self.assertIsNone(fv.causa(e))

    def test_la_casa_que_se_cierra_con_la_referencia_caida(self):            # el nodo pasa a ciego: ya mantiene el agua cerrada
        self.assertEqual(sale(ABIERTA, vis("falla"), CERRADA), 3)            # con la válvula sin conocer, «puede estar abierta»
        self.assertEqual(sale(ABIERTA, vis("falla"), CERRADA, vis("falla", ciego=True)), 3)

    def test_la_palanca_vieja_no_revive_lo_que_el_nodo_dio_por_terminado(self):
        e = estado(CERRADA, valv("cerrada", "sondas"), VREF, valv("abierta", "ninguno"), vis(), MANUAL)
        self.assertIsNone(fv.causa(e))

    def test_nodo_que_se_actualiza_con_una_causa_pegada(self):
        h = Reinicio()
        h.llega(ABIERTA, VREF, segundos=60)                                 # firmware sin el tópico: no hay fin
        h.llega(vis("sin_dato", "sin_dato"), segundos=20)
        self.assertEqual(h.ids(), [4])
        h.llega(vis(), segundos=60)
        self.assertEqual(h.ids(), [4, None])

    def test_reinicio_del_hub_en_cualquier_orden(self):
        F, L = vis("falla", ciego=True), vis("falla", "falla", True)
        casos = {
            "sigue la referencia": ([CERRADA, F, valv("cerrada", "sondas")], [], 3),
            "volvió con el hub apagado": ([CERRADA, F, valv("cerrada", "orden")], [vis()], None),
            "volvió con la casa abierta": ([ABIERTA, vis("falla")], [vis()], None),
            "empezó con el hub apagado": ([CERRADA, vis()], [F], 3),
            "el lector volvió con el transductor dañado": ([ABIERTA, vis(lector="falla"), ("nivel", {"valido": False})], [vis()], None),
            "el lector sigue": ([ABIERTA, vis(lector="falla"), ("nivel", {"valido": False})], [], 6),
            "todo caído, vuelve solo la referencia": ([CERRADA, L], [vis(lector="falla")], 5),
            "nodo recién arrancado": ([CERRADA, F], [vis("sin_dato", "sin_dato")], 3),
            "se cerró la casa con el hub apagado": ([ABIERTA, vis("falla")], [CERRADA, F], 3),
        }
        for nombre, (antes, apagado, espera) in casos.items():
            for primero in (True, False):
                for orden in (1, -1):
                    h = Reinicio()
                    h.llega(*antes, segundos=60)
                    for tema, p in apagado:
                        h.ret[tema] = p
                    h.reinicia(primero, orden)
                    self.assertEqual(fv.causa(h.e), espera, (nombre, primero, orden))

    def test_mensajes_raros(self):
        antes = estado(CERRADA, vis("falla", "falla", True))
        for p in (None, "x", 5, [], {}, {"vref": 1, "lector": None, "ciego": "no"}, {"vref": "OK"}, {"vref": ["ok"]}):
            self.assertEqual(fv.aplicar(antes, "visibilidad", p), antes, p)
        e = fv.aplicar(antes, "visibilidad", {"vref": "ok"})                # un campo suelto no toca los otros
        self.assertEqual((e["vref"], e["adc"], e["ciego"]), (False, True, True))


SONDAS = valv("cerrada", "sondas")


SECA = sonda(1, "seca")


class LectorYFrase11(unittest.TestCase):
    """P48, puntos 3 y 4 de la ronda 0.8.37."""
    def test_el_lector_caido_gana_a_la_referencia(self):
        for casa, ciego, fila in ((CERRADA, True, 5), (ABIERTA, False, 6)):
            for orden in (1, -1):
                ms = [vis("falla", "falla", ciego), ev("falla_vref"), ADC][::orden]
                self.assertEqual(sale(casa, *ms), fila, (fila, orden))
            self.assertEqual(sale(casa, vis("falla", "ok", ciego)), {5: 3, 6: 4}[fila])

    def test_las_sondas_siguen_ganando_al_lector(self):
        L = vis("falla", "falla", True)
        self.assertEqual(sale(CERRADA, L, sonda(1, "abierta"), sonda(2, "abierta")), 1)
        self.assertEqual(sale(CERRADA, L, sonda(1, "abierta")), 2)

    def test_sin_el_topico_la_referencia_sigue_ganando(self):               # un falla_adc suelto puede ser de las sondas
        self.assertEqual(sale(CERRADA, VREF, ADC), 3)
        self.assertEqual(sale(ABIERTA, VREF, ADC), 4)
        self.assertEqual(sale(CERRADA, vis("falla", "ok", True), ADC), 3)

    def test_sin_dato_no_cambia_la_frase_y_ok_devuelve_la_prioridad(self):
        e = estado(CERRADA, vis("falla", "falla", True), vis("sin_dato", "sin_dato"))
        self.assertEqual(fv.causa(e), 5)
        e = fv.aplicar(e, *vis("falla", "ok", True))
        self.assertEqual(fv.causa(e), 3)
        self.assertEqual(fv.causa(fv.aplicar(e, *ADC)), 3)

    def test_el_convertidor_se_cae_y_vuelve_una_frase_por_etapa(self):
        h = Reinicio()
        h.llega(CERRADA, SECA, vis(), valv("abierta", "ninguno"), segundos=60)
        h.llega(vis(lector="falla"), ADC, segundos=4)                       # 2 s: el lector; 5 s: la referencia y el cierre
        h.llega(vis("falla", "falla", True), ev("falla_vref"), ev("ciego"), SONDAS, segundos=60)
        h.llega(vis("falla", "falla"), segundos=15)
        h.llega(vis(), segundos=60)
        self.assertEqual(h.ids(), [5, 11])
        h.llega(valv("abriendo", "ninguno"), valv("abierta", "ninguno"), segundos=60)
        self.assertEqual(h.ids(), [5, 11, None])

    def test_reinicio_del_hub_con_el_nodo_recien_arrancado(self):
        for antes, espera in ((vis("falla", "falla", True), 5), (vis("falla", "ok", True), 3)):
            for primero in (True, False):
                for orden in (1, -1):
                    h = Reinicio()
                    h.llega(CERRADA, antes, segundos=60)
                    h.ret["visibilidad"] = vis("sin_dato", "sin_dato")[1]
                    h.reinicia(primero, orden)
                    self.assertEqual(fv.causa(h.e), espera, (espera, primero, orden))

    def test_un_retenido_sin_la_referencia_no_da_la_prioridad(self):        # la 5 salió sin competir: no prueba nada
        e = fv.estado_desde_retenido(fv.vacio(), {"id": 5, "activas": {"vref": False, "adc": True}})
        self.assertEqual(fv.causa(fv.aplicar(fv.aplicar(e, *CERRADA), *VREF)), 3)
        e = fv.estado_desde_retenido(fv.vacio(), {"id": 3, "activas": {"vref": True, "vref_cerrada": True, "adc": True}})
        self.assertEqual(fv.causa(fv.aplicar(e, *CERRADA)), 3)              # la referencia ganaba: nodo sin el tópico

    def test_si_el_nivel_prueba_que_el_lector_volvio_queda_la_referencia(self):
        e = estado(CERRADA, vis("falla", "falla", True), vis("sin_dato", "sin_dato"), ("nivel", {"valido": True}))
        self.assertEqual(fv.causa(e), 3)

    def test_la_11_sale_al_volver_la_lectura_con_el_agua_cerrada(self):
        self.assertEqual(sale(CERRADA, SECA, SONDAS, vis()), 11)
        self.assertEqual(sale(ABIERTA, SECA, SONDAS, vis()), 11)                  # abrieron la casa, pero nadie pidió abrir el agua
        self.assertEqual(sale(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), SONDAS, vis(ciego=True),
                              sonda(1, "seca"), sonda(2, "seca"), vis()), 11)

    def test_la_11_no_tapa_una_fuga_sin_resolver(self):                    # A1 de la revisión del #227: V07 y luego V24
        h = Reinicio()
        h.llega(CERRADA, vis(), sonda(1, "mojada"), sonda(2, "seca"), valv("falla", "fuga", bloqueo_fuga=True), segundos=60)
        h.llega(sonda(1, "abierta"), sonda(2, "abierta"), vis(ciego=True), valv("cerrada", "sondas", bloqueo_fuga=True), segundos=60)
        h.llega(sonda(1, "seca"), sonda(2, "seca"), vis(), segundos=60)
        self.assertEqual(h.ids(), [7, 7])                                   # la de agua abierta y, ya cerrada, la normal (P50)
        self.assertEqual([x["agua_abierta"] for x in h.salidas if x["id"] == 7][-1], False)
        h.llega(valv("cerrada", "sondas", bloqueo_fuga=False), segundos=60)
        self.assertEqual(h.ids(), [7, 7, 11])

    def test_la_11_no_sale_sin_todas_sus_pruebas(self):
        self.assertEqual(sale(CERRADA, SONDAS, vis()), 10)                  # no se conoce ninguna sonda
        self.assertEqual(sale(CERRADA, sonda(1, "inactiva"), SONDAS, vis()), 10)
        self.assertEqual(sale(CERRADA, SECA, SONDAS), 10)                         # nodo sin el tópico
        self.assertEqual(sale(CERRADA, SECA, SONDAS, vis("sin_dato", "sin_dato")), 10)
        self.assertEqual(sale(CERRADA, SECA, SONDAS, vis("ok", "sin_dato")), 10)
        self.assertEqual(sale(CERRADA, SECA, SONDAS, vis("sin_dato", "ok")), 10)
        self.assertEqual(sale(CERRADA, SECA, SONDAS, vis(ciego=True)), 10)
        self.assertEqual(sale(CERRADA, SECA, SONDAS, ("visibilidad", {"vref": "ok", "lector": "ok"})), 10)
        self.assertEqual(sale(CERRADA, SONDAS, vis(), sonda(3, "corto")), 13)
        self.assertEqual(sale(CERRADA, SONDAS, vis(), ev("falla_vref", 1)), 3)
        self.assertEqual(sale(CERRADA, SONDAS, vis("falla", "ok", True)), 3)

    def test_la_11_solo_con_el_agua_cerrada_por_sondas(self):
        for por, fila in (("ninguno", None), ("orden", None), ("ejercicio", None), ("bateria", 8), ("fuga", 10)):
            self.assertEqual(sale(CERRADA, vis(), valv("cerrada", por)), fila, por)
        self.assertEqual(sale(CERRADA, vis(), ("valvula/state", {"estado": "cerrada", "cerrada_por": "fuga", "bloqueo_fuga": True})), 7)

    def test_la_10_y_la_11_solo_con_la_valvula_cerrada(self):               # A1: dirían «agua cerrada» sin ser cierto
        for val in ("abierta", "abriendo", "cerrando", "desconocida", "falla"):
            self.assertIsNone(sale(CERRADA, vis(), valv(val, "sondas")), val)
            self.assertIsNone(sale(CERRADA, valv(val, "sondas")), val)
            self.assertIsNone(sale(CERRADA, valv(val, "sondas"), ("evento", {"tipo": "ciego"})), val)
        self.assertIsNone(sale(CERRADA, vis(), ("valvula/state", {"cerrada_por": "sondas"})))

    def test_la_palanca_quita_la_11(self):
        h = Reinicio()
        h.llega(CERRADA, SECA, SONDAS, vis(), segundos=60)
        h.llega(valv("abierta", "sondas"), segundos=60)
        self.assertEqual(h.ids(), [11, None])

    def test_la_11_pide_15_s_seguidos_y_no_tiene_tope(self):
        for bien, sale_11 in ((14, False), (17, True)):
            h = Reinicio()
            h.llega(CERRADA, vis(), SONDAS, sonda(1, "abierta"), sonda(2, "abierta"), segundos=60)
            for _ in range(9):                                              # 5 min de cable flojo
                h.llega(sonda(1, "seca"), sonda(2, "seca"), segundos=bien)
                h.llega(sonda(1, "abierta"), sonda(2, "abierta"), segundos=25)
            self.assertEqual(11 in h.ids(), sale_11, bien)
            if not sale_11:
                self.assertEqual(h.ids(), [1])

    def test_la_11_no_sale_por_el_tope_con_parpadeo_rapido(self):
        h = Reinicio()
        h.llega(CERRADA, vis(), SONDAS, sonda(1, "abierta"), sonda(2, "abierta"), segundos=60)
        for _ in range(30):
            h.llega(sonda(1, "seca"), sonda(2, "seca"), segundos=5)
            h.llega(sonda(1, "abierta"), sonda(2, "abierta"), segundos=5)
        self.assertEqual(h.ids(), [1])

    def test_parpadeo_mensaje_a_mensaje_una_sola_frase(self):              # M2: la 2 dura milisegundos entre un `fuga` y el otro
        for mal, bien in ((6, 5), (5, 6), (3, 3), (10, 11)):
            h = Reinicio()
            h.llega(CERRADA, SONDAS, vis(), sonda(1, "abierta"), sonda(2, "abierta"), segundos=60)
            for _ in range(30):
                for e_, seg in (("seca", bien), ("abierta", mal)):
                    h.llega(sonda(1, e_), segundos=1)
                    h.llega(sonda(2, e_), segundos=seg - 1)
            self.assertEqual(h.ids(), [1], (mal, bien))

    def test_el_tope_vale_aunque_en_ese_momento_toque_la_11(self):         # M3: la 13 no espera a los 15 s de la 11
        for antes, valvula in ((vis("falla", "ok", True), SONDAS), (vis(), SONDAS)):
            for mal in range(3, 11):
                for bien in range(3, 15):
                    e, previo, t, primera = estado(CERRADA, SECA, valvula, antes), None, 0, None
                    while t < 60:
                        _, previo = fv.evaluar(e, previo, t); t += 1
                    e, t0 = fv.aplicar(e, *vis()), t
                    while t < t0 + 120 and primera is None:
                        e = fv.aplicar(e, *sonda(3, "abierta" if (t - t0) % (mal + bien) < mal else "seca"))
                        out, previo = fv.evaluar(e, previo, t)
                        if out and out["id"] == 13:
                            primera = t - t0
                        t += 1
                    self.assertTrue(bien >= fv.ESTABILIZACION_S or (primera is not None and primera <= 47), (mal, bien, primera))

    def test_el_tope_publica_la_mas_grave_y_nunca_el_fin(self):
        e2, nada, previo, ids = estado(CERRADA, sonda(1, "abierta")), estado(CERRADA, sonda(1, "seca")), None, []
        for t in range(200):
            out, previo = fv.evaluar(e2 if t % 10 < 5 else nada, previo, t)
            if out:
                ids.append(out["id"])
        self.assertEqual(ids, [2])

    def _alterna(self, a, b, desde=None, segundos=200):
        previo, ids, ep = desde, [], (desde or {}).get("episodio", 0)
        for t in range(segundos):
            out, previo = fv.evaluar(a if t % 10 < 5 else b, previo, t)
            if out and out["episodio"] != ep:                               # frase nueva, no solo `activas`
                ids.append(out["id"])
                ep = out["episodio"]
        return ids

    def test_en_el_tope_el_lector_gana_a_la_referencia(self):              # P48: 5 y 6 van antes que 3 y 4
        refe = estado(CERRADA, SECA, vis("falla", "ok", True))
        lector = estado(CERRADA, SECA, vis("falla", "falla", True))
        self.assertEqual((fv.causa(refe), fv.causa(lector)), (3, 5))
        self.assertEqual(self._alterna(refe, lector), [5])
        self.assertEqual(self._alterna(lector, refe), [5])

    def test_la_11_no_sale_por_el_tope_aunque_sea_la_unica_vista(self):
        once, nada = estado(CERRADA, SECA, SONDAS, vis()), estado(CERRADA, SECA, vis())
        self.assertEqual((fv.causa(once), fv.causa(nada)), (11, None))
        self.assertEqual(self._alterna(once, nada), [])

    def test_la_11_es_solo_del_cierre_por_sondas(self):
        self.assertEqual(sale(CERRADA, SECA, valv("cerrada", "fuga"), vis()), 10)

    def test_la_prioridad_del_lector_tapada_aguanta_el_reinicio(self):     # B2
        for primero in (True, False):
            h = Reinicio()
            h.llega(CERRADA, sonda(1, "abierta"), sonda(2, "seca"), vis("falla", "falla", True), segundos=60)
            h.ret["visibilidad"] = vis("sin_dato", "sin_dato")[1]
            h.reinicia(primero)
            h.llega(sonda(1, "seca"), segundos=60)
            self.assertEqual(h.ids(), [2, 5], primero)

    def test_la_11_sale_a_los_15_s(self):
        for e, sale_a in ((estado(CERRADA, SECA, SONDAS, vis()), 15), (estado(CERRADA, SONDAS), 12)):    # la 10 sigue a los 12 s
            previo = None
            for t in range(sale_a + 1):
                out, previo = fv.evaluar(e, previo, t)
                self.assertEqual(bool(out), t == sale_a, (sale_a, t))

    def test_un_ciego_de_la_cola_no_cuenta_si_el_retenido_dice_que_no(self):
        self.assertIsNone(sale(CERRADA, vis(), valv("cerrada", "orden"), ("evento", {"tipo": "ciego"})))

    def test_eventos_con_ok_retenido_por_edad(self):                        # FR-VIG-09 (g)
        for edad, fila in ((None, 3), (9, 3), (9.9, 3), (10, None), (10.5, None), (600, None)):
            p = {"tipo": "falla_vref"} if edad is None else {"tipo": "falla_vref", "edad_s": edad}
            self.assertEqual(sale(CERRADA, vis(), ("evento", p)), fila, edad)

    def test_la_11_aguanta_el_reinicio_del_hub_sin_repetirse(self):
        for primero in (True, False):
            for orden in (1, -1):
                h = Reinicio()
                h.llega(CERRADA, SECA, SONDAS, vis(), segundos=60)
                self.assertEqual(h.ids(), [11])
                h.reinicia(primero, orden)
                h.pasa(120)
                self.assertEqual(fv.causa(h.e), 11)
                self.assertEqual(h.ids(), [11], (primero, orden))


class SoloFrases(unittest.TestCase):
    def test_sin_ordenes_ni_red(self):
        fuente = (RAIZ / "diagnostico/frases_visibilidad.py").read_text(encoding="utf-8")
        codigo = "\n".join(l for l in fuente.splitlines() if not l.lstrip().startswith("#"))
        for prohibido in ("valvula/set", "bomba/set", "cmd/ota", "config/set", "medidor/set", "import socket",
                          "paho", "requests", "subprocess", "urllib", ".publish("):
            self.assertNotIn(prohibido, codigo, prohibido)

    def test_el_modulo_no_lleva_texto_de_frases(self):
        fuente = (RAIZ / "diagnostico/frases_visibilidad.py").read_text(encoding="utf-8")
        for ini in ("No tengo visibilidad de las", "No tengo visibilidad del", "No tengo visibilidad de si", "Ya puedo leer"):
            self.assertNotIn(ini, fuente)

    def test_las_11_frases_son_las_del_yaml(self):
        self.assertEqual(sorted(TABLA), list(range(1, 14)))
        for i, f in TABLA.items():
            self.assertTrue(f["frase"].startswith("Ya puedo leer" if i == 11 else "No tengo visibilidad de"))

    def test_la_salida_es_solo_texto_y_numeros(self):
        e = estado(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"))
        out, prev = fv.evaluar(e, None, 5)
        self.assertIsNone(out)
        out, prev = fv.evaluar(e, prev, 5 + fv.ESTABILIZACION_S)
        self.assertEqual(set(out), {"id", "causa", "frase", "episodio", "desde", "t", "agua_abierta", "activas", "tapadas", "declarada", "callada", "sonda_avisada", "sonda", "cierre_sonado", "sonada", "bat_sonada", "bat_cierre_sonado", "bat_falla_sonada", "diez_sonada", "avisadas", "falla_sonada", "aviso"})
        self.assertEqual(set(prev), {"id", "abierta", "episodio", "candidato", "desde", "t0", "igual", "vistas", "cerrando", "cerrando_visto", "activas",
                                     "tapadas", "sembrar", "lector_visto", "declarada", "floja", "desde_frase", "sonada",
                                     "callada", "sonda_avisada", "sonda", "sin_dato_desde", "lee_desde", "falla_sonada", "aviso", "otra_desde", "cierre_sonado",
                                     "avisadas", "bat_sonada", "bat_cierre_sonado", "bat_falla_sonada", "diez_sonada"})
        json.dumps([out, prev])                                             # se publica y se guarda como JSON


ESTADOS = ("arranque", "desconocida", "abierta", "abriendo", "falla")          # y sin conocer: el agua puede estar abierta
LUZ, SIN_LUZ, CRITICA = ("red", {"estado": "presente"}), ("red", {"estado": "ausente"}), ("bateria", {"estado": "critica"})
FUGA = {"bloqueo_fuga": True}


class FugaPrimeroYAguaAbierta(unittest.TestCase):                             # TC-VIG-A10 · P50, reglas (i), (j) y (k)
    CAUSAS = {1: (CERRADA, sonda(1, "abierta"), sonda(2, "abierta")), 2: (CERRADA, sonda(1, "abierta")), 3: (CERRADA, VREF),
              4: (ABIERTA, VREF), 5: (CERRADA, ("evento", {"tipo": "falla_adc"})), 6: (ABIERTA, ("evento", {"tipo": "falla_adc"})),
              8: (CRITICA, SIN_LUZ), 9: (("nivel_invalido", {"v": True}),)}

    def lineas(self, h):
        """(fila, agua_abierta, segundo) de cada frase nueva."""
        out, ep = [], 0
        for s in h.salidas:
            if s["episodio"] != ep:
                out.append((s["id"], s["agua_abierta"], s["t"]))
            ep = s["episodio"]
        return out

    def test_la_fuga_gana_a_cada_una_de_las_otras(self):
        for fila, msjs in self.CAUSAS.items():
            self.assertEqual(sale(*msjs), fila)
            for por in ("fuga", "sondas", "ninguno"):
                self.assertEqual(sale(*msjs, valv("cerrada", por, **FUGA)), 7, (fila, por))

    def test_la_fuga_no_la_tapa_una_sonda_que_alterna(self):
        h = Reinicio()
        h.llega(CERRADA, sonda(2, "mojada"), valv("cerrada", "fuga", **FUGA))
        for k in range(40):
            h.llega(sonda(1, "abierta" if k % 2 else "seca"), segundos=5)
        self.assertEqual(h.ids(), [7])

    def test_cada_fila_con_cada_estado_de_la_valvula(self):
        for fila, msjs in {**self.CAUSAS, 7: ()}.items():
            mas = FUGA if fila == 7 else {}
            for val in (*ESTADOS, None):
                out = publica(estado(*msjs, *([valv(val, "ninguno", **mas)] if val else [("valvula/state", mas)])))
                self.assertEqual((out["id"], out["agua_abierta"]), (fila, fila in (1, 3, 5, 7, 8)), (fila, val))
                self.assertEqual("puede estar abierta" in out["frase"], fila in (1, 3, 5, 7, 8))
                self.assertNotIn("mantengo el agua cerrada", out["frase"])
            out = publica(estado(*msjs, valv("cerrada", "ninguno", **mas)))
            self.assertEqual((out["id"], out["agua_abierta"], out["frase"]), (fila, False, TABLA[fila]["frase"]))

    def test_en_cerrando_la_5_y_la_8_valen_y_la_1_3_y_7_esperan(self):
        for fila in (2, 4, 5, 6, 8, 9):
            out = publica(estado(*self.CAUSAS[fila], valv("cerrando", "orden")))
            self.assertEqual((out["id"], out["agua_abierta"]), (fila, False), fila)
        for fila in (1, 3):
            self.assertIsNone(publica(estado(*self.CAUSAS[fila], valv("cerrando", "orden")), hasta=fv.TOPE_S))

    def test_fuga_con_el_motor_cerrando(self):
        for dura in (8, 30, 40, 44):
            for fin, ab in (("cerrada", False), ("falla", True)):
                h = Reinicio()
                h.llega(valv("abierta", "ninguno", bloqueo_fuga=False), segundos=100)
                h.llega(valv("cerrando", "fuga", **FUGA), segundos=dura)
                self.assertEqual(self.lineas(h), [], dura)
                h.llega(valv(fin, "fuga", **FUGA), segundos=100)
                ((fila, abierta, t),) = self.lineas(h)
                self.assertEqual((fila, abierta), (7, ab), dura)
                self.assertLessEqual(t - 100 - dura, 60)
        h = Reinicio()
        h.llega(valv("cerrando", "fuga", **FUGA), segundos=60)               # el motor no termina: a los 45 s se dice
        h.llega(valv("cerrada", "fuga", **FUGA), segundos=60)
        self.assertEqual(self.lineas(h), [(7, True, 45), (7, False, 72)])

    def test_los_45_s_cuentan_desde_que_entro_en_cerrando(self):
        h = Reinicio()
        for k in range(8):                                                   # otras causas cambian desde 40 s antes
            h.llega(sonda(1, "abierta" if k % 2 == 0 else "seca"), valv("abierta", "ninguno", bloqueo_fuga=False), segundos=5)
        h.llega(valv("cerrando", "fuga", **FUGA), segundos=20)
        h.llega(valv("cerrada", "fuga", **FUGA), segundos=60)
        self.assertEqual([x[:2] for x in self.lineas(h) if x[0] == 7], [(7, False)])

    def test_la_valvula_cambia_con_la_frase_puesta(self):
        h = Reinicio()
        h.llega(valv("cerrada", "fuga", **FUGA), segundos=60)
        h.llega(valv("abierta", "ninguno", **FUGA), segundos=60)              # la palanca
        h.llega(valv("abierta", "ninguno", **FUGA), segundos=60)              # republicación
        h.llega(valv("cerrada", "fuga", **FUGA), segundos=60)
        self.assertEqual([x[:2] for x in self.lineas(h)], [(7, False), (7, True), (7, False)])

    def test_la_bateria_hasta_que_el_nodo_reabra(self):
        h = Reinicio()
        h.llega(vis(), CRITICA, SIN_LUZ, valv("cerrada", "bateria"), segundos=60)
        h.llega(LUZ, segundos=600)
        h.llega(("bateria", {"estado": "ok"}), segundos=60)                   # sigue cerrada: el nodo reabre solo (V23)
        self.assertEqual(h.ids(), [8])
        h.llega(valv("abriendo", "ninguno"), valv("abierta", "ninguno"), segundos=60)
        self.assertEqual(h.ids(), [8, None])

    def test_la_bateria_termina_si_la_valvula_ya_no_esta_cerrada(self):
        for val in ("abierta", "falla"):
            h = Reinicio()
            h.llega(CRITICA, SIN_LUZ, valv("cerrada", "bateria"), segundos=60)
            h.llega(valv(val, "bateria"), segundos=60)
            h.llega(LUZ, segundos=60)
            self.assertEqual([x[:2] for x in self.lineas(h)], [(8, False), (8, True), (None, False)], val)

    def test_ciego_implica_casa_cerrada_antes_de_config_state(self):          # regla (k)
        ciego = vis("falla", ciego=True)
        self.assertEqual(sale(ciego), 3)
        self.assertEqual(sale(vis("falla", "falla", True)), 5)
        self.assertEqual(sale(vis(ciego=True), sonda(1, "abierta"), sonda(2, "abierta")), 1)

    def test_el_tope_usa_la_casa_y_la_valvula_de_ese_momento(self):          # regla (i)
        h = Reinicio()
        h.llega(CERRADA, valv("cerrada", "orden"), sonda(1, "abierta"), sonda(2, "abierta"))
        for k in range(12):
            h.llega(sonda(2, "seca" if k % 2 == 0 else "abierta"), segundos=4)
            if k == 8:
                h.llega(ABIERTA, valv("abierta", "ninguno"), sonda(2, "seca"))   # la 1 se vio hace un momento y ya no es cierta
        self.assertEqual({x[0] for x in self.lineas(h)}, {12})
        h = Reinicio()
        h.llega(CERRADA, valv("cerrada", "orden"))
        for k in range(12):
            h.llega(sonda(1, "abierta"), sonda(2, "seca" if k % 2 else "abierta"), *([valv("abierta", "ninguno")] if k == 10 else []), segundos=4)
        self.assertEqual([x[:2] for x in self.lineas(h)], [(1, True)])

    def test_el_tope_no_saca_una_causa_que_termino_hace_mas_de_15_s(self):
        h = Reinicio()
        h.llega(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), valv("cerrada", "orden"), segundos=5)
        h.llega(sonda(2, "seca"), segundos=3)
        for k in range(20):
            h.llega(sonda(1, "seca" if k % 2 == 0 else "abierta"), segundos=4)
        self.assertEqual({x[0] for x in self.lineas(h)}, {2})
        self.assertLessEqual(self.lineas(h)[0][2], 60)

    def test_el_tope_nunca_saca_el_fin_ni_la_10_con_el_agua_abierta(self):
        h = Reinicio()
        for k in range(30):
            h.llega(CERRADA, valv("cerrada" if k % 2 == 0 else "abierta", "sondas"), segundos=5)
            for s in h.salidas:
                if s["id"] == 10 and s["t"] >= h.t - 5:
                    self.assertEqual(h.e["valvula"], "cerrada")
        self.assertEqual(set(h.ids()), {10})

    def test_el_tope_no_saca_una_causa_de_la_otra_casa(self):
        h = Reinicio()
        for k in range(20):                                                  # hasta los 40 s la 1 y la 2; después se abre la casa
            casa = (CERRADA, valv("cerrada", "orden"), sonda(1, "abierta"), sonda(2, "seca" if k % 2 else "abierta")) if k < 10 else (
                ABIERTA, valv("abierta", "ninguno"), sonda(2, "seca"), sonda(1, "abierta" if k % 2 else "seca"))
            h.llega(*casa, segundos=4)
        self.assertEqual(h.ids()[0], 2)
        h = Reinicio()
        for k in range(20):                                                  # lo mismo con la 6 y la 9 al cerrar la casa
            lector = "falla" if k < 10 and k % 2 else "ok"
            h.llega(ABIERTA if k < 10 else CERRADA, vis("ok", lector), ("nivel_invalido", {"v": k % 2 == 0}), segundos=4)
        self.assertEqual(h.ids()[0], 9)

    def test_cerrando_otra_vez_empieza_a_contar_de_nuevo(self):
        h = Reinicio()
        h.llega(valv("cerrando", "orden", bloqueo_fuga=False), segundos=10)
        h.llega(valv("abierta", "ninguno", bloqueo_fuga=False), segundos=20)
        h.llega(valv("cerrando", "fuga", **FUGA), segundos=30)
        self.assertEqual(h.ids(), [])

    def test_un_reintento_del_cierre_no_alarga_la_espera(self):
        for paso in ("falla", "desconocida"):
            h = Reinicio()
            h.llega(valv("cerrando", "fuga", **FUGA), segundos=30)
            h.llega(valv(paso, "fuga", **FUGA), segundos=1)
            h.llega(valv("cerrando", "fuga", **FUGA), segundos=29)
            self.assertEqual(h.ids(), [7], paso)

    def test_un_cerrando_seguido_no_reinicia_la_espera(self):     # C-1: cuenta la última vez que se vio, no la primera
        h = Reinicio()
        h.llega(valv("cerrando", "orden", bloqueo_fuga=False), segundos=60)
        h.salidas.clear()
        h.llega(valv("cerrando", "fuga", **FUGA), segundos=20)
        self.assertEqual([s["id"] for s in h.salidas], [7])

    def test_una_falla_vieja_no_deja_vencida_la_espera(self):
        for paso in ("falla", "desconocida"):
            h = Reinicio()
            h.llega(valv("cerrando", "orden", bloqueo_fuga=False), segundos=30)
            h.llega(valv(paso, "ninguno", bloqueo_fuga=False), segundos=600)
            h.salidas.clear()
            h.llega(valv("cerrando", "fuga", **FUGA), segundos=30)
            h.llega(valv("cerrada", "fuga", **FUGA), segundos=30)
            self.assertEqual([(s["id"], s["agua_abierta"]) for s in h.salidas], [(7, False)], paso)

    def test_la_bateria_con_el_motor_cerrando_y_la_luz_de_vuelta(self):
        self.assertEqual(sale(LUZ, valv("cerrando", "bateria")), 8)

    def test_reinicio_con_la_frase_de_agua_abierta(self):
        h = Reinicio()
        h.llega(valv("falla", "fuga", **FUGA), segundos=60)
        n = len(h.salidas)
        h.reinicia()
        h.pasa(60)
        self.assertEqual(len(h.salidas), n)                                  # no se repite
        viejo = {k: v for k, v in h.frase.items() if k != "agua_abierta"}
        self.assertFalse(fv.previo_desde_retenido(viejo)["abierta"])          # retenido de una versión anterior: se corrige


class ListaDeLaTablet(unittest.TestCase):                                     # TC-VIG-A13 · P55, regla (l)
    FUGA = ("valvula/state", {"estado": "cerrada", "cerrada_por": "fuga", **FUGA})
    SIN_FUGA = ("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno", "bloqueo_fuga": False})

    def con_fuga(self, *mas):
        h = Reinicio()
        h.llega(CERRADA, self.FUGA, segundos=60)
        self.assertEqual((h.frase["id"], h.frase["tapadas"]), (7, []))         # la 10 (cerrada_por=fuga) no va en la lista
        if mas:
            h.llega(*mas, segundos=20)
        return h

    def textos(self, *filas):
        return [TABLA[f]["lista"] for f in filas]

    def test_cada_causa_con_la_fuga(self):
        for f, mensajes in FugaPrimeroYAguaAbierta.CAUSAS.items():
            for antes in (False, True):                                       # la otra causa, después o antes de la fuga
                h = Reinicio()
                h.llega(*((*mensajes, self.FUGA) if antes else (CERRADA, self.FUGA)), segundos=60)
                h.llega(*mensajes, segundos=60)
                self.assertEqual((h.frase["id"], h.frase["tapadas"]), (7, self.textos(f)), (f, antes))
                self.assertEqual(h.ids(), [7])                                # una sola frase: Telegram no se entera

    def test_varias_en_orden_y_sin_repetir(self):
        h = self.con_fuga(("nivel_invalido", {"v": True}), CRITICA, SIN_LUZ, VREF, sonda(1, "abierta"))
        self.assertEqual(h.frase["tapadas"], self.textos(2, 3, 8, 9))
        h.llega(sonda(2, "corto"), segundos=20)
        self.assertEqual(h.frase["tapadas"], self.textos(1, 3, 8, 9))         # la 1 ya dice lo de la 2
        h.llega(("visibilidad", {"vref": "falla", "lector": "falla", "ciego": True}), segundos=20)
        self.assertEqual(h.frase["tapadas"], self.textos(1, 5, 8))            # la 5 ya dice lo de la 9
        self.assertEqual(h.ids(), [7])

    def test_la_primera_frase_de_la_fuga_ya_trae_la_lista(self):
        h = Reinicio()
        h.llega(CERRADA, sonda(1, "abierta"), self.FUGA, segundos=60)
        self.assertEqual([(s["id"], s["tapadas"]) for s in h.salidas], [(7, self.textos(2))])

    def test_la_referencia_no_calla_al_lector(self):                          # sin `lector`=falla, `causas` solo da la 3 o la 4
        for casa, ref, lec in ((CERRADA, 3, 5), (ABIERTA, 4, 6)):
            for orden in (1, -1):
                h = Reinicio()
                h.llega(casa, self.FUGA, *(VREF, ("evento", {"tipo": "falla_adc"}))[::orden], segundos=60)
                self.assertEqual(h.frase["tapadas"], self.textos(lec))
                h.reinicia()
                h.pasa(60)
                self.assertEqual(h.frase["tapadas"], self.textos(lec))
                n = len(h.salidas)
                for _ in range(10):                                           # el nivel va y viene: la lista no parpadea
                    h.llega(("nivel", {"valido": True}), segundos=5)
                    h.llega(("evento", {"tipo": "falla_adc"}), segundos=5)
                self.assertTrue(all(s["tapadas"] == self.textos(lec) for s in h.salidas[n:]))
                h.llega(("nivel", {"valido": True}), segundos=60)
                self.assertEqual((h.frase["tapadas"], h.ids()), (self.textos(ref), [7]))

    def test_el_nivel_no_se_repite_con_el_lector_caido(self):
        for casa, fila in ((CERRADA, 5), (ABIERTA, 6)):
            h = Reinicio()
            h.llega(casa, self.FUGA, ("evento", {"tipo": "falla_adc"}), ("nivel_invalido", {"v": True}), segundos=60)
            self.assertEqual((h.frase["id"], h.frase["tapadas"]), (7, self.textos(fila)))

    def test_entra_en_un_minuto_y_sale_a_los_15_s(self):
        h = self.con_fuga()
        n, t = len(h.salidas), h.t
        h.llega(sonda(1, "abierta"), segundos=60)
        self.assertEqual([(s["tapadas"], s["episodio"]) for s in h.salidas[n:]], [(self.textos(2), h.salidas[0]["episodio"])])
        self.assertLessEqual(h.salidas[-1]["t"] - t, 60)
        t = h.t
        h.llega(sonda(1, "seca"), segundos=60)
        self.assertEqual((h.salidas[-1]["tapadas"], h.salidas[-1]["t"] - t, len(h.salidas)), ([], fv.VISTA_S, n + 2))

    def test_un_cable_flojo_no_parpadea(self):
        for paso in (1, 5, 10):
            h = self.con_fuga(sonda(1, "abierta"))
            n = len(h.salidas)
            for _ in range(30):
                h.llega(sonda(1, "seca"), segundos=paso)
                h.llega(sonda(1, "abierta"), segundos=paso)
            self.assertEqual(len(h.salidas), n, paso)

    def test_vacia_con_otra_frase_o_sin_ninguna(self):
        h = Reinicio()
        h.llega(CERRADA, sonda(1, "abierta"), sonda(2, "abierta"), VREF, segundos=60)
        self.assertEqual((h.frase["id"], h.frase["tapadas"]), (1, []))        # sin fuga: la 1 tapa a la 3 y no hay lista
        h.llega(self.FUGA, segundos=60)
        self.assertEqual((h.frase["id"], h.frase["tapadas"]), (7, self.textos(1, 3)))
        h.llega(self.SIN_FUGA, segundos=60)
        self.assertEqual((h.frase["id"], h.frase["tapadas"]), (1, []))
        self.assertTrue(all(s["tapadas"] == [] for s in h.salidas if s["id"] != 7))

    def test_la_casa_que_cambia_no_deja_la_causa_de_la_otra(self):
        h = self.con_fuga(sonda(1, "abierta"), sonda(2, "abierta"), VREF)
        self.assertEqual(h.frase["tapadas"], self.textos(1, 3))
        h.llega(ABIERTA, segundos=1)
        self.assertEqual(h.frase["tapadas"], self.textos(12, 4))              # al momento, sin esperar los 15 s
        h.llega(CERRADA, segundos=1)
        self.assertEqual(h.frase["tapadas"], self.textos(1, 3))
        self.assertEqual(h.ids(), [7])

    def test_ciego_dice_que_la_casa_esta_cerrada(self):                       # regla (k)
        h = Reinicio()
        h.llega(("visibilidad", {"vref": "falla", "lector": "ok", "ciego": True}), sonda(1, "abierta"), sonda(2, "abierta"),
                self.FUGA, segundos=60)
        self.assertEqual(h.frase["tapadas"], self.textos(1, 3))
        h.prev["vistas"][6] = h.t
        h.pasa(2)
        self.assertEqual(h.frase["tapadas"], self.textos(1, 3))               # la 6 es de casa abierta

    def test_el_reinicio_del_hub_no_la_vacia(self):
        for primero in (True, False):
            for orden in (1, -1):
                h = self.con_fuga(sonda(1, "abierta"), sonda(2, "abierta"), VREF, CRITICA, SIN_LUZ, ("nivel_invalido", {"v": True}))
                n, t = len(h.salidas), h.t
                h.reinicia(primero, orden)
                h.pasa(60)
                self.assertEqual(len(h.salidas), n, (primero, orden))
                # los retenidos llegan 5 s después: la lista aguanta
                h.e, h.prev = fv.estado_desde_retenido(fv.vacio(), h.frase), fv.previo_desde_retenido(h.frase)
                h.pasa(5)
                self.assertEqual(len(h.salidas), n)
                h.llega(*h.ret.items(), segundos=60)
                self.assertEqual(len(h.salidas), n)

    def test_lo_que_termino_con_el_hub_apagado_sale_de_la_lista(self):
        h = self.con_fuga(sonda(1, "abierta"))
        h.ret["fuga/1"] = {"estado": "seca"}
        h.reinicia()
        t = h.t
        h.pasa(60)
        self.assertEqual((h.frase["tapadas"], h.salidas[-1]["t"] - t, h.ids()), ([], fv.VISTA_S + 1, [7]))

    def test_retenido_sin_lista_o_roto(self):
        h = self.con_fuga(sonda(1, "abierta"))
        for malo in (None, "x", 5, {"a": 1}, [1, None, {"b": 2}], ["otro texto"]):
            h.frase = {**h.frase, "tapadas": malo}
            h.reinicia()
            self.assertTrue(all(isinstance(x, str) for x in h.prev["tapadas"]), malo)
            h.pasa(20)
            self.assertEqual(h.frase["tapadas"], self.textos(2), malo)
        h.frase.pop("tapadas")                                                # un hub de la versión anterior
        h.reinicia()
        h.pasa(20)
        self.assertEqual((h.frase["tapadas"], h.ids()), (self.textos(2), [7]))


class MenoresU18(unittest.TestCase):
    VREF = ("evento", {"tipo": "falla_vref"})

    def caida(self):
        """Casa cerrada, referencia caída y el agua cerrada; sin `visibilidad` (frase 3)."""
        return (CERRADA, valv("cerrada", "orden"), self.VREF)

    def test_n1_la_casa_abierta_que_llega_despues_deshace_el_fin(self):
        for tarde in (ABIERTA, ("evento", {"tipo": "casa_cerrada", "v": False})):
            self.assertEqual(sale(*self.caida(), valv("abierta", "ninguno"), tarde), 4, tarde)
            self.assertEqual(sale(*self.caida(), valv("abierta", "ninguno"), ("nivel", {"valido": False}), tarde), 4)

    def test_n1_deshacer_el_fin_no_borra_una_falla_mas_nueva(self):
        base = (CERRADA, valv("cerrada", "remoto"), valv("abierta", "ninguno"), self.VREF)
        for tarde in (ABIERTA, ("evento", {"tipo": "movimiento_manual"})):
            e = estado(*base, tarde)
            self.assertTrue(e["vref"], tarde)
        self.assertEqual(sale(*base, ABIERTA), 4)

    def test_n1_el_fin_de_verdad_sigue_saliendo(self):
        self.assertIsNone(sale(*self.caida(), valv("abierta", "ninguno")))
        self.assertIsNone(sale(*self.caida(), valv("abriendo", "ninguno"), ABIERTA))     # el motor sí lo prueba

    def test_n1_un_minuto_despues_abrir_la_casa_ya_no_revive(self):
        nivel = ("nivel", {"valido": False})
        self.assertIsNone(sale(*self.caida(), valv("abierta", "ninguno"), nivel, nivel, ABIERTA))

    def test_n3_declarada_solo_si_el_nodo_lo_dice_ahora(self):
        e = estado(CERRADA, valv("cerrada", "orden"), self.VREF)
        out, prev = None, None
        for t in range(20):
            o, prev = fv.evaluar(e, prev, t)
            out = o or out
        self.assertEqual((out["id"], out["declarada"]), (3, False))
        ep = out["episodio"]
        for vis, si in (("falla", True), ("sin_dato", False)):
            e = fv.aplicar(e, "visibilidad", {"vref": vis, "lector": "ok", "ciego": False})
            out, prev = fv.evaluar(e, prev, 30)
            self.assertEqual((out["id"], out["declarada"], out["episodio"]), (3, si, ep), vis)    # sin otro Telegram
            self.assertEqual(fv.previo_desde_retenido(out)["declarada"], si)
            self.assertEqual(fv.evaluar(e, prev, 31)[0], None)

    def test_n5_el_evento_atrasado_se_cura_con_la_siguiente_visibilidad(self):
        ok = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False})
        atrasado = ("evento", {"tipo": "falla_vref", "edad_s": 0})
        self.assertEqual(sale(CERRADA, ok, atrasado), 3)          # puede ser un firmware sin el tópico: se avisa
        self.assertIsNone(sale(CERRADA, ok, atrasado, ok))


class Decisiones22Dic(unittest.TestCase):
    def corre(self, e, previo, desde, hasta):
        salidas = []
        for t in range(desde, hasta):
            o, previo = fv.evaluar(e, previo, t)
            salidas += [o] if o else []
        return salidas, previo

    def test_la_sonda_floja_solo_suena_una_vez_por_hora(self):
        mala, bien = estado(ABIERTA, sonda(3, "abierta")), estado(ABIERTA, sonda(3, "seca"))
        s, p = self.corre(mala, None, 100, 130)
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (2, False))
        primera = s[-1]["episodio"]
        s, p = self.corre(bien, p, 130, 160)
        self.assertEqual((s[-1]["id"], s[-1]["sonda_avisada"]), (None, primera))
        p = fv.previo_desde_retenido(s[-1])                       # reinicio del hub: la hora no se pierde
        s, p = self.corre(mala, p, 160, 200)
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (2, True))
        s, p = self.corre(bien, p, 200, 240)
        s, p = self.corre(mala, p, 3800, 3840)                    # pasada la hora, vuelve a sonar
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (2, False))

    def test_una_causa_mas_grave_nunca_se_calla(self):
        s, p = self.corre(estado(CERRADA, sonda(3, "abierta")), None, 100, 130)
        s, p = self.corre(estado(CERRADA, sonda(3, "seca")), p, 130, 160)
        s, p = self.corre(estado(CERRADA, sonda(3, "abierta"), sonda(4, "abierta")), p, 160, 200)
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (1, False))
        s, p = self.corre(estado(CERRADA, sonda(3, "abierta"), sonda(4, "seca")), p, 200, 240)
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (2, True))      # una vez por hora: la 1 no reinicia la hora de la 2

    MALA = (CERRADA, sonda(3, "abierta"), sonda(5, "seca"))

    def floja(self, casa=ABIERTA):
        """La sonda 3 falla, suena, se arregla; devuelve (previo, hora del último segundo)."""
        _, p = self.corre(estado(casa, sonda(3, "abierta")), None, 100, 130)
        _, p = self.corre(estado(casa, sonda(3, "seca")), p, 130, 160)
        return p

    def test_otra_sonda_o_varias_nunca_se_callan(self):
        for caida in ((sonda(5, "abierta"),), tuple(sonda(n, "abierta") for n in range(1, 9))):
            s, _ = self.corre(estado(ABIERTA, *caida), self.floja(), 180, 220)
            self.assertFalse(s[-1]["callada"], caida)

    def test_callada_que_sigue_al_cumplirse_la_hora_suena(self):
        mala = estado(ABIERTA, sonda(3, "abierta"))
        s, p = self.corre(mala, self.floja(), 180, 220)
        self.assertTrue(s[-1]["callada"])
        ep = s[-1]["episodio"]
        s, p = self.corre(mala, p, 220, 3800)
        self.assertEqual([(x["id"], x["callada"]) for x in s], [(2, False)])
        self.assertGreater(s[-1]["episodio"], ep)
        s, p = self.corre(mala, p, 3800, 3900)
        self.assertEqual(s, [])

    def test_callada_y_despues_caen_las_demas_suena_en_el_acto(self):
        s, p = self.corre(estado(ABIERTA, sonda(3, "abierta")), self.floja(), 180, 220)
        self.assertTrue(s[-1]["callada"])
        todas = estado(ABIERTA, *(sonda(n, "abierta") for n in range(1, 9)))
        s, p = self.corre(todas, p, 220, 300)
        self.assertEqual([(x["id"], x["callada"]) for x in s], [(12, False)])
        self.assertLess(s[-1]["t"], 220 + 60)

    def test_un_cierre_nuevo_despues_de_una_callada_suena(self):
        s, p = self.corre(estado(ABIERTA, sonda(3, "abierta")), self.floja(), 180, 220)
        cierre = (ABIERTA, valv("cerrada", "sondas"), ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False}))
        s, p = self.corre(estado(*cierre, sonda(3, "seca"), sonda(4, "seca")), p, 220, 300)
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (11, False))

    def test_si_el_reloj_retrocede_no_se_calla(self):
        p = self.floja()
        s, _ = self.corre(estado(ABIERTA, sonda(3, "abierta")), p, 20, 60)
        self.assertEqual((s[-1]["id"], s[-1]["callada"]), (2, False))

    def test_la_vuelta_11_y_2_con_el_agua_cerrada_no_suena_cada_vez(self):
        base = (CERRADA, valv("cerrada", "sondas"), ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False}))
        bien, mala = estado(*base, sonda(3, "seca")), estado(*base, sonda(3, "abierta"))
        p, suenan = None, []
        for k in range(8):
            s, p = self.corre(mala if k % 2 == 0 else bien, p, 100 + k * 30, 130 + k * 30)
            suenan += [x["id"] for x in s if not x["callada"]]
        self.assertEqual(suenan, [13])                            # la 11 espera 10 min seguidos (Rafael, 26-dic)

    VIS = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False})

    def test_un_episodio_retenido_disparatado_no_se_arrastra(self):
        for malo, sigue in ((10 ** 30, False), (10 ** 13, False), (9 * 10 ** 12, True)):
            p = fv.previo_desde_retenido({"id": None, "episodio": malo, "agua_abierta": False})
            s, _ = self.corre(estado(ABIERTA, sonda(3, "abierta")), p, 100, 130)
            self.assertEqual(s[-1]["episodio"] > malo, sigue, malo)
            self.assertEqual(s[-1]["id"], 2)

    def test_un_cierre_que_no_ha_sonado_no_se_calla_con_la_13(self):
        p = self.floja()
        cerrando = estado(CERRADA, valv("cerrando", "sondas"), self.VIS, sonda(3, "abierta"), sonda(5, "abierta"))
        s, p = self.corre(cerrando, p, 170, 180)                 # la 1 todavía espera a la válvula
        queda_una = estado(CERRADA, valv("cerrada", "sondas"), self.VIS, sonda(3, "abierta"), sonda(5, "seca"))
        s, p = self.corre(queda_una, p, 180, 240)
        self.assertEqual([(x["id"], x["callada"]) for x in s if x["id"]][-1], (13, False))

    def test_dos_sondas_con_el_agua_cerrada_y_la_casa_abierta_no_dice_solo_aviso(self):
        e = estado(ABIERTA, valv("cerrada", "sondas"), self.VIS, sonda(3, "abierta"), sonda(5, "abierta"))
        s, _ = self.corre(e, None, 100, 200)
        self.assertEqual({x["id"] for x in s}, {1})

    def test_sin_saber_la_casa_no_sale_la_12(self):
        e = estado(sonda(3, "abierta"), sonda(5, "abierta"))
        s, _ = self.corre(e, None, 100, 200)
        self.assertNotIn(12, {x["id"] for x in s})
        self.assertTrue(s)

    def test_por_el_tope_no_sale_la_2_con_el_agua_cerrada_por_las_sondas(self):
        e = estado(CERRADA, valv("cerrada", "sondas"), self.VIS, sonda(3, "abierta"), sonda(5, "seca"))
        self.assertEqual(fv._la_mas_grave_vista({2: 0, 12: 0, 13: 0}, e), 13)

    def test_la_11_aguanta_un_sin_dato_de_menos_de_un_minuto(self):
        def vis(x):
            return ("visibilidad", {"vref": x, "lector": x, "ciego": False})
        base = (CERRADA, valv("cerrada", "sondas"), sonda(1, "seca"), sonda(2, "seca"))
        s, p = self.corre(estado(*base, vis("ok")), None, 0, 30)
        self.assertEqual(s[-1]["id"], 11)
        s, q = self.corre(estado(*base, vis("sin_dato")), p, 30, 30 + fv.SIN_DATO_S - 1)
        self.assertEqual([x["id"] for x in s if x["id"] != 11], [])
        s, q = self.corre(estado(*base, vis("ok")), q, 90, 130)
        self.assertEqual([x for x in s if x["episodio"] != q["episodio"]], [])
        s, _ = self.corre(estado(*base, vis("sin_dato")), p, 30, 120)     # si dura más, sale la 10
        self.assertEqual(s[-1]["id"], 10)


class ParpadeoLento(unittest.TestCase):
    """H-113: una falla que va y viene despacio no llena el teléfono; lo que es noticia sigue sonando."""
    VIS = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False})
    CIERRE = (CERRADA, valv("cerrada", "sondas"), VIS)
    DOS = (sonda(2, "abierta"), sonda(7, "abierta"))
    BIEN = (sonda(2, "seca"), sonda(7, "seca"))

    def tramos(self, *tramos, previo=None, t=100):
        """Corre [(estado, segundos)…]; devuelve ([(id, agua_abierta, t) de lo que suena], previo, t)."""
        suena = []
        for e, dura in tramos:
            for t in range(t, t + dura):
                o, previo = fv.evaluar(e, previo, t)
                if o and o["id"] and not o["callada"] and o["episodio"] == int(t * 1000):
                    suena.append((o["id"], o["agua_abierta"], t))
            t += 1
        return suena, previo, t

    def test_ninguna_pareja_suena_mas_de_unas_pocas_veces_por_hora(self):
        ref = ("visibilidad", {"vref": "falla", "lector": "ok", "ciego": True})
        lec = ("visibilidad", {"vref": "ok", "lector": "falla", "ciego": True})
        una = (sonda(2, "abierta"), sonda(7, "seca"))
        parejas = {
            "1 y 11": ((*self.CIERRE, *self.DOS), (*self.CIERRE, *self.BIEN)),
            "3 y 11": ((*self.CIERRE, *self.BIEN, ref), (*self.CIERRE, *self.BIEN)),
            "5 y 11": ((*self.CIERRE, *self.BIEN, lec), (*self.CIERRE, *self.BIEN)),
            "3 y 5": ((*self.CIERRE, *self.BIEN, ref), (*self.CIERRE, *self.BIEN, lec)),
            "1 y 13": ((*self.CIERRE, *self.DOS), (*self.CIERRE, *una)),
            "1 y fin, cerrada por orden": ((CERRADA, valv("cerrada", "orden"), *self.DOS), (CERRADA, valv("cerrada", "orden"), *self.BIEN)),
            "1 y fin, abierta con la palanca": ((CERRADA, valv("abierta", "ninguno"), *self.DOS), (CERRADA, valv("abierta", "ninguno"), *self.BIEN)),
            "1 y 2, abierta con la palanca": ((CERRADA, valv("abierta", "ninguno"), *self.DOS), (CERRADA, valv("abierta", "ninguno"), *una)),
            "1 y 2, válvula trabada": ((CERRADA, valv("falla", "sondas"), *self.DOS), (CERRADA, valv("falla", "sondas"), *una)),
            "12 y 2": ((ABIERTA, *self.DOS), (ABIERTA, *una)),
            "12 y fin": ((ABIERTA, *self.DOS), (ABIERTA, *self.BIEN)),
            "4 y fin": ((ABIERTA, *self.BIEN, ref), (ABIERTA, *self.BIEN, self.VIS)),
            "9 y fin": ((ABIERTA, ("nivel_invalido", {"v": True})), (ABIERTA, ("nivel_invalido", {"v": False}))),
        }
        for nombre, (mal, bien) in parejas.items():
            for a, b in ((15, 20), (30, 30), (30, 90), (300, 300)):
                with self.subTest(nombre, mal=a, bien=b):
                    suena, _, _ = self.tramos(*[(estado(*mal), a), (estado(*bien), b)] * (3 * 3600 // (a + b)))
                    self.assertTrue(suena)
                    for t0 in {t for _, _, t in suena}:
                        self.assertLessEqual(sum(t0 <= t < t0 + 3600 for _, _, t in suena), 4, suena)

    def test_tres_causas_que_se_turnan_tampoco_llenan_el_telefono(self):
        ref = ("visibilidad", {"vref": "falla", "lector": "ok", "ciego": True})
        for valvula in (valv("cerrada", "sondas"), valv("cerrada", "orden"), valv("abierta", "ninguno"), valv("falla", "sondas")):
            base = (CERRADA, valvula, self.VIS)
            vuelta = [estado(*base, *self.DOS), estado(*base, sonda(2, "abierta"), sonda(7, "seca")), estado(*base, *self.BIEN, ref),
                      estado(*base, *self.BIEN)]
            suena, _, _ = self.tramos(*[(e, 30) for e in vuelta] * 90)
            for i in {(i, ab) for i, ab, _ in suena}:             # cada frase, dos veces por hora como mucho
                ts = [t for *x, t in suena if tuple(x) == i]
                self.assertLessEqual(max(sum(a <= b < a + 3600 for b in ts) for a in ts), 2, (valvula, i))

    def test_dos_sondas_flojas_que_se_turnan(self):
        a, b, nada = (estado(ABIERTA, sonda(2, x), sonda(7, y)) for x, y in (("abierta", "seca"), ("seca", "abierta"), ("seca", "seca")))
        suena, _, _ = self.tramos(*[(a, 30), (nada, 30), (b, 30), (nada, 30)] * 29)
        self.assertEqual([i for i, _, _ in suena], [2, 2])        # una vez por cada sonda

    def test_dos_sondas_que_se_turnan_sin_pausa_y_una_tercera_nueva_si_suena(self):
        def una(n):
            return estado(ABIERTA, *(sonda(i, "abierta" if i == n else "seca") for i in (2, 5, 7)))
        nada = una(0)
        ida = [(una(2), 30), (nada, 30), (una(7), 30), (nada, 30)]
        suena, p, t = self.tramos(*ida, *[(una(2), 30), (una(7), 30)] * 25)
        self.assertEqual([i for i, _, _ in suena], [2, 2])
        suena, _, _ = self.tramos((una(2), 30), (una(5), 30), previo=p, t=t)
        self.assertEqual([i for i, _, _ in suena], [2])

    def test_callada_que_se_queda_suena_al_cumplirse_la_hora(self):
        mal, bien = estado(*self.CIERRE, *self.DOS), estado(*self.CIERRE, *self.BIEN)
        suena, _, _ = self.tramos((mal, 30), (bien, 30), (mal, 4000))
        self.assertEqual([i for i, _, _ in suena], [1, 1])
        self.assertEqual(suena[1][2] - suena[0][2], 3600)

    def test_un_cierre_nuevo_suena_aunque_no_haya_pasado_la_hora(self):
        mal, bien = estado(*self.CIERRE, *self.DOS), estado(*self.CIERRE, *self.BIEN)
        reabrio = estado(CERRADA, valv("abierta", "ninguno"), self.VIS, *self.BIEN)
        suena, _, _ = self.tramos((mal, 30), (bien, 30), (mal, 30), (bien, 30), (reabrio, 60), (mal, 30), (bien, 30))
        self.assertEqual([i for i, _, _ in suena], [1, 1])

    def test_una_mas_grave_suena_y_despues_la_menor_espera_su_hora(self):
        una = estado(ABIERTA, sonda(2, "abierta"), sonda(7, "seca"))
        suena, _, _ = self.tramos((una, 30), (estado(ABIERTA, *self.DOS), 30), (una, 30))
        self.assertEqual([i for i, _, _ in suena], [2, 12])

    def test_como_mucho_una_vez_en_la_hora_aunque_suene_una_mas_grave(self):
        ref = estado(*self.CIERRE, *self.BIEN, ("visibilidad", {"vref": "falla", "lector": "ok", "ciego": True}))
        una = estado(*self.CIERRE, sonda(2, "abierta"), sonda(7, "seca"))
        suena, _, _ = self.tramos((ref, 30), (una, 30), (ref, 30), (estado(*self.CIERRE, *self.DOS), 30), (ref, 30))
        self.assertEqual([i for i, _, _ in suena], [3, 13, 1])

    def test_despues_de_la_fuga_todo_vuelve_a_ser_noticia(self):
        dos = estado(ABIERTA, *self.DOS)
        fuga = estado(ABIERTA, valv("cerrada", "fuga", bloqueo_fuga=True), *self.DOS)
        self.assertEqual([i for i, _, _ in self.tramos((dos, 30), (fuga, 30), (dos, 30))[0]], [12, 7, 12])

    def test_otro_cierre_sin_causa_conocida_suena(self):
        cierre, abierta = estado(CERRADA, valv("cerrada", "otra")), estado(CERRADA, valv("abierta", "ninguno"))
        self.assertEqual([i for i, _, _ in self.tramos((cierre, 30), (abierta, 30), (cierre, 30))[0]], [10, 10])

    def test_la_fuga_nunca_se_calla_y_lo_de_despues_es_noticia(self):
        mal = estado(*self.CIERRE, *self.DOS)
        fuga = estado(CERRADA, valv("cerrada", "fuga", bloqueo_fuga=True), self.VIS, *self.DOS)
        suena, _, _ = self.tramos((mal, 30), (fuga, 30), (mal, 30), (fuga, 30))
        self.assertEqual([i for i, _, _ in suena], [1, 7, 1, 7])

    def test_agua_abierta_suena_si_no_es_lo_ultimo_que_oyo_el_dueno(self):
        cerrada, trabada = estado(*self.CIERRE, *self.DOS), estado(CERRADA, valv("falla", "sondas"), self.VIS, *self.DOS)
        suena, _, _ = self.tramos((trabada, 30), (cerrada, 30), (trabada, 30))
        self.assertEqual([(i, ab) for i, ab, _ in suena], [(1, True), (1, False), (1, True)])

    def test_un_reinicio_del_hub_no_olvida_lo_que_sono(self):
        mal, bien = estado(*self.CIERRE, *self.DOS), estado(*self.CIERRE, *self.BIEN)
        _, p, t = self.tramos((mal, 30), (bien, 30))
        retenido = json.loads(json.dumps(fv._salida(p, p["activas"], TABLA, t)))
        suena, _, _ = self.tramos((mal, 60), (bien, 60), previo=fv.previo_desde_retenido(retenido), t=t)
        self.assertEqual(suena, [])

    def test_un_retenido_sin_avisadas_o_roto_suena(self):
        for malo in (None, [], "x", {"1": "ayer"}, {"zz": [5]}, {"1": [True]}, {"1": []}, {"1": 5},
                     {"99": [5]}, {"1": [10 ** 15]}, {"1": [1, 2, 3]}):
            p = fv.previo_desde_retenido({"id": None, "episodio": 50_000, "cierre_sonado": True, "avisadas": malo})
            suena, _, _ = self.tramos((estado(*self.CIERRE, *self.DOS), 30), previo=p)
            self.assertEqual([i for i, _, _ in suena], [1], malo)

    def test_si_el_reloj_retrocede_suena(self):
        mal, bien = estado(*self.CIERRE, *self.DOS), estado(*self.CIERRE, *self.BIEN)
        _, p, _ = self.tramos((mal, 30), (bien, 30), t=9000)
        o = None
        for m in range(30):                                       # la hora de pared salta 2 h atrás; el reloj de la ventana, no
            x, p = fv.evaluar(mal, p, 1800 + m, mono=9100 + m)
            o = x or o
        self.assertEqual((o["id"], o["callada"]), (1, False))


class LecturaBuena(unittest.TestCase):
    """Rafael, 26-dic: «ya puedo leer las sondas» va al teléfono tras 10 min seguidos sin falla, una vez por hora como mucho."""
    tramos = ParpadeoLento.tramos
    MAL = estado(*ParpadeoLento.CIERRE, *ParpadeoLento.DOS)
    BIEN = estado(*ParpadeoLento.CIERRE, *ParpadeoLento.BIEN)

    def ids(self, *tramos, **k):
        suena, p, t = self.tramos(*tramos, **k)
        return [i for i, _, _ in suena], suena, p, t

    def test_sale_a_los_10_min_justos_y_la_tablet_la_ve_antes(self):
        _, p, t = self.tramos((self.MAL, 30))
        tablet = suena = None
        for s in range(700):
            o, p = fv.evaluar(self.BIEN, p, t + s)
            if o and o["id"] == 11:
                tablet = s if tablet is None else tablet
                suena = s if not o["callada"] else suena
        self.assertEqual((tablet, suena), (fv.LECTURA_S, fv.LECTURA_AVISO_S))

    def test_30_s_y_30_s_durante_3_h(self):
        ids, suena, _, _ = self.ids(*[(self.MAL, 30), (self.BIEN, 30)] * 180)
        self.assertEqual(ids, [1, 1, 1])
        self.assertGreaterEqual(min(b[2] - a[2] for a, b in zip(suena, suena[1:])), 3600)

    def test_vuelve_a_los_9_min_50_s_y_la_cuenta_empieza_de_cero(self):
        ids, suena, _, _ = self.ids((self.MAL, 30), (self.BIEN, 590), (self.MAL, 30), (self.BIEN, 595), (self.BIEN, 100))
        self.assertEqual(ids, [1, 11])
        self.assertEqual(suena[1][2], 100 + 30 + 590 + 30 + 600)

    def test_un_parpadeo_de_1_s_tambien_empieza_la_cuenta_de_cero(self):
        ids, _, _, _ = self.ids((self.MAL, 30), (self.BIEN, 590), (self.MAL, 1), (self.BIEN, 595))
        self.assertEqual(ids, [1])

    def test_vuelve_a_los_10_min_10_s_y_se_queda_suena_enseguida(self):
        ids, suena, _, _ = self.ids((self.MAL, 30), (self.BIEN, 610), (self.MAL, 1200))
        self.assertEqual(ids, [1, 11, 1])
        self.assertLess(suena[2][2] - (100 + 30 + 610), 60)

    def test_tras_la_11_tambien_suena_una_sola_sonda(self):
        una = estado(*ParpadeoLento.CIERRE, sonda(2, "abierta"), sonda(7, "seca"))
        self.assertEqual(self.ids((una, 30), (self.BIEN, 610), (una, 100))[0], [13, 11, 13])

    def test_el_peor_ritmo_vuelve_justo_pasados_los_10_min_durante_3_h(self):
        for mal, bien in ((13, 601), (15, 610), (30, 610), (60, 605)):
            with self.subTest(mal=mal, bien=bien):
                ids, suena, _, _ = self.ids(*[(self.MAL, mal), (self.BIEN, bien)] * (3 * 3600 // (mal + bien)))
                ts = [t for *_, t in suena]
                self.assertLessEqual(max(sum(a <= b < a + 3600 for b in ts) for a in ts), 4, suena)
                onces = [t for i, _, t in suena if i == 11]
                self.assertGreaterEqual(min(b - a for a, b in zip(onces, onces[1:])), 3600)

    def test_la_11_que_espera_la_hora_sale_al_cumplirse(self):
        ids, suena, _, _ = self.ids((self.MAL, 30), (self.BIEN, 610), (self.MAL, 30), (self.BIEN, 4000))
        self.assertEqual(ids, [1, 11, 1, 11])
        self.assertEqual(suena[3][2] - suena[1][2], 3600)

    def test_no_se_repite_si_nada_sono_despues(self):
        self.assertEqual(self.ids((self.MAL, 30), (self.BIEN, 9000))[0], [1, 11])

    def test_reinicio_del_hub_a_mitad_de_los_10_min_empieza_de_cero_y_sale(self):
        _, _, p, t = self.ids((self.MAL, 30), (self.BIEN, 300))
        retenido = json.loads(json.dumps(fv._salida(p, p["activas"], TABLA, t)))
        ids, suena, _, _ = self.ids((self.BIEN, 700), previo=fv.previo_desde_retenido(retenido), t=t)
        self.assertEqual((ids, suena[0][2] - t), ([11], 600))

    def test_el_reloj_que_retrocede_o_salta_no_cambia_los_10_min(self):
        for salto in (-7200, 7200):
            _, _, p, t = self.ids((self.MAL, 30), (self.BIEN, 300), t=9000)
            suena = []
            for s in range(700):
                o, p = fv.evaluar(self.BIEN, p, t + s + salto, mono=t + s)
                suena += [s] if o and o["id"] == 11 and not o["callada"] else []
            self.assertEqual(suena, [300], salto)

    def test_una_fuga_a_mitad_suena_y_la_cuenta_empieza_de_nuevo(self):
        fuga = estado(CERRADA, valv("cerrada", "fuga", bloqueo_fuga=True), ParpadeoLento.VIS, *ParpadeoLento.BIEN)
        ids, suena, _, _ = self.ids((self.MAL, 30), (self.BIEN, 300), (fuga, 400), (self.BIEN, 590))
        self.assertEqual([i for i in ids if i != 11 or suena[-1][2] >= 100 + 30 + 300 + 400 + 600], [1, 7])

    def test_la_fuga_no_borra_la_hora_de_la_11(self):
        fuga = estado(CERRADA, valv("cerrada", "sondas", bloqueo_fuga=True), ParpadeoLento.VIS, *ParpadeoLento.BIEN)
        ids, suena, _, _ = self.ids((self.MAL, 30), (self.BIEN, 610), (fuga, 30), (self.BIEN, 4000))
        self.assertEqual(ids, [1, 11, 7, 11])
        self.assertEqual(suena[3][2] - suena[1][2], 3600)

    def test_un_cierre_por_una_falla_muy_corta_no_se_queda_callado(self):
        """La falla dura 6 s: no llega a tener frase y la 11 es el único aviso de que el agua se cerró."""
        ids, suena, _, _ = self.ids((self.MAL, 6), (self.BIEN, 100))
        self.assertEqual(ids, [11])
        self.assertLess(suena[0][2] - 100, 60)

    def test_la_espera_se_puede_ajustar(self):
        _, p, t = self.tramos((self.MAL, 30))
        suena = []
        for s in range(400):
            o, p = fv.evaluar(self.BIEN, p, t + s, espera_buena=120)
            suena += [s] if o and o["id"] == 11 and not o["callada"] else []
        self.assertEqual(suena, [120])


class SondasLeenBien(unittest.TestCase):
    """«Las sondas de agua ya se leen bien.»: la falla sonó en el teléfono y termina sin que aplique la 11 (Rafael, 26-dic)."""
    ABIERTA = (("config/state", {"casa_cerrada": False}), valv("abierta", "ninguno"), ParpadeoLento.VIS)
    ORDEN = (CERRADA, valv("cerrada", "orden"), ParpadeoLento.VIS)
    DOS, BIEN = ParpadeoLento.DOS, ParpadeoLento.BIEN
    FUGA = (CERRADA, valv("cerrada", "fuga", bloqueo_fuga=True), ParpadeoLento.VIS)

    def oye(self, *tramos, previo=None, t=100, **k):
        """Lo que oye el teléfono, como lo reenvía HA: [(id o "bien", segundo)]."""
        p, oido, ult = previo, [], None
        for est, dura in tramos:
            for _ in range(dura):
                o, p = fv.evaluar(est, p, t, **k)
                if o and (o["frase"] or o["aviso"]) and not o["callada"] and o["episodio"] != ult:
                    ult = o["episodio"]
                    self.assertFalse(o["frase"] and o["aviso"])
                    oido.append((o["id"] or "bien", t))
                t += 1
        self.p, self.t = p, t
        return oido

    def test_casa_abierta_y_agua_cerrada_por_una_orden(self):
        for casa, falla in ((self.ABIERTA, 12), (self.ORDEN, 1)):
            oido = self.oye((estado(*casa, *self.DOS), 30), (estado(*casa, *self.BIEN), 9000))
            self.assertEqual([i for i, _ in oido], [falla, "bien"])
            self.assertEqual(oido[1][1], 100 + 30 + 600)

    def test_en_la_tablet_el_episodio_termina_como_siempre(self):
        self.oye((estado(*self.ABIERTA, *self.DOS), 30), (estado(*self.ABIERTA, *self.BIEN), 599))
        o, _ = fv.evaluar(estado(*self.ABIERTA, *self.BIEN), self.p, self.t + 1)
        self.assertEqual((o["id"], o["frase"], o["aviso"], o["callada"]), (None, "", "Las sondas de agua ya se leen bien.", False))

    def test_una_falla_que_nunca_sono_no_da_buena_noticia(self):
        self.assertEqual(self.oye((estado(*self.ABIERTA, *self.DOS), 8), (estado(*self.ABIERTA, *self.BIEN), 5000)), [])
        self.assertEqual(self.oye((estado(*self.ABIERTA, *self.BIEN), 5000)), [])

    def test_solo_el_nivel_de_la_cisterna_no_habla_de_las_sondas(self):
        oido = self.oye((estado(*self.ABIERTA, *self.BIEN, ("nivel_invalido", {"v": True})), 30), (estado(*self.ABIERTA, *self.BIEN), 5000))
        self.assertEqual([i for i, _ in oido], [9])

    def test_una_fuga_durante_la_espera(self):
        bien = estado(*self.ABIERTA, *self.BIEN)
        oido = self.oye((estado(*self.ABIERTA, *self.DOS), 30), (bien, 300), (estado(*self.FUGA, *self.BIEN), 5000), (bien, 700))
        self.assertEqual([i for i, _ in oido], [12, 7, "bien"])
        self.assertEqual(oido[2][1], 100 + 30 + 300 + 5000 + 600)

    def test_nunca_con_bateria_critica_u_otra_falla_activa(self):
        otras = ((("bateria", {"estado": "critica"}), ("red", {"estado": "ausente"})), (("nivel_invalido", {"v": True}),),
                 (sonda(5, "corto"),), (("visibilidad", {"vref": "falla", "lector": "ok", "ciego": False}),),
                 (("visibilidad", {"vref": "ok", "lector": "falla", "ciego": False}),),
                 (("visibilidad", {"vref": "sin_dato", "lector": "sin_dato", "ciego": False}),))
        for otra in otras:
            with self.subTest(otra=otra):
                oido = self.oye((estado(*self.ABIERTA, *self.DOS), 30), (estado(*self.ABIERTA, *self.BIEN, *otra), 5000))
                self.assertNotIn("bien", [i for i, _ in oido])

    def test_de_casa_abierta_a_cerrada_por_las_sondas_durante_la_espera(self):
        cierre = estado(*ParpadeoLento.CIERRE, *self.BIEN)
        for falla in (0, 30):
            oido = self.oye((estado(*self.ABIERTA, *self.DOS), 30), (estado(*self.ABIERTA, *self.BIEN), 300),
                            *([(estado(*ParpadeoLento.CIERRE, *self.DOS), falla)] if falla else []), (cierre, 9000))
            self.assertEqual([i for i, _ in oido], [12, 1, 11] if falla else [12, 11])

    def test_de_cerrada_por_las_sondas_a_abierta_durante_la_espera(self):
        mal, cierre = estado(*ParpadeoLento.CIERRE, *self.DOS), estado(*ParpadeoLento.CIERRE, *self.BIEN)
        for antes, espera in ((300, ["bien"]), (700, [11])):
            oido = self.oye((mal, 30), (cierre, antes), (estado(*self.ABIERTA, *self.BIEN), 9000))
            self.assertEqual([i for i, _ in oido], [1, *espera])

    def test_30_s_y_30_s_y_el_peor_ritmo_con_la_casa_abierta_durante_3_h(self):
        mal, bien = estado(*self.ABIERTA, *self.DOS), estado(*self.ABIERTA, *self.BIEN)
        self.assertEqual([i for i, _ in self.oye(*[(mal, 30), (bien, 30)] * 180)], [12] * 3)
        for m, b in ((13, 601), (30, 610)):
            ts = [t for _, t in self.oye(*[(mal, m), (bien, b)] * (10800 // (m + b)))]
            self.assertLessEqual(max(sum(a <= x < a + 3600 for x in ts) for a in ts), 4)

    def test_tras_la_buena_noticia_la_falla_vuelve_a_sonar(self):
        mal, bien = estado(*self.ABIERTA, *self.DOS), estado(*self.ABIERTA, *self.BIEN)
        oido = self.oye((mal, 30), (bien, 610), (mal, 1200))
        self.assertEqual([i for i, _ in oido], [12, "bien", 12])
        self.assertLess(oido[2][1] - (100 + 30 + 610), 60)

    def test_un_reinicio_del_hub_no_la_pierde_ni_la_repite(self):
        mal, bien = estado(*self.ABIERTA, *self.DOS), estado(*self.ABIERTA, *self.BIEN)
        self.oye((mal, 30), (bien, 300))
        for espera in (["bien"], []):                             # a mitad de la espera; y cuando ya salió
            ret = json.loads(json.dumps(fv._salida(self.p, self.p["activas"], TABLA, self.t)))
            self.assertEqual([i for i, _ in self.oye((bien, 5000), previo=fv.previo_desde_retenido(ret), t=self.t)], espera)

    def test_el_texto_no_dice_como_esta_el_agua(self):
        t = fv.buena_noticia()
        self.assertNotRegex(t, r"(?i)abiert|cerrad|cierr|abr|\d|_|\{")
        self.assertTrue(t.endswith(".") and t.count(".") == 1 and len(t) <= 260)


class Revision276(unittest.TestCase):
    """Los hallazgos de la revisión independiente del #276 (26-dic)."""
    DOS, BIEN, CIERRE = ParpadeoLento.DOS, ParpadeoLento.BIEN, ParpadeoLento.CIERRE
    ABIERTA = (CERRADA, valv("abierta", "ninguno"), ParpadeoLento.VIS)

    def causas_de_cierre(self):
        return {1: (self.DOS, ParpadeoLento.VIS),
                3: (self.BIEN, ("visibilidad", {"vref": "falla", "lector": "ok", "ciego": True})),
                5: (self.BIEN, ("visibilidad", {"vref": "ok", "lector": "falla", "ciego": True})),
                13: ((sonda(2, "abierta"), sonda(7, "seca")), ParpadeoLento.VIS)}

    def test_A1_un_cierre_nuevo_suena_aunque_la_valvula_tarde_en_cerrar(self):
        for fila, (sondas, vis) in self.causas_de_cierre().items():
            for tarda in (8, 20, 30):
                with self.subTest(fila=fila, tarda=tarda):
                    cerrado = estado(CERRADA, valv("cerrada", "sondas"), vis, *sondas)
                    bien = estado(*self.ABIERTA, *self.BIEN)
                    self.oye((cerrado, 60), (bien, 300))
                    oido = self.oye((estado(CERRADA, valv("cerrando", "sondas"), vis, *sondas), tarda), (cerrado, 120),
                                    previo=self.p, t=self.t)
                    self.assertTrue([x for x in oido if not x[2] and x[1] <= self.t - 120 + 20], oido)

    def oye(self, *tramos, previo=None, t=100):
        p, oido, ult = previo, [], None
        for est, dura in tramos:
            for _ in range(dura):
                o, p = fv.evaluar(est, p, t)
                if o and (o["frase"] or o.get("aviso")) and not o["callada"] and o["episodio"] != ult:
                    ult = o["episodio"]
                    oido.append((o["id"] or "bien", t, o["agua_abierta"]))
                t += 1
        self.p, self.t = p, t
        return oido

    def causas_de_cierre(self):
        return {1: (self.DOS, ParpadeoLento.VIS),
                3: (self.BIEN, ("visibilidad", {"vref": "falla", "lector": "ok", "ciego": True})),
                5: (self.BIEN, ("visibilidad", {"vref": "ok", "lector": "falla", "ciego": True})),
                13: ((sonda(2, "abierta"), sonda(7, "seca")), ParpadeoLento.VIS)}

    def test_A1_un_cierre_nuevo_suena_aunque_la_valvula_tarde_en_cerrar(self):
        for fila, (sondas, vis) in self.causas_de_cierre().items():
            for tarda in (8, 20, 30):
                with self.subTest(fila=fila, tarda=tarda):
                    cerrado = estado(CERRADA, valv("cerrada", "sondas"), vis, *sondas)
                    bien = estado(*self.ABIERTA, *self.BIEN)
                    self.oye((cerrado, 60), (bien, 300))
                    oido = self.oye((estado(CERRADA, valv("cerrando", "sondas"), vis, *sondas), tarda), (cerrado, 120),
                                    previo=self.p, t=self.t)
                    self.assertTrue([x for x in oido if not x[2] and x[1] <= self.t - 120 + 20], oido)

    def test_una_vez_por_hora_es_estricta_aunque_suene_una_mas_grave(self):
        abierta = (("config/state", {"casa_cerrada": False}), valv("abierta", "ninguno"), ParpadeoLento.VIS)
        dos, una = estado(*abierta, *self.DOS), estado(*abierta, sonda(2, "abierta"), sonda(7, "seca"))
        bien = estado(*abierta, *self.BIEN)
        oido = self.oye((una, 30), (dos, 30), (una, 30), (bien, 30), (dos, 30), (una, 30))
        self.assertEqual([i for i, *_ in oido], [2, 12], oido)

    def test_A2_la_bateria_critica_con_una_falla_que_parpadea(self):
        bat = (("bateria", {"estado": "critica"}), ("red", {"estado": "ausente"}))
        mal, bien = estado(*self.ABIERTA, *bat, *self.DOS), estado(*self.ABIERTA, *bat, *self.BIEN)
        oido = self.oye(*[(mal, 30), (bien, 30)] * 60)
        self.assertLessEqual(len(oido), 2, oido)
        sana = estado(*self.ABIERTA, *self.BIEN)
        oido = self.oye((sana, 120), (bien, 120), previo=self.p, t=self.t)        # crítica otra vez: nunca se calla
        self.assertEqual([i for i, *_ in oido], [8])

    def test_A2_un_cierre_nuevo_por_bateria_suena(self):
        bat = (("bateria", {"estado": "critica"}), ("red", {"estado": "ausente"}))
        oido = self.oye((estado(*self.ABIERTA, *self.BIEN, *bat), 100),
                        (estado(CERRADA, valv("cerrada", "bateria"), ParpadeoLento.VIS, *self.BIEN, *bat), 100))
        self.assertEqual([i for i, *_ in oido], [8, 8])


    def test_A2_la_bateria_no_borra_la_memoria_de_las_otras(self):
        abierta = (("config/state", {"casa_cerrada": False}), valv("abierta", "ninguno"), ParpadeoLento.VIS)
        bat = (("bateria", {"estado": "critica"}), ("red", {"estado": "ausente"}))
        dos = estado(*abierta, *self.DOS)
        oido = self.oye((dos, 30), (estado(*abierta, *self.BIEN, *bat), 30), (dos, 30))     # la 12, la 8 y otra vez la 12
        self.assertEqual([i for i, *_ in oido], [12, 8], oido)

    def test_M1_una_sonda_que_parpadea_rapido_y_descansa(self):
        mal, bien = estado(*self.ABIERTA, sonda(2, "abierta"), sonda(7, "seca")), estado(*self.ABIERTA, *self.BIEN)
        for pausa in (13, 20, 60):
            with self.subTest(pausa=pausa):
                ciclo = [(mal, 5), (bien, 5)] * 6 + [(bien, pausa)]
                oido = self.oye(*ciclo * (3600 // (60 + pausa)))
                self.assertLessEqual(sum(i == 2 for i, *_ in oido), 1, oido[:10])

    def test_B1_la_hora_desde_no_cambia_porque_suene_mas_tarde(self):
        mal, bien = estado(*self.CIERRE, *self.DOS), estado(*self.CIERRE, *self.BIEN)
        self.oye((mal, 30))
        p, t, vistos = self.p, self.t, {}
        for k in range(700):
            o, p = fv.evaluar(bien, p, t + k)
            if o and o["id"] == 11:
                vistos.setdefault(o["callada"], o["desde"])
        self.assertEqual(set(vistos), {True, False})
        self.assertEqual(vistos[True], vistos[False])
        self.assertEqual(vistos[True], (t + fv.LECTURA_S) * 1000)


    def test_la_10_tambien_tiene_limite(self):
        causa = estado(*self.ABIERTA[:1], valv("cerrada", "sondas"), ParpadeoLento.VIS, *self.DOS)
        muda = estado(CERRADA, valv("cerrada", "sondas"), ("visibilidad", {"vref": "sin_dato", "lector": "sin_dato", "ciego": False}), *self.BIEN)
        oido = self.oye((causa, 30), *[(muda, 120), (causa, 30)] * 5)
        self.assertEqual([i for i, *_ in oido].count(10), 1, oido)

    def test_la_buena_noticia_limpia_la_sonda_floja(self):
        una = estado(*self.ABIERTA, sonda(2, "abierta"), sonda(7, "seca"))
        oido = self.oye((una, 30), (estado(*self.ABIERTA, *self.BIEN), 700), (una, 30))
        self.assertEqual([i for i, *_ in oido], [2, "bien", 2], oido)

    def test_cada_falla_de_sondas_que_sono_tiene_su_buena_noticia(self):
        casa_abierta = ("config/state", {"casa_cerrada": False})
        lector = ("visibilidad", {"vref": "ok", "lector": "falla", "ciego": True})
        una = (sonda(2, "abierta"), sonda(7, "seca"))
        casos = {2: estado(*self.ABIERTA, *una), 13: estado(CERRADA, valv("cerrada", "sondas"), ParpadeoLento.VIS, *una),
                 5: estado(CERRADA, valv("cerrada", "sondas"), lector, *self.BIEN),
                 6: estado(casa_abierta, valv("abierta", "ninguno"), ("visibilidad", {"vref": "ok", "lector": "falla", "ciego": False}), *self.BIEN)}
        for fila, falla in casos.items():
            with self.subTest(fila=fila):
                oido = self.oye((falla, 30), (estado(*self.ABIERTA, *self.BIEN), 700))
                self.assertEqual([i for i, *_ in oido], [fila, "bien"], oido)

    def test_la_11_no_se_repite_si_el_telefono_no_oyo_otra_cosa(self):
        ms = 10_000_000
        self.assertFalse(fv._toca_la_11({"avisadas": {"11": [ms - 3_700_000]}}, ms))
        self.assertTrue(fv._toca_la_11({"avisadas": {"11": [ms - 3_700_000], "2:3": [ms - 60_000]}}, ms))

    def test_el_agua_otra_vez_abierta_es_noticia_si_lo_ultimo_fue_cerrada(self):
        for fila, campo in ((3, "vref"), (5, "lector")):
            with self.subTest(fila=fila):
                vis = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False, campo: "falla"})
                abierta, cerrada = [estado(CERRADA, valv(v, por), vis, *self.BIEN) for v, por in (("abierta", "ninguno"), ("cerrada", "orden"))]
                oido = self.oye((abierta, 30), (cerrada, 30), (abierta, 30))
                self.assertEqual([(i, a) for i, _, a in oido], [(fila, True), (fila, False), (fila, True)])

    def ochos(self, *tramos, **k):
        t0 = k.get("t", 100)
        return [t - t0 for i, t, _ in self.oye(*tramos, **k) if i == 8]

    def luz(self, hay, *mas):
        return estado(*(mas or (*self.ABIERTA, *self.BIEN)), ("bateria", {"estado": "critica"}),
                      ("red", {"estado": "presente" if hay else "ausente"}))

    def test_corte_nuevo_pasada_la_hora_suena_enseguida(self):
        self.assertEqual(self.ochos((self.luz(False), 60), (self.luz(True), 3700), (self.luz(False), 60)), [12, 3772])

    def test_corte_nuevo_dentro_de_la_hora_suena_al_cumplirse_si_sigue_el_riesgo(self):
        dentro = ((self.luz(False), 60), (self.luz(True), 540), (self.luz(False), 3600))
        self.assertEqual(self.ochos(*dentro), [12, 3612])
        volvio = ((self.luz(False), 60), (self.luz(True), 540), (self.luz(False), 600), (self.luz(True), 3600))
        self.assertEqual(self.ochos(*volvio), [12])

    def test_luz_que_va_y_viene_cada_minuto_una_por_hora(self):
        oido = self.ochos(*[(self.luz(False), 60), (self.luz(True), 60)] * 90)
        self.assertEqual(len([t for t in oido if t < 3600]), 1, oido)
        self.assertEqual(len(oido), 3, oido)
        self.assertTrue(all(b - a >= 3600 for a, b in zip(oido, oido[1:])), oido)

    def test_un_cierre_por_bateria_dentro_de_la_hora_suena(self):
        cerrado = self.luz(False, CERRADA, valv("cerrada", "bateria"), ParpadeoLento.VIS, *self.BIEN)
        self.assertEqual(self.ochos((self.luz(False), 60), (self.luz(True), 540), (cerrado, 60)), [12, 612])

    def test_un_corte_nuevo_con_la_8_puesta_tambien_suena(self):
        cerrada = (CERRADA, valv("cerrada", "bateria"), ParpadeoLento.VIS, *self.BIEN)
        oido = self.ochos((self.luz(False, *cerrada), 60), (self.luz(True, *cerrada), 3700), (self.luz(False, *cerrada), 60))
        self.assertEqual(len(oido), 2, oido)


class SegundaRevision276(unittest.TestCase):
    """Segunda revisión del #276 (26-dic): M3, B5, B6 y B8."""
    ABIERTA, DOS, BIEN = Revision276.ABIERTA, ParpadeoLento.DOS, ParpadeoLento.BIEN
    oye, luz = Revision276.oye, Revision276.luz

    def valvula(self, v, por, *sondas, vis=ParpadeoLento.VIS, casa=CERRADA):
        return estado(casa, valv(v, por), vis, *(sondas or self.BIEN))

    def bat(self, v, por="bateria"):
        return self.luz(False, CERRADA, valv(v, por), ParpadeoLento.VIS, *self.BIEN)

    def test_M3_la_valvula_en_falla_con_bateria_critica_suena_siempre(self):
        abierta = lambda oido: [a for i, _, a in oido if i == 8 and a]
        for antes in (((self.bat("cerrando"), 30),), ((self.bat("cerrando"), 5),), ((self.bat("abierta", "ninguno"), 30),)):
            with self.subTest(antes=antes[0][1], v=antes[0][0]["valvula"]):
                self.assertTrue(abierta(self.oye(*antes, (self.bat("falla"), 120))[-1:]))
        oido = self.oye((self.bat("cerrando"), 30), (self.bat("falla"), 120), (self.bat("cerrando"), 30), (self.bat("falla"), 7200))
        self.assertEqual(len(abierta(oido)), 2, oido)                  # una por cada vez que entra en falla

    def test_B5_el_segundo_cierre_que_pasa_por_falla_suena_al_cerrar(self):
        dos = lambda v: self.valvula(v, "sondas", *self.DOS)
        sana = self.valvula("abierta", "ninguno")
        self.oye((dos("cerrada"), 30), (sana, 60))
        oido = self.oye((dos("cerrando"), 5), (dos("falla"), 60), (dos("cerrada"), 60), previo=self.p, t=self.t)
        self.assertIn((1, False), [(i, a) for i, _, a in oido], oido)

    def test_B5_si_sono_cerrando_y_fallo_el_cierre_logrado_suena(self):
        sondas, vis = Revision276.causas_de_cierre(self)[5]             # la 5 no espera a que la válvula termine
        lector = lambda v: self.valvula(v, "sondas", *sondas, vis=vis)
        oido = self.oye((lector("cerrando"), 30), (lector("falla"), 60), (lector("cerrada"), 60))
        self.assertEqual(oido[-1][::2], (5, False), oido)                  # lo último que oye: el agua está cerrada

    def test_B6_la_10_por_otra_causa_tambien_una_vez_por_hora(self):
        ciego = lambda e: {**self.valvula("cerrada", "orden", sonda(2, e), sonda(7, "seca")), "ciego": True}
        oido = self.oye(*[(ciego("seca"), 30), (ciego("abierta"), 30)] * 60)
        self.assertEqual([i for i, *_ in oido].count(10), 1, oido)
        cierre, abierta = self.valvula("cerrada", "otra"), self.valvula("abierta", "ninguno")
        self.assertEqual([i for i, *_ in self.oye((cierre, 30), (abierta, 30), (cierre, 30))], [10, 10])

    def test_B8_un_cierre_nuevo_reinicia_la_hora(self):
        casa = ("config/state", {"casa_cerrada": False})
        otra = self.valvula("abierta", "ninguno", *self.DOS, casa=casa)                # la 12
        sana = self.valvula("abierta", "ninguno", casa=casa)
        for fila, (sondas, vis) in Revision276.causas_de_cierre(self).items():
            with self.subTest(fila=fila):
                cierre = estado(CERRADA, valv("cerrada", "sondas"), vis, *sondas)
                oido = self.oye((otra, 30), (sana, 30), (cierre, 30), (sana, 30), (otra, 30))
                self.assertEqual([i for i, *_ in oido].count(12), 2, oido)
                self.assertEqual(oido[-1][0], 12, oido)

    def test_B8_un_cierre_por_bateria_reinicia_la_hora_y_el_siguiente_tambien_suena(self):
        casa = ("config/state", {"casa_cerrada": False})
        otra = self.valvula("abierta", "ninguno", *self.DOS, casa=casa)
        oido = self.oye((otra, 30), (self.bat("cerrada"), 30), (otra, 30), (self.bat("cerrada"), 30), (otra, 30))
        self.assertEqual([i for i, *_ in oido], [12, 8, 12, 8, 12], oido)

    def test_B8_el_mismo_corte_no_vuelve_a_sonar_al_reaparecer_pasada_la_hora(self):
        bien, dos = self.luz(False), self.luz(False, *self.ABIERTA, *self.DOS)     # casa cerrada: la 1
        oido = self.oye((bien, 30), (dos, 3700), (bien, 60))
        self.assertEqual([i for i, *_ in oido], [8, 1], oido)

    def test_B8_lo_avisado_de_bateria_valvula_y_cierre_sobrevive_al_reinicio(self):
        o = None
        p = None
        for t, e in enumerate([self.bat("cerrando")] * 30 + [self.bat("falla")] * 60, 100):
            s, p = fv.evaluar(e, p, t)
            o = s or o
        r = fv.previo_desde_retenido(json.loads(json.dumps(o)))
        for campo in ("bat_sonada", "bat_cierre_sonado", "bat_falla_sonada", "diez_sonada", "sonada", "cierre_sonado"):
            self.assertEqual(r[campo], p[campo], campo)
        self.assertTrue(r["bat_sonada"] and r["bat_falla_sonada"] and r["sonada"])


class Vaiven276(unittest.TestCase):
    """M4 (26-dic): la válvula que vibra con la falla no llena el teléfono."""
    ABIERTA, DOS, BIEN, VIS = SegundaRevision276.ABIERTA, ParpadeoLento.DOS, ParpadeoLento.BIEN, ParpadeoLento.VIS
    oye, luz, valvula, bat = Revision276.oye, Revision276.luz, SegundaRevision276.valvula, SegundaRevision276.bat

    def en_una_hora(self, a, b, periodo):
        return self.oye(*[(a, periodo), (b, periodo)] * (3600 // (2 * periodo)))

    def test_M4_vaiven_con_bateria_critica(self):
        for otro, por in (("abierta", "ninguno"), ("cerrando", "bateria")):
            for periodo in (1, 13, 30, 60):
                with self.subTest(otro=otro, periodo=periodo):
                    oido = self.en_una_hora(self.bat("falla"), self.bat(otro, por), periodo)
                    if (otro, periodo) != ("cerrando", 1):       # ahí la falla no dura para ponerse de frase (igual que main)
                        self.assertTrue([1 for i, _, a in oido if i == 8 and a], oido)   # M3: la falla suena
                    self.assertLessEqual(len(oido), 3, oido[:8])

    def test_M4_la_primera_falla_suena_aunque_la_8_ya_sono_y_la_8_siga_puesta(self):
        abierta = self.bat("abierta", "ninguno")                  # la 8 puesta ya dice «puede estar abierta»
        oido = self.oye((abierta, 30), (self.bat("falla"), 30))
        self.assertEqual([(i, a) for i, _, a in oido], [(8, True), (8, True)], oido)

    def test_M4_el_tope_sobrevive_al_reinicio_y_un_cierre_o_una_fuga_nuevos_lo_reinician(self):
        abierta, falla = self.bat("abierta", "ninguno"), self.bat("falla")
        self.oye((abierta, 30), (falla, 30), (abierta, 30))
        antes, t = self.p, self.t
        salida = fv._salida(antes, fv.activas(falla), fv.frases(), t)
        self.assertEqual(fv.previo_desde_retenido(json.loads(json.dumps(salida)))["avisadas"], antes["avisadas"])
        self.assertEqual(self.oye((falla, 60), previo=antes, t=t), [])
        fuga = {**self.bat("cerrada", "fuga"), "bloqueo_fuga": True}
        cierre = self.valvula("cerrada", "sondas", *self.DOS)
        for nombre, nuevo in (("fuga", fuga), ("cierre", cierre)):
            with self.subTest(nuevo=nombre):
                oido = self.oye((nuevo, 30), (abierta, 30), (falla, 30), previo=antes, t=t)
                self.assertEqual((oido[-1][0], oido[-1][2]), (8, True), oido)

    def test_M4_vaiven_de_un_cierre_por_sondas_y_por_otra_causa(self):
        casos = {f: (self.valvula("falla", "sondas", *son, vis=vis), self.valvula("cerrada", "sondas", *son, vis=vis))
                 for f, (son, vis) in Revision276.causas_de_cierre(self).items()}
        casos[10] = (self.valvula("falla", "otra"), self.valvula("cerrada", "otra"))
        for fila, (falla, cerrada) in casos.items():
            for periodo in (13, 30, 60):
                with self.subTest(fila=fila, periodo=periodo):
                    oido = self.en_una_hora(falla, cerrada, periodo)
                    self.assertLessEqual(len(oido), 5, oido[:8])     # cerrado, abierta, y una recuperación («c»)


class H119(unittest.TestCase):
    """H-119: B9 (la clave «c» sobrevive), B10 (el «ya puedo leer» tras «puede estar abierta») y mutantes."""
    ABIERTA, DOS, BIEN, VIS = SegundaRevision276.ABIERTA, ParpadeoLento.DOS, ParpadeoLento.BIEN, ParpadeoLento.VIS
    oye, valvula = Revision276.oye, SegundaRevision276.valvula
    OK = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False})

    def lector(self, v, vis=None):
        son, falla = Revision276.causas_de_cierre(self)[5]
        return self.valvula(v, "sondas", *son, vis=vis or falla)

    causas_de_cierre = Revision276.causas_de_cierre

    def test_B9_la_clave_c_sobrevive_al_reinicio(self):
        self.oye((self.lector("cerrando"), 30), (self.lector("falla"), 60), (self.lector("cerrada"), 60))
        self.assertIn("c", self.p["avisadas"])
        salida = fv._salida(self.p, fv.activas(self.lector("cerrada")), fv.frases(), self.t)
        self.assertEqual(fv.previo_desde_retenido(json.loads(json.dumps(salida)))["avisadas"], self.p["avisadas"])

    def test_B10_tras_puede_estar_abierta_el_ya_puedo_leer_no_espera(self):
        antes = ((self.lector("cerrando"), 30), (self.lector("falla"), 60))
        oido = self.oye(*antes, (self.lector("cerrando", self.OK), 30), (self.lector("cerrada", self.OK), 60))
        onces = [t for i, t, _ in oido if i == 11]
        self.assertEqual(len(onces), 1, oido)
        self.assertLess(onces[0] - (100 + 90), 60, oido)

    def test_B10_el_vaiven_del_lector_con_la_valvula_no_llena_el_telefono(self):
        for p in (13, 30, 60):
            with self.subTest(periodo=p):
                ronda = [(self.lector("cerrando"), p), (self.lector("falla"), p), (self.lector("cerrando", self.OK), p)]
                oido = self.oye(*ronda * (3600 // (3 * p)))
                self.assertLessEqual(len(oido), 8, oido)

    def test_la_recuperacion_c_pide_que_lo_ultimo_oido_sea_abierta(self):
        self.oye((self.lector("cerrando"), 30), (self.lector("falla"), 60), (self.lector("cerrada"), 60))
        prev = {**self.p, "avisadas": {k: v for k, v in self.p["avisadas"].items() if k != "c"}}
        ms = int(self.t * 1000)
        cerrada = self.lector("cerrada")
        self.assertFalse(fv._cierre_logrado(prev, "5", ms, cerrada))           # «cerrado» ya se oyó después de «abierta»
        prev["avisadas"] = {"5": [ms - 3000], "5a": [ms - 2000]}
        self.assertTrue(fv._cierre_logrado(prev, "5", ms, cerrada))
        self.assertFalse(fv._cierre_logrado(prev, "5", ms, self.lector("desconocida")))

    def test_una_frase_oida_con_la_valvula_en_falla_no_cuenta_como_cierre_avisado(self):
        self.oye((self.lector("falla"), 60))
        self.assertFalse(self.p["cierre_sonado"])

    def test_M2_lector_que_va_y_viene_con_la_valvula_atascada_como_mucho_4_en_una_hora(self):
        ronda = [(self.lector("falla"), 30), (self.lector("cerrando", self.OK), 5), (self.lector("cerrada", self.OK), 40)]
        oido = self.oye(*ronda * (3600 // 75))
        self.assertLessEqual(len(oido), 4, oido)


if __name__ == "__main__":
    unittest.main()
