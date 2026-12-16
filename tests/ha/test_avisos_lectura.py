"""A-09 · FR-VIG-07 · avisos de lectura no válida (`nivel_invalido`, `presion_invalida`), sin HA real.

Se simula la automatización de ha/paquetes/avisos_lectura.yaml como lo hace HA: la condición, las variables en
orden y las acciones (ayudantes input_number / input_boolean y script.agua_aviso) sobre un diccionario de
estados. El plazo de ≤ 1 min y el aviso en el teléfono son de la casa (field)."""
import datetime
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
PAQ = cargar(RAIZ / "ha/paquetes/avisos_lectura.yaml")
AUTO = {a["id"]: a for a in PAQ["automation"]}
TEXTOS = yaml.safe_load((RAIZ / "ha/avisos_texto.yaml").read_text(encoding="utf-8"))["avisos_lectura"]
T0 = 1_800_000_000                     # 2027-01-15 08:00 UTC = 04:00 en hora de RD
BASE = "sitio1/zona1/agua-a1b2c3"


def _env():
    env = jinja2.Environment()
    env.filters["bool"] = lambda v: v if isinstance(v, bool) else str(v).strip().lower() in ("true", "1", "yes", "on")
    env.filters["timestamp_custom"] = lambda t, f: datetime.datetime.fromtimestamp(float(t), RD).strftime(f)
    return env


class Ha:
    """Estados de los ayudantes + avisos enviados; `llega(...)` entrega un mensaje MQTT a las automatizaciones."""

    def __init__(self):
        self.estado = {}
        self.avisos = []
        self.llamadas = []                       # todas las acciones ejecutadas (para ver que no hay órdenes)
        self.ahora = float(T0)
        self.env = _env()

    def states(self, eid):
        return str(self.estado.get(eid, "0" if eid.startswith("input_number.") else "off"))

    def _r(self, plantilla, ctx):
        return self.env.from_string(str(plantilla)).render(**ctx).strip()

    def llega(self, magnitud, payload, tema=None, avanza=60.0):
        self.ahora += avanza
        auto = AUTO[f"agua_{magnitud}_validez"]
        tema = tema or f"{BASE}/{magnitud}"
        ahora = type("Ahora", (), {"timestamp": lambda s, a=self.ahora: a})()
        pj = payload if isinstance(payload, dict) else None
        trig = type("T", (), {"topic": tema, "payload_json": pj})()
        ctx = {"trigger": trig, "now": lambda: ahora, "states": self.states,
               "is_state": lambda e, v: self.states(e) == v}
        if not all(self._r(c["value_template"], ctx) == "True" for c in auto["conditions"]):
            return
        for k, v in auto["variables"].items():
            ctx[k] = payload if k == "p" else self._r(v, ctx)
        self._acciones(auto["actions"], ctx)

    def _acciones(self, acciones, ctx):
        for a in acciones:
            if "choose" in a:
                for rama in a["choose"]:
                    if all(self._r(c["value_template"], ctx) == "True" for c in rama["conditions"]):
                        self._acciones(rama["sequence"], ctx)
                        break
                continue
            nombre = a["action"]
            self.llamadas.append(nombre)
            eid = a.get("target", {}).get("entity_id")
            if nombre == "input_number.set_value":
                self.estado[eid] = self._r(a["data"]["value"], ctx)
            elif nombre == "input_boolean.turn_on":
                self.estado[eid] = "on"
            elif nombre == "input_boolean.turn_off":
                self.estado[eid] = "off"
            elif nombre == "script.agua_aviso":
                self.avisos.append(self._r(a["data"]["mensaje"], ctx))
            else:
                raise AssertionError(f"acción no prevista: {nombre}")


def muestra(valido, ts=None, v=250):
    p = {"v": v, "u": "cm", "valido": valido}
    if ts is not None:
        p["ts"] = ts
    return p


def fresca(ha, valido):
    return muestra(valido, ts=int(ha.ahora))


# --- FR-VIG-07: el contrato -----------------------------------------------------------------------

def test_una_sola_publicacion_no_valida_no_avisa():
    ha = Ha()
    ha.llega("nivel", fresca(ha, False))
    assert ha.avisos == []


def test_no_valida_valida_no_valida_no_avisa():
    ha = Ha()
    for ok in (False, True, False):
        ha.llega("nivel", fresca(ha, ok))
    assert ha.avisos == []


@pytest.mark.parametrize("magnitud, clave", [("nivel", "nivel_invalido"), ("presion", "presion_invalida")])
def test_dos_seguidas_dan_un_aviso_con_la_hora_de_rd_y_el_texto_de_la_hoja(magnitud, clave):
    ha = Ha()
    ha.llega(magnitud, fresca(ha, False))
    ha.llega(magnitud, fresca(ha, False))
    assert len(ha.avisos) == 1
    # la hora es la del `ts` de la segunda publicación (se armó 60 s antes de llegar a HA)
    hora = datetime.datetime.fromtimestamp(ha.ahora - 60, RD).strftime("%d/%m %H:%M")
    assert hora == "15/01 04:01" and "08:01" not in ha.avisos[0]          # hora de RD, nunca UTC (§1.6)
    base = TEXTOS[clave]["texto"].replace("{hora}", hora)
    assert ha.avisos[0] == "Agua: " + base[0].lower() + base[1:] + " " + TEXTOS[clave]["que_hacer"]


def test_un_solo_aviso_por_episodio_y_termina_con_dos_validas():
    ha = Ha()
    for _ in range(6):
        ha.llega("nivel", fresca(ha, False))
    assert len(ha.avisos) == 1
    ha.llega("nivel", fresca(ha, True))
    ha.llega("nivel", fresca(ha, False))        # una válida suelta no termina el episodio
    ha.llega("nivel", fresca(ha, False))
    assert len(ha.avisos) == 1
    ha.llega("nivel", fresca(ha, True))
    ha.llega("nivel", fresca(ha, True))         # dos válidas seguidas: termina
    assert ha.states("input_boolean.agua_nivel_aviso_activo") == "off"
    ha.llega("nivel", fresca(ha, False))
    ha.llega("nivel", fresca(ha, False))        # episodio nuevo, aviso nuevo
    assert len(ha.avisos) == 2


def test_nivel_y_presion_son_independientes():
    ha = Ha()
    ha.llega("nivel", fresca(ha, False))
    ha.llega("presion", fresca(ha, False))
    ha.llega("nivel", fresca(ha, True))
    ha.llega("presion", fresca(ha, False))
    assert len(ha.avisos) == 1 and "presión" in ha.avisos[0]


# --- retenidos ------------------------------------------------------------------------------------------

def test_un_retenido_con_ts_viejo_no_cuenta():
    ha = Ha()
    viejo = muestra(False, ts=int(ha.ahora) - 3600)
    ha.llega("nivel", viejo, avanza=0)
    ha.llega("nivel", fresca(ha, False), avanza=1)          # el nodo manda su primera publicación nueva
    assert ha.avisos == []                                  # el retenido (1 h) no es la primera: solo hay una fresca
    ha.llega("nivel", fresca(ha, False))
    assert len(ha.avisos) == 1


def test_dos_retenidos_no_avisan():
    ha = Ha()
    ha.llega("nivel", muestra(False, ts=int(ha.ahora) - 7200), avanza=0)
    ha.llega("nivel", muestra(False, ts=int(ha.ahora) - 7200), avanza=0)
    assert ha.avisos == []


def test_sin_hora_solo_cuenta_si_pasaron_45_s_del_mensaje_anterior():
    ha = Ha()
    ha.llega("nivel", muestra(False), avanza=60)
    ha.llega("nivel", muestra(False), avanza=5)             # pegado al anterior: un retenido o un rebote
    assert ha.avisos == []
    ha.llega("nivel", muestra(False), avanza=60)            # ya hay dos válidos de 60 s: avisa
    assert len(ha.avisos) == 1


def test_sin_hora_dos_publicaciones_a_60_s_avisan():
    ha = Ha()
    ha.llega("nivel", muestra(False), avanza=60)
    ha.llega("nivel", muestra(False), avanza=60)
    assert len(ha.avisos) == 1


# --- lo que no debe pasar -------------------------------------------------------------------------------

def test_otro_nodo_o_payload_raro_no_cuenta():
    ha = Ha()
    for _ in range(3):
        ha.llega("nivel", fresca(ha, False), tema="sitio1/zona1/estacion-x/nivel")
        ha.llega("nivel", "no json")
        ha.llega("nivel", {"v": 1})                         # sin `valido`
        ha.llega("nivel", {"v": 1, "valido": "false"})      # texto, no booleano
    assert ha.avisos == [] and ha.llamadas == []


def test_solo_avisa_y_guarda_contadores_ninguna_orden_a_valvula_ni_bomba():
    ha = Ha()
    for ok in (False, False, True, True):
        ha.llega("nivel", fresca(ha, ok))
    assert set(ha.llamadas) <= {"input_number.set_value", "input_boolean.turn_on", "input_boolean.turn_off",
                                "script.agua_aviso"}
    texto = (RAIZ / "ha/paquetes/avisos_lectura.yaml").read_text(encoding="utf-8")
    for prohibido in ("valvula/set", "bomba/set", "button.press", "mqtt.publish", "cmd/"):
        assert prohibido not in texto


def test_los_ayudantes_que_usa_el_paquete_estan_definidos():
    texto = (RAIZ / "ha/paquetes/avisos_lectura.yaml").read_text(encoding="utf-8")
    import re
    usados = set(re.findall(r"(?:input_number|input_boolean)\.agua_\w+", texto))
    definidos = {f"input_number.{k}" for k in PAQ["input_number"]} | {f"input_boolean.{k}" for k in PAQ["input_boolean"]}
    assert usados <= definidos and usados
