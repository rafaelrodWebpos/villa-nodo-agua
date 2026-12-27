"""TC-VIG-A15 y TC-VIG-A16 · FR-VIG-13 y FR-VIG-14 · ha/paquetes/avisos_consumo.yaml: los avisos del corte por consumo,
palabra por palabra como los aprobó el propietario. Sin HA real: un HA pequeño corre las automatizaciones, los scripts y
los sensores del paquete con un reloj de 1 s. El teléfono es de la casa (field)."""
import ast
import pathlib
import re
import sys
from datetime import datetime, timezone

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_vistas import _env_ha, cargar, slug  # noqa: E402

PAQ = cargar(RAIZ / "ha/paquetes/avisos_consumo.yaml")
T0 = 1_800_000_000 + 11 * 3600 + 600                    # 15/01 3:10 p. m., hora de RD (múltiplo de 60: cae en la revisión)
BASE = "sitio1/zona1/agua-a1b2c3/"
BOMBA = " La bomba quedó parada. Revise llaves, inodoros, riego y piscina."
CERRE = "Cerré el agua por consumo anormal: 76.4 gal en 120 min con la casa cerrada (3:10 p. m.)." + BOMBA
ABIERTA = ("Consumo anormal: 76.4 gal en 120 min (3:10 p. m.). Mandé cerrar el agua, pero la válvula no confirma: puede estar "
           "ABIERTA. Mire la válvula.")
NIVEL = " El sensor de nivel no se leía: pudo ser un llenado de la cisterna."
SOLO = "Consumo anormal: 60 gal en 120 min (3:10 p. m.). El agua NO se cerró porque {}."
RAZONES = {"casa_abierta": "la casa está abierta", "sin_factor": "falta medir la cisterna",
           "sin_modo": "el nodo del agua no sabe si la casa está cerrada",
           "rearme_en_persona": "alguien rearmó en la casa hace menos de 24 h"}
DIARIO = ("El agua sigue cerrada por consumo anormal. Si ya revisó y está todo bien, rearme el corte, abra el agua y rearme "
          "la bomba.")
DIARIO_CASA = ("El agua sigue cerrada por consumo anormal. Ahora solo se puede rearmar en la casa, con una pulsación larga del "
               "botón.")
NO_ABRI = ("No abrí el agua: está cerrada por consumo anormal. Primero rearme el corte, después abra y rearme la bomba, con 10 "
           "segundos entre una orden y la otra.")
NO_ABRI_CASA = ("No abrí el agua: está cerrada por consumo anormal y solo se puede rearmar en la casa, con una pulsación larga "
                "del botón.")
SIN_MODO = "El nodo del agua no sabe si la casa está cerrada: el cierre automático por consumo puede no actuar."
SIN_FACTOR = "El corte de agua por consumo solo avisa: falta medir la cisterna."
# textos 12 a 15
SIN_RESPUESTA = ("El agua se cerró por consumo anormal, pero el nodo del agua no responde: no sé si sigue cerrada. Revise en la "
                 "casa.")
NO_ABRI_SIN = ("No abrí el agua: hay un corte por consumo anormal. La válvula no confirma que está cerrada: puede estar ABIERTA. "
               "Mire la válvula.")
REARMADO = "Hubo un corte de agua por consumo anormal: 76.4 gal en 120 min (3:10 p. m.). Ya está rearmado."
CONFIRMADA = "La válvula ya confirmó: el agua está cerrada."
SIN_GAL_ABIERTA = ("Consumo anormal (no sé a qué hora). Mandé cerrar el agua, pero la válvula no confirma: puede estar ABIERTA. "
                   "Mire la válvula.")
SIN_GAL_CERRE = "Cerré el agua por consumo anormal con la casa cerrada (no sé a qué hora)." + BOMBA


class Fallo(Exception):
    """El envío que falla: corta la secuencia, como en HA."""


class Estado:
    def __init__(self, valor, t):
        self.state, self.last_changed = valor, t


class Estados(dict):
    def __call__(self, eid):
        return self[eid].state if eid in self else "unknown"

    def __getattr__(self, dominio):
        d = self
        return type("Dominio", (), {"__getattr__": lambda _s, n: d[f"{dominio}.{n}"] if f"{dominio}.{n}" in d
                                    else Estado("unknown", 0)})()


class Disparo:
    def __init__(self, id_=None, topic=None, payload=None):
        self.id, self.topic = id_, topic
        if payload is not None:
            self.payload_json = payload


class Ha:
    def __init__(self):
        self.t, self.e, self.mensajes, self.esperando = T0 - 600, Estados(), [], []
        for dom, ini in (("input_boolean", "off"), ("input_number", "0"), ("input_text", "")):
            for k in PAQ[dom]:
                self.e[f"{dom}.{k}"] = Estado(ini, self.t)
        self.env = _env_ha()
        self.env.filters.update(bool=lambda x: str(x).lower() in ("true", "on", "1"), as_timestamp=float,
                                select=lambda xs, _t, pat: [x for x in xs if re.search(pat, x)])
        self.falla, self.demora = 0, 0
        self.env.globals.update(is_state=lambda eid, v: self.e(eid) == v)
        self.compiladas = {}                             # compilar cada vez hace lentas las pruebas de varios días

    def r(self, plantilla, ctx):
        if not isinstance(plantilla, str) or "{" not in plantilla:
            return plantilla
        ahora = datetime.fromtimestamp(self.t, timezone.utc)
        if plantilla not in self.compiladas:
            self.compiladas[plantilla] = self.env.from_string(plantilla)
        txt = self.compiladas[plantilla].render(states=self.e, now=lambda: ahora, **ctx).strip()
        try:
            return ast.literal_eval(txt)                 # como los tipos nativos de HA
        except (ValueError, SyntaxError):
            return txt

    def cumple(self, plantilla, ctx):
        return str(self.r(plantilla, ctx)) == "True"

    def corre(self, acciones, ctx):
        """Generador: cede en cada `wait_template`; devuelve False si una condición cortó la secuencia."""
        for a in acciones:
            if "condition" in a:
                if not self.cumple(a["value_template"], ctx):
                    return False
            elif "if" in a:
                if all(self.cumple(c["value_template"], ctx) for c in a["if"]):
                    if not (yield from self.corre(a["then"], ctx)):
                        return False
            elif "variables" in a:
                for k, v in a["variables"].items():
                    ctx[k] = self.r(v, ctx)
            elif "wait_template" in a:
                fin = self.t + a["timeout"]
                assert a["continue_on_timeout"]
                while self.t < fin and not self.cumple(a["wait_template"], ctx):
                    yield
            elif a["action"] == "script.agua_aviso":
                datos = {k: self.r(v, ctx) for k, v in a["data"].items()}
                fin = self.t + self.demora
                while self.t < fin:
                    yield
                if self.falla:
                    self.falla -= 1
                    raise Fallo
                self.mensajes.append(" ".join(str(datos["mensaje"]).split()))
            elif a["action"].startswith("script."):
                datos = {k: self.r(v, ctx) for k, v in (a.get("data") or {}).items()}
                yield from self.corre(PAQ["script"][a["action"].split(".")[1]]["sequence"], datos)   # la llamada espera
            else:
                self.accion(a, ctx)
        return True

    def accion(self, a, ctx):
        datos = {k: self.r(v, ctx) for k, v in (a.get("data") or {}).items()}
        eid = self.r((a.get("target") or {}).get("entity_id"), ctx)
        dom, nombre = a["action"].split(".")
        if a["action"] != "homeassistant.save_persistent_states":
            assert eid in self.e, eid
            valor = {"turn_on": "on", "turn_off": "off"}.get(nombre) or str(datos["value"])
            assert len(valor) <= 255
            self.e[eid].state = valor

    def avanza(self, g):
        """True si la secuencia sigue esperando."""
        try:
            return next(g, "fin") != "fin"
        except Fallo:
            return False

    def arranca(self, acciones, ctx):
        g = self.corre(acciones, dict(ctx))
        if self.avanza(g):
            self.esperando.append(g)

    def sigue(self):
        for g in list(self.esperando):
            if not self.avanza(g):
                self.esperando.remove(g)

    def auto(self, id_):
        (a,) = [a for a in PAQ["automation"] if a["id"] == id_]
        return a

    def lanza(self, id_, trig):
        a, ctx = self.auto(id_), {"trigger": trig}
        if all(self.cumple(c["value_template"], ctx) for c in a.get("conditions", [])):
            self.arranca(a["actions"], ctx)

    def llega(self, sufijo, payload, nodo=BASE):
        trig = Disparo(topic=nodo + sufijo, payload=payload)
        if sufijo == "evento":
            self.lanza("agua_consumo_evento", trig)
            return
        for bloque in PAQ["template"]:
            if bloque["triggers"][0]["topic"] != "+/+/+/" + sufijo:
                continue
            if all(self.cumple(c["value_template"], {"trigger": trig}) for c in bloque["conditions"]):
                for dom in ("binary_sensor", "sensor"):
                    for s in bloque.get(dom, []):
                        v = self.r(s["state"], {"trigger": trig})
                        self.pon(f"{dom}.{s['unique_id']}", {True: "on", False: "off"}[v] if dom == "binary_sensor" else str(v))
        self.sigue()

    def pon(self, eid, valor):
        if self.e(eid) == valor:
            return
        self.e[eid] = Estado(valor, self.t)
        for tr in self.auto("agua_consumo_fin")["triggers"]:
            if tr["entity_id"] == eid and tr["to"] == valor:
                self.lanza("agua_consumo_fin", Disparo(tr["id"]))

    def pasa(self, seg):
        assert self.auto("agua_consumo_revision")["triggers"] == [{"trigger": "time_pattern", "minutes": "/1"}]
        for _ in range(seg):
            self.t += 1
            self.sigue()
            if self.t % 60 == 0:
                self.lanza("agua_consumo_revision", Disparo())

    def reinicia(self):
        """HA se reinicia: se pierden las esperas; los estados vuelven con el reloj en cero."""
        self.esperando = []
        for st in self.e.values():
            st.last_changed = self.t
        assert self.auto("agua_consumo_al_arrancar")["triggers"] == [{"trigger": "homeassistant", "event": "start"}]
        self.lanza("agua_consumo_al_arrancar", Disparo())


def valvula(ha, estado="cerrada", bloqueo=True, persona=False):
    ha.llega("valvula/state", {"estado": estado, "bloqueo_fuga": False, "bloqueo_consumo": bloqueo, "solo_en_persona": persona})


def config(ha, corte="activo", cerrada=True, modo=True, factor=13.2, gal=50, ventana=120):
    ha.llega("config/state", {"casa_cerrada": cerrada, "corte_consumo": corte, "modo_casa_recibido": modo,
                              "consumo_corte_gal": gal, "cisterna_gal_por_cm": factor, "consumo_corte_ventana_min": ventana})


def corte(ha, **mas):
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "corte", "gal": 76.4, "ventana_min": 120, "ts": T0, **mas})


def casa():
    ha = Ha()
    valvula(ha, "abierta", False)
    config(ha)
    ha.llega("status", {"estado": "online"})
    ha.llega("nivel", {"valido": True, "cm": 80})
    ha.pasa(600)
    assert ha.t == T0 and ha.mensajes == []
    return ha


def test_los_nombres_dan_el_id_que_usan_las_automatizaciones():
    for bloque in PAQ["template"]:
        for s in bloque.get("binary_sensor", []) + bloque.get("sensor", []):
            assert slug(s["name"]) == s["unique_id"]


# ------------------------------------------------------------------ el corte
def test_el_corte_dice_cerrada_cuando_la_valvula_confirma():
    ha = casa()
    valvula(ha, "cerrando")
    corte(ha)
    ha.pasa(6)
    assert ha.mensajes == []
    valvula(ha, "cerrada")
    assert ha.mensajes == [CERRE]
    ha.pasa(3600)
    assert ha.mensajes == [CERRE]


@pytest.mark.parametrize("estado", ["cerrando", "falla", "abierta"])
def test_sin_confirmacion_a_los_45_s_dice_que_puede_estar_abierta(estado):
    ha = casa()
    valvula(ha, estado)
    corte(ha)
    ha.pasa(44)
    assert ha.mensajes == []
    ha.pasa(1)
    assert ha.mensajes == [ABIERTA]
    ha.pasa(3600)
    assert ha.mensajes == [ABIERTA]


def test_nivel_no_valido_se_dice():
    ha = casa()
    ha.llega("nivel", {"valido": False})
    valvula(ha)
    corte(ha)
    assert ha.mensajes == [CERRE + NIVEL]


def test_reenvio_de_mqtt_no_repite_y_un_corte_nuevo_nunca_se_retiene():
    ha = casa()
    valvula(ha)
    corte(ha)
    corte(ha)
    assert ha.mensajes == [CERRE]
    valvula(ha, "abierta", False)
    ha.pasa(120)
    valvula(ha)
    corte(ha, ts=T0 + 120)                                  # menos de una hora después
    assert ha.mensajes == [CERRE, CERRE.replace("3:10", "3:12")]


def test_un_evento_de_otro_dia_lleva_la_fecha():
    ha = casa()
    valvula(ha)
    corte(ha, ts=T0 - 86400)
    assert ha.mensajes == [CERRE.replace("(3:10", "(14/01, 3:10")]


def test_sin_evento_sale_por_valvula_state_sin_galones():
    ha = casa()
    valvula(ha)
    ha.pasa(59)
    assert ha.mensajes == []
    ha.pasa(1)
    sin = "Cerré el agua por consumo anormal con la casa cerrada (no sé a qué hora)." + BOMBA
    assert ha.mensajes == [sin]
    corte(ha, ts=T0 - 5)                                    # llega tarde, de la cola
    ha.pasa(60)
    assert ha.mensajes == [sin]


def test_la_revision_no_se_adelanta_a_la_espera_del_evento():
    ha = casa()
    ha.pasa(30)
    valvula(ha, "cerrando")
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "corte", "gal": 76.4, "ventana_min": 120, "ts": T0 + 30})
    ha.pasa(30)                                             # revisión con solo 30 s de bloqueo
    assert ha.mensajes == []
    ha.pasa(15)
    assert ha.mensajes == [ABIERTA]
    ha.pasa(600)
    assert len(ha.mensajes) == 1


def test_dos_cortes_sin_hora_del_nodo_salen_los_dos():
    ha = casa()
    valvula(ha)
    ev = {"tipo": "consumo_anormal", "motivo": "corte", "gal": 76.4, "ventana_min": 120}
    ha.llega("evento", ev)
    valvula(ha, "abierta", False)
    ha.pasa(600)
    valvula(ha)
    ha.llega("evento", ev)
    assert ha.mensajes == [CERRE, CERRE.replace("3:10", "3:20")]


def test_sin_evento_y_sin_confirmar():
    ha = casa()
    valvula(ha, "falla")
    ha.pasa(60)
    assert ha.mensajes == ["Consumo anormal (no sé a qué hora). Mandé cerrar el agua, pero la válvula no confirma: puede estar "
                           "ABIERTA. Mire la válvula."]


def test_ha_se_reinicia_mientras_espera_la_valvula():
    ha = casa()
    valvula(ha, "cerrando")
    corte(ha)
    ha.pasa(10)
    ha.reinicia()
    valvula(ha)
    ha.pasa(120)
    assert ha.mensajes == ["Cerré el agua por consumo anormal con la casa cerrada (no sé a qué hora)." + BOMBA]


# ------------------------------------------------------------------ recordatorio y rechazo
@pytest.mark.parametrize("persona,texto", [(False, DIARIO), (True, DIARIO_CASA)])
def test_un_recordatorio_al_dia_mientras_siga_el_bloqueo(persona, texto):
    ha = casa()
    valvula(ha, persona=persona)
    corte(ha)
    ha.pasa(86399)
    assert ha.mensajes == [CERRE]
    ha.pasa(61)
    assert ha.mensajes == [CERRE, texto]
    ha.pasa(86400)
    assert ha.mensajes == [CERRE, texto, texto]
    valvula(ha, "abierta", False)
    ha.pasa(3 * 86400)
    assert len(ha.mensajes) == 3


@pytest.mark.parametrize("persona,texto", [(False, NO_ABRI), (True, NO_ABRI_CASA)])
def test_abrir_rechazado_por_consumo_una_vez_por_hora(persona, texto):
    ha = casa()
    valvula(ha, persona=persona)
    corte(ha)
    ev = {"tipo": "orden_rechazada", "orden": "valvula/set", "motivo": "consumo", "ts": T0}
    ha.llega("evento", ev)
    ha.llega("evento", ev)
    assert ha.mensajes == [CERRE, texto]
    ha.pasa(3600)
    ha.llega("evento", ev)
    assert ha.mensajes == [CERRE, texto, texto]


@pytest.mark.parametrize("orden,motivo", [("bomba/set", "consumo"), ("valvula/set", "bateria"), ("medidor/set", "ocupado")])
def test_otros_rechazos_no_dicen_nada(orden, motivo):
    ha = casa()
    ha.llega("evento", {"tipo": "orden_rechazada", "orden": orden, "motivo": motivo, "ts": T0})
    assert ha.mensajes == []


# ------------------------------------------------------------------ solo aviso y ajustes
@pytest.mark.parametrize("estado,razon", RAZONES.items())
def test_solo_aviso_dice_por_que_y_una_vez_por_hora(estado, razon):
    ha = casa()
    config(ha, estado)
    ev = {"tipo": "consumo_anormal", "motivo": "solo_aviso", "gal": 60, "ventana_min": 120, "ts": T0}
    ha.llega("evento", ev)
    ha.llega("evento", ev)
    assert ha.mensajes == [SOLO.format(razon)]
    ha.pasa(3600)
    ha.llega("evento", {**ev, "ts": T0 + 3600})
    assert ha.mensajes[-1] == SOLO.format(razon).replace("3:10", "4:10")
    assert len([m for m in ha.mensajes if m.startswith("Consumo anormal")]) == 2


def test_solo_aviso_sin_razon_conocida():
    ha = casa()
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "solo_aviso", "gal": 60, "ventana_min": 120, "ts": T0})
    assert ha.mensajes == ["Consumo anormal: 60 gal en 120 min (3:10 p. m.). El agua NO se cerró."]


@pytest.mark.parametrize("motivo,antes,v,factor,fin", [
    ("consumo_corte_gal", 50, 100, 13.2, "Ahora corta a partir de 126.4 gal en 120 min."),
    ("consumo_corte_ventana_min", 120, 60, 13.2, "Ahora corta a partir de 76.4 gal en 60 min."),
    ("cisterna_gal_por_cm", 0, 13.2, 0, "Ahora corta a partir de 76.4 gal en 120 min."),
    ("cisterna_gal_por_cm", 13.2, 0, 13.2, "Por ahora solo avisa."),
    ("galones_por_pulso", 1, 10, 0, "Por ahora solo avisa."),
])
def test_cambio_de_ajuste(motivo, antes, v, factor, fin):
    nombres = {"consumo_corte_gal": "límite", "consumo_corte_ventana_min": "ventana",
               "cisterna_gal_por_cm": "galones por centímetro de la cisterna", "galones_por_pulso": "galones por pulso del medidor"}
    ha = casa()
    config(ha, factor=factor)                               # todavía el valor viejo: el nuevo sale del evento
    ev = {"tipo": "corte_config", "motivo": motivo, "antes": antes, "v": v, "ts": T0}
    ha.llega("evento", ev)
    ha.llega("evento", ev)
    if motivo != "galones_por_pulso":
        config(ha, **{{"consumo_corte_gal": "gal", "consumo_corte_ventana_min": "ventana",
                       "cisterna_gal_por_cm": "factor"}[motivo]: v})
    ha.pasa(1)
    assert ha.mensajes == [f"Cambió un ajuste del corte de agua: {nombres[motivo]} pasó de {antes} a {v} (3:10 p. m.). {fin}"]


def test_dos_cambios_seguidos_salen_los_dos():
    ha = casa()
    for v in (60, 70):
        ha.llega("evento", {"tipo": "corte_config", "motivo": "consumo_corte_gal", "antes": 50, "v": v, "ts": T0})
    ha.pasa(30)
    assert len(ha.mensajes) == 2


# ------------------------------------------------------------------ FR-VIG-14
def test_sin_modo_solo_pasados_10_min_con_el_nodo_conectado_y_una_vez():
    ha = casa()
    config(ha, "sin_modo", modo=False)
    ha.pasa(600)
    assert ha.mensajes == []
    ha.pasa(60)
    assert ha.mensajes == [SIN_MODO]
    ha.pasa(86400)
    config(ha, "sin_modo", modo=False)
    ha.pasa(700)
    assert ha.mensajes == [SIN_MODO]
    config(ha)
    config(ha, "sin_modo", modo=False)                      # otro episodio
    ha.pasa(660)
    assert ha.mensajes == [SIN_MODO, SIN_MODO]


def test_con_el_nodo_desconectado_no_se_avisa():
    ha = casa()
    config(ha, "sin_modo", modo=False)
    ha.llega("status", {"estado": "offline"})
    ha.pasa(3600)
    assert ha.mensajes == []
    ha.llega("status", {"estado": "online"})
    ha.pasa(600)
    assert ha.mensajes == []
    ha.pasa(60)
    assert ha.mensajes == [SIN_MODO]


def test_sin_factor_solo_con_la_casa_cerrada():
    ha = casa()
    config(ha, "casa_abierta", cerrada=False, factor=0)
    ha.pasa(3600)
    assert ha.mensajes == []
    config(ha, "sin_factor", factor=0)
    ha.pasa(300)
    assert ha.mensajes == []
    ha.pasa(3 * 86400)
    assert ha.mensajes == [SIN_FACTOR]


def test_otro_nodo_no_es_el_del_agua():
    ha = casa()
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "corte", "gal": 1, "ventana_min": 1, "ts": T0},
             nodo="sitio1/zona1/clima-a1b2c3/")
    ha.llega("valvula/state", {"estado": "cerrada", "bloqueo_consumo": True}, nodo="sitio1/zona1/clima-a1b2c3/")
    ha.pasa(120)
    assert ha.mensajes == []


# ------------------------------------------------------------------ «cerrada» solo con la confirmación (H1)
@pytest.mark.parametrize("estado", ["falla", "abierta", "cerrando"])
def test_el_recordatorio_no_dice_cerrada_si_la_valvula_no_confirma(estado):
    ha = casa()
    valvula(ha)
    corte(ha)
    valvula(ha, estado)                                     # falla, o alguien la abrió con la palanca
    ha.pasa(86460)
    assert ha.mensajes == [CERRE, SIN_GAL_ABIERTA]


def test_el_recordatorio_con_el_nodo_desconectado():
    ha = casa()
    valvula(ha)
    corte(ha)
    ha.llega("status", {"estado": "offline"})
    ha.pasa(86460)
    assert ha.mensajes == [CERRE, SIN_RESPUESTA]


@pytest.mark.parametrize("estado,conectado", [("falla", "online"), ("abierta", "online"), ("cerrada", "offline")])
def test_el_rechazo_no_dice_cerrada_sin_confirmacion(estado, conectado):
    ha = casa()
    valvula(ha)
    corte(ha)
    valvula(ha, estado)
    ha.llega("status", {"estado": conectado})
    ev = {"tipo": "orden_rechazada", "orden": "valvula/set", "motivo": "consumo", "ts": T0}
    ha.llega("evento", ev)
    ha.llega("evento", ev)
    assert ha.mensajes == [CERRE, NO_ABRI_SIN]


def test_un_corte_nuevo_no_hereda_el_limite_de_los_rechazos():
    ha = casa()
    ev = {"tipo": "orden_rechazada", "orden": "valvula/set", "motivo": "consumo", "ts": T0}
    valvula(ha)
    corte(ha)
    ha.llega("evento", ev)
    valvula(ha, "abierta", False)
    ha.pasa(120)
    valvula(ha)
    corte(ha, ts=T0 + 120)
    ha.llega("evento", ev)
    assert ha.mensajes.count(NO_ABRI) == 2


# ------------------------------------------------------------------ rearmado, orden de llegada y envíos (H2, H3, H4)
@pytest.mark.parametrize("estado", ["abierta", "cerrada"])
def test_un_corte_de_la_cola_ya_rearmado_no_es_un_peligro_de_ahora(estado):
    ha = casa()
    valvula(ha, estado, False)                              # rearmado en la casa; cerrada puede ser por otra causa
    corte(ha)
    ha.pasa(45)
    assert ha.mensajes == [REARMADO]
    ha.pasa(2 * 86400)
    assert ha.mensajes == [REARMADO]


def test_el_evento_antes_que_el_estado_da_un_solo_aviso():
    ha = casa()
    valvula(ha, "cerrada", False)                           # ya estaba cerrada
    corte(ha)
    ha.pasa(2)
    valvula(ha)
    ha.pasa(300)
    assert ha.mensajes == [CERRE]


def test_un_envio_lento_no_da_dos():
    ha = casa()
    ha.demora = 20
    ha.pasa(10)
    valvula(ha)
    ha.pasa(55)                                             # la revisión cae con el envío a medias
    assert ha.mensajes == []
    ha.pasa(400)
    assert ha.mensajes == [SIN_GAL_CERRE]


def test_un_envio_que_falla_no_pierde_el_aviso():
    ha = casa()
    valvula(ha)
    ha.falla = 1
    corte(ha)
    assert ha.mensajes == []
    ha.pasa(120)
    assert ha.mensajes == [SIN_GAL_CERRE]


def test_confirmacion_tardia_un_segundo_aviso():
    ha = casa()
    valvula(ha, "cerrando")
    corte(ha)
    ha.pasa(120)
    valvula(ha)
    ha.pasa(60)
    assert ha.mensajes == [ABIERTA, CONFIRMADA]
    ha.pasa(3600)
    assert ha.mensajes == [ABIERTA, CONFIRMADA]


def test_rearmado_antes_de_confirmar_no_dice_cerrada():
    ha = casa()
    valvula(ha, "falla")
    corte(ha)
    ha.pasa(120)
    valvula(ha, "cerrada", False)
    ha.pasa(600)
    assert ha.mensajes == [ABIERTA]


def test_rearme_y_corte_nuevo_con_ha_apagado():
    ha = casa()
    valvula(ha)
    corte(ha)
    ha.pasa(7200)                                           # HA apagado: el bloqueo se ve igual al volver
    ha.reinicia()
    valvula(ha)
    ha.pasa(59)
    assert ha.mensajes == [CERRE]
    ha.pasa(61)
    assert ha.mensajes == [CERRE, DIARIO]


def test_reiniciar_ha_poco_despues_no_repite():
    ha = casa()
    valvula(ha)
    corte(ha)
    ha.pasa(600)
    ha.reinicia()
    ha.pasa(600)
    assert ha.mensajes == [CERRE]


# ------------------------------------------------------------------ lo demás de la revisión (H6)
def test_el_mismo_evento_con_hora_no_se_repite_nunca():
    ha = casa()
    valvula(ha)
    corte(ha)
    ha.pasa(61)
    corte(ha, ts=T0 + 30, gal=80)
    ha.pasa(61)
    corte(ha)                                               # reenvío del primero, detrás de otro
    assert len(ha.mensajes) == 2


def test_un_solo_aviso_viejo_sale_sin_motivo():
    ha = casa()
    config(ha, "sin_factor", factor=0)
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "solo_aviso", "gal": 60, "ventana_min": 120, "ts": T0 - 3600})
    assert ha.mensajes == ["Consumo anormal: 60 gal en 120 min (2:10 p. m.). El agua NO se cerró."]


def test_una_hora_futura_no_calla_los_avisos():
    ha = casa()
    for k in ("rechazo", "solo_otro"):
        ha.e[f"input_number.agua_consumo_t_{k}"].state = str(T0 + 30 * 86400)
    ha.e["input_number.agua_consumo_recordatorio_ts"].state = str(T0 + 30 * 86400)
    ha.e["input_boolean.agua_consumo_corte_dado"].state = "on"
    valvula(ha)
    ha.llega("evento", {"tipo": "orden_rechazada", "orden": "valvula/set", "motivo": "consumo", "ts": T0})
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "solo_aviso", "gal": 60, "ventana_min": 120, "ts": T0})
    ha.pasa(61)
    assert len(ha.mensajes) == 3 and DIARIO in ha.mensajes


def _ajuste(ha, motivo, antes, v=None):
    ha.llega("evento", {"tipo": "corte_config", "motivo": motivo, "antes": antes, "ts": T0, **({} if v is None else {"v": v})})


def test_ajuste_sin_valor_no_se_pierde():
    ha = casa()
    _ajuste(ha, "consumo_corte_gal", 50)
    assert ha.mensajes == ["Cambió un ajuste del corte de agua: límite pasó de 50 a no sé (3:10 p. m.)."]


def test_dos_ajustes_con_config_atrasada_usan_los_valores_nuevos():
    ha = casa()
    _ajuste(ha, "cisterna_gal_por_cm", 13.2, 20)
    _ajuste(ha, "consumo_corte_gal", 50, 100)
    assert ha.mensajes == []
    ha.pasa(2)
    config(ha, factor=20, gal=100)
    assert len(ha.mensajes) == 2 and all(m.endswith("Ahora corta a partir de 140 gal en 120 min.") for m in ha.mensajes)


def test_si_config_no_llega_no_se_dice_un_limite_viejo():
    ha = casa()
    _ajuste(ha, "consumo_corte_gal", 50, 100)
    ha.pasa(20)
    assert ha.mensajes == ["Cambió un ajuste del corte de agua: límite pasó de 50 a 100 (3:10 p. m.)."]


def test_con_el_nivel_no_valido_el_limite_va_sin_margen():
    ha = casa()
    ha.llega("nivel", {"valido": False})
    config(ha, gal=100)
    _ajuste(ha, "consumo_corte_gal", 50, 100)
    assert ha.mensajes[0].endswith("Ahora corta a partir de 100 gal en 120 min.")


def test_corte_sin_galones_en_el_evento():
    ha = casa()
    valvula(ha)
    ha.llega("evento", {"tipo": "consumo_anormal", "motivo": "corte", "ts": T0})
    assert ha.mensajes == [CERRE.replace(": 76.4 gal en 120 min", "")]


def test_un_nodo_que_se_cae_a_ratos_tambien_avisa_sin_modo():
    ha = casa()
    config(ha, "sin_modo", modo=False)
    for _ in range(4):
        ha.pasa(480)
        ha.llega("status", {"estado": "offline"})
        ha.pasa(60)
        ha.llega("status", {"estado": "online"})
    assert ha.mensajes == [SIN_MODO]


# ------------------------------------------------------------------ cosas que un cambio podría quitar sin que se note
def test_el_nivel_no_se_menciona_si_el_evento_se_perdio():
    ha = casa()
    ha.llega("nivel", {"valido": False})
    valvula(ha)
    ha.pasa(60)
    assert ha.mensajes == [SIN_GAL_CERRE]


def test_qos_modos_y_tipos():
    disparos = [t for a in PAQ["automation"] for t in a["triggers"]] + [t for b in PAQ["template"] for t in b["triggers"]]
    assert all(t["qos"] == 1 for t in disparos if t["trigger"] == "mqtt")
    assert {a["id"]: a["mode"] for a in PAQ["automation"]} == {
        "agua_consumo_evento": "parallel", "agua_consumo_revision": "single", "agua_consumo_fin": "queued",
        "agua_consumo_al_arrancar": "single"}
    ha = casa()
    valvula(ha, "cerrada")
    ha.llega("valvula/state", {"estado": "abierta", "bloqueo_consumo": "false"})
    ha.llega("valvula/state", {"estado": 1, "bloqueo_consumo": False})
    assert ha.e("binary_sensor.agua_consumo_bloqueo") == "on" and ha.e("binary_sensor.agua_consumo_cerrada") == "on"
    ha.llega("nivel", {"valido": False})
    ha.llega("nivel", {"valido": "no"})
    assert ha.e("binary_sensor.agua_consumo_nivel_malo") == "on"


def test_sin_evento_no_sale_antes_de_los_60_s():
    ha = casa()
    ha.pasa(10)
    valvula(ha)
    ha.pasa(50)                                             # revisión con 50 s de bloqueo
    assert ha.mensajes == []
    ha.pasa(60)
    assert ha.mensajes == [SIN_GAL_CERRE]


def test_la_revision_no_repite_un_aviso_que_esta_saliendo():
    ha = casa()
    ha.demora = 20
    valvula(ha)                                             # bloqueo desde T0
    ha.pasa(50)
    corte(ha)                                               # sale del T0+50 al T0+70; la revisión cae en T0+60
    ha.pasa(300)
    assert ha.mensajes == [CERRE]


# ------------------------------------------------------------------ segunda revisión (J1 y J2)
def test_un_reloj_que_estuvo_adelantado_no_calla_un_corte():
    for con_evento in (True, False):
        ha = casa()
        for k in ("enviando_ts", "estado_ts"):
            ha.e[f"input_number.agua_consumo_{k}"].state = str(T0 + 2 * 86400)
        valvula(ha)
        if con_evento:
            corte(ha)
        ha.pasa(61)
        assert ha.mensajes == [CERRE if con_evento else SIN_GAL_CERRE]


def test_una_hora_futura_no_calla_un_cambio_de_ajuste():
    ha = casa()
    ha.e["input_text.agua_consumo_ajuste_visto"].state = "consumo_corte_gal=100"
    ha.e["input_number.agua_consumo_ajuste_visto_ts"].state = str(T0 + 30 * 86400)
    _ajuste(ha, "consumo_corte_gal", 50, 100)
    ha.pasa(30)
    assert len(ha.mensajes) == 1


def test_la_confirmacion_no_se_pierde_si_falla_su_envio():
    ha = casa()
    valvula(ha, "cerrando")
    corte(ha)
    ha.pasa(120)
    ha.falla = 1
    valvula(ha)
    ha.pasa(180)
    assert ha.mensajes == [ABIERTA, CONFIRMADA]


def test_tambien_confirma_despues_de_un_recordatorio_que_dijo_abierta():
    ha = casa()
    valvula(ha)
    corte(ha)
    valvula(ha, "falla")
    ha.pasa(86460)
    valvula(ha)
    ha.pasa(120)
    assert ha.mensajes == [CERRE, SIN_GAL_ABIERTA, CONFIRMADA]


def test_un_corte_con_el_nodo_desconectado_no_dice_cerrada():
    ha = casa()
    valvula(ha)
    ha.llega("status", {"estado": "offline"})
    corte(ha)
    ha.pasa(46)
    assert ha.mensajes == [ABIERTA]


def test_con_el_nodo_desconectado_no_se_da_por_rearmado():
    ha = casa()
    valvula(ha, "cerrada", False)
    ha.llega("status", {"estado": "offline"})
    corte(ha)
    ha.pasa(46)
    assert ha.mensajes == [ABIERTA]


def test_desconectado_no_se_da_por_confirmada():
    ha = casa()
    valvula(ha, "falla")
    corte(ha)
    ha.pasa(46)
    ha.llega("status", {"estado": "offline"})
    valvula(ha)
    ha.pasa(600)
    assert ha.mensajes == [ABIERTA]


def test_un_corte_nuevo_no_hereda_la_confirmacion_pendiente():
    ha = casa()
    valvula(ha, "falla")
    corte(ha)
    ha.pasa(46)
    valvula(ha, "abierta", False)
    ha.pasa(120)
    valvula(ha)
    ha.pasa(180)
    assert ha.mensajes == [ABIERTA, SIN_GAL_CERRE]
