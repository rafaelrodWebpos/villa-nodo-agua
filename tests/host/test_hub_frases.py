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
        c = Banco().arrancado(CERRADA, ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False}),
                              ("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno"}), ("hub/frase", vieja))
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
