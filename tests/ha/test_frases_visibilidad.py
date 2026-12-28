"""FR-VIG-09 · ha/paquetes/frases_visibilidad.yaml: HA solo reenvía la frase que calcula el hub, sin HA real.

Se simula la automatización como lo hace HA (condición, acciones con plantillas, ayudante input_number) y el
sensor de la tablet. El plazo de ≤ 1 min y el mensaje en el teléfono son de la casa (field, TC-VIG-A7)."""
import json
import ast
import pathlib
import sys

import pytest
import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(RAIZ))
from test_vistas import _env_ha, cargar, recorrer  # noqa: E402
from diagnostico import frases_visibilidad as fv  # noqa: E402

PAQ = cargar(RAIZ / "ha/paquetes/frases_visibilidad.yaml")
(AUTO,) = PAQ["automation"]
(PLANTILLA,) = PAQ["template"]
TOPICO = "sitio1/zona1/agua-a1b2c3/hub/frase"


class Disparo:
    def __init__(self, topic, payload):
        self.topic = topic
        if payload is not None:
            self.payload_json = payload


class Ha:
    def __init__(self):
        self.env = _env_ha()
        self.estado = {"input_number.agua_frase_episodio": "0"}
        self.mensajes = []
        self.acciones = []

    def states(self, eid):
        return self.estado.get(eid, "unknown")

    def _r(self, t, ctx):
        return self.env.from_string(str(t)).render(**ctx).strip()

    def llega(self, payload, topic=TOPICO):
        filtro = AUTO["triggers"][0]["topic"].split("/")           # como el broker: «+» = un nivel
        if len(filtro) != len(topic.split("/")) or any(f not in ("+", t) for f, t in zip(filtro, topic.split("/"))):
            return
        ctx = {"trigger": Disparo(topic, payload), "states": self.states}
        # sensor de la tablet (plantilla con disparador MQTT)
        if self._r(PLANTILLA["conditions"][0]["value_template"], ctx) == "True":
            self.atributos = {k: self._r(v, ctx) for k, v in PLANTILLA["sensor"][0]["attributes"].items()}
            self.estado["sensor.agua_frase_visibilidad"] = self._r(PLANTILLA["sensor"][0]["state"], ctx)
        # automatización de reenvío
        if self._r(AUTO["conditions"][0]["value_template"], ctx) != "True":
            return
        ctx["is_state"] = lambda e, v: self.states(e) == v
        pasos = []
        for a in AUTO["actions"]:
            if "if" not in a:
                pasos.append(a)
            elif all(self._r(c["value_template"], ctx) == "True" for c in a["if"]):
                pasos += a["then"]
        for a in pasos:
            self.acciones.append(a["action"])
            datos = {k: self._r(v, ctx) for k, v in (a.get("data") or {}).items()}
            if a["action"] == "input_number.set_value":
                self.estado[a["target"]["entity_id"]] = datos["value"]
            elif a["action"] == "script.agua_aviso":
                self.mensajes.append(datos["mensaje"])


def hub(*pasos, fin=None):
    """Solo las frases nuevas del hub (episodio nuevo); `publicado` da todo lo que sale en hub/frase."""
    out, ep = [], 0
    for s in publicado(*pasos, fin=fin):
        if s["episodio"] != ep:
            out.append(s)
        ep = s["episodio"]
    return out


def publicado(*pasos, fin=None):
    """Lo que el hub publica en hub/frase con una línea de tiempo de 1 s: pasos [(t, tema, payload)]."""
    e, prev, out = fv.vacio(), None, []
    for t in range(0, (fin or max(p[0] for p in pasos) + fv.TOPE_S + 5)):
        for tt, tema, p in pasos:
            if tt == t:
                e = fv.aplicar(e, tema, p)
        s, prev = fv.evaluar(e, prev, t)
        if s:
            out.append(s)
    return out


CERRADA = ("config/state", {"casa_cerrada": True})
AGUA = ("valvula/state", {"estado": "cerrada", "cerrada_por": "orden"})          # el agua ya cerrada: la frase normal (P50)


def test_reenvia_la_misma_frase_por_telegram_y_tablet():
    (s,) = hub((100, *CERRADA), (100, *AGUA), (101, "evento", {"tipo": "falla_vref"}))
    ha = Ha()
    ha.llega(s)
    assert ha.mensajes == [fv.frases()[3]["frase"]]
    assert ha.estado["sensor.agua_frase_visibilidad"] == ha.mensajes[0]      # tablet = Telegram, palabra por palabra


def test_la_frase_de_agua_abierta_llega_igual_y_reemplaza():                      # P50
    sal = hub((100, "valvula/state", {"estado": "falla", "cerrada_por": "fuga", "bloqueo_fuga": True}),
              (200, "valvula/state", {"estado": "cerrada", "cerrada_por": "fuga", "bloqueo_fuga": True}))
    ha = Ha()
    for s in sal:
        ha.llega(s)
    t = fv.frases()[7]
    assert ha.mensajes == [t["abierta"], t["frase"]] and ha.estado["sensor.agua_frase_visibilidad"] == t["frase"]


def test_una_vez_por_episodio_aunque_el_broker_reentregue_el_retenido():
    (s,) = hub((100, *CERRADA), (101, "evento", {"tipo": "falla_vref"}))
    ha = Ha()
    for _ in range(3):
        ha.llega(s)
    assert len(ha.mensajes) == 1


def test_la_frase_que_reemplaza_sale_y_el_episodio_nuevo_tambien():
    sal = hub((100, *CERRADA), (100, *AGUA), (101, "fuga/1", {"estado": "abierta"}), (200, "fuga/2", {"estado": "abierta"}),
              (300, "fuga/1", {"estado": "seca"}), (300, "fuga/2", {"estado": "seca"}), (4000, "fuga/1", {"estado": "abierta"}))     # pasada la hora: antes, la sonda floja no repite
    ha = Ha()
    for s in sal:
        ha.llega(s)
    t = fv.frases()
    assert ha.mensajes == [t[2]["frase"], t[1]["frase"], t[2]["frase"]]      # 2, la 1 la reemplaza, fin (vacío), 2 de nuevo


def test_el_fin_del_episodio_vacia_la_tablet_y_no_manda_mensaje():
    sal = hub((100, *CERRADA), (101, "valvula/state", {"cerrada_por": "sondas"}), (102, "evento", {"tipo": "falla_vref"}),
              (300, "valvula/state", {"cerrada_por": "ninguno"}))
    assert [x["id"] for x in sal] == [3, None]
    ha = Ha()
    for s in sal:
        ha.llega(s)
    assert len(ha.mensajes) == 1 and ha.estado["sensor.agua_frase_visibilidad"] == ""


def test_rafaga_de_reconexion_telegram_y_tablet_acaban_con_la_misma_frase_la_mas_grave():     # A2 (U-09)
    # al reconectar el nodo publica seguidas las `fuga/<n>` y los eventos: antes salían 2 o 3 frases en el mismo segundo
    sal = hub((100, *CERRADA), (100, *AGUA), (200, "fuga/1", {"estado": "abierta"}), (200, "evento", {"tipo": "falla_adc"}),
              (200, "fuga/2", {"estado": "abierta"}), (201, "evento", {"tipo": "ciego"}))
    ha = Ha()
    for s in sal:
        ha.llega(s)
    grave = fv.frases()[1]["frase"]
    assert ha.mensajes == [grave]
    assert ha.estado["sensor.agua_frase_visibilidad"] == grave


def test_dos_frases_seguidas_con_episodio_distinto_llegan_las_dos_en_orden():
    a, b = {"id": 2, "frase": "una", "episodio": 1_800_000_000_100}, {"id": 1, "frase": "dos", "episodio": 1_800_000_000_101}
    ha = Ha()
    ha.llega(a)
    ha.llega(b)
    assert ha.mensajes == ["una", "dos"] and ha.estado["sensor.agua_frase_visibilidad"] == "dos"


def test_cuando_solo_cambian_las_activas_no_sale_otro_mensaje():                  # U18-4
    sal = publicado((100, "config/state", {"casa_cerrada": False}), (101, "fuga/1", {"estado": "abierta"}),
                    (200, "evento", {"tipo": "falla_vref"}), (300, "evento", {"tipo": "falla_adc"}),
                    (400, "nivel", {"valido": True}))
    assert len(sal) == 4 and len({s["episodio"] for s in sal}) == 1             # la frase y tres cambios de `activas`
    ha = Ha()
    for s in sal:
        ha.llega(s)
        assert ha.estado["sensor.agua_frase_visibilidad"] == fv.frases()[2]["frase"]
    assert ha.mensajes == [fv.frases()[2]["frase"]]


def test_las_activas_antes_de_la_primera_frase_no_mandan_nada():
    sal = publicado((100, *CERRADA), (101, "evento", {"tipo": "falla_vref"}), fin=105)
    assert [(s["id"], s["frase"], s["episodio"]) for s in sal] == [(None, "", 0)]
    ha = Ha()
    ha.llega(sal[0])
    assert ha.mensajes == [] and ha.estado["sensor.agua_frase_visibilidad"] == "" and ha.atributos["fila"] == "0"


def test_el_sensor_lleva_la_fila_para_la_tablet():                              # U18-2
    ha = Ha()
    for s in hub((100, *CERRADA), (101, "evento", {"tipo": "falla_vref"})):
        ha.llega(s)
    assert ha.atributos["fila"] == "3"


@pytest.mark.parametrize("topic,payload", [
    ("sitio1/zona1/clima-a1b2c3/hub/frase", {"id": 3, "frase": "x", "episodio": 5}),     # otro nodo
    ("sitio1/zona1/agua-a1b2c3/hub/otra", {"id": 3, "frase": "x", "episodio": 5}),        # otro tópico
    (TOPICO, "texto que no es JSON"),
    (TOPICO, None),
    (TOPICO, {"id": 3, "frase": "x"}),                                                    # sin episodio
    (TOPICO, {"id": 3, "frase": 7, "episodio": 5}),                                       # frase que no es texto
    (TOPICO, {"id": None, "frase": "", "episodio": 5}),                                   # fin del episodio
])
def test_no_reenvia_lo_que_no_es_una_frase(topic, payload):
    ha = Ha()
    ha.llega(payload, topic)
    assert ha.mensajes == []


def test_la_frase_callada_va_a_la_tablet_y_no_a_telegram():
    ha = Ha()
    ha.llega({"id": 2, "frase": "x", "episodio": 9, "callada": True})
    assert ha.mensajes == []
    ha.llega({"id": 2, "frase": "x", "episodio": 10, "callada": False})
    assert ha.mensajes == ["x"]


def test_el_paquete_solo_reenvia_sin_ordenes():
    assert AUTO["triggers"][0]["topic"] == "+/+/+/hub/frase" and AUTO["mode"] == "queued"
    pasos = [x for a in AUTO["actions"] for x in (a["then"] if "if" in a else [a])]     # el único «si»: la frase 9
    assert [a["action"] for a in pasos] == ["input_number.set_value", "script.agua_aviso"]
    texto = (RAIZ / "ha/paquetes/frases_visibilidad.yaml").read_text(encoding="utf-8")
    cuerpo = "\n".join(l for l in texto.splitlines() if not l.lstrip().startswith("#"))
    for prohibido in ("valve.", "valvula/set", "bomba/set", "cmd/", "switch.", "No tengo visibilidad"):
        assert prohibido not in cuerpo, prohibido
    assert "lit" + "ros" not in texto.lower()


def test_la_tablet_muestra_el_sensor_del_paquete():
    vista = cargar(RAIZ / "ha/vistas/agua.yaml")
    md = [d for d in recorrer(vista) if d.get("type") == "markdown" and "sensor.agua_frase_visibilidad" in str(d.get("content"))]
    assert len(md) == 1
    assert PLANTILLA["sensor"][0]["unique_id"] == "agua_frase_visibilidad"
    assert "episodio" in PLANTILLA["sensor"][0]["attributes"]          # la tablet muestra desde cuándo (edad de la causa)


def _tablet(frase, ahora, episodio=1_800_000_000_123, fila=3, tapadas=None, declarada=None, desde=None):
    vista = cargar(RAIZ / "ha/vistas/agua.yaml")
    (md,) = [d for d in recorrer(vista) if d.get("type") == "markdown" and "sensor.agua_frase_visibilidad" in str(d.get("content"))]
    env = _env_ha()
    env.globals["state_attr"] = lambda e, a: {"episodio": episodio, "desde": desde, "fila": fila, "tapadas": tapadas, "declarada": declarada}[a]                 # 2027-01-15 08:00 UTC = 4:00 a. m. en hora de RD
    env.globals["now"] = lambda: ahora
    env.globals["as_timestamp"] = lambda x: x
    return env.from_string(md["content"]).render(states=lambda e: frase).strip()


T0 = 1_800_000_000
F = "No tengo visibilidad de algo; hago algo hasta algo."


def test_la_tablet_muestra_desde_cuando_en_hora_de_rd_de_12_horas():            # B8
    assert _tablet(F, T0 + 60) == F + " (desde las 4:00 a. m.)"
    assert _tablet(F, T0 + 86400) == F + " (desde el 15/01 a las 4:00 a. m.)"       # otro día: con la fecha
    assert "p. m." in _tablet(F, T0 + 60, episodio=(T0 + 3600 * 12) * 1000)         # 4:00 p. m.
    assert "12:" in _tablet(F, T0 + 60, episodio=(T0 + 3600 * 8) * 1000)            # 12:00 p. m. (mediodía), no «0:00»
    # B1: la frase que suena más tarde trae otro `episodio`, pero la tablet sigue diciendo desde cuándo está puesta
    assert _tablet(F, T0 + 700, episodio=(T0 + 600) * 1000, desde=1_800_000_000_123) == F + " (desde las 4:00 a. m.)"


DIA = 86400
SIN_CONFIRMAR = "Sin confirmar desde el 15/01 a las 4:00 a. m.: " + F


@pytest.mark.parametrize("fila", range(1, 12))
def test_sin_confirmar_solo_en_las_filas_que_nacen_de_un_evento_y_a_los_7_dias(fila):     # N1, E9, U18-2
    con_edad = F + " (desde el 15/01 a las 4:00 a. m.)"
    for dias in (3, 4, 6.9):                                    # la casa pasa 4 días cerrada: nunca antes de 7
        assert _tablet(F, T0 + dias * DIA, fila=fila) == con_edad
    for dias in (7.1, 30):
        assert _tablet(F, T0 + dias * DIA, fila=fila) == (SIN_CONFIRMAR if fila in (3, 4, 5, 6) else con_edad)


@pytest.mark.parametrize("fila", (3, 4, 5, 6))
def test_si_el_nodo_la_declara_no_dice_sin_confirmar(fila):                  # N3
    for si in (True, "True"):
        assert _tablet(F, T0 + 30 * DIA, fila=fila, declarada=si) == F + " (desde el 15/01 a las 4:00 a. m.)"
    for no in (False, "False", None):
        assert _tablet(F, T0 + 30 * DIA, fila=fila, declarada=no) == SIN_CONFIRMAR


def test_el_sensor_lleva_si_el_nodo_la_declara():
    plantilla = PLANTILLA["sensor"][0]["attributes"]["declarada"]
    for dato, sale in (({"declarada": True}, "True"), ({"declarada": False}, "False"), ({"declarada": "true"}, "False"), ({}, "False")):
        assert _env_ha().from_string(plantilla).render(trigger={"payload_json": dato}) == sale


def test_sin_la_fila_la_tablet_muestra_la_frase_con_su_edad():
    for fila in (None, "", "unknown", 0):                       # sensor restaurado de la versión anterior
        assert _tablet(F, T0 + 30 * DIA, fila=fila) == F + " (desde el 15/01 a las 4:00 a. m.)"


def test_la_tablet_vacia_sin_causa():
    for estado in ("unknown", "unavailable", ""):
        assert _tablet(estado, T0) == ""


FUGA7 = {"estado": "cerrada", "cerrada_por": "fuga", "bloqueo_fuga": True}


def test_la_lista_va_a_la_tablet_y_no_a_telegram():                               # P55, TC-VIG-A13
    sal = publicado((100, *CERRADA), (100, "valvula/state", FUGA7), (200, "fuga/1", {"estado": "abierta"}),
                    (300, "evento", {"tipo": "falla_vref"}), (400, "fuga/1", {"estado": "seca"}))
    ha, listas, t = Ha(), [], fv.frases()
    for s in sal:
        ha.llega(s)
        listas.append(ast.literal_eval(ha.atributos["tapadas"]))
    assert ha.mensajes == [t[7]["frase"]]
    vistas = [x for i, x in enumerate(listas) if i == 0 or x != listas[i - 1]]
    assert vistas == [[], [t[2]["lista"]], [t[2]["lista"], t[3]["lista"]], [t[3]["lista"]]]


@pytest.mark.parametrize("tapadas,sale", [
    (["a.", "b."], ["a.", "b."]), ([], []), (None, []), ("texto", []), (7, []), ({"a": 1}, []), (["a.", 3, None], ["a."])])
def test_el_atributo_solo_deja_pasar_textos(tapadas, sale):
    ha = Ha()
    ha.llega({"id": 7, "frase": F, "episodio": 5, "tapadas": tapadas})
    assert ast.literal_eval(ha.atributos["tapadas"]) == sale and ha.mensajes == [F]


def test_un_hub_sin_lista_sigue_valiendo():
    ha = Ha()
    ha.llega({"id": 7, "frase": F, "episodio": 5})
    assert ha.atributos["tapadas"] == "[]"


def test_la_tablet_pone_la_lista_debajo_de_la_frase():
    base = _tablet(F, T0 + 60, fila=7)
    assert _tablet(F, T0 + 60, fila=7, tapadas=["Una.", "Dos."]) == base + "\n\nAdemás:\n\n- Una.\n- Dos."
    assert _tablet(F, T0 + 60, fila=7, tapadas=[]) == base and "Además" not in base
    assert _tablet("", T0 + 60, fila=0, tapadas=["Una."]) == ""


def test_la_buena_noticia_va_al_telefono_una_vez_y_la_tablet_queda_vacia():
    ha, texto = Ha(), fv.buena_noticia()
    fin = {"id": None, "causa": None, "frase": "", "episodio": 5, "t": 1, "callada": False, "aviso": ""}
    ha.llega(fin)
    assert ha.mensajes == []
    for _ in range(2):                                   # el broker reentrega el retenido
        ha.llega({**fin, "episodio": 6, "aviso": texto})
    assert len(ha.mensajes) == 1 and texto in str(ha.mensajes[0])
    assert ha.estado["sensor.agua_frase_visibilidad"] == ""
    for malo in (None, 7, ["x"], ""):
        ha.llega({**fin, "episodio": 7, "aviso": malo})
    ha.llega({k: v for k, v in fin.items() if k != "aviso"} | {"episodio": 8})      # un hub anterior
    ha.llega({**fin, "episodio": 9, "aviso": texto, "callada": True})
    assert len(ha.mensajes) == 1


def _payloads(tramos, p=None, t=100):
    for est, dura in tramos:
        for _ in range(dura):
            o, p = fv.evaluar(est, p, 1_800_000_000 + t, mono=t)
            if o:
                yield json.loads(json.dumps(o))
            t += 1


def _abierta(mal):
    e = fv.vacio()
    for tema, dato in (("config/state", {"casa_cerrada": False}), ("valvula/state", {"estado": "abierta", "cerrada_por": "ninguno"}),
                       ("visibilidad", {"vref": "ok", "lector": "ok", "ciego": False}),
                       ("fuga/1", {"estado": mal}), ("fuga/2", {"estado": mal})):
        e = fv.aplicar(e, tema, dato)
    return e


def test_M2_ha_caido_mientras_suena_recibe_la_frase_vigente_una_sola_vez():
    mal, bien = _abierta("abierta"), _abierta("seca")
    todos = list(_payloads([(mal, 20)] + [(bien, 30), (mal, 30)] * 20))
    ha, ultimo_retenido = Ha(), todos[0]
    for o in todos[1:]:
        ha.llega(o)                                     # HA estaba caído cuando sonó la primera: la 12 solo en `todos[0]`
    assert len(ha.mensajes) == 1, ha.mensajes
    for o in todos[-3:]:
        ha.llega(o)                                     # reentregas: no se repite
    assert len(ha.mensajes) == 1


def test_M2_ha_que_la_recibio_no_la_repite():
    mal, bien = _abierta("abierta"), _abierta("seca")
    ha = Ha()
    for o in _payloads([(mal, 20)] + [(bien, 30), (mal, 30)] * 5):
        ha.llega(o)
    assert len(ha.mensajes) == 1


def test_la_frase_9_no_repite_en_telegram_lo_que_ya_dijo_el_aviso_de_nivel():
    ha = Ha()
    frase = {"id": 9, "frase": "No tengo visibilidad del nivel de la cisterna.", "episodio": 5}
    ha.estado["input_boolean.agua_nivel_aviso_activo"] = "on"
    ha.llega(frase)
    assert ha.mensajes == [] and ha.estado["sensor.agua_frase_visibilidad"] == frase["frase"]     # la tablet sí
    otras = [{"id": i, "frase": f"frase {i}", "episodio": 10 + i} for i in (1, 3, 7, 8, 10)]
    for f in otras:                                          # solo la 9 se calla: la fuga y las demás salen
        ha.llega(f)
    assert ha.mensajes == [f["frase"] for f in otras]
    ha.estado["input_boolean.agua_nivel_aviso_activo"] = "off"
    ha.llega(dict(frase, episodio=30))
    assert ha.mensajes[-1] == frase["frase"]
