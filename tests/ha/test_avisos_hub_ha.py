"""A-46 PR 2 · entrega de los avisos del hub y latido, sin HA real: se ejecutan las plantillas y acciones del paquete
ha/paquetes/avisos_hub.yaml sobre un diccionario de estados. El mensaje en el teléfono es de la casa (field)."""
import datetime
import json
import pathlib
import sys
from zoneinfo import ZoneInfo

import jinja2
import pytest
import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_vistas import cargar  # noqa: E402

RD = ZoneInfo("America/Santo_Domingo")
PAQ = cargar(RAIZ / "ha/paquetes/avisos_hub.yaml")
AUTO = {a["id"]: a for a in PAQ["automation"]}
TEXTOS = yaml.safe_load((RAIZ / "ha/avisos_texto.yaml").read_text(encoding="utf-8"))["avisos_lectura"]
REGLAS = ("nivel_atascado", "nivel_deriva", "nivel_baja_sin_causa", "consumo_nocturno")
BASE = "sitio1/zona1/agua-a1b2c3"
T0 = 1_800_000_000


class Ha:
    def __init__(self):
        self.env = jinja2.Environment()
        self.env.filters["bool"] = lambda v: v if isinstance(v, bool) else str(v).strip().lower() in ("true", "on", "1")
        self.env.filters["timestamp_custom"] = lambda t, f: datetime.datetime.fromtimestamp(float(t), RD).strftime(f)
        self.estado, self.avisos, self.publicado, self.ahora, self.falla = {}, [], [], float(T0), False

    def states(self, e):
        return str(self.estado.get(e, "off" if e.startswith("input_boolean.") else ""))

    def _r(self, t, ctx):
        return self.env.from_string(str(t)).render(**ctx).strip()

    def _correr(self, auto, trigger):
        ahora = self.ahora
        ctx = {"trigger": trigger, "states": self.states, "is_state": lambda e, v: self.states(e) == v,
               "now": lambda: type("N", (), {"timestamp": lambda s: ahora})()}
        for k, v in auto.get("variables", {}).items():
            if isinstance(v, dict):
                ctx[k] = v
            elif k == "p":
                ctx[k] = getattr(trigger, "payload_json", {}) if isinstance(getattr(trigger, "payload_json", {}), dict) else {}
            else:
                ctx[k] = self._r(v, ctx)
        if all(self._r(c["value_template"], ctx) == "True" for c in auto.get("conditions", [])):
            self._hacer(auto["actions"], ctx)

    def _hacer(self, acciones, ctx):
        for a in acciones:
            if "choose" in a:
                for rama in a["choose"]:
                    if all(self._r(c["value_template"], ctx) == "True" for c in rama["conditions"]):
                        self._hacer(rama["sequence"], ctx)
                        break
                continue
            if "if" in a:
                if all(self._r(c["value_template"], ctx) == "True" for c in a["if"]):
                    self._hacer(a["then"], ctx)
                continue
            n, d = a["action"], {k: self._r(v, ctx) if isinstance(v, str) else v for k, v in a.get("data", {}).items()}
            eid = self._r(a.get("target", {}).get("entity_id", ""), ctx)
            if n in ("input_number.set_value", "input_text.set_value"):
                self.estado[eid] = d["value"]
            elif n in ("input_boolean.turn_on", "input_boolean.turn_off"):
                self.estado[eid] = "on" if n.endswith("on") else "off"
            elif n == "script.agua_aviso":
                if self.falla:
                    raise RuntimeError("Telegram caído")
                self.avisos.append(d["mensaje"])
            elif n == "mqtt.publish":
                self.publicado.append(d)
            else:
                raise AssertionError(f"acción no prevista: {n}")

    def aviso(self, regla, episodio=1, t=T0 - 60, confirmada=True, base=BASE, payload=None):
        d = payload if payload is not None else {"aviso": regla, "episodio": episodio, "t": t,
                                                 "hora_confirmada": confirmada, "evidencia": {}}
        tr = type("T", (), {"topic": f"{base}/hub/aviso/{regla}", "payload_json": d})()
        self._correr(AUTO["agua_hub_aviso"], tr)

    def vivo(self, t=None, base=BASE):
        tr = type("T", (), {"id": "vivo", "topic": f"{base}/hub/vivo",
                            "payload_json": {"t": int(self.ahora) if t is None else t}})()
        self._correr(AUTO["agua_hub_latido"], tr)

    def cambia_nivel(self, estado):
        self.estado["input_boolean.agua_nivel_aviso_activo"] = estado
        self._correr(AUTO["agua_hub_latido"], type("T", (), {"id": "nivel"})())

    def arranca(self):
        self._correr(AUTO["agua_hub_arranque"], None)

    def cada_5_min(self, pasan):
        self.ahora += pasan
        self._correr(AUTO["agua_hub_mudo"], None)


@pytest.mark.parametrize("regla", REGLAS)
def test_cada_regla_sale_una_vez_con_el_texto_de_la_hoja_y_la_hora_de_rd(regla):
    ha = Ha()
    ha.aviso(regla)
    ha.aviso(regla)                                          # el retenido otra vez
    hora = datetime.datetime.fromtimestamp(T0 - 60, RD).strftime("%d/%m %H:%M")
    base = TEXTOS[regla]["texto"].replace("{hora}", hora)
    assert ha.avisos == ["Agua: " + base[0].lower() + base[1:] + " " + TEXTOS[regla]["que_hacer"]]
    ha.aviso(regla, episodio=2)                              # el recordatorio es otro número
    assert len(ha.avisos) == 2


def test_un_aviso_viejo_no_se_manda_como_nuevo_y_sin_hora_se_dice():
    ha = Ha()
    ha.aviso("nivel_atascado", t=T0 - 8 * 86400)
    assert ha.avisos == [] and ha.states("input_number.agua_hub_ep_nivel_atascado") == "1"
    ha.aviso("nivel_deriva", t=T0 - 8 * 86400, confirmada=False)
    assert "(hora sin confirmar)" in ha.avisos[0]


def test_si_telegram_falla_no_se_da_por_enviado():
    ha = Ha()
    ha.falla = True
    with pytest.raises(RuntimeError):
        ha.aviso("consumo_nocturno")
    ha.falla = False
    ha.aviso("consumo_nocturno")
    assert len(ha.avisos) == 1


def test_lo_raro_no_cuenta():
    ha = Ha()
    ha.aviso("otra_regla")
    ha.aviso("nivel_atascado", base="sitio1/zona1/estacion-1")
    for p in ({}, {"episodio": "1"}, {"episodio": 0}, []):
        ha.aviso("nivel_atascado", payload=p)
    assert ha.avisos == []


TEXTO_LATIDO = ("Agua: los avisos del nivel y del consumo dejaron de vigilar hace más de 15 minutos. "
                "La protección de fugas del nodo sigue igual. Si no vuelve solo, llame.")      # aprobado el 27-dic


def test_latido_un_solo_aviso_y_vuelve_a_vigilar():
    ha = Ha()
    ha.cada_5_min(3600)                                      # hub sin instalar: nada
    ha.cada_5_min(3600)
    assert ha.avisos == []
    ha.vivo()
    ha.cada_5_min(890)
    ha.cada_5_min(0)
    assert ha.avisos == []                                   # todavía no van 15 min
    ha.vivo(t=int(ha.estado["input_number.agua_hub_vivo_t"]))        # el retenido repetido no es un latido
    ha.cada_5_min(20)                                        # 910 s: primera revisión, solo sospecha
    assert ha.avisos == []
    ha.cada_5_min(300)
    ha.cada_5_min(300)
    assert ha.avisos == [TEXTO_LATIDO]                       # uno solo
    ha.vivo()
    ha.cada_5_min(1000)
    ha.cada_5_min(300)
    assert len(ha.avisos) == 2


def test_latido_corte_de_luz_o_salto_de_hora_no_dan_falsa_alarma():
    ha = Ha()
    ha.vivo()
    ha.ahora += 3600                                         # HA estuvo apagado 1 h
    ha.arranca()
    ha.cada_5_min(5)                                         # la revisión llega antes que el primer latido
    ha.cada_5_min(300)
    assert ha.avisos == []
    ha.vivo()
    ha.cada_5_min(3600)                                      # salto de +1 h con el hub vivo: una sola revisión sin latido
    ha.vivo()
    ha.cada_5_min(300)
    assert ha.avisos == []
    ha.cada_5_min(900)                                       # y si el hub muere de verdad tras un arranque, avisa
    ha.cada_5_min(300)
    assert ha.avisos == [TEXTO_LATIDO]


def test_latido_con_la_hora_atrasada_no_queda_mudo_para_siempre():
    ha = Ha()
    ha.vivo()
    ha.ahora -= 7200                                         # la hora estaba adelantada 2 h y se corrige; el hub muerto
    for pasan in (0, 920, 300):
        ha.cada_5_min(pasan)
    assert ha.avisos == [TEXTO_LATIDO]


def test_disparadores_y_modos_del_paquete():
    d = {i: a["triggers"] for i, a in AUTO.items()}
    assert d["agua_hub_aviso"] == [{"trigger": "mqtt", "topic": "+/+/+/hub/aviso/+", "qos": 1}]
    assert d["agua_hub_latido"] == [{"trigger": "mqtt", "id": "vivo", "topic": "+/+/+/hub/vivo", "qos": 1},
                                    {"trigger": "state", "id": "nivel", "entity_id": "input_boolean.agua_nivel_aviso_activo",
                                     "to": ["on", "off"]}]
    assert d["agua_hub_arranque"] == [{"trigger": "homeassistant", "event": "start"}]
    assert d["agua_hub_mudo"] == [{"trigger": "time_pattern", "minutes": "/5"}]
    assert AUTO["agua_hub_aviso"]["mode"] == AUTO["agua_hub_latido"]["mode"] == "queued"


def test_nivel_invalido_hacia_el_hub_retenido_y_repetido_con_cada_latido():
    ha = Ha()
    ha.cambia_nivel("on")
    assert ha.publicado == []                                # todavía no se sabe el tópico
    ha.vivo()
    ha.cambia_nivel("off")
    ha.cambia_nivel("on")                                    # al empezar la falla, sin esperar el latido
    assert [(p["topic"], json.loads(p["payload"])["v"], p["retain"]) for p in ha.publicado] == [
        (BASE + "/hub/nivel_invalido", v, True) for v in (True, False, True)]


def test_ninguna_orden_a_valvula_ni_bomba_y_ayudantes_definidos():
    import re
    texto = (RAIZ / "ha/paquetes/avisos_hub.yaml").read_text(encoding="utf-8")
    for prohibido in ("valvula/set", "bomba/set", "button.press", "cmd/"):
        assert prohibido not in texto
    definidos = {f"input_number.{k}" for k in PAQ["input_number"]} | {f"input_boolean.{k}" for k in PAQ["input_boolean"]} \
        | {f"input_text.{k}" for k in PAQ["input_text"]} | {"input_boolean.agua_nivel_aviso_activo"}
    assert set(re.findall(r"(?:input_number|input_boolean|input_text)\.agua_\w*[a-z]", texto)) - definidos <= {
        "input_number.agua_hub_ep"}
    assert {f"agua_hub_ep_{r}" for r in REGLAS} <= set(PAQ["input_number"])
