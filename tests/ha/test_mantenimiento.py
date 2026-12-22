"""Ventana de mantenimiento (FSD P41, FR-MAN-01…03) y aviso de flotador pegado (FR-VIG-06), sin HA real:
la ventana de casa.yaml (validación y binary_sensor generado), el paquete ha/paquetes/mantenimiento_agua.yaml
(OTA solo en la ventana, ejercicio con su resultado, recordatorio) y el aviso de ha/paquetes/avisos_nodo.yaml.
El plazo de ≤ 1 min y el aviso en el teléfono son de la casa (field)."""
import copy
import datetime
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

import jinja2
import pytest
import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts" / "casa"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import casa_agua  # noqa: E402
import ha_agua  # noqa: E402
from test_vistas import TOPICO, TS, aviso, cargar  # noqa: E402

RD = ZoneInfo("America/Santo_Domingo")
EJEMPLO = yaml.safe_load((RAIZ / "casa/casa.ejemplo.yaml").read_text(encoding="utf-8"))
PAQ = cargar(RAIZ / "ha/paquetes/mantenimiento_agua.yaml")
AUTO = {a["id"]: a for a in PAQ["automation"]}


class Estado(str):
    def __new__(cls, valor, cambio=None):
        o = super().__new__(cls, valor)
        o.state, o.last_changed = valor, cambio
        return o


class Estados:
    """`states('x.y')` y `states.x.y` como en HA."""
    def __init__(self, tabla):
        self.tabla = tabla

    def __call__(self, eid):
        return str(self.tabla.get(eid, "unknown"))

    def __getattr__(self, dominio):
        return type("D", (), {"__getattr__": lambda _, obj: self.tabla.get(f"{dominio}.{obj}")})()


def render(plantilla, tabla=None, ahora=None, **ctx):
    env = jinja2.Environment()
    env.filters["bool"] = lambda v: v if isinstance(v, bool) else str(v).lower() in ("true", "1", "yes", "on")
    st = Estados(tabla or {})
    ahora = ahora or datetime.datetime(2027, 1, 2, 8, 0, tzinfo=RD)
    return env.from_string(plantilla).render(states=st, is_state=lambda e, v: st(e) == v,
                                             now=lambda: ahora, **ctx).strip()


# --- la ventana en casa.yaml ------------------------------------------------------------------

def test_ejemplo_trae_la_ventana_de_fabrica():
    assert casa_agua.validar(EJEMPLO) == []
    assert casa_agua.ventana(EJEMPLO) == {"semana": 1, "dia": "sabado", "inicio": "08:00", "duracion_min": 120}
    assert casa_agua.ventana({"nodo_agua": {}}) == casa_agua.VENTANA_FABRICA


@pytest.mark.parametrize("mal, texto", [
    ({"semana": 5}, "semana"), ({"semana": True}, "semana"), ({"dia": "sábado"}, "dia"),
    ({"inicio": 480}, "inicio"),            # 8:00 sin comillas: YAML 1.1 lo lee como 480
    ({"inicio": "8:00"}, "inicio"), ({"duracion_min": 20}, "duracion_min"), ({"duracion_min": 241}, "duracion_min"),
    ({"inicio": "23:00", "duracion_min": 120}, "mismo día"), ({"hora": "08:00"}, "desconocidos")])
def test_ventana_mal_puesta_no_valida(mal, texto):
    casa = copy.deepcopy(EJEMPLO)
    casa["nodo_agua"]["mantenimiento"].update(mal)
    assert any(texto in e for e in casa_agua.validar(casa))


def test_yaml_sin_comillas_tambien_se_rechaza():
    casa = yaml.safe_load((RAIZ / "casa/casa.ejemplo.yaml").read_text(encoding="utf-8").replace('"08:00"', "8:00"))
    assert any("inicio" in e for e in casa_agua.validar(casa))


def test_ejercicio_dias_de_fabrica_cubre_la_ventana():
    # P41: el periodo más largo entre dos ventanas; con el n-ésimo día de la semana siempre son 35
    fabrica = casa_agua.params_firmware()["ejercicio_dias"][1]
    assert casa_agua.periodo_max_dias(casa_agua.ventana(EJEMPLO)) == fabrica == 35
    for sem in range(1, 5):
        for dia in casa_agua.DIAS:
            assert casa_agua.periodo_max_dias({"semana": sem, "dia": dia}) <= fabrica
    assert not [m for m in casa_agua.mensajes(EJEMPLO)[1] if m["param"] == "ejercicio_dias"]


def test_nivel_flotador_pct_se_valida_con_el_rango_del_firmware():
    casa = copy.deepcopy(EJEMPLO)
    casa["nodo_agua"]["config"] = {"nivel_flotador_pct": 25}
    assert casa_agua.validar(casa) == [] and casa_agua.mensajes(casa)[1] == [{"param": "nivel_flotador_pct", "v": 25}]
    casa["nodo_agua"]["config"] = {"nivel_flotador_pct": 95}
    assert any("nivel_flotador_pct" in e for e in casa_agua.validar(casa))


# --- el binary_sensor generado ----------------------------------------------------------------

def _en_ventana(casa, cuando):
    (bs,) = ha_agua.paquete(casa)["template"][0]["binary_sensor"]
    return render(bs["state"], ahora=cuando) == "True"


@pytest.mark.parametrize("cuando, dentro", [
    (datetime.datetime(2027, 1, 2, 8, 0), True),       # 1.er sábado de enero de 2027, 8:00 a. m.
    (datetime.datetime(2027, 1, 2, 9, 59), True),
    (datetime.datetime(2027, 1, 2, 7, 59), False),
    (datetime.datetime(2027, 1, 2, 10, 0), False),
    (datetime.datetime(2027, 1, 9, 8, 30), False),     # 2.º sábado
    (datetime.datetime(2027, 1, 3, 8, 30), False),     # domingo
    (datetime.datetime(2027, 5, 1, 8, 30), True),      # sábado 1 de mayo
    (datetime.datetime(2027, 5, 8, 8, 30), False)])
def test_ventana_de_fabrica(cuando, dentro):
    assert _en_ventana(EJEMPLO, cuando.replace(tzinfo=RD)) is dentro


def test_otra_ventana_de_la_casa():
    casa = copy.deepcopy(EJEMPLO)
    casa["nodo_agua"]["mantenimiento"] = {"semana": 3, "dia": "martes", "inicio": "21:30", "duracion_min": 60}
    assert _en_ventana(casa, datetime.datetime(2027, 1, 19, 22, 0, tzinfo=RD))       # 3.er martes
    assert not _en_ventana(casa, datetime.datetime(2027, 1, 12, 22, 0, tzinfo=RD))
    assert not _en_ventana(casa, datetime.datetime(2027, 1, 19, 22, 30, tzinfo=RD))


# --- FR-MAN-01: OTA solo en la ventana ---------------------------------------------------------

def _ota(en_ventana, emergencia=False, base="sitio1/zona1/agua-a1b2c3"):
    s = PAQ["script"]["agua_ota"]
    tabla = {"binary_sensor.agua_ventana_mantenimiento": "on" if en_ventana else "off", "sensor.agua_topico_base": base}
    ctx = {"url": "https://ejemplo.invalid/fw.bin", "emergencia": emergencia}
    for k, v in s["variables"].items():
        r = render(v, tabla, **ctx)
        ctx[k] = r == "True" if k == "en_ventana" else r
    (paso,) = s["sequence"]
    if render(paso["if"][0]["value_template"], tabla, **ctx) != "True":
        return None
    d = paso["then"][0]["data"]
    return render(d["topic"], tabla, **ctx), render(d["payload"], tabla, **ctx), d["retain"]


def test_ota_dentro_de_la_ventana():
    assert _ota(True) == ("sitio1/zona1/agua-a1b2c3/cmd/ota", '{"url": "https://ejemplo.invalid/fw.bin"}', False)


def test_ota_fuera_de_la_ventana_solo_de_emergencia():
    assert _ota(False) is None
    assert _ota(False, emergencia=True) is not None
    assert _ota(True, base="unknown") is None


def test_el_paquete_solo_publica_cmd_ota_desde_el_script():
    texto = (RAIZ / "ha/paquetes/mantenimiento_agua.yaml").read_text(encoding="utf-8")
    assert texto.count("/cmd/ota") == 1
    for p in (RAIZ / "ha/paquetes").glob("*.yaml"):
        if p.name != "mantenimiento_agua.yaml":
            assert "cmd/ota" not in p.read_text(encoding="utf-8"), p.name


def test_topico_base_solo_de_un_nodo_de_agua():
    b = PAQ["template"][0]
    trig = lambda t: type("T", (), {"topic": t})()
    assert render(b["conditions"][0]["value_template"], trigger=trig("sitio1/zona1/agua-a1b2c3/status")) == "True"
    assert render(b["conditions"][0]["value_template"], trigger=trig("sitio1/zona1/clima-a1b2c3/status")) == "False"
    assert render(b["sensor"][0]["state"], trigger=trig("sitio1/zona1/agua-a1b2c3/status")) == "sitio1/zona1/agua-a1b2c3"


# --- FR-MAN-02 y FR-MAN-03: al abrir la ventana ---------------------------------------------------

def test_al_abrir_la_ventana_recordatorio_y_ejercicio():
    a = AUTO["agua_ventana_abre"]
    assert a["triggers"] == [{"trigger": "state", "entity_id": "binary_sensor.agua_ventana_mantenimiento", "to": "on"}]
    rec = a["variables"]["recordatorio"]
    for prueba in ("sonda", "switch de la Pi", "flotador", "presión", "borneras"):
        assert prueba in rec
    assert a["actions"][0]["action"] == "script.agua_aviso"
    ej = a["actions"][1]["then"]
    assert [p["action"] for p in ej] == ["input_boolean.turn_on", "button.press"]
    assert ej[1]["target"]["entity_id"] == "button.agua_ejercicio"


def test_el_boton_es_el_del_firmware():
    src = (RAIZ / "components/ha_discovery/ha_discovery.c").read_text(encoding="utf-8")
    linea = src[src.index('{"button", "ejercicio"'):][:300]
    assert "~/valvula/set" in linea and re.search(r'payload_press[^,]*accion[^,]*:[^,]*ejercicio', linea)


class Disparo:
    def __init__(self, topic, payload):
        self.topic, self.payload_json = topic, payload


def _resultado(topic, payload, pendiente="on", hace_s=60):
    a = AUTO["agua_ejercicio_resultado"]
    ahora = datetime.datetime(2027, 1, 2, 8, 2, tzinfo=RD)
    tabla = {"input_boolean.agua_ejercicio_pendiente": Estado(pendiente, ahora - datetime.timedelta(seconds=hace_s))}
    assert a["conditions"][0] == {"condition": "state", "entity_id": "input_boolean.agua_ejercicio_pendiente", "state": "on"}
    if pendiente != "on":
        return None
    ctx = {"trigger": Disparo(topic, payload)}
    if render(a["conditions"][1]["value_template"], tabla, ahora, **ctx) != "True":
        return None
    ctx["p"] = payload
    return render(a["variables"]["mensaje"], tabla, ahora, **ctx)


BASE = "sitio1/zona1/agua-a1b2c3"


def test_resultado_con_los_tiempos():
    m = _resultado(f"{BASE}/valvula/state", {"estado": "abierta", "cerrada_por": "ninguno",
                                             "t_cierre_ms": 8200, "t_apertura_ms": 8100})
    assert "cerró en 8.2 s" in m and "abrió en 8.1 s" in m


def test_resultado_rechazado_con_motivo():
    m = _resultado(f"{BASE}/evento", {"tipo": "orden_rechazada", "orden": "valvula", "motivo": "estado"})
    assert "RECHAZADO" in m and "estado" in m


@pytest.mark.parametrize("topic, payload, kw", [
    (f"{BASE}/valvula/state", {"estado": "cerrada", "t_cierre_ms": 8200}, {}),          # a mitad del ejercicio
    (f"{BASE}/valvula/state", {"estado": "abierta"}, {"hace_s": 2}),                    # eco inmediato
    (f"{BASE}/valvula/state", {"estado": "abierta"}, {"pendiente": "off"}),             # sin ejercicio pedido
    (f"{BASE}/evento", {"tipo": "orden_rechazada", "orden": "bomba", "motivo": "estado"}, {}),
    (f"{BASE}/evento", {"tipo": "fuga"}, {}),
    ("sitio1/zona1/clima-a1b2c3/valvula/state", {"estado": "abierta"}, {})])
def test_sin_aviso_de_resultado(topic, payload, kw):
    assert _resultado(topic, payload, **kw) is None


def test_sin_respuesta_a_los_12_min_regla_7_1():
    # 2 carreras al máximo de t_carrera_max_s (configuracion.c), × 3 como mínimo (regla 7.1)
    t_max = casa_agua.params_firmware()["t_carrera_max_s"][3]
    a = AUTO["agua_ejercicio_sin_respuesta"]
    (t,) = a["triggers"]
    assert t["entity_id"] == "input_boolean.agua_ejercicio_pendiente" and t["to"] == "on"
    assert t["for"]["minutes"] * 60 >= 3 * 2 * t_max
    assert [p["action"] for p in a["actions"]] == ["input_boolean.turn_off", "script.agua_aviso"]


def test_aviso_por_el_canal_de_mensajes():
    s = PAQ["script"]["agua_aviso_envio"]
    (rama,) = [p for p in s["sequence"] if "if" in p]
    assert s["mode"] == "queued"
    assert rama["else"][0]["action"] == "persistent_notification.create"
    rep = rama["then"][0]["repeat"]
    (envio,) = rep["sequence"]
    assert envio["action"] == "script.villa_mensaje"
    env = jinja2.Environment()

    def partes(mensaje):
        lista = [x.strip(" '\"") for x in [env.from_string(rep["for_each"]).render(mensaje=mensaje)]]
        lista = yaml.safe_load(lista[0]) if lista[0].startswith("[") else lista
        out = []
        for i, item in enumerate(lista):
            r = {"item": item, "index": i + 1, "first": i == 0, "last": i == len(lista) - 1}
            out.append({k: env.from_string(v).render(repeat=r, hora="04:01") for k, v in envio["data"].items()})
        return out
    corto = "Fuga: una sonda se mojó (15/01 04:01); por seguridad el nodo cierra el agua."
    assert partes(corto) == [{"categoria": "aviso", "titulo": "Nodo de agua", "detalle": corto, "hora": "04:01"}]
    largo = " ".join(AUTO["agua_ventana_abre"]["variables"]["recordatorio"].split())
    ps = partes(largo)
    assert len(ps) >= 2 and all(len(p["detalle"]) <= 120 for p in ps) and " ".join(p["detalle"] for p in ps) == largo
    assert [p["titulo"] for p in ps] == [f"Nodo de agua ({i + 1})" for i in range(len(ps))]


# Los campos de script.villa_mensaje (ha/mensajes.yaml del tablero). Con otro nombre, el Telegram sale vacío: «ℹ️ ? / —».
CAMPOS_VILLA_MENSAJE = {"categoria", "titulo", "detalle", "hora", "clave"}


def _recorrer(x):
    if isinstance(x, dict):
        yield x
        x = list(x.values())
    if isinstance(x, list):
        for y in x:
            yield from _recorrer(y)


def test_nadie_manda_un_telegram_vacio():
    vistos = 0
    for f in sorted((RAIZ / "ha/paquetes").glob("*.yaml")):
        for d in _recorrer(cargar(f)):
            if d.get("action") == "script.villa_mensaje":
                vistos += 1
                assert set(d["data"]) <= CAMPOS_VILLA_MENSAJE and {"titulo", "detalle"} <= set(d["data"]), f.name
            if d.get("action") == "script.agua_aviso":
                assert "mensaje" in d["data"] and set(d["data"]) <= {"mensaje", "hora"}, f.name
    assert vistos == 2                                      # script.agua_aviso_envio y la estación del tiempo


def test_los_campos_de_los_scripts_son_validos_en_ha():      # una coma sin comillas crea un campo de más y HA no carga el script
    for f in sorted((RAIZ / "ha/paquetes").glob("*.yaml")):
        for s in (cargar(f).get("script") or {}).values():
            for c in (s.get("fields") or {}).values():
                assert set(c) <= {"name", "description", "required", "default", "example", "selector", "advanced"}, (f.name, c)


# --- FR-VIG-06: flotador pegado -------------------------------------------------------------------

def test_aviso_flotador_pegado_con_hora():
    m = aviso(TOPICO, {"tipo": "flotador_pegado", "ts": TS, "edad_s": 0})
    assert "flotador" in m and "pegado" in m and "15/01 04:00" in m and "08:00" not in m
    assert len(m) <= 120
