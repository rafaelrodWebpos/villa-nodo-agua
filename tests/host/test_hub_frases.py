"""TC-VIG-A14 · FR-VIG-09 · el proceso del hub (diagnostico/hub_frases.py), solo host: sin broker ni paho."""
import json
import pathlib
import sys
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from diagnostico import frases_visibilidad as fv  # noqa: E402
from diagnostico import hub_frases as h  # noqa: E402

B = "sitio/zona/agua-0001"
FRASE = B + "/hub/frase"


class Banco:
    def __init__(self):
        self.t = 1000.0
        self.salidas = []
        self.hub = h.Hub(lambda t, m: self.salidas.append((t, json.loads(m))), pared=lambda: 1.8e9 + self.t,
                         mono=lambda: self.t)

    def llega(self, tema, dato, base=B):
        self.hub.mensaje(f"{base}/{tema}", json.dumps(dato).encode())

    def pasan(self, segundos):
        for _ in range(int(segundos)):
            self.t += 1
            self.hub.tic()

    def arrancado(self, *mensajes):
        self.hub.al_suscribir()
        for tema, dato in mensajes:
            self.llega(tema, dato)
        self.pasan(h.VENTANA_ARRANQUE_S + 1)
        return self


CERRADA = ("config/state", {"casa_cerrada": True})
CERRADA_SONDAS = ("valvula/state", {"estado": "cerrada", "cerrada_por": "sondas", "bloqueo_fuga": False})
DOS_SIN = (("fuga/1", {"estado": "abierta"}), ("fuga/2", {"estado": "corto"}))
# todo lo que el nodo tiene retenido: sin verlo completo el hub no da una buena noticia tras reiniciar
SECO = (CERRADA, ("bateria", {"estado": "ok"}), ("red", {"estado": "presente"}),
        ("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno", "bloqueo_fuga": False}),
        *((f"fuga/{n}", {"estado": "seca"}) for n in range(1, 9)))
FUGA = ("valvula/state", {"estado": "cerrada", "cerrada_por": "fuga", "bloqueo_fuga": True})


class Proceso(unittest.TestCase):
    def test_publica_la_frase_del_yaml_y_solo_hub_frase(self):
        b = Banco().arrancado(CERRADA, CERRADA_SONDAS, *DOS_SIN)
        b.pasan(30)
        self.assertEqual({t for t, _ in b.salidas}, {FRASE})
        self.assertEqual(b.salidas[-1][1]["id"], 1)
        self.assertEqual(b.salidas[-1][1]["frase"], fv.frases()[1]["frase"])

    def test_nada_antes_de_terminar_el_arranque(self):
        b = Banco()
        for tema, dato in (CERRADA, *DOS_SIN):
            b.llega(tema, dato)
        b.pasan(100)                                    # sin suscripción no empieza la ventana
        self.assertEqual(b.salidas, [])
        b.hub.al_suscribir()
        b.pasan(h.VENTANA_ARRANQUE_S - 1)
        self.assertEqual(b.salidas, [])

    def test_corte_durante_el_arranque_reinicia_la_ventana_sin_perder_lo_juntado(self):
        b = Banco()
        b.hub.al_suscribir()
        b.llega("evento", {"tipo": "falla_vref"})
        b.hub.al_desconectar()
        b.pasan(60)
        self.assertFalse(b.hub.listo)
        b.hub.al_suscribir()
        b.pasan(60)
        self.assertEqual(b.salidas[-1][1]["id"], 4)

    def test_siembra_primero_aunque_la_frase_llegue_al_final(self):
        b = Banco().arrancado(CERRADA, CERRADA_SONDAS, ("evento", {"tipo": "falla_vref"}))
        b.pasan(30)
        vieja = b.salidas[-1][1]
        self.assertEqual(vieja["id"], 3)
        c = Banco().arrancado(CERRADA, CERRADA_SONDAS, ("hub/frase", vieja))     # hub reiniciado
        c.pasan(120)
        self.assertEqual(c.salidas, [])                 # no repite la frase ni publica un fin falso

    def test_el_evento_de_la_cola_termina_la_causa_sembrada(self):
        """La siembra va antes que todo: un `visibilidad` ok que llegó antes que el retenido no se pisa."""
        vieja = {"id": 3, "episodio": 5, "activas": {"vref": True, "adc": False}}
        c = Banco().arrancado(("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False}), *SECO, ("hub/frase", vieja))
        c.pasan(60)
        self.assertEqual(c.salidas[-1][1]["id"], None)

    def test_despues_del_arranque_no_lee_su_propio_retenido(self):
        b = Banco().arrancado(CERRADA)
        b.llega("hub/frase", {"id": 3, "episodio": 9, "activas": {"vref": True, "adc": False}})
        b.pasan(60)
        self.assertEqual(b.salidas, [])

    def test_al_reconectar_vuelve_a_publicar_la_ultima_y_sin_conexion_no_publica(self):
        b = Banco().arrancado(CERRADA, CERRADA_SONDAS, *DOS_SIN)
        b.pasan(30)
        n = len(b.salidas)
        b.hub.al_desconectar()
        b.llega("fuga/1", {"estado": "seca"})
        b.pasan(60)
        self.assertEqual(len(b.salidas), n)
        b.hub.al_suscribir()
        self.assertEqual(len(b.salidas), n + 1)
        self.assertEqual(b.salidas[-1][1]["id"], 2)

    def test_mensajes_rotos_o_ajenos_no_tumban_ni_crean_nada(self):
        b = Banco().arrancado()
        for topico, cuerpo in ((B + "/evento", b""), (B + "/evento", b"{"), (B + "/evento", b"\xff"),
                               (B + "/evento", b"[1]"), (B + "/evento", b"[" * 100000),
                               (B + "/valvula/set", b"{}"), ("a/b/clima-1/evento", b'{"tipo":"falla_vref"}'),
                               ("evento", b"{}")):
            b.hub.mensaje(topico, cuerpo)
        b.pasan(60)
        self.assertEqual(b.salidas, [])
        self.assertEqual(b.hub.nodos, {})

    def test_dos_nodos_no_se_mezclan(self):
        b = Banco().arrancado()
        b.llega("evento", {"tipo": "falla_vref"}, base="s/z/agua-0001")
        b.llega("nivel", {"valido": True}, base="s/z/agua-0002")
        b.pasan(60)
        self.assertEqual({t for t, _ in b.salidas}, {"s/z/agua-0001/hub/frase"})

    def test_las_suscripciones_cubren_lo_que_lee_la_biblioteca(self):
        for tema in ("fuga/+", "config/state", "evento", "visibilidad", "nivel", "valvula/state", "bateria", "red", "hub/frase"):
            self.assertIn("+/+/+/" + tema, h.SUSCRIPCIONES)


class SinDatosNoHayBuenaNoticia(unittest.TestCase):
    """Revisión de H2 (22-dic): broker sin retenidos o ACL incompleta daban «fin» con la fuga activa."""

    def fuga(self):
        b = Banco().arrancado(*SECO, FUGA)
        b.pasan(30)
        self.assertEqual(b.salidas[-1][1]["id"], 7)
        return b.salidas[-1][1]

    def test_broker_sin_retenidos_no_termina_la_fuga(self):
        vieja = self.fuga()
        c = Banco().arrancado(("hub/frase", vieja))
        c.pasan(7300)
        self.assertEqual(c.salidas, [])

    def test_acl_que_no_deja_leer_la_valvula_o_las_sondas(self):
        vieja = self.fuga()
        self.assertEqual(h.PRUEBA, {t for t, _ in SECO})                 # las 8 sondas y los 4 estados
        for quitado in ("valvula/state", "fuga/1", "fuga/8", "config/state", "bateria", "red"):
            resto = [m for m in SECO if m[0] != quitado]
            c = Banco().arrancado(*resto, ("hub/frase", vieja))
            c.pasan(120)
            self.assertNotIn(None, [s["id"] for _, s in c.salidas], quitado)
            self.assertEqual({s["episodio"] for _, s in c.salidas} - {vieja["episodio"]}, set(), quitado)

    def test_con_todos_los_datos_si_termina(self):
        c = Banco().arrancado(*SECO, ("hub/frase", self.fuga()))
        c.pasan(60)
        self.assertIsNone(c.salidas[-1][1]["id"])

    def test_los_datos_que_llegan_tarde_liberan(self):
        c = Banco().arrancado(("hub/frase", self.fuga()))
        c.pasan(600)
        for tema, dato in SECO:
            c.llega(tema, dato)
        c.pasan(60)
        self.assertIsNone(c.salidas[-1][1]["id"])

    def test_una_causa_mas_grave_sale_aunque_falten_datos(self):
        b = Banco().arrancado(("evento", {"tipo": "falla_vref"}), CERRADA)
        b.pasan(30)
        c = Banco().arrancado(("hub/frase", b.salidas[-1][1]))
        c.llega(*FUGA)
        c.pasan(60)
        self.assertEqual(c.salidas[-1][1]["id"], 7)

    def test_una_causa_menos_grave_se_guarda_sin_reemplazar_la_fuga(self):
        vieja = self.fuga()
        c = Banco().arrancado(("hub/frase", vieja))
        c.llega("evento", {"tipo": "falla_vref"})
        c.pasan(60)
        ultima = c.salidas[-1][1]
        self.assertEqual((ultima["id"], ultima["episodio"], ultima["frase"], ultima["activas"]["vref"]),
                         (7, vieja["episodio"], vieja["frase"], True))


class LaRegla(unittest.TestCase):
    ACT = {"vref": False, "adc": False, "lector_manda": False}

    def caso(self, salida, vistos=()):
        anterior = {"id": 7, "frase": "agua cerrada", "agua_abierta": False, "episodio": 5, "activas": self.ACT, "tapadas": []}
        viejo = {"id": 7, "abierta": False, "tapadas": [], "activas": self.ACT}
        n = {"previo": viejo, "ultima": anterior, "vistos": set(vistos)}
        return h._sin_buena_noticia(n, {**anterior, **salida}, {**viejo, "activas": salida.get("activas", self.ACT)}), anterior

    def test_no_cambia_a_la_de_agua_abierta_sin_ver_la_valvula(self):
        (salida, _), _ = self.caso({"agua_abierta": True, "frase": "otra", "episodio": 9})
        self.assertIsNone(salida)
        (salida, _), _ = self.caso({"agua_abierta": True, "frase": "otra", "episodio": 9}, ["valvula/state"])
        self.assertEqual(salida["frase"], "otra")

    def test_un_cambio_descartado_no_pierde_la_causa_nueva(self):
        nuevas = {**self.ACT, "vref": True}
        (salida, previo), anterior = self.caso({"id": 3, "frase": "otra", "episodio": 9, "activas": nuevas})
        self.assertEqual(salida, {**anterior, "activas": nuevas})
        self.assertEqual((previo["id"], previo["activas"]), (7, nuevas))


class Disco(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.ruta = tempfile.mkdtemp() + "/estado.json"

    def banco(self):
        b = Banco()
        b.hub = h.Hub(b.hub.publicar, pared=b.hub.pared, mono=b.hub.mono, disco=self.ruta)
        return b

    def test_corte_de_luz_con_el_broker_atrasado_no_repite_el_aviso(self):
        a = self.banco().arrancado(*SECO)
        for tema, dato in (FUGA,):
            a.llega(tema, dato)
        a.pasan(30)
        dada = a.salidas[-1][1]
        atrasada = {"id": None, "episodio": 0, "frase": ""}             # el broker no alcanzó a guardar
        for broker in ((("hub/frase", atrasada),), ()):
            c = self.banco().arrancado(*SECO, FUGA, *broker)
            c.pasan(60)
            self.assertEqual({s["episodio"] for _, s in c.salidas}, {dada["episodio"]}, broker)
            self.assertEqual(c.salidas[0][1]["id"], 7)

    def test_el_broker_mas_nuevo_gana_al_disco(self):
        a = self.banco().arrancado(*SECO, FUGA)
        a.pasan(30)
        nueva = {"id": None, "frase": "", "episodio": a.salidas[-1][1]["episodio"] + 1, "activas": {"vref": False, "adc": False}}
        c = self.banco().arrancado(*SECO, ("hub/frase", nueva))
        c.pasan(60)
        self.assertEqual(c.salidas, [])

    def test_el_evento_confirmado_durante_el_arranque_no_se_pierde(self):
        a = self.banco()
        a.hub.al_suscribir()
        a.llega("evento", {"tipo": "falla_vref"})                        # el hub muere antes de acabar la ventana
        c = self.banco().arrancado(CERRADA)
        c.pasan(30)
        self.assertEqual(c.salidas[-1][1]["id"], 3)
        with open(self.ruta) as f:
            self.assertEqual(json.load(f)["pendientes"], [])

    def test_archivo_roto_o_carpeta_que_no_existe_no_tumban_el_hub(self):
        for basura in ("{", "[]", '{"frases": 5}', '{"frases": {}, "pendientes": 3}', ""):
            with open(self.ruta, "w") as f:
                f.write(basura)
            self.banco().arrancado(CERRADA)
        self.ruta = "/no/existe/estado.json"
        b = self.banco().arrancado(CERRADA, *DOS_SIN)
        b.pasan(30)
        self.assertEqual(b.salidas[-1][1]["id"], 1)


class Systemd(unittest.TestCase):
    def test_el_aviso_no_bloquea_si_nadie_lee(self):
        import os, socket, tempfile
        d = tempfile.mkdtemp()
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as lector:
            lector.bind(d + "/n")
            os.environ["NOTIFY_SOCKET"] = d + "/n"
            try:
                for _ in range(2000):                       # la cola del kernel es mucho más corta
                    h.avisar_systemd("WATCHDOG=1")
                self.assertEqual(lector.recv(100), b"WATCHDOG=1")
            finally:
                del os.environ["NOTIFY_SOCKET"]


if __name__ == "__main__":
    unittest.main()
