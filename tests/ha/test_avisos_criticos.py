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


class Ha:
    def __init__(self):
        self.t, self.e, self.mensajes, self.esperas = T0, Estados(), [], []
        for dom, ini in (("input_boolean", "off"), ("input_number", "0"), ("input_text", "")):
            for k in PAQ[dom]:
                self.e.update({f"{dom}.{k}": Estado(ini, self.t)})
        self.guarda()
        self.env = _env_ha()
        self.env.filters.update(bool=lambda x: str(x).lower() in ("true", "on", "1"), as_timestamp=float,
                                select=lambda xs, _t, pat: [x for x in xs if re.search(pat, x)])

    def guarda(self):
        self.disco = {k: v.state for k, v in self.e.items()}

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
            if "variables" in a:
                self.vars(a["variables"], ctx)
                continue
            datos = {k: self.r(v, ctx) for k, v in (a.get("data") or {}).items()}
            eid = self.r((a.get("target") or {}).get("entity_id"), ctx)
            accion = self.r(a["action"], ctx)
            if a["action"] == "script.agua_aviso":                # lo pone en la lista y la guarda (test_avisos_pendientes.py)
                self.mensajes.append(datos["mensaje"])
                assert datos["hora"] == ("" if "no sé" in datos["mensaje"] else re.search(r"\d\d:\d\d", datos["mensaje"])[0])
                self.guarda()
            elif a["action"] == "script.agua_aviso_critico":
                self.corre(PAQ["script"]["agua_aviso_critico"]["sequence"], dict(datos))
            elif a["action"] == "homeassistant.save_persistent_states":
                self.guarda()
            else:
                assert eid in self.e, eid
                valor = {"turn_on": "on", "turn_off": "off"}.get(accion.split(".")[1]) or str(datos["value"])
                assert len(valor) <= 255
                self.e[eid].state = valor

    def lanza(self, auto, trig):
        ctx = {"trigger": trig}
        if any(str(self.r(c["value_template"], ctx)) != "True" for c in auto.get("conditions", [])):
            return
        self.corre(auto["actions"], ctx)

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
        for a in PAQ["automation"]:                           # las que miran el cambio sin `for`
            for tr in a["triggers"]:
                if tr["trigger"] == "state" and "for" not in tr and tr["entity_id"] == eid and tr["to"] == valor:
                    self.lanza(a, Disparo(tr.get("id")))

    def pasa(self, seg):
        for _ in range(seg):
            self.t += 1
            for tr in self.auto("agua_aviso_por_estado")["triggers"]:
                st = self.e[tr["entity_id"]]
                if st and st.cambio and st.state == tr["to"] and self.t - st.last_changed == int(tr["for"].split(":")[2]):
                    self.lanza(self.auto("agua_aviso_por_estado"), Disparo(tr["id"]))
            (cada,) = self.auto("agua_aviso_falla_pendiente")["triggers"]
            if self.t % (60 * int(cada["minutes"].lstrip("/"))) == 0:
                self.lanza(self.auto("agua_aviso_falla_pendiente"), Disparo())
            listas = [x for x in self.esperas if x[0] <= self.t]
            self.esperas = [x for x in self.esperas if x[0] > self.t]
            for _t, acciones, ctx in listas:
                self.corre(acciones, ctx)

    def arranca(self, apagado=0, corte=False):
        """HA se reinicia: los ayudantes y los sensores con disparador vuelven con su último valor, y el reloj de cada estado, a cero."""
        self.t += apagado
        self.esperas = []
        if not corte:
            self.guarda()
        for k, st in self.e.items():                             # con un corte, solo queda lo último que se guardó
            st.state = self.disco.get(k, "unknown")
            st.last_changed, st.cambio = self.t, False          # repuesto: no hay un cambio que dispare el `for`
        assert self.auto("agua_aviso_al_arrancar")["triggers"] == [{"trigger": "homeassistant", "event": "start"}]
        self.lanza(self.auto("agua_aviso_al_arrancar"), Disparo())


def valvula(ha, estado="cerrada", fuga=False, por=None):
    ha.llega("valvula/state", {"estado": estado, "bloqueo_fuga": fuga, "cerrada_por": por or ("fuga" if fuga else "ninguno"), "ts": ha.t})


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


def test_sin_ts_dos_fugas_de_la_misma_sonda_en_5_min_son_dos():
    ha = casa()
    for _ in range(2):
        ha.llega("evento", {"tipo": "fuga", "sonda": 1})
        ha.pasa(300)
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


def pon(ha, cual, si):
    valvula(ha, "abierta" if not si else "falla" if cual == "falla_valvula" else "cerrada", si and cual == "fuga")


@pytest.mark.parametrize("cual", ["fuga", "falla_valvula"])
def test_el_evento_de_un_episodio_no_calla_el_siguiente(cual):       # B-2 y B-5
    for dura, sondas in ((38, (1, 3)), (38, (1,)), (10, (1,))):
        ha = casa()
        for n in sondas:                                             # el primer evento, un instante antes que el estado
            ha.llega("evento", {"tipo": cual, "sonda": n, "ts": ha.t})
            pon(ha, cual, True)
            ha.pasa(4)
        ha.pasa(dura - 4 * len(sondas))
        pon(ha, cual, False)
        ha.pasa(3600 if cual == "falla_valvula" else 5)              # la de válvula tiene tope de una por hora (H-119)
        pon(ha, cual, True)                                          # otro, y su evento se pierde
        ha.pasa(60)
        primeros = 1 if cual == "falla_valvula" else len(sondas)     # dos eventos de válvula seguidos: un aviso
        assert ha.mensajes[primeros:] == [SIN_HORA[cual]], (dura, sondas)


def test_un_corte_con_el_evento_justo_antes_que_el_estado():         # B-1
    ha = casa()
    fuga(ha)
    valvula(ha, "cerrada", True)
    ha.pasa(65)
    ha.arranca(5, corte=True)
    valvula(ha, "cerrada", True)
    ha.pasa(60)
    assert len(ha.mensajes) == 1


def test_ocho_sondas_a_la_vez_y_todo_reenviado():                    # B-3
    ha = casa()
    t = ha.t
    for _ in range(2):
        for n in range(1, 9):
            ha.llega("evento", {"tipo": "fuga", "sonda": n, "ts": t})
        ha.pasa(5)
    assert len(ha.mensajes) == 8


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


def test_un_corte_brusco_de_ha_no_calla_ni_repite():                  # M2
    for apagado in (5, 600):
        ha = casa()
        valvula(ha, "cerrada", True)
        fuga(ha)
        ha.pasa(5)
        ha.arranca(apagado, corte=True)                              # justo después de avisar
        valvula(ha, "cerrada", True)
        ha.pasa(60)
        assert len(ha.mensajes) == 1
        valvula(ha, "abierta", False)                                # se rearma, HA se corta a los 5 s y hay otra fuga con HA apagado
        ha.pasa(5)
        ha.arranca(apagado, corte=True)
        valvula(ha, "cerrada", True)
        ha.pasa(60)
        assert ha.mensajes[1:] == [SIN_HORA["fuga"]]


def test_al_arrancar_termina_un_episodio_y_empieza_otro():           # B1
    ha = casa()
    valvula(ha, "cerrada", True)
    fuga(ha)
    ha.pasa(60)
    ha.arranca(10)
    ha.pasa(3)
    valvula(ha, "abierta", False)
    ha.pasa(5)
    valvula(ha, "cerrada", True)
    ha.pasa(60)
    assert ha.mensajes[1:] == [SIN_HORA["fuga"]]


def test_un_evento_de_hace_5_min_sin_su_estado_no_cuenta_para_la_fuga_de_ahora():
    ha = casa()
    fuga(ha, hace=300)
    valvula(ha, "cerrada", True)
    ha.pasa(60)
    assert len(ha.mensajes) == 2


def test_los_dos_estados_avisan_a_los_30_s():
    (a,) = [a for a in PAQ["automation"] if a["id"] == "agua_aviso_por_estado"]
    assert [(t["to"], t["for"], t["id"]) for t in a["triggers"]] == [("on", "00:00:30", "fuga"), ("on", "00:00:30", "falla")]


def test_ayudantes_sin_estrenar():
    ha = casa()
    for k, v in ha.e.items():
        if k.startswith("input_"):
            v.state = "unknown"
    fuga(ha)
    assert ha.e("input_text.agua_aviso_fuga_vistos").count(";") == 0 and "unknown" not in ha.e("input_text.agua_aviso_fuga_vistos")
    fuga(ha)
    valvula(ha, "cerrada", True)
    ha.pasa(60)
    assert len(ha.mensajes) == 1


def test_un_envio_lento_no_da_dos_avisos():
    """M1: HA calcula las `variables` de un script o de una automatización al llegar, no cuando le toca en la cola. Aquí la
    memoria se lee dentro de la secuencia, se marca antes de mandar y el envío no se espera."""
    g = PAQ["script"]["agua_aviso_critico"]
    assert g["mode"] == "queued" and g["max"] >= 100 and "variables" not in g and "variables" in g["sequence"][0]
    texto = str(g["sequence"])
    assert texto.count("'action': 'script.agua_aviso'") == 1 and "villa_mensaje" not in texto
    assert texto.index("input_text.set_value") < texto.index("input_boolean.turn_on") < texto.index("script.agua_aviso'")
    for id_ in ("agua_aviso_fuga_y_valvula", "agua_aviso_por_estado", "agua_aviso_fin_del_episodio"):
        (a,) = [a for a in PAQ["automation"] if a["id"] == id_]
        assert a["mode"] == "queued" and a["max"] >= 100 and "variables" not in a and "delay" not in str(a["actions"])
    aviso = cargar(RAIZ / "ha/paquetes/mantenimiento_agua.yaml")["script"]["agua_aviso"]
    assert aviso["mode"] == "queued" and aviso["max"] >= 100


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
    assert acciones == {"script.agua_aviso", "script.agua_aviso_critico", "homeassistant.save_persistent_states",
                        "input_text.set_value", "input_number.set_value", "input_boolean.turn_on", "input_boolean.turn_off"}
    temas = [t.get("topic") for a in (*PAQ["automation"], *PAQ["template"]) for t in a["triggers"] if t["trigger"] == "mqtt"]
    assert set(temas) == {"+/+/+/evento", "+/+/+/valvula/state"}
    assert all(t["qos"] == 1 for a in (*PAQ["automation"], *PAQ["template"]) for t in a["triggers"] if t["trigger"] == "mqtt")
    for dom in ("input_boolean", "input_number", "input_text"):
        assert all("initial" not in v for v in PAQ[dom].values())    # con `initial` HA olvidaría el episodio al arrancar


# H-119: la válvula que vibra (final de carrera suelto) no llena el teléfono
def vaiven(ha, periodo, segundos, con_evento):
    for _ in range(segundos // (2 * periodo)):
        valvula(ha, "falla")
        if con_evento:
            trabada(ha)
        ha.pasa(periodo)
        valvula(ha, "abierta")
        ha.pasa(periodo)


@pytest.mark.parametrize("periodo", [1, 13, 30, 60])
@pytest.mark.parametrize("con_evento", [True, False])
def test_la_valvula_que_vibra_avisa_una_vez_por_hora(periodo, con_evento):
    ha = casa()
    vaiven(ha, periodo, 3480, con_evento)
    assert len(ha.mensajes) == 1, ha.mensajes[:5]
    vaiven(ha, periodo, 600, con_evento)                      # pasada la hora, vuelve a avisar una vez
    assert len(ha.mensajes) == 2, ha.mensajes[:5]


def test_una_fuga_nunca_se_calla_y_reinicia_la_hora_de_la_valvula():
    ha = casa()
    trabada(ha)
    for n in range(3):
        ha.pasa(100)
        fuga(ha, n + 1)
        trabada(ha)
    assert [m.startswith("Fuga") for m in ha.mensajes] == [False, True, False, True, False, True, False]


def test_el_tope_de_la_valvula_sobrevive_al_reinicio_de_ha():
    ha = casa()
    trabada(ha)
    ha.arranca(60)
    ha.pasa(100)
    trabada(ha)
    assert len(ha.mensajes) == 1



# A1: el tope retrasa o agrupa; nunca calla una falla que sigue
def no_abre_y_luego_no_cierra(ha, por, con_evento=True):
    valvula(ha, "falla")                                      # no abrió
    if con_evento:
        trabada(ha)
    ha.pasa(2100)
    valvula(ha, "cerrando", por=por)
    ha.pasa(20)
    valvula(ha, "falla", por=por)                             # a los 35 min no cierra
    if con_evento:
        trabada(ha)


@pytest.mark.parametrize("por", ["orden", "consumo", "ejercicio", "fuga"])
@pytest.mark.parametrize("con_evento", [True, False])
def test_no_cerro_avisa_aunque_haya_un_aviso_de_que_no_abrio(por, con_evento):
    ha = casa()
    no_abre_y_luego_no_cierra(ha, por, con_evento)
    ha.pasa(60)
    assert len(ha.mensajes) == 2, ha.mensajes
    ha.pasa(6 * 3600)
    assert len(ha.mensajes) == 2, ha.mensajes


@pytest.mark.parametrize("reinicio", [False, True])
def test_lo_que_el_tope_callo_sale_al_vencer_la_hora_y_una_sola_vez(reinicio):
    ha = casa()
    valvula(ha, "falla", por="bateria")
    trabada(ha)
    ha.pasa(60)
    valvula(ha, "abierta")
    ha.pasa(840)
    valvula(ha, "falla", por="bateria")                       # vuelve a los 15 min y se queda
    if not reinicio:
        trabada(ha)
    ha.pasa(600)
    if reinicio:
        ha.arranca(60)
    assert len(ha.mensajes) == 1, ha.mensajes
    ha.pasa(3600 - 1500 - 60)                                 # justo antes de la hora
    assert len(ha.mensajes) == 1, ha.mensajes
    ha.pasa(600)
    assert len(ha.mensajes) == 2, ha.mensajes
    ha.pasa(6 * 3600)
    assert len(ha.mensajes) == 2, ha.mensajes


def test_lo_callado_que_se_arregla_no_sale_y_el_siguiente_reintento_corto_tampoco():
    ha = casa()
    trabada(ha)
    ha.pasa(2)                                                # otra hora de evento: no es un reenvío
    valvula(ha, "falla")
    trabada(ha)
    assert ha.e("input_boolean.agua_aviso_falla_callada") == "on"
    ha.pasa(60)
    valvula(ha, "abierta")
    ha.pasa(3600)
    assert len(ha.mensajes) == 1
    ha.pasa(300 - ha.t % 300 - 10)                            # que la revisión de cada 5 min caiga dentro
    valvula(ha, "falla")                                      # pasada la hora: 20 s y se arregla
    ha.pasa(20)
    valvula(ha, "abierta")
    ha.pasa(3600)
    assert len(ha.mensajes) == 1, ha.mensajes


def test_un_reloj_que_estuvo_adelantado_no_calla():          # M1
    ha = casa()
    ha.t += 7200
    trabada(ha)
    ha.pasa(5)
    ha.t -= 7200
    trabada(ha)
    assert len(ha.mensajes) == 2, ha.mensajes


def test_el_evento_tarde_tras_el_aviso_por_vaiven_no_da_dos():   # B13
    ha = casa()
    valvula(ha, "falla")
    ha.pasa(10)
    valvula(ha, "abierta")
    ha.pasa(10)
    valvula(ha, "falla")                                      # segunda entrada sin evento: avisa por vaivén
    assert len(ha.mensajes) == 1
    ha.pasa(5)
    fuga(ha)                                                  # reinicia las horas: el tope ya no puede tapar un doble
    trabada(ha, hace=10)
    assert [m.startswith("Fuga") for m in ha.mensajes] == [False, True], ha.mensajes


def test_el_vaiven_que_llega_con_la_valvula_ya_fuera_de_falla_no_avisa():   # B13: el script en cola
    ha = casa()
    ha.corre(PAQ["script"]["agua_aviso_critico"]["sequence"], {"origen": "vaiven", "x": "falla"})
    assert ha.mensajes == []


def test_la_fuga_reinicia_tambien_la_hora_de_no_cerro():                 # R2
    ha = casa()
    valvula(ha, "falla", por="orden")
    trabada(ha)
    ha.pasa(100)
    fuga(ha)
    valvula(ha, "falla", fuga=True)
    trabada(ha)
    assert [m.startswith("Fuga") for m in ha.mensajes] == [False, True, False], ha.mensajes


def test_con_bloqueo_por_fuga_la_falla_cuenta_como_no_cerro():           # R2
    ha = casa()
    valvula(ha, "falla")
    trabada(ha)                                                          # «no abrió»
    ha.pasa(2)
    valvula(ha, "falla", fuga=True, por="ninguno")
    trabada(ha)                                                          # con fuga puesta es otra hora
    assert len(ha.mensajes) == 2, ha.mensajes


# --- palanca (decisión del propietario, 27-dic) con tope (revisión de #322, A1) --------------------------------

PALANCA = TEXTOS["movimiento_manual"]["texto"]


def palanca(ha):
    ha.lanza(ha.auto("agua_aviso_palanca"), Disparo("evento", BASE + "evento", {"tipo": "movimiento_manual", "ts": ha.t}))


def cada_5(ha):
    ha.lanza(ha.auto("agua_aviso_palanca"), Disparo("pendiente"))


def test_palanca_el_primero_sale_en_el_acto_con_el_texto_aprobado():
    ha = casa()
    palanca(ha)
    assert ha.mensajes == [PALANCA.format(hora="15/01 04:01")]


def test_rafaga_de_palanca_con_una_fuga_en_medio():
    ha = casa()
    for i in range(1200):                                    # 2 por segundo durante 10 min
        ha.pasa(i % 2)
        palanca(ha)
        if i == 600:
            fuga(ha)
            assert ha.mensajes[-1] == TEXTOS["fuga"]["texto"].format(hora="15/01 04:06")      # sale en el acto
        if ha.t % 300 == 0:
            cada_5(ha)
    assert len(ha.mensajes) == 2                             # delante de la fuga solo había un aviso de palanca
    assert ha.e("input_number.agua_aviso_palanca_callados") == "1199"


def test_lo_callado_sale_al_vencer_la_hora_y_no_antes():
    ha = casa()
    palanca(ha)
    ha.t += 60
    palanca(ha)
    ha.t += 3500
    cada_5(ha)
    assert len(ha.mensajes) == 1
    ha.t += 100
    cada_5(ha)
    cada_5(ha)
    assert ha.mensajes[1:] == [PALANCA.format(hora="15/01 04:02")]           # la hora del último movimiento
    ha.t += 3700
    cada_5(ha)
    assert len(ha.mensajes) == 2                             # sin nada callado no hay aviso
    palanca(ha)
    assert len(ha.mensajes) == 3


def test_palanca_con_la_marca_en_el_futuro_no_calla():
    ha = casa()
    palanca(ha)
    ha.t -= 7200
    palanca(ha)
    assert len(ha.mensajes) == 2


def test_palanca_de_otro_nodo_o_de_otro_tipo_no_cuenta():
    ha = casa()
    for topico, p in (("sitio1/zona1/clima-x/evento", {"tipo": "movimiento_manual"}), (BASE + "evento", {"tipo": "fuga"})):
        ha.lanza(ha.auto("agua_aviso_palanca"), Disparo("evento", topico, p))
    assert ha.mensajes == []
    assert ha.auto("agua_aviso_palanca")["triggers"][1] == {"trigger": "time_pattern", "minutes": "/5", "id": "pendiente"}
