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
        # el nodo ya venía publicando: el mensaje anterior llegó justo antes (si no, el primero no cuenta)
        self.estado = {f"input_number.agua_{m}_t_ultimo": T0 for m in ("nivel", "presion")}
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
        trig = type("T", (), {"topic": tema})()          # sin payload_json si no es JSON (undefined en HA)
        if isinstance(payload, dict):
            trig.payload_json = payload
        ctx = {"trigger": trig, "now": lambda: ahora, "states": self.states,
               "is_state": lambda e, v: self.states(e) == v}
        # como HA: PRIMERO las variables (cualquier error de plantilla es un fallo de la prueba), DESPUÉS las condiciones
        for k, v in auto["variables"].items():
            ctx[k] = (payload if isinstance(payload, dict) else {}) if k == "p" else self._r(v, ctx)
        if not all(self._r(c["value_template"], ctx) == "True" for c in auto["conditions"]):
            return
        self._acciones(auto["actions"], ctx)

    def _acciones(self, acciones, ctx):
        for a in acciones:
            if "choose" in a:
                for rama in a["choose"]:
                    if all(self._r(c["value_template"], ctx) == "True" for c in rama["conditions"]):
                        self._acciones(rama["sequence"], ctx)
                        break
                continue
            if "if" in a:
                if all(self._r(c["value_template"], ctx) == "True" for c in a["if"]):
                    self._acciones(a["then"], ctx)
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

def test_el_mismo_mensaje_otra_vez_no_cuenta_aunque_sea_reciente():
    """Reconectar HA o el broker < 60 s después de una publicación `valido`=false: el retenido es el mismo mensaje."""
    ha = Ha()
    m = fresca(ha, False)
    ha.llega("nivel", m, avanza=0)
    ha.llega("nivel", dict(m), avanza=40)                   # el retenido de la reconexión, mismo `ts`
    assert ha.avisos == []
    ha.llega("nivel", fresca(ha, False), avanza=20)         # la siguiente publicación nueva del nodo
    assert len(ha.avisos) == 1


def test_con_el_reloj_de_ha_desfasado_el_aviso_sale_igual():
    ha = Ha()
    for _ in range(2):
        ha.llega("nivel", muestra(False, ts=int(ha.ahora) - 4000 + 60 * _ + 60))        # nodo 1 h atrasado
    assert len(ha.avisos) == 1


def test_el_reloj_del_nodo_que_retrocede_mucho_no_silencia_el_aviso_pero_tarda_una_publicacion():
    ha = Ha()
    ha.llega("nivel", muestra(True, ts=T0 + 100_000), avanza=0)
    for k in range(3):                                      # el nodo vuelve a una hora 28 h atrasada
        ha.llega("nivel", muestra(False, ts=T0 + k * 60), avanza=60)
    assert len(ha.avisos) == 1                              # la 1.ª (el salto) no cuenta; las otras dos sí


def test_un_retenido_viejo_de_la_base_del_broker_no_cuenta():
    """El broker se reinicia solo y devuelve un `nivel` inválido de hace 25 min: no puede dar aviso con una real."""
    ha = Ha()
    for _ in range(3):
        ha.llega("nivel", fresca(ha, True))
    ha.llega("nivel", muestra(False, ts=int(ha.ahora) - 1500), avanza=30)      # el retenido de la base guardada
    ha.llega("nivel", fresca(ha, False))                                         # una sola publicación real
    assert ha.avisos == []
    ha.llega("nivel", fresca(ha, False))
    assert len(ha.avisos) == 1


def test_el_primer_mensaje_tras_un_hueco_no_cuenta_y_reinicia_los_contadores():
    ha = Ha()
    ha.llega("nivel", fresca(ha, False))                    # 1 inválida
    ha.llega("nivel", fresca(ha, True), avanza=3 * 3600)    # hueco de 3 h: no cuenta, contadores a 0
    ha.llega("nivel", fresca(ha, False))
    assert ha.avisos == []                                   # una sola desde el hueco
    ha.llega("nivel", fresca(ha, False))
    assert len(ha.avisos) == 1


def test_un_retenido_invalido_tras_una_caida_de_ha_no_adelanta_el_aviso():
    ha = Ha()
    ha.llega("nivel", fresca(ha, True))
    viejo = muestra(False, ts=int(ha.ahora) - 30)            # retenido: es el último del nodo antes de la caída
    ha.llega("nivel", viejo, avanza=7200)                    # HA vuelve 2 h después
    ha.llega("nivel", fresca(ha, False), avanza=30)
    assert ha.avisos == []                                   # el retenido no cuenta; hay una sola nueva
    ha.llega("nivel", fresca(ha, False))
    assert len(ha.avisos) == 1


def test_dos_retenidos_viejos_no_avisan():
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
