"""A-46 · el hub llama a las reglas de aviso y guarda su historial (diagnostico/avisos_hub.py), solo host: sin broker."""
import datetime
import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock
from zoneinfo import ZoneInfo

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from diagnostico import avisos_hub as ah  # noqa: E402
from diagnostico import hub_frases as h  # noqa: E402

B = "sitio/zona/agua-0001"
RD = ZoneInfo("America/Santo_Domingo")
MEDIODIA = datetime.datetime(2026, 12, 10, 12, tzinfo=RD).timestamp()
MEDIANOCHE = datetime.datetime(2026, 12, 10, 0, tzinfo=RD).timestamp()
CERRADA, ABIERTA = {"casa_cerrada": True}, {"casa_cerrada": False}
H = 3600
VIVO = B + "/hub/vivo"


BASE = None


def setUpModule():
    global BASE
    BASE = tempfile.TemporaryDirectory(prefix="avisos-hub-")


def tearDownModule():
    BASE.cleanup()


class Pi:
    """La Pi, el broker (sus retenidos) y el nodo. El reloj de verdad es `real`; el de la Pi puede estar mal puesto."""

    def __init__(self, inicio=MEDIODIA, apagadas=("nivel_deriva",)):
        self.real, self.mono, self.error, self.sincronizada = inicio, 500.0, 0.0, True
        self.arranque, self.apagadas = "a1", apagadas
        self.carpeta = tempfile.mkdtemp(dir=BASE.name)
        self.retenidos, self.salidas, self.registro = {}, [], []
        self.nivel, self.gal, self.gal_min = 150.0, 1000.0, 0.0
        self.hub = None

    def publicar(self, topico, texto):
        dato = json.loads(texto)
        self.salidas.append((topico, dato))
        self.retenidos[topico] = dato

    def avisos_nuevos(self):
        """Lo que haría Home Assistant: cada (regla, episodio) distinto, una vez."""
        out = []
        for t, d in self.salidas:
            if "/hub/aviso/" in t and (d["aviso"], d["episodio"]) not in out:
                out.append((d["aviso"], d["episodio"]))
        return out

    def reglas(self):
        return [r for r, _ in self.avisos_nuevos()]

    def servicio(self, retenidos=(), cola=(), reglas=None):
        """Arranca el servicio. `cola`: lo que el broker le guardó; llega antes que los retenidos."""
        avisos = ah.Avisos(self.publicar, self.carpeta, pared=lambda: self.real + self.error, mono=lambda: self.mono,
                           hora_ok=lambda: self.sincronizada, arranque=self.arranque, apagadas=self.apagadas,
                           log=self.registro.append, reglas=reglas)
        self.hub = h.Hub(self.publicar, pared=lambda: self.real + self.error, mono=lambda: self.mono,
                         disco=self.carpeta + "/estado.json", avisos=avisos)
        self.hub.al_suscribir()
        for tema, dato in cola:
            self.llega(tema, dato)
        for topico, dato in list(self.retenidos.items()):
            self.hub.mensaje(topico, json.dumps(dato).encode(), True)
        for tema, dato in retenidos:
            self.llega(tema, dato, True)
        self.duerme(h.VENTANA_ARRANQUE_S + 1)
        self.hub.tic()
        return self

    def duerme(self, s):
        self.real += s
        self.mono += s

    def corte_de_luz(self, apagada, reloj_atrasado=True):
        """La Pi se apaga sin despedirse y vuelve con la hora donde la dejó."""
        self.real += apagada
        self.mono, self.arranque = 20.0, self.arranque + "x"
        if reloj_atrasado:
            self.error -= apagada
            self.sincronizada = False

    def ntp(self):
        self.error, self.sincronizada = 0.0, True

    def llega(self, tema, dato, retenido=False):
        self.hub.mensaje(f"{B}/{tema}", json.dumps(dato).encode(), retenido)

    def minutos(self, n, baja=0.0, gal_min=0.0):
        """El nodo publica cada minuto; el nivel baja `baja` cm por minuto y entran `gal_min` gal por minuto."""
        for _ in range(int(n)):
            self.duerme(60)
            self.nivel -= baja
            self.gal += gal_min
            ts = int(self.real)
            self.llega("nivel", {"v": round(self.nivel, 2), "u": "cm", "valido": True, "ts": ts})
            self.llega("medidor", {"total_gal": round(self.gal, 2), "ts": ts})
            self.hub.tic()
        return self


def leer(pi, archivo):
    with open(os.path.join(pi.carpeta, archivo), encoding="utf-8") as f:
        return json.load(f)


class Avisa(unittest.TestCase):
    def test_nivel_atascado_sale_en_su_topico_con_su_forma(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(25 * 60, gal_min=0.1)
        self.assertEqual(pi.reglas(), ["nivel_atascado"])
        dato = pi.retenidos[B + "/hub/aviso/nivel_atascado"]
        self.assertEqual(set(dato), {"aviso", "episodio", "t", "hora_confirmada", "evidencia"})
        self.assertAlmostEqual(dato["t"], pi.real, delta=3700)
        self.assertGreaterEqual(dato["evidencia"]["entrada_gal"], 50)

    def test_sin_fallas_no_dice_nada(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(27 * 60)
        self.assertEqual(pi.avisos_nuevos(), [])

    def test_consumo_nocturno(self):
        pi = Pi(MEDIANOCHE).servicio([("config/state", ABIERTA)]).minutos(90, gal_min=1)
        self.assertEqual(pi.reglas(), ["consumo_nocturno"])

    def test_casa_cerrada_4_dias_y_fuga_a_la_hora_60(self):
        """La casa solo se publica al cambiar: su última muestra se conserva aunque sea más vieja que la ventana."""
        pi = Pi().servicio([("config/state", CERRADA)])
        for _ in range(60):
            for i in range(60):                          # 60 h: las muestras de cada hora y una evaluación
                pi.hub.avisos.nodos[B]["propias"].append((pi.mono + i * 60, "nivel_cm", 150.0))
            pi.duerme(H)
            pi.minutos(1)
        self.assertEqual(pi.reglas(), [])
        self.assertGreater(pi.mono - pi.hub.avisos.nodos[B]["propias"][0][0], ah.POR_MINUTO_S)
        pi.minutos(120, baja=0.06)
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])

    def test_la_casa_y_la_bomba_se_conservan_mas_alla_de_los_15_dias(self):
        filas = [(0.0, "casa_cerrada", False), (10.0, "casa_cerrada", True), (20.0, "bomba_permiso", "cortada")]
        self.assertEqual(ah._compactar(filas, 40 * ah.DIA), filas[1:])

    def test_un_riego_permitido_no_avisa_ni_si_el_servicio_muere_despues(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(30)
        pi.llega("evento", {"tipo": "consumo_permitido", "hasta_min": 200, "ts": int(pi.real)})
        pi.servicio([("config/state", CERRADA)])                    # muere en el acto: el evento ya no vuelve
        pi.minutos(180, baja=0.1)
        self.assertEqual(pi.avisos_nuevos(), [])

    def test_un_riego_que_espero_en_la_cola_termina_a_su_hora(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(10)
        cola = [("evento", {"tipo": "consumo_permitido", "hasta_min": 60, "ts": int(pi.real)})]
        pi.duerme(5 * H)
        pi.servicio([("config/state", CERRADA)], cola).minutos(100, baja=0.1)
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])

    def test_lo_que_ya_dijo_el_nodo_no_se_repite_y_lo_viejo_de_la_cola_no_calla(self):
        pi = Pi().servicio([("config/state", CERRADA)])
        pi.llega("evento", {"tipo": "consumo_anormal", "ts": int(pi.real)})
        pi.minutos(90, baja=0.1)
        self.assertEqual(pi.avisos_nuevos(), [])
        otra = Pi().servicio([("config/state", CERRADA)], [("evento", {"tipo": "consumo_anormal", "ts": int(MEDIODIA - 9 * H)})])
        otra.minutos(90, baja=0.1)
        self.assertEqual(otra.reglas(), ["nivel_baja_sin_causa"])


class NadaSeBorra(unittest.TestCase):
    def test_ha_apagado_y_dos_avisos_seguidos_los_dos_quedan(self):
        """Home Assistant solo ve los retenidos al volver."""
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(24 * 60 + 5, gal_min=0.1)
        pi.minutos(100, baja=0.1)
        self.assertEqual({r for r in pi.reglas()}, {"nivel_atascado", "nivel_baja_sin_causa"})
        for r in ("nivel_atascado", "nivel_baja_sin_causa"):
            self.assertEqual(pi.retenidos[f"{B}/hub/aviso/{r}"]["aviso"], r)

    def test_dos_avisos_en_el_mismo_minuto(self):
        def siempre(regla):
            return lambda hist, ahora, est: ([] if est else [{"aviso": regla, "t": ahora, "evidencia": {}}], {regla: {"x": 1}})
        pi = Pi().servicio([("config/state", CERRADA)], reglas={r: siempre(r) for r in ah.REGLAS})
        self.assertEqual(set(pi.reglas()), set(ah.REGLAS) - {"nivel_deriva"})

    def test_sin_broker_sale_al_volver_y_el_broker_vacio_lo_recupera(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(30)
        pi.hub.al_desconectar()
        pi.hub.conectado = False
        pi.minutos(90, baja=0.1)                                     # los mensajes llegan, publicar no se puede
        self.assertEqual(pi.avisos_nuevos(), [])
        pi.hub.al_suscribir()
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])
        pi.retenidos.clear()
        pi.hub.al_desconectar()
        pi.hub.al_suscribir()
        self.assertIn(B + "/hub/aviso/nivel_baja_sin_causa", pi.retenidos)
        self.assertEqual(len(pi.avisos_nuevos()), 1)

    def test_muere_entre_guardar_y_publicar(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(30)
        bien, pi.hub.avisos.publicar = pi.publicar, mock.Mock(side_effect=OSError)
        pi.minutos(90, baja=0.1)
        self.assertEqual(pi.avisos_nuevos(), [])
        pi.publicar = bien
        pi.servicio()
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])


    def test_corte_justo_despues_de_avisar_con_el_broker_vacio(self):
        pi = Pi().servicio([("config/state", CERRADA)])
        while not pi.avisos_nuevos():
            pi.minutos(1, baja=0.1)
        pi.retenidos.clear()
        pi.servicio([("config/state", CERRADA)]).minutos(3, baja=0.1)
        self.assertIn(B + "/hub/aviso/nivel_baja_sin_causa", pi.retenidos)
        self.assertEqual(len(pi.avisos_nuevos()), 1)


class Reinicios(unittest.TestCase):
    def avisado(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(120, baja=0.1)
        self.assertEqual(len(pi.avisos_nuevos()), 1)
        return pi

    def test_reiniciar_no_repite(self):
        pi = self.avisado()
        for _ in range(5):
            pi.servicio([("config/state", CERRADA)]).minutos(20)
        self.assertEqual(len(pi.avisos_nuevos()), 1)

    def test_corte_de_luz_no_repite(self):
        pi = self.avisado()
        pi.corte_de_luz(3 * H)
        pi.servicio([("config/state", CERRADA)]).minutos(10)
        pi.ntp()
        pi.minutos(120)
        self.assertEqual(len(pi.avisos_nuevos()), 1)

    def test_corte_de_luz_a_mitad_del_fin_del_episodio_no_deja_mudo(self):
        pi = self.avisado()
        pi.minutos(23 * 60)
        pi.corte_de_luz(60)
        pi.servicio([("config/state", CERRADA)]).minutos(4 * 60)
        pi.minutos(120, baja=0.1)
        self.assertEqual(len(pi.avisos_nuevos()), 2)

    def test_con_el_estado_perdido_se_apoya_en_su_retenido(self):
        pi = self.avisado()
        with open(pi.carpeta + "/avisos_estado.json", "w") as f:
            f.write('{"arranque"')
        pi.servicio([("config/state", CERRADA)]).minutos(30)
        self.assertEqual(len(pi.avisos_nuevos()), 1)

    def test_un_episodio_nuevo_si_avisa_y_con_numero_mayor(self):
        pi = self.avisado()
        pi.error = -30 * ah.DIA                                      # y con la hora atrasada
        pi.sincronizada = False
        pi.minutos(26 * 60)
        pi.minutos(120, baja=0.1)
        (_, uno), (_, dos) = pi.avisos_nuevos()
        self.assertGreater(dos, uno)

    def test_consumo_nocturno_una_vez_por_noche_con_reinicio(self):
        pi = Pi(MEDIANOCHE).servicio([("config/state", ABIERTA)]).minutos(80, gal_min=1)
        pi.servicio([("config/state", ABIERTA)]).minutos(120, gal_min=1)
        self.assertEqual(len(pi.avisos_nuevos()), 1)


class Revision289(unittest.TestCase):
    def test_el_recordatorio_cuenta_el_tiempo_con_la_pi_apagada(self):              # M1
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(120, baja=0.1)
        self.assertEqual(len(pi.avisos_nuevos()), 1)
        pi.minutos(60)
        pi.corte_de_luz(30 * H)
        pi.servicio([("config/state", CERRADA)]).minutos(10)
        pi.ntp()
        pi.minutos(130, baja=0.1)
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"] * 2)

    def test_un_aviso_retenido_sin_fondo_no_deja_mudo(self):                       # B1
        pi = Pi().servicio([("config/state", CERRADA)])
        hondo = []
        for _ in range(100000):
            hondo = [hondo]
        a = pi.hub.avisos
        a.mensaje(B, "hub/aviso/nivel_atascado",
                  {"aviso": "nivel_atascado", "episodio": 5, "t": int(pi.real), "evidencia": hondo}, True, True)
        a.cerrar()
        self.assertEqual(a.nodos[B]["numero"]["nivel_atascado"], 5)
        self.assertNotIn("evidencia", leer(pi, "avisos_estado.json")["nodos"][B]["ultimos"]["nivel_atascado"])

    def test_la_cola_vieja_no_tapa_el_estado_retenido_mas_nuevo(self):              # B2
        vieja = {"casa_cerrada": False, "ts": int(MEDIODIA - 5 * H)}
        nueva = {"casa_cerrada": True, "ts": int(MEDIODIA - 2 * H)}
        pi = Pi().servicio([("config/state", nueva)], cola=[("config/state", vieja)])
        self.assertEqual([x[2] for x in pi.hub.avisos.nodos[B]["propias"] if x[1] == "casa_cerrada"][-1], True)


class NumerosEnormes(unittest.TestCase):
    def test_un_entero_enorme_no_es_un_numero(self):
        for v in (10 ** 400, -10 ** 400, float("inf"), float("nan"), True, "1"):
            self.assertFalse(ah._num(v), repr(v)[:20])
        self.assertTrue(ah._num(10 ** 20))


class LaHora(unittest.TestCase):
    def test_saltos_sin_fallas_no_inventan(self):
        for salto in (-40 * ah.DIA, -10 * H, -H, H, 10 * H, 40 * ah.DIA):
            with self.subTest(salto=salto):
                pi = Pi().servicio([("config/state", CERRADA)]).minutos(60)
                pi.error += salto
                pi.sincronizada = False
                pi.minutos(130)
                pi.ntp()
                pi.minutos(130)
                self.assertEqual(pi.avisos_nuevos(), [])

    def test_despues_de_un_salto_no_se_queda_callado(self):
        for salto in (-40 * ah.DIA, -10 * H, 10 * H, 40 * ah.DIA):
            for vuelve in (True, False):
                with self.subTest(salto=salto, vuelve=vuelve):
                    pi = Pi().servicio([("config/state", CERRADA)]).minutos(60)
                    pi.error += salto
                    pi.sincronizada = False
                    pi.minutos(30)
                    if vuelve:
                        pi.ntp()
                    pi.minutos(100, baja=0.1)
                    self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])

    def test_baja_lenta_con_la_pi_apagada_no_es_una_baja_en_2_h(self):
        """9 cm en 20 h, sin saber la hora: para la Pi pasaron 5 minutos."""
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(60)
        pi.corte_de_luz(20 * H)
        pi.nivel -= 9
        pi.servicio([("config/state", CERRADA)]).minutos(60)
        self.assertEqual(pi.avisos_nuevos(), [])
        pi.ntp()
        pi.minutos(60)
        self.assertEqual(pi.avisos_nuevos(), [])

    def test_la_pi_arranca_sin_hora_y_avisa_igual(self):
        pi = Pi()
        pi.error, pi.sincronizada = -300 * ah.DIA, False
        pi.servicio([("config/state", CERRADA)]).minutos(120, baja=0.1)
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])
        self.assertFalse(pi.retenidos[B + "/hub/aviso/nivel_baja_sin_causa"]["hora_confirmada"])

    def test_corte_de_luz_durante_un_riego(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(10)
        pi.llega("evento", {"tipo": "consumo_permitido", "hasta_min": 240, "ts": int(pi.real)})
        pi.corte_de_luz(30 * 60)
        pi.servicio([("config/state", CERRADA)]).minutos(100, baja=0.1)
        pi.servicio([("config/state", CERRADA)]).minutos(60, baja=0.1)
        self.assertEqual(pi.avisos_nuevos(), [])

    def test_la_madrugada_espera_a_tener_hora(self):
        pi = Pi(MEDIODIA)
        pi.error, pi.sincronizada = MEDIANOCHE - MEDIODIA, False      # es mediodía y la Pi cree que son las 12 de la noche
        pi.servicio([("config/state", ABIERTA)]).minutos(120, gal_min=1)
        self.assertEqual(pi.avisos_nuevos(), [])
        self.assertEqual(pi.retenidos[VIVO]["reglas"]["consumo_nocturno"], "espera_hora")
        pi.ntp()
        pi.minutos(5, gal_min=1)
        self.assertEqual(pi.avisos_nuevos(), [])
        otra = Pi(MEDIANOCHE)
        otra.error, otra.sincronizada = -5 * H, False
        otra.servicio([("config/state", ABIERTA)]).minutos(90, gal_min=1)
        otra.ntp()
        otra.minutos(2, gal_min=1)
        self.assertEqual(otra.reglas(), ["consumo_nocturno"])        # lo recibido antes de tener hora también cuenta

    def test_con_la_hora_de_vuelta_cuenta_lo_de_antes_del_corte(self):
        pi = Pi(MEDIANOCHE).servicio([("config/state", ABIERTA)]).minutos(40, gal_min=1)
        pi.corte_de_luz(5 * 60)
        pi.servicio([("config/state", ABIERTA)]).minutos(30, gal_min=1)
        self.assertEqual(pi.avisos_nuevos(), [])
        pi.ntp()
        pi.minutos(2, gal_min=1)
        self.assertEqual(pi.reglas(), ["consumo_nocturno"])

    def test_un_salto_quita_la_hora_confirmada(self):
        pi = Pi(MEDIODIA).servicio([("config/state", ABIERTA)]).minutos(5)
        pi.error, pi.sincronizada = MEDIANOCHE - MEDIODIA, False      # alguien la puso en las 12 de la noche
        pi.minutos(120, gal_min=1)
        self.assertEqual(pi.avisos_nuevos(), [])

    def test_un_dia_sin_internet_no_quita_la_hora(self):
        pi = Pi(MEDIANOCHE - 12 * H).servicio([("config/state", ABIERTA)])
        pi.sincronizada = False
        pi.minutos(12 * 60)
        pi.servicio([("config/state", ABIERTA)]).minutos(80, gal_min=1)
        self.assertEqual(pi.reglas(), ["consumo_nocturno"])

    def test_el_reloj_del_nodo_no_manda(self):
        """Medidas y estados llevan la hora de llegada, aunque el `ts` del nodo venga de otro año."""
        for ts in (5, 4_000_000_000):
            pi = Pi().servicio([("config/state", {**CERRADA, "ts": ts})])
            for _ in range(100):
                pi.duerme(60)
                pi.nivel -= 0.1
                pi.llega("nivel", {"v": pi.nivel, "u": "cm", "valido": True, "ts": ts})
                pi.hub.tic()
            self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"], ts)

    def test_lo_que_tiene_hora_futura_no_cuenta_y_se_descarta(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(10)
        a = pi.hub.avisos
        n = a.nodos[B]
        n["viejas"].append((pi.real + 9 * H, "nivel_cm", 1.0))
        self.assertNotIn(1.0, [x["valor"] for x in a.historial(n, pi.real) if x["senal"] == "nivel_cm"])
        a.compactar()
        self.assertEqual(n["viejas"], [])


class Retenidos(unittest.TestCase):
    def test_un_retenido_no_es_una_medida(self):
        pi = Pi().servicio([("config/state", CERRADA), ("nivel", {"v": 300, "u": "cm", "valido": True, "ts": 5}),
                            ("medidor", {"total_gal": 5, "ts": 5})])
        for _ in range(8):
            pi.minutos(1)
            pi.llega("nivel", {"v": 300, "u": "cm", "valido": True, "ts": 5}, retenido=True)
        self.assertEqual(pi.avisos_nuevos(), [])
        self.assertNotIn(300.0, [x[2] for x in pi.hub.avisos.nodos[B]["propias"]])

    def test_un_estado_retenido_viejo_no_pisa_al_nuevo(self):
        pi = Pi().servicio([("bomba/state", {"permiso": "permitida", "ts": int(MEDIODIA)})]).minutos(10)
        pi.llega("bomba/state", {"permiso": "cortada", "ts": int(pi.real)})
        pi.minutos(5)
        pi.llega("bomba/state", {"permiso": "permitida", "ts": int(MEDIODIA)}, retenido=True)
        self.assertEqual([x[2] for x in pi.hub.avisos.nodos[B]["propias"] if x[1] == "bomba_permiso"][-1], "cortada")

    def test_datos_raros_se_ignoran(self):
        pi = Pi().servicio()
        for tema, dato in (("nivel", {"valido": True}), ("nivel", {"valido": True, "v": "9"}), ("nivel", {"valido": False, "v": 9}),
                           ("nivel", {"valido": True, "v": float("nan")}), ("nivel", {"valido": True, "v": 9, "u": "psi"}),
                           ("medidor", {"total_gal": True}), ("config/state", {"casa_cerrada": 1}), ("config/state", {}),
                           ("bomba/state", {"permiso": ["x"]}), ("bomba/state", {"permiso": "x"}),
                           ("evento", {"tipo": "consumo_permitido", "hasta_min": -5}), ("evento", {"tipo": "consumo_permitido"}),
                           ("evento", {"tipo": "consumo_permitido", "hasta_min": 1e9}), ("evento", {"tipo": ["x"]}),
                           ("hub/aviso/nivel_atascado", {"episodio": 9e12})):
            pi.llega(tema, dato)
        self.assertEqual(pi.hub.avisos.nodos[B]["propias"], [])
        self.assertEqual(pi.registro, [])


class Disco(unittest.TestCase):
    def test_historial_danado_o_a_medias(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(60)
        ruta = pi.carpeta + "/avisos_historial.json"
        with open(ruta, encoding="utf-8") as f:
            entero = f.read()
        d = json.loads(entero)
        filas = d["nodos"][B]["propias"]
        raro = {**d, "nodos": {B: {"propias": [[1], "x", None, ["a", "nivel_cm", 1], [5, "nivel_cm", "x"], [5, "otra", 1],
                                                [5, "casa_cerrada", [1]], *filas], "viejas": 7}, "x": 3}}
        for texto in ("", "{", entero[:len(entero) // 2], "[]", "null", '{"nodos": 3}', json.dumps({**d, "nodos": [1]}),
                      json.dumps(raro), json.dumps({**d, "mono": 10 ** 400}), "[" * 100000, "\x00" * 50):
            for archivo in ("avisos_historial.json", "avisos_estado.json"):
                with open(pi.carpeta + "/" + archivo, "w", encoding="utf-8") as f:
                    f.write(texto)
            pi.salidas.clear()
            pi.nivel = 150.0
            pi.servicio([("config/state", CERRADA)]).minutos(30)
            self.assertEqual(pi.avisos_nuevos(), [], texto[:30])
            pi.minutos(90, baja=0.1)
            self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"], texto[:30])
            pi.retenidos.clear()

    def test_una_fila_mala_no_pierde_las_buenas(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(60)
        d = leer(pi, "avisos_historial.json")
        buenas = len(d["nodos"][B]["propias"])
        d["nodos"][B]["propias"] += [[1], [5, "nivel_cm", None], [9e9, "nivel_cm", 3.0]]
        with open(pi.carpeta + "/avisos_historial.json", "w", encoding="utf-8") as f:
            json.dump(d, f)
        pi.servicio()
        self.assertEqual(len(pi.hub.avisos.nodos[B]["propias"]), buenas)

    def test_se_escribe_cada_5_min_y_lo_urgente_en_el_acto(self):
        pi = Pi().servicio([("config/state", CERRADA)])
        with mock.patch.object(ah.os, "replace", wraps=os.replace) as r:
            pi.minutos(60)
        historiales = [c for c in r.call_args_list if "historial" in c.args[1]]
        self.assertEqual(len(historiales), 12)
        self.assertLessEqual(len(r.call_args_list), 25)
        pi.llega("config/state", ABIERTA)
        self.assertEqual([x[2] for x in leer(pi, "avisos_estado.json")["nodos"][B]["propias"]][-1], False)

    def test_corte_al_escribir_deja_el_anterior(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(30)
        antes = leer(pi, "avisos_historial.json")
        with mock.patch.object(ah.os, "fsync", side_effect=OSError):
            pi.minutos(30)
        self.assertEqual(leer(pi, "avisos_historial.json"), antes)
        self.assertEqual(pi.retenidos[VIVO]["disco"], "falla")
        pi.minutos(6)
        self.assertEqual(pi.retenidos[VIVO]["disco"], "ok")

    def test_disco_lleno_avisa_igual(self):
        pi = Pi()
        pi.carpeta = "/no/existe"
        pi.servicio([("config/state", CERRADA)]).minutos(120, baja=0.1)
        self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])

    def test_tamano_del_historial(self):
        ahora = 20.0 * ah.DIA
        filas = [(t * 60.0 + 7, s, float(t)) for t in range(20 * 1440) for s in ah.MEDIDAS]
        c = ah._compactar(filas, ahora)
        for s in ah.MEDIDAS:
            ts = [t for t, x, _ in c if x == s]
            self.assertAlmostEqual(sum(ahora - t <= 2 * ah.DIA for t in ts), 2880, delta=61)
            self.assertAlmostEqual(sum(ahora - t > 2 * ah.DIA for t in ts), 13 * 24, delta=61)
            self.assertLessEqual(ahora - ts[0], 15 * ah.DIA)
        self.assertEqual(ah._compactar(c, ahora), c)
        viejo = [f for f in c if ahora - f[0] > 3 * ah.DIA]
        self.assertEqual({t for t, s, _ in viejo if s == "nivel_cm"}, {t for t, s, _ in viejo if s == "medidor_gal"})

    def test_por_hora_el_medidor_es_el_del_momento_del_nivel(self):
        filas = [(3400.0, "medidor_gal", 100.0), (3410.0, "nivel_cm", 150.0), (3500.0, "medidor_gal", 200.0)]
        self.assertEqual(ah._compactar(filas, 5.0 * ah.DIA), filas[:2])

    def test_deriva_con_el_historial_por_hora(self):
        """Encendida: 0,6 cm por día durante 15 días sale con lo guardado por hora; quieto, no."""
        for baja, sale in ((0.6 / 1440, ["nivel_deriva"]), (0.0, [])):
            pi = Pi(apagadas=("nivel_atascado", "nivel_baja_sin_causa", "consumo_nocturno"))
            pi.servicio([("config/state", CERRADA)])
            a = pi.hub.avisos
            for i in range(15 * 1440):
                a.nodos[B]["propias"].append((pi.mono + i * 60, "nivel_cm", 150 - i * baja))
                a.nodos[B]["propias"].append((pi.mono + i * 60, "medidor_gal", 1000.0))
            pi.duerme(15 * ah.DIA)
            a.compactar()
            pi.hub.tic()
            self.assertEqual(pi.reglas(), sale)


class CadaReglaAparte(unittest.TestCase):
    def reglas(self, **malas):
        return {**ah.cargar_reglas(), **malas}

    def test_una_que_revienta_no_tumba_a_las_demas_ni_a_las_frases(self):
        for mala in (mock.Mock(side_effect=RuntimeError("x")), ImportError("falta"), lambda *a: 5, lambda *a: ([], {})):
            pi = Pi().servicio([("config/state", CERRADA)], reglas=self.reglas(nivel_atascado=mala))
            pi.llega("valvula/state", {"estado": "cerrada", "cerrada_por": "fuga", "bloqueo_fuga": True})
            pi.minutos(100, baja=0.1)
            self.assertEqual(pi.reglas(), ["nivel_baja_sin_causa"])
            self.assertEqual(pi.retenidos[B + "/hub/frase"]["id"], 7)
            self.assertEqual(pi.retenidos[VIVO]["reglas"], {"nivel_atascado": "falla", "nivel_deriva": "apagada",
                                                            "nivel_baja_sin_causa": "ok", "consumo_nocturno": "ok"})
            self.assertEqual(sum("nivel_atascado falló" in x for x in pi.registro), 2)      # una vez por hora

    def test_las_dos_de_consumo_no_se_tumban_entre_si(self):
        from diagnostico import avisos_consumo_hub as ac
        baja, noche = "nivel_baja_sin_causa", "consumo_nocturno"
        for rota, mala, buena, correr in (
                ("_seguido", noche, baja, lambda: Pi().servicio([("config/state", CERRADA)]).minutos(100, baja=0.1)),
                ("_baja", baja, noche,
                 lambda: Pi(MEDIANOCHE).servicio([("config/state", ABIERTA)]).minutos(90, gal_min=1))):
            with self.subTest(rota=mala), mock.patch.object(ac, rota, side_effect=RuntimeError("x")):
                pi = correr()
                self.assertEqual(pi.reglas(), [buena])
                vivo = pi.retenidos[VIVO]["reglas"]
                self.assertEqual((vivo[mala], vivo[buena]), ("falla", "ok"))

    def test_todo_el_modulo_roto_deja_las_frases(self):
        pi = Pi().servicio([("config/state", CERRADA)])
        roto = mock.Mock()
        for que in ("mensaje", "tic", "reconectar", "olvidar"):
            getattr(roto, que).side_effect = RuntimeError("x")
        pi.hub.avisos = roto
        pi.llega("valvula/state", {"estado": "cerrada", "cerrada_por": "fuga", "bloqueo_fuga": True})
        pi.minutos(3)
        pi.hub.al_desconectar()
        pi.hub.al_suscribir()
        self.assertEqual(pi.retenidos[B + "/hub/frase"]["id"], 7)

    def test_una_falla_suelta_no_se_da_por_falla(self):
        verdadera, veces = ah.cargar_reglas()["nivel_atascado"], []

        def una(*a):
            veces.append(1)
            if len(veces) == 3:
                raise RuntimeError
            return verdadera(*a)
        pi = Pi().servicio([("config/state", CERRADA)], reglas=self.reglas(nivel_atascado=una)).minutos(10)
        self.assertEqual({d["reglas"]["nivel_atascado"] for t, d in pi.salidas if t == VIVO}, {"ok"})


class Vivo(unittest.TestCase):
    def test_cada_minuto_con_la_hora(self):
        pi = Pi().servicio([("config/state", CERRADA)])
        n = len([1 for t, _ in pi.salidas if t == VIVO])
        pi.minutos(10)
        latidos = [d for t, d in pi.salidas if t == VIVO]
        self.assertEqual(len(latidos), n + 10)
        self.assertEqual((latidos[-1]["t"], latidos[-1]["hora_confirmada"], latidos[-1]["disco"]), (int(pi.real), True, "ok"))

    def test_un_nodo_olvidado_deja_de_latir(self):
        pi = Pi().servicio([("config/state", CERRADA)]).minutos(3)
        pi.hub.mensaje(B + "/hub/frase", b"")
        n = len(pi.salidas)
        pi.duerme(120)
        pi.hub.tic()
        self.assertEqual(len(pi.salidas), n)


class Encendido(unittest.TestCase):
    def test_de_fabrica_solo_nivel_atascado(self):
        todas = set(ah.REGLAS)
        self.assertEqual(set(h.reglas_apagadas({})), todas - {"nivel_atascado"})
        self.assertEqual(set(ah.Avisos(print, reglas={}).apagadas), todas - {"nivel_atascado"})
        si = {f"HUB_{r.upper()}": "1" for r in todas}
        self.assertEqual(h.reglas_apagadas(si), [])
        self.assertEqual(set(h.reglas_apagadas({**si, "HUB_NIVEL_ATASCADO": "0", "HUB_CONSUMO_NOCTURNO": "quizás"})),
                         {"nivel_atascado", "consumo_nocturno"})

    def test_el_ejemplo_del_servicio_trae_lo_de_fabrica(self):
        texto = (RAIZ / "diagnostico/servicio/agua-hub-frases.env.ejemplo").read_text(encoding="utf-8")
        entorno = dict(x.split("=", 1) for x in texto.splitlines() if "=" in x and not x.startswith("#"))
        for r in ah.REGLAS:
            self.assertIn(f"HUB_{r.upper()}", entorno)
        self.assertEqual(h.reglas_apagadas(entorno), h.reglas_apagadas({}))

    def test_el_servicio_monta_los_avisos_junto_a_su_estado(self):
        d = tempfile.mkdtemp(dir=BASE.name)
        a = h.crear_avisos(print, {"STATE_DIRECTORY": d})
        self.assertEqual(a.f_historial, os.path.join(d, "avisos_historial.json"))
        self.assertFalse([r for r, f in a.reglas.items() if isinstance(f, Exception)])
        with mock.patch.object(h, "avisos_hub", None):
            self.assertIsNone(h.crear_avisos(print, {}))

    def test_se_suscribe_a_lo_que_usan(self):
        for tema in ("nivel", "medidor", "config/state", "bomba/state", "evento", "hub/aviso/+", "hub/nivel_invalido"):
            self.assertIn("+/+/+/" + tema, h.SUSCRIPCIONES)


if __name__ == "__main__":
    unittest.main()
