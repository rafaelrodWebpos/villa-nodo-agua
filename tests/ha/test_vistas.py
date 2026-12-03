"""Pruebas de configuración de ha/ (vista Agua, vista Tiempo y paquete de la estación), sin HA real.

- El YAML carga.
- La vista Agua solo usa entidades que el firmware anuncia por discovery
  (components/ha_discovery/ha_discovery.c), con el ID canónico <dominio>.agua_<objeto>.
- Cisterna con umbral del 25 % (rojo por debajo); la válvula se cierra solo con confirmación.
- Solo tarjetas nativas.
- La vista Tiempo solo usa entidades que define el paquete, y las plantillas de rtl_433 dan
  °C, km/h y pulgadas con un mensaje WS69 de muestra, ignorando otros modelos e IDs.
"""
import re
import unicodedata
from pathlib import Path

import jinja2
import pytest
import yaml

RAIZ = Path(__file__).resolve().parents[2]
HA = RAIZ / "ha"
DISCOVERY = RAIZ / "components" / "ha_discovery" / "ha_discovery.c"

NATIVAS = {"heading", "gauge", "history-graph", "tile", "markdown", "entities", "statistics-graph",
           "entity", "glance", "sensor", "vertical-stack", "horizontal-stack", "grid", "button"}


class Cargador(yaml.SafeLoader):
    pass


for _tag in ("!secret", "!include", "!include_dir_named", "!input", "!env_var"):
    Cargador.add_constructor(_tag, lambda l, n: l.construct_scalar(n))


def cargar(p):
    return yaml.load(p.read_text(encoding="utf-8"), Loader=Cargador)


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


def entidades_firmware():
    src = DISCOVERY.read_text(encoding="utf-8")
    cuerpo = src[src.index("static const had_def_t DEF[]"):src.index("#define N_DEF")]
    ents = set(re.findall(r'\{"(\w+)",\s*"(\w+)"', cuerpo))
    ents |= {("binary_sensor", f"fuga_{n}") for n in re.findall(r"FUGA\((\d+)\)", cuerpo)}
    return ents


def recorrer(nodo):
    if isinstance(nodo, dict):
        yield nodo
        for v in nodo.values():
            yield from recorrer(v)
    elif isinstance(nodo, list):
        for v in nodo:
            yield from recorrer(v)


def tarjetas(vista):
    return [d for d in recorrer(vista["sections"]) if "type" in d and not d.get("action")]


def ids_en(vista):
    ids = set()
    for d in recorrer(vista):
        for k in ("entity", "entity_id"):
            v = d.get(k)
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, str) and "." in x:
                    ids.add(x)
        for e in d.get("entities", []) or []:
            if isinstance(e, str):
                ids.add(e)
    return ids


@pytest.fixture(scope="module")
def agua():
    return cargar(HA / "vistas" / "agua.yaml")


@pytest.fixture(scope="module")
def tiempo():
    return cargar(HA / "vistas" / "tiempo.yaml")


@pytest.fixture(scope="module")
def paquete():
    return cargar(HA / "paquetes" / "estacion_tiempo.yaml")


def test_todo_el_yaml_carga():
    archivos = sorted(HA.rglob("*.yaml"))
    assert archivos
    for p in archivos:
        assert cargar(p), p


def test_agua_entidades_del_firmware(agua):
    fw = entidades_firmware()
    assert ("valve", "valvula") in fw and ("sensor", "nivel_pct") in fw  # el análisis del .c funciona
    for eid in ids_en(agua):
        dom, obj = eid.split(".", 1)
        assert obj.startswith("agua_"), f"{eid}: no tiene el ID canónico <dominio>.agua_<objeto>"
        assert (dom, obj[len("agua_"):]) in fw, f"{eid}: el firmware no la anuncia por discovery"


def test_agua_cisterna_umbral_25(agua):
    g = [t for t in tarjetas(agua) if t["type"] == "gauge" and t.get("entity") == "sensor.agua_nivel_pct"]
    assert len(g) == 1, "una tarjeta gauge de la cisterna en %"
    seg = sorted(g[0]["segments"], key=lambda s: s["from"])
    assert seg[0]["from"] == 0 and seg[1]["from"] == 25
    assert seg[0]["color"].lower() in ("#db4437", "red", "var(--red-color)"), "rojo por debajo del 25 %"
    assert seg[1]["color"].lower() not in ("#db4437", "red", "var(--red-color)")


def test_agua_fugas_por_zona(agua):
    fugas = {e for e in ids_en(agua) if e.startswith("binary_sensor.agua_fuga_")}
    assert fugas == {f"binary_sensor.agua_fuga_{n}" for n in range(1, 9)}


def test_agua_valvula_solo_con_confirmacion(agua):
    cerrar = 0
    for t in tarjetas(agua):
        if t.get("entity") != "valve.agua_valvula":
            continue
        assert t["type"] == "tile", "la válvula va en tile (contorno, no botón relleno)"
        assert "features" not in t, "sin controles de la tile que cierren sin confirmar"
        for k in ("tap_action", "icon_tap_action", "hold_action", "double_tap_action"):
            a = t.get(k)
            if k in ("tap_action", "icon_tap_action"):
                assert a is not None, f"{k} explícito (el de fábrica abre los controles sin confirmar)"
            if a is None:
                continue
            if a["action"] == "none":
                continue
            assert a["action"] == "perform-action", f"{k}: {a['action']} deja cerrar sin confirmar"
            assert a.get("confirmation", {}).get("text"), f"{k}: sin confirmación"
            if a["perform_action"] == "valve.close_valve":
                cerrar += 1
                assert t.get("color") == "red", "cerrar: borde/acento rojo"
                assert "card_mod" not in t and "style" not in t, "nunca relleno sólido ni CSS externo"
    assert cerrar >= 1, "falta la acción de cerrar con confirmación"


@pytest.mark.parametrize("vista", ["agua", "tiempo"])
def test_solo_tarjetas_nativas(vista, request):
    for t in tarjetas(request.getfixturevalue(vista)):
        assert t["type"] in NATIVAS and not t["type"].startswith("custom:"), t["type"]


def ids_del_paquete(p):
    ids = {f"input_text.{k}" for k in p["input_text"]}
    for dom, lista in p["mqtt"].items():
        ids |= {f"{dom}.{slug(e['name'])}" for e in lista}
    ids |= {f"sensor.{k}" for k in p["utility_meter"]}
    ids |= {f"sensor.{slug(e['name'])}" for e in p["sensor"]}
    for bloque in p["template"]:
        for dom, lista in bloque.items():
            ids |= {f"{dom}.{slug(e['name'])}" for e in lista}
    return ids


def test_tiempo_entidades_del_paquete(tiempo, paquete):
    definidas = ids_del_paquete(paquete)
    for eid in ids_en(tiempo):
        assert eid in definidas, f"{eid}: el paquete no la define"
    usadas = {e for d in recorrer(paquete) for k in ("source", "entity_id") if isinstance(e := d.get(k), str)}
    for eid in usadas:
        assert eid in definidas, f"{eid}: referida en el paquete pero no definida"


def test_tiempo_unidades(paquete):
    por = {e["unique_id"]: e for e in paquete["mqtt"]["sensor"]}
    assert por["est_temperatura"]["unit_of_measurement"] == "°C"
    assert por["est_viento"]["unit_of_measurement"] == "km/h"
    assert por["est_rafaga"]["unit_of_measurement"] == "km/h"
    lluvia = por["est_lluvia_total"]
    assert lluvia["unit_of_measurement"] == "in" and "device_class" not in lluvia  # HA métrico lo pasaría a mm


class Este:
    def __init__(self, state):
        self.state = state


def render(plantilla, value_json, este="unknown", ids=("101", "202")):
    estados = {"input_text.est_ws69_id": ids[0], "input_text.est_wh32b_id": ids[1]}
    env = jinja2.Environment()
    t = env.from_string(plantilla)
    return t.render(value_json=value_json, this=Este(este), states=lambda e: estados.get(e, "unknown")).strip()


WS69 = {"model": "Fineoffset-WS69", "id": 101, "battery_ok": 0, "temperature_C": 29.4, "humidity": 76,
        "wind_dir_deg": 146, "wind_avg_m_s": 1.0, "wind_max_m_s": 2.5, "rain_mm": 25.4}
WH32B = {"model": "Fineoffset-WH32B", "id": 202, "battery_ok": 1, "temperature_C": 27.0, "humidity": 60,
         "pressure_hPa": 1012.3}


def test_plantillas_rtl_433(paquete):
    s = {e["unique_id"]: e["value_template"] for e in paquete["mqtt"]["sensor"]}
    b = {e["unique_id"]: e["value_template"] for e in paquete["mqtt"]["binary_sensor"]}
    assert render(s["est_temperatura"], WS69) == "29.4"
    assert render(s["est_humedad"], WS69) == "76"
    assert render(s["est_viento"], WS69) == "3.6"
    assert render(s["est_rafaga"], WS69) == "9.0"
    assert render(s["est_viento_dir"], WS69) == "146"
    assert render(s["est_lluvia_total"], WS69) == "1.0"
    assert render(s["est_presion"], WH32B) == "1012.3"
    assert render(b["est_pila"], WS69) == "ON"
    assert render(b["est_pila"], dict(WS69, battery_ok=1)) == "OFF"
    # otro modelo u otro ID (un vecino): se queda el valor anterior, o desconocido
    assert render(s["est_temperatura"], WH32B, este="28.0") == "28.0"
    assert render(s["est_temperatura"], dict(WS69, id=5)) == "None"
    assert render(b["est_pila"], dict(WS69, id=5), este="off") == "OFF"
    assert render(s["est_presion"], WS69, este="1010.0") == "1010.0"


def test_plantillas_compilan(paquete):
    env = jinja2.Environment()
    for d in recorrer(paquete):
        for k in ("value_template", "state", "availability", "message", "mensaje"):
            v = d.get(k)
            if isinstance(v, str) and "{" in v:
                env.parse(v)


def test_pila_baja_por_el_canal_de_mensajes(paquete):
    (auto,) = [a for a in paquete["automation"] if a["id"] == "est_pila_baja"]
    assert auto["triggers"][0]["entity_id"] == "binary_sensor.estacion_pila_del_sensor"
    (rama,) = auto["actions"]
    assert "script.villa_mensaje" in rama["if"][0]["value_template"], "solo si HARNESS ya lo publicó"
    assert rama["then"][0]["action"] == "script.villa_mensaje"
    assert rama["else"][0]["action"] == "persistent_notification.create"
    assert len(auto["variables"]["mensaje"]) <= 120
