"""TC-VIG-A11 · FR-VIG-10 · ha/paquetes/avisos_nodo.yaml: un aviso por cada `fuga` y cada `falla_valvula`, también si el
evento se pierde. Sin HA real: aquí hay un HA pequeño que corre las automatizaciones, el script y los sensores del paquete
con un reloj de 1 s. El mensaje en el teléfono es de la casa (field, TC-VIG-A7)."""
import ast
import pathlib
import re
import sys
from datetime import datetime, timezone

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_vistas import _env_ha, cargar  # noqa: E402

PAQ = cargar(RAIZ / "ha/paquetes/avisos_nodo.yaml")
TEXTOS = cargar(RAIZ / "ha/avisos_texto.yaml")["eventos"]
T0 = 1_800_000_000                                       # 15/01 4:00 a. m., hora de RD
BASE = "sitio1/zona1/agua-a1b2c3/"
SENSORES = {s["unique_id"]: s["state"] for s in PAQ["template"][0]["binary_sensor"]}


class Estado:
    def __init__(self, valor, t):
        self.state, self.last_changed, self.cambio = valor, t, True


class Estados(dict):
    def __call__(self, eid):
        return self[eid].state if eid in self else "unknown"

    def __getitem__(self, eid):
        return dict.get(self, eid)


class Disparo:
    def __init__(self, id_=None, topic=None, payload=None):
        self.id, self.topic = id_, topic
        if payload is not None:
            self.payload_json = payload


class Alto(Exception):
    """El envío falló: HA corta la automatización ahí."""


class Ha:
    def __init__(self):
        self.t, self.e, self.mensajes, self.esperas, self.falla_envio, self.acciones = T0, Estados(), [], [], 0, set()
        for dom, ini in (("input_boolean", "off"), ("input_number", "0"), ("input_text", "")):
            for k in PAQ[dom]:
                self.e.update({f"{dom}.{k}": Estado(ini, self.t)})
        self.env = _env_ha()
        self.env.filters.update(bool=lambda x: str(x).lower() in ("true", "on", "1"), as_timestamp=float,
                                select=lambda xs, _t, pat: [x for x in xs if re.search(pat, x)])

    def r(self, plantilla, ctx):
        if not isinstance(plantilla, str) or "{" not in plantilla:
            return plantilla
        ahora = datetime.fromtimestamp(self.t, timezone.utc)
        txt = self.env.from_string(plantilla).render(states=self.e, now=lambda: ahora, **ctx).strip()
        try:
            return ast.literal_eval(txt)                 # como los tipos nativos de HA
        except (ValueError, SyntaxError):
            return txt

    def vars(self, defs, ctx):
        for k, v in (defs or {}).items():
            ctx[k] = self.r(v, ctx)
        return ctx

    def corre(self, acciones, ctx):
        """Devuelve lo que queda pendiente si hay un `delay`."""
        for i, a in enumerate(acciones):
            if "delay" in a:
                self.esperas.append((self.t + int(a["delay"].split(":")[2]), acciones[i + 1:], ctx))
                return
            if "if" in a:
                ok = all(str(self.r(c["value_template"], ctx)) == "True" for c in a["if"])
                self.corre(a["then"] if ok else a.get("else", []), ctx)
                continue
            datos = {k: self.r(v, ctx) for k, v in (a.get("data") or {}).items()}
            eid = self.r((a.get("target") or {}).get("entity_id"), ctx)
            self.acciones.add(a["action"])
            if a["action"] == "script.agua_aviso":
                if self.falla_envio:
                    self.falla_envio -= 1
                    raise Alto
                self.mensajes.append(datos["mensaje"])
            elif a["action"] == "script.agua_aviso_estado":
                g = PAQ["script"]["agua_aviso_estado"]
                self.corre(g["sequence"], self.vars(g["variables"], dict(datos)))
            else:
                assert eid in self.e, eid
                valor = {"turn_on": "on", "turn_off": "off"}.get(a["action"].split(".")[1]) or str(datos["value"])
                assert len(valor) <= 255
                self.e[eid].state = valor

    def lanza(self, auto, trig):
        ctx = {"trigger": trig}
        if any(str(self.r(c["value_template"], ctx)) != "True" for c in auto.get("conditions", [])):
            return
        try:
            self.corre(auto["actions"], self.vars(auto.get("variables"), ctx))
        except Alto:
            pass

    def auto(self, id_):
        (a,) = [a for a in PAQ["automation"] if a["id"] == id_]
        return a

    def llega(self, sufijo, payload, nodo=BASE):
        trig = Disparo(topic=nodo + sufijo, payload=payload)
        if sufijo == "evento":
            self.lanza(self.auto("agua_aviso_fuga_y_valvula"), trig)
        elif str(self.r(PAQ["template"][0]["conditions"][0]["value_template"], {"trigger": trig})) == "True":
            for uid, tpl in SENSORES.items():
                self.pon("binary_sensor." + uid, "on" if self.r(tpl, {"trigger": trig}) is True else "off")

    def pon(self, eid, valor):
        if self.e(eid) == valor:
            return
        self.e.update({eid: Estado(valor, self.t)})
        for tr in self.auto("agua_aviso_por_estado")["triggers"]:
            if tr.get("entity_id") == eid and tr["to"] == valor and "for" not in tr:
                self.lanza(self.auto("agua_aviso_por_estado"), Disparo(tr["id"]))

    def pasa(self, seg):
        for _ in range(seg):
            self.t += 1
            for tr in self.auto("agua_aviso_por_estado")["triggers"]:
                st = self.e[tr.get("entity_id")] if "entity_id" in tr else None
                if st and "for" in tr and st.cambio and st.state == tr["to"] and self.t - st.last_changed == int(tr["for"].split(":")[2]):
                    self.lanza(self.auto("agua_aviso_por_estado"), Disparo(tr["id"]))
            listas = [x for x in self.esperas if x[0] <= self.t]
            self.esperas = [x for x in self.esperas if x[0] > self.t]
            for _t, acciones, ctx in listas:
                self.corre(acciones, ctx)

    def arranca(self, apagado=0):
        """HA se reinicia: los ayudantes y los sensores con disparador vuelven con su último valor, y el reloj de cada estado, a cero."""
        self.t += apagado
        self.esperas = []
        for st in self.e.values():
            st.last_changed, st.cambio = self.t, False          # repuesto: no hay un cambio que dispare el `for`
        assert {"trigger": "homeassistant", "event": "start", "id": "arranque"} in self.auto("agua_aviso_por_estado")["triggers"]
        self.lanza(self.auto("agua_aviso_por_estado"), Disparo("arranque"))


def valvula(ha, estado="cerrada", fuga=False):
    ha.llega("valvula/state", {"estado": estado, "bloqueo_fuga": fuga, "cerrada_por": "fuga" if fuga else "ninguno", "ts": ha.t})


def fuga(ha, sonda=1, hace=0, **mas):
    ha.llega("evento", {"tipo": "fuga", "sonda": sonda, "ts": ha.t - hace, **mas})


def trabada(ha, hace=0):
    ha.llega("evento", {"tipo": "falla_valvula", "ts": ha.t - hace})


def casa():
    ha = Ha()
    valvula(ha, "abierta")
    ha.pasa(100)
    return ha


SIN_HORA = {k: TEXTOS[k]["texto"].format(hora="no sé a qué hora") for k in ("fuga", "falla_valvula")}


def test_el_texto_es_el_de_avisos_texto_y_la_hora_la_de_rd():
    ha = casa()
    fuga(ha)
    trabada(ha)
    assert ha.mensajes == [TEXTOS[k]["texto"].format(hora="15/01 04:01") for k in ("fuga", "falla_valvula")]
    assert all(len(m) <= 120 for m in (*ha.mensajes, *SIN_HORA.values()))


@pytest.mark.parametrize("payload,hora", [({"ts": T0 - 3600, "edad_s": 3700}, "15/01 03:00"), ({"edad_s": 3600}, "15/01 03:01"), ({}, "15/01 04:01")])
def test_la_hora_es_la_del_evento_aunque_llegue_de_la_cola(payload, hora):
    ha = casa()
    ha.llega("evento", {"tipo": "fuga", "sonda": 1, **payload})
    assert ha.mensajes == [TEXTOS["fuga"]["texto"].format(hora=hora)]


def test_el_caso_normal_da_uno_solo():
    for antes in (0, 1):                                      # el evento, un instante antes o después del estado
        ha = casa()
        if antes:
            fuga(ha)
        valvula(ha, "cerrando", True)
        if not antes:
            fuga(ha)
        ha.pasa(10)
        valvula(ha, "cerrada", True)
        ha.pasa(3600)
        assert len(ha.mensajes) == 1


def test_el_mismo_evento_repetido_en_60_s():
    ha = casa()
    ev = [{"tipo": "fuga", "sonda": n, "ts": ha.t} for n in (1, 3)]
    for k in range(3):                                        # el reenvío de la 1 llega después de la 3
        for p in ev:
            ha.llega("evento", p)
        ha.pasa(5)
    assert len(ha.mensajes) == 2


@pytest.mark.parametrize("cual,estado,bloqueo", [("fuga", "cerrada", True), ("falla_valvula", "falla", False)])
def test_sin_el_evento_avisa_el_estado(cual, estado, bloqueo):
    ha = casa()
    t = ha.t
    valvula(ha, estado, bloqueo)
    ha.pasa(29)
    assert ha.mensajes == []
    ha.pasa(2)
    assert ha.mensajes == [SIN_HORA[cual]] and ha.t - t <= 60
    ha.pasa(29)
    ha.llega("evento", {"tipo": cual, "sonda": 1, "ts": t})           # llega 60 s después, con su hora
    valvula(ha, estado, bloqueo)
    ha.pasa(3600)
    assert len(ha.mensajes) == 1


def test_evento_a_los_5_s_y_la_republicacion():
    ha = casa()
    valvula(ha, "cerrada", True)
    ha.pasa(5)
    fuga(ha, hace=5)
    for _ in range(5):
        ha.pasa(600)
        valvula(ha, "cerrada", True)
    assert len(ha.mensajes) == 1


def test_la_fuga_avisada_no_calla_la_valvula_trabada():             # C1
    ha = casa()
    valvula(ha, "cerrando", True)
    fuga(ha)
    ha.pasa(30)
    valvula(ha, "falla", True)                                      # su evento se pierde
    ha.pasa(60)
    assert ha.mensajes[1:] == [SIN_HORA["falla_valvula"]]
    ha = casa()
    valvula(ha, "cerrando", True)                                   # se pierde el de la fuga; el de la válvula llega
    ha.pasa(40)
    trabada(ha, hace=20)
    assert ha.mensajes[0] == SIN_HORA["fuga"] and len(ha.mensajes) == 2


def test_un_reintento_de_la_valvula_no_avisa_antes_de_30_s():
    ha = casa()
    valvula(ha, "falla")
    ha.pasa(5)
    valvula(ha, "cerrando")
    ha.pasa(10)
    valvula(ha, "cerrada")
    ha.pasa(600)
    assert ha.mensajes == []


def test_dos_sondas_con_el_mismo_bloqueo():
    ha = casa()
    valvula(ha, "cerrada", True)
    fuga(ha, 1)
    ha.pasa(600)
    fuga(ha, 3)
    ha.pasa(600)
    assert len(ha.mensajes) == 2


def test_una_fuga_nueva_avisa_con_evento_o_sin_el():
    for evento in (True, False):
        ha = casa()
        valvula(ha, "cerrada", True)
        ha.pasa(60)
        valvula(ha, "abierta", False)
        ha.pasa(600)
        valvula(ha, "cerrada", True)
        if evento:
            fuga(ha)
        ha.pasa(60)
        assert len(ha.mensajes) == 2, evento


def test_un_evento_viejo_no_cuenta_para_la_fuga_nueva():
    ha = casa()
    fuga(ha, hace=3600, edad_s=3600)                                # de la cola, ya resuelta
    ha.pasa(20)
    valvula(ha, "cerrada", True)                                    # otra fuga, y su evento se pierde
    ha.pasa(60)
    assert len(ha.mensajes) == 2 and ha.mensajes[1] == SIN_HORA["fuga"]


def test_un_evento_de_la_cola_con_el_bloqueo_puesto_no_da_dos():     # el nodo estuvo sin red: primero el estado, luego la cola
    ha = casa()
    valvula(ha, "cerrada", True)
    fuga(ha, hace=3600, edad_s=3600)
    ha.pasa(600)
    assert len(ha.mensajes) == 1


def test_un_evento_no_cuenta_para_dos_episodios():                   # D1: se rearma y hay otra fuga antes de 60 s, sin su evento
    for antes in (True, False):                                      # el primer evento, antes o después de su estado
        ha = casa()
        if antes:
            fuga(ha)
        valvula(ha, "cerrada", True)
        if not antes:
            fuga(ha)
        ha.pasa(35)
        valvula(ha, "abierta", False)
        ha.pasa(5)
        valvula(ha, "cerrada", True)
        ha.pasa(60)
        assert ha.mensajes[1:] == [SIN_HORA["fuga"]], antes


def test_reinicio_de_ha():
    ha = Ha()                                                        # primera vez, con el retenido y sin el evento
    ha.arranca()
    valvula(ha, "falla", True)
    ha.pasa(60)
    assert sorted(ha.mensajes) == sorted(SIN_HORA.values())
    for apagado in (5, 600):
        ha.arranca(apagado)
        valvula(ha, "falla", True)
        ha.pasa(600)
    assert len(ha.mensajes) == 2
    ha = casa()                                                      # se apaga a los 10 s de la fuga, antes de avisar
    valvula(ha, "cerrada", True)
    ha.pasa(10)
    ha.arranca(60)
    ha.pasa(60)
    assert ha.mensajes == [SIN_HORA["fuga"]]


def test_al_arrancar_un_paso_corto_por_falla_no_avisa():
    ha = casa()
    ha.arranca(60)
    ha.pasa(25)
    valvula(ha, "falla")
    ha.pasa(10)
    valvula(ha, "cerrando")
    ha.pasa(60)
    assert ha.mensajes == []


def test_el_evento_llega_20_s_antes_que_el_estado():
    ha = casa()
    fuga(ha)
    ha.pasa(20)
    valvula(ha, "cerrada", True)
    ha.pasa(60)
    assert len(ha.mensajes) == 1


def test_la_fuga_se_resuelve_con_ha_apagado_y_despues_hay_otra():
    ha = casa()
    valvula(ha, "cerrada", True)
    fuga(ha)
    ha.pasa(60)
    ha.arranca(600)
    valvula(ha, "abierta", False)
    ha.pasa(600)
    valvula(ha, "cerrada", True)
    ha.pasa(60)
    assert len(ha.mensajes) == 2


def test_perder_el_broker_no_termina_el_episodio():
    ha = casa()
    valvula(ha, "cerrada", True)
    fuga(ha)
    ha.pasa(600)
    for p in (None, "", "x", {}, {"estado": "cerrada"}, {"estado": 3, "bloqueo_fuga": False}, {"estado": "cerrada", "bloqueo_fuga": "no"}):
        ha.llega("valvula/state", p)                                 # nada de esto es un estado
    valvula(ha, "cerrada", True)
    ha.pasa(600)
    assert len(ha.mensajes) == 1


def test_si_el_envio_falla_lo_vuelve_a_intentar_el_aviso_por_estado():
    ha = casa()
    ha.falla_envio = 1
    valvula(ha, "cerrada", True)
    fuga(ha)
    assert ha.mensajes == []
    ha.pasa(60)
    assert ha.mensajes == [SIN_HORA["fuga"]]


def test_otros_nodos_y_otros_eventos_no_avisan_aqui():
    ha = casa()
    ha.llega("evento", {"tipo": "fuga", "sonda": 1}, nodo="sitio1/zona1/clima-a1b2c3/")
    ha.llega("valvula/state", {"estado": "falla", "bloqueo_fuga": True}, nodo="sitio1/zona1/riego-a1b2c3/")
    ha.llega("evento", {"tipo": "falla_nvs", "motivo": "init"})
    ha.llega("evento", None)
    ha.pasa(60)
    assert ha.mensajes == []


def test_solo_avisa_sin_hub_y_sin_ordenes():
    acciones = set(re.findall(r"action: ([a-z_.]+)", (RAIZ / "ha/paquetes/avisos_nodo.yaml").read_text(encoding="utf-8")))
    assert acciones == {"script.villa_mensaje", "persistent_notification.create", "script.agua_aviso", "script.agua_aviso_estado",
                        "input_text.set_value", "input_number.set_value", "input_boolean.turn_on", "input_boolean.turn_off"}
    temas = [t.get("topic") for a in (*PAQ["automation"], *PAQ["template"]) for t in a["triggers"] if t["trigger"] == "mqtt"]
    assert set(temas) == {"+/+/+/evento", "+/+/+/valvula/state"}
    assert all(t["qos"] == 1 for a in (*PAQ["automation"], *PAQ["template"]) for t in a["triggers"] if t["trigger"] == "mqtt")
    for dom in ("input_boolean", "input_number", "input_text"):
        assert all("initial" not in v for v in PAQ[dom].values())    # con `initial` HA olvidaría el episodio al arrancar
