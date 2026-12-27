"""TC-VIG-A14 · FR-VIG-09 · el proceso del hub (diagnostico/hub_frases.py), solo host: sin broker ni paho."""
import json
import pathlib
import sys
import os
import tempfile
import unittest

import yaml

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

    def llega(self, tema, dato, base=B, retenido=False):
        self.hub.mensaje(f"{base}/{tema}", json.dumps(dato).encode(), retenido)

    def pasan(self, segundos):
        for _ in range(int(segundos)):
            self.t += 1
            self.hub.tic()

    def arrancado(self, *mensajes, retenido=False):
        self.hub.al_suscribir()
        for tema, dato in mensajes:
            self.llega(tema, dato, retenido=retenido)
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
        for tema, dato in (CERRADA, CERRADA_SONDAS):          # el nodo vuelve a publicar
            b.llega(tema, dato)
        b.pasan(30)
        self.assertEqual(b.salidas[-1][1]["id"], 13)          # una sonda y el agua cerrada por las sondas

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


class BrokerAtrasado(unittest.TestCase):
    """2.ª revisión de H2: el broker vuelve con retenidos viejos (todo seco) y el disco sabe de la fuga."""

    def setUp(self):
        Disco.setUp(self)

    def escena(self):
        a = Disco.banco(self).arrancado(*SECO, FUGA)
        a.pasan(30)
        c = Disco.banco(self)
        c.repedidos = []
        c.hub.repedir = lambda: c.repedidos.append(c.t)
        c.arrancado(*SECO, ("nivel", {"valido": True}), retenido=True)   # un retenido no es «oír al nodo»
        return a.salidas[-1][1], c

    def test_con_el_nodo_mudo_no_hay_fin(self):
        dada, c = self.escena()
        c.pasan(7200)
        self.assertEqual({(s["id"], s["episodio"]) for _, s in c.salidas}, {(7, dada["episodio"])})
        self.assertEqual(c.repedidos, [])

    def sin_fin(self, c, dada):
        c.pasan(600)
        self.assertEqual({(s["id"], s["episodio"]) for _, s in c.salidas}, {(7, dada["episodio"])})

    def test_cae_solo_el_broker_y_vuelve_atrasado_con_el_hub_vivo(self):          # 3.ª revisión, caso 1
        a = Disco.banco(self).arrancado(*SECO, FUGA)
        a.pasan(30)
        dada = a.salidas[-1][1]
        a.hub.al_desconectar()
        a.pasan(10)
        a.hub.al_suscribir()
        for tema, dato in SECO:
            a.llega(tema, dato, retenido=True)
        a.pasan(600)
        self.assertEqual(a.salidas[-1][1]["episodio"], dada["episodio"])
        self.assertNotIn(None, [s["id"] for _, s in a.salidas[1:]])

    def test_una_fuga_que_solo_dice_un_retenido_sale_en_el_acto(self):          # 4.ª revisión
        b = Banco().arrancado(*SECO, ("fuga/3", {"estado": "abierta"}))
        b.pasan(30)
        vieja = b.salidas[-1][1]
        self.assertEqual(vieja["id"], 2)
        c = Banco().arrancado(*SECO, FUGA, ("hub/frase", vieja), retenido=True)      # el hub murió antes de publicarla
        c.pasan(45)
        self.assertEqual(c.salidas[-1][1]["id"], 7)

    def test_sin_ver_la_casa_nunca_sale_la_frase_de_solo_aviso(self):           # 5.ª revisión, 1
        for puesta in (8, 9, 10):
            for evento in ("falla_vref", "falla_adc"):
                vieja = {"id": puesta, "episodio": 7, "frase": "x", "agua_abierta": False, "tapadas": [],
                         "activas": {"vref": False, "adc": False, "lector_manda": False}}
                c = Banco().arrancado(("hub/frase", vieja))
                c.llega("evento", {"tipo": evento})
                c.pasan(120)
                self.assertEqual({s["id"] for _, s in c.salidas} - {puesta}, set(), (puesta, evento))

    def test_mientras_duda_no_publica_ni_escribe_cada_segundo(self):              # 5.ª revisión, 2
        b = Banco().arrancado(*SECO, ("fuga/3", {"estado": "abierta"}))
        b.pasan(30)
        c = Banco().arrancado(*SECO, FUGA, ("hub/frase", b.salidas[-1][1]), retenido=True)
        c.pasan(150)
        self.assertLessEqual(len(c.salidas), 3, c.salidas)

    def test_haber_oido_al_nodo_antes_del_corte_no_vale_despues(self):
        a = Banco().arrancado(*SECO, FUGA)
        a.pasan(30)
        a.llega("nivel", {"valido": True})
        a.hub.al_desconectar()
        a.pasan(h.REPEDIR_S + 30)
        repedidos = []
        a.hub.repedir = lambda: repedidos.append(1)
        a.hub.al_suscribir()
        for tema, dato in SECO:
            a.llega(tema, dato, retenido=True)
        a.pasan(600)
        self.assertEqual(repedidos, [])
        self.assertNotIn(None, [s["id"] for _, s in a.salidas[1:]])

    def test_segundo_reinicio_con_la_frase_ya_en_el_broker(self):                 # caso 2 y 3
        dada, _ = self.escena()
        for broker_tiene in (dada, {**dada}):
            d = Disco.banco(self).arrancado(*SECO, ("hub/frase", broker_tiene), retenido=True)
            d.pasan(600)
            self.assertEqual({(s["id"], s["episodio"]) for _, s in d.salidas} - {(7, dada["episodio"])}, set())

    def test_el_nodo_publica_en_vivo_y_la_fuga_sigue_sin_aviso_nuevo(self):
        dada, c = self.escena()
        for tema, dato in (*SECO, FUGA):
            c.llega(tema, dato)
        c.pasan(120)
        self.assertEqual({(s["id"], s["episodio"]) for _, s in c.salidas}, {(7, dada["episodio"])})

    def test_al_oir_al_nodo_pide_los_retenidos_otra_vez_y_entonces_si_termina(self):
        _, c = self.escena()
        c.llega("nivel", {"valido": True, "v": 100})
        c.pasan(h.REPEDIR_S - 2)
        self.assertEqual(c.repedidos, [])
        c.pasan(5)
        self.assertEqual(len(c.repedidos), 1)
        for tema, dato in SECO:                              # los retenidos frescos: ya no hay fuga
            c.llega(tema, dato, retenido=True)
        c.pasan(60)
        self.assertIsNone(c.salidas[-1][1]["id"])

    def test_averia_nueva_sobre_una_sonda_sale_y_no_olvida_la_anterior(self):
        b = Banco().arrancado(*SECO, ("fuga/3", {"estado": "abierta"}))
        b.pasan(30)
        self.assertEqual(b.salidas[-1][1]["id"], 2)
        c = Banco().arrancado(*[m for m in SECO if m[0] != "fuga/8"], ("hub/frase", b.salidas[-1][1]))
        c.llega("valvula/state", {"estado": "cerrada", "cerrada_por": "bateria", "bloqueo_fuga": False})
        c.pasan(120)
        self.assertEqual(c.salidas[-1][1]["id"], 8)
        self.assertIn(fv.frases()[2]["lista"], c.salidas[-1][1]["tapadas"])

    def test_sin_datos_completos_una_sonda_que_sana_no_da_el_fin(self):
        b = Banco().arrancado(*SECO, ("fuga/3", {"estado": "abierta"}))
        b.pasan(30)
        c = Banco().arrancado(*[m for m in SECO if m[0] != "fuga/8"], ("hub/frase", b.salidas[-1][1]))
        c.pasan(120)
        self.assertNotIn(None, [s["id"] for _, s in c.salidas])

    def test_sin_saber_la_casa_no_cambia_a_la_frase_de_casa_abierta(self):
        b = Banco().arrancado(*SECO, CERRADA, ("evento", {"tipo": "falla_vref"}))
        b.pasan(30)
        vieja = b.salidas[-1][1]
        self.assertEqual(vieja["id"], 3)
        c = Banco().arrancado(("hub/frase", vieja))
        c.pasan(120)
        self.assertEqual({s["id"] for _, s in c.salidas} - {3}, set())

    def test_nodo_retirado_se_olvida(self):
        a = Disco.banco(self).arrancado(*SECO, FUGA)
        a.pasan(30)
        a.hub.mensaje(FRASE, b"")
        c = Disco.banco(self).arrancado()
        c.pasan(60)
        self.assertEqual((c.salidas, c.hub.nodos), ([], {}))

    def test_un_evento_con_texto_roto_no_tumba_el_hub(self):
        a = Disco.banco(self)
        a.hub.al_suscribir()
        a.hub.mensaje(B + "/evento", b'{"tipo":"falla_vref","x":"\\ud800"}')
        a.pasan(30)
        self.assertEqual(a.salidas[-1][1]["id"], 4)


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

    def test_de_una_frase_de_agua_cerrada_no_se_pasa_a_sigo_vigilando_sin_ver_la_valvula(self):
        def caso(antes, nueva, vistos):
            anterior = {"id": antes, "causa": "x", "frase": "agua cerrada", "agua_abierta": False, "episodio": 5,
                        "activas": self.ACT, "tapadas": []}
            viejo = {"id": antes, "abierta": False, "tapadas": [], "activas": self.ACT}
            n = {"previo": viejo, "ultima": anterior, "vistos": set(vistos)}
            (salida, previo) = h._sin_buena_noticia(n, {**anterior, "id": nueva, "frase": "otra", "episodio": 9},
                                                    {**viejo, "id": nueva, "episodio": 9})
            return (salida or anterior)["id"], previo["id"]
        for antes in (10, 11, 13):
            self.assertEqual(caso(antes, 2, []), (13, 13), antes)
            self.assertEqual(caso(antes, 12, ["config/state"]), (1, 1), antes)
        self.assertEqual(caso(1, 12, []), (1, 1))
        self.assertEqual(caso(11, 2, ["valvula/state", "config/state"]), (2, 2))

    def test_la_13_callada_sigue_pendiente_de_sonar_tras_la_sustitucion(self):
        marcas = {"callada": True, "sonda_avisada": 500, "sonda": "3", "otra_desde": None}
        anterior = {"id": 13, "causa": "x", "frase": "agua cerrada", "agua_abierta": False, "episodio": 5,
                    "activas": self.ACT, "tapadas": [], "callada": True, "sonda_avisada": 500, "sonda": "3"}
        viejo = {"id": 13, "abierta": False, "tapadas": [], "activas": self.ACT, **marcas}
        n = {"previo": viejo, "ultima": anterior, "vistos": set()}
        _, previo = h._sin_buena_noticia(n, {**anterior, "id": 2, "callada": False, "sonda_avisada": 9000, "episodio": 9},
                                         {**viejo, "id": 2, "callada": False, "sonda_avisada": 9000})
        self.assertEqual({k: previo[k] for k in marcas}, marcas)

    def test_la_sustitucion_anota_la_frase_que_sono_y_no_la_descartada(self):          # H-113
        anterior = {"id": 11, "causa": "x", "frase": "ya leo", "agua_abierta": False, "episodio": 5, "activas": self.ACT,
                    "tapadas": [], "callada": False, "sonda": None, "avisadas": {"11": [5]}}
        viejo = {"id": 11, "abierta": False, "tapadas": [], "activas": self.ACT, "avisadas": {"11": [5]}}
        for fila, sale, clave in ((2, 13, "13:3"), (12, 1, "1")):
            nueva = {"id": fila, "episodio": 9, "sonda": "3" if fila == 2 else None, "avisadas": {"11": [5], "otra": [9]}}
            salida, previo = h._sin_buena_noticia({"previo": viejo, "ultima": anterior, "vistos": set()}, {**anterior, **nueva},
                                                  {**viejo, **nueva})
            self.assertEqual((salida["id"], salida["avisadas"], previo["avisadas"]), (sale, {"11": [5], clave: [9]}, salida["avisadas"]))

    def test_un_cambio_descartado_no_pierde_la_causa_nueva(self):
        nuevas = {**self.ACT, "vref": True}
        (salida, previo), anterior = self.caso({"id": 3, "frase": "otra", "episodio": 9, "activas": nuevas})
        self.assertEqual(salida, {**anterior, "activas": nuevas})
        self.assertEqual((previo["id"], previo["activas"]), (7, nuevas))


class LecturaBuena(unittest.TestCase):
    """La 11 por Telegram pide 10 min oyendo al nodo, no 10 min de silencio (Rafael, 26-dic)."""
    VIS = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False})

    def falla_y_vuelve(self):
        b = Banco().arrancado(*SECO, CERRADA_SONDAS, self.VIS, *DOS_SIN)
        self.vive(b, 60)
        for n in (1, 2):
            b.llega(f"fuga/{n}", {"estado": "seca"})
        return b

    def vive(self, b, segundos):
        for _ in range(segundos // 60):
            b.llega("nivel", {"valido": True})
            b.pasan(60)

    def onces(self, b):
        return [x for t, x in b.salidas if x["id"] == 11 and not x["callada"]]

    def test_con_el_nodo_hablando_sale_a_los_10_min(self):
        b = self.falla_y_vuelve()
        self.vive(b, 540)
        self.assertEqual(self.onces(b), [])
        self.vive(b, 120)
        self.assertEqual(len(self.onces(b)), 1)

    def test_con_el_nodo_callado_no_sale(self):
        b = self.falla_y_vuelve()
        b.pasan(3000)
        self.assertEqual(self.onces(b), [])
        self.vive(b, 660)                                         # vuelve a hablar: cuenta desde ahí
        self.assertEqual(len(self.onces(b)), 1)

    def test_un_corte_del_broker_empieza_la_cuenta_de_nuevo(self):
        b = self.falla_y_vuelve()
        self.vive(b, 540)
        b.hub.al_desconectar()
        b.pasan(5)
        b.hub.al_suscribir()
        for m in (CERRADA_SONDAS, *(x for x in SECO if x[0] != "valvula/state"), self.VIS):
            b.llega(*m)
        self.vive(b, 540)
        self.assertEqual(self.onces(b), [])
        self.vive(b, 120)
        self.assertEqual(len(self.onces(b)), 1)

    def test_sin_haberlo_visto_todo_no_sale(self):
        b = self.falla_y_vuelve()
        b.hub.al_desconectar()
        b.hub.al_suscribir()
        for m in (CERRADA_SONDAS, *(x for x in SECO if x[0] != "valvula/state"), self.VIS):
            if m[0] != "fuga/8":
                b.llega(*m)
        self.vive(b, 1200)
        self.assertEqual(self.onces(b), [])
        b.llega("fuga/8", {"estado": "seca"})
        b.pasan(5)
        self.assertEqual(len(self.onces(b)), 1)

    def test_ajuste_por_el_entorno(self):
        for texto, s in (("", 600), ("120", 120), ("60", 60), ("3600", 3600), ("59", 600), ("3601", 600), ("-5", 600), ("diez", 600), ("²", 600)):
            self.assertEqual(h.espera_buena({"HUB_LECTURA_BUENA_S": texto}), s, texto)
        self.assertEqual(h.espera_buena({}), 600)

    def test_sondas_leen_bien_espera_a_verlo_todo_y_sale_una_vez(self):
        b = Banco().arrancado(*SECO, ("config/state", {"casa_cerrada": False}), self.VIS, *DOS_SIN)
        self.vive(b, 60)
        for n in (1, 2):
            b.llega(f"fuga/{n}", {"estado": "seca"})
        self.vive(b, 300)
        b.hub.al_desconectar()
        b.hub.al_suscribir()
        faltan = [m for m in (*SECO, ("config/state", {"casa_cerrada": False}), self.VIS) if m[0] != "fuga/8"]
        for m in faltan:
            b.llega(*m)
        self.vive(b, 1200)
        avisos = lambda: {x["episodio"] for _, x in b.salidas if x.get("aviso") and not x["callada"]}
        self.assertEqual(avisos(), set())
        b.llega("fuga/8", {"estado": "seca"})
        self.vive(b, 1200)
        self.assertEqual(len(avisos()), 1)


class NoticiaPendiente(unittest.TestCase):
    """B3: con una buena noticia pendiente y un tema que no llega, solo se retiene la buena noticia."""
    DATOS = {**dict(SECO), "visibilidad": {"vref": "ok", "lector": "ok", "ciego": False}}
    PENDIENTE = ("hub/frase", {"id": None, "episodio": 5, "falla_sonada": True})

    def test_las_frases_salen_aunque_falte_un_tema(self):
        cierre = ("valvula/state", {"estado": "cerrada", "cerrada_por": "otra", "bloqueo_fuga": False})
        referencia = ("visibilidad", {"vref": "falla", "lector": "ok", "ciego": False})
        abierta = ("config/state", {"casa_cerrada": False})
        for falta, cambios, fila in (("bateria", (cierre,), 10), ("fuga/3", (cierre,), 10), ("config/state", (cierre,), 10),
                                     ("config/state", (abierta, referencia), 4)):
            with self.subTest(falta=falta, fila=fila):
                datos = {**self.DATOS, **dict(cambios)}
                del datos[falta]
                b = Banco().arrancado(*datos.items(), self.PENDIENTE)
                b.pasan(120)
                self.assertEqual([o["id"] for _, o in b.salidas if o["frase"] and not o["callada"]], [fila])

    def test_la_buena_noticia_si_espera_los_datos(self):
        datos = dict(self.DATOS)
        del datos["fuga/3"]
        b = Banco().arrancado(*datos.items(), self.PENDIENTE)
        for _ in range(20):
            b.llega("nivel", {"valido": True})
            b.pasan(60)
        self.assertEqual([o for _, o in b.salidas if o.get("aviso") and not o["callada"]], [])


class EsperaDeLaBuenaNoticia(unittest.TestCase):
    """HUB_LECTURA_BUENA_S tiene que llegar hasta `evaluar`; y la 11, como el `aviso`, solo sale con todo visto."""
    VIS = ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False})

    def pasa(self, banco, segundos):
        for _ in range(segundos // 60):
            banco.llega("nivel", {"valido": True})
            banco.pasan(60)

    def test_la_espera_del_entorno_llega_a_evaluar(self):
        for espera, minutos, sale in ((60, 3, True), (3600, 30, False)):
            with self.subTest(espera=espera):
                b = Banco()
                b.hub.espera_buena = espera
                b.arrancado(CERRADA, CERRADA_SONDAS, self.VIS, *DOS_SIN)
                b.pasan(30)                                      # el cierre ya sonó con la 1
                for n in (1, 2):
                    b.llega(f"fuga/{n}", {"estado": "seca"})
                self.pasa(b, minutos * 60)
                self.assertEqual(any(o["id"] == 11 and not o["callada"] for _, o in b.salidas), sale)

    def test_la_11_no_suena_si_falta_un_tema(self):
        datos = {**dict(SECO), "visibilidad": self.VIS[1], "valvula/state": CERRADA_SONDAS[1]}
        del datos["fuga/3"]
        vieja = {"id": 11, "episodio": 5, "callada": True, "cierre_sonado": True, "avisadas": {"1": [1_800_000_000_000]}}
        b = Banco().arrancado(*datos.items(), ("hub/frase", vieja))
        self.pasa(b, 1800)
        self.assertEqual([o for _, o in b.salidas if o["id"] == 11 and not o["callada"]], [])


class Textos(unittest.TestCase):
    """B4: un avisos_texto.yaml viejo tumba el hub al arrancar, con un mensaje claro, no diez minutos después."""
    def test_falta_una_frase_o_la_buena_noticia(self):
        with open(fv._TEXTOS, encoding="utf-8") as f:
            bueno = yaml.safe_load(f)
        h.comprobar_textos()
        for malo, pista in (({k: v for k, v in bueno.items() if k != "buena_noticia"}, "buena_noticia"),
                            ({**bueno, "frases_visibilidad": bueno["frases_visibilidad"][:-1]}, "13")):
            with tempfile.TemporaryDirectory() as d:
                ruta = os.path.join(d, "t.yaml")
                with open(ruta, "w", encoding="utf-8") as f:
                    yaml.safe_dump(malo, f, allow_unicode=True)
                with self.assertRaises(SystemExit) as e:
                    h.comprobar_textos(ruta)
                self.assertIn(pista, str(e.exception))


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


class NivelInvalido(unittest.TestCase):
    """H3: `hub/nivel_invalido` retenido (lo calcula HA) da la frase 9, y un reinicio del hub no la pierde ni la termina."""
    MAL, BIEN = ("hub/nivel_invalido", {"v": True}), ("hub/nivel_invalido", {"v": False})

    def con_la_9(self):
        b = Banco().arrancado(*SECO, self.MAL, retenido=True)
        b.pasan(30)
        self.assertEqual([x["id"] for _, x in b.salidas], [9])
        return b

    def test_sale_y_termina(self):
        b = self.con_la_9()
        b.llega(*self.BIEN)
        b.pasan(30)
        self.assertIsNone(b.salidas[-1][1]["id"])

    def test_reinicio_sin_el_retenido_no_da_un_fin(self):
        vieja = self.con_la_9().salidas[-1][1]
        for retenidos, fin in (((), False), ((self.MAL,), False), ((self.BIEN,), True)):
            c = Banco().arrancado(*SECO, ("hub/frase", vieja), *retenidos)
            c.pasan(120)
            self.assertEqual(None in [x["id"] for _, x in c.salidas], fin, retenidos)

    def test_un_valor_raro_no_cuenta(self):
        for v in ("false", 1, None, [1]):
            b = Banco().arrancado(*SECO, ("hub/nivel_invalido", {"v": v}))
            b.pasan(60)
            self.assertEqual(b.salidas, [], v)


class ColaYRetenidos(unittest.TestCase):
    """Punto 25: el broker puede entregar un retenido antes que lo que tenía en la cola."""
    VIS = {"vref": "ok", "lector": "ok", "ciego": False}

    def test_lo_viejo_de_la_cola_no_pisa_al_retenido(self):
        b = Banco()
        b.hub.al_suscribir()
        for tema, dato in SECO:
            b.llega(tema, dato, retenido=True)
        b.llega("visibilidad", {**self.VIS, "ts": 200}, retenido=True)
        b.llega("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno", "bloqueo_fuga": False, "ts": 200}, retenido=True)
        b.llega("evento", {"tipo": "falla_vref", "ts": 100})
        b.llega("valvula/state", {**FUGA[1], "ts": 100})
        b.pasan(60)
        self.assertEqual(b.salidas, [])

    def test_lo_nuevo_que_llega_en_vivo_si_manda(self):
        b = Banco()
        b.hub.al_suscribir()
        for tema, dato in SECO:
            b.llega(tema, dato, retenido=True)
        b.llega("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno", "bloqueo_fuga": False, "ts": 200}, retenido=True)
        b.llega("valvula/state", {**FUGA[1], "ts": 201})
        b.pasan(60)
        self.assertEqual(b.salidas[-1][1]["id"], 7)


if __name__ == "__main__":
    unittest.main()
