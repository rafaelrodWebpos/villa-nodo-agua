"""Pruebas de configuración de ha/ (vista Agua, vista Tiempo y paquete de la estación), sin HA real.

- El YAML carga.
- La vista Agua solo usa entidades que el firmware anuncia por discovery
  (components/ha_discovery/ha_discovery.c) con default_entity_id = <dominio>.agua_<objeto>
  (FR-HA-A2), o las del paquete ha/paquetes/agua.yaml (consumo del día en L y gal).
- Cisterna con umbral del 25 % (rojo por debajo); la válvula se cierra solo con confirmación.
- Solo tarjetas nativas.
- La vista Tiempo solo usa entidades que define el paquete, y las plantillas de rtl_433 dan
  °C, km/h y pulgadas con un mensaje WS69 de muestra, ignorando otros modelos e IDs.
"""
import re
import unicodedata
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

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
    cab = (DISCOVERY.parent / "include" / "ha_discovery.h").read_text(encoding="utf-8")
    assert '#define HAD_PREFIJO_ENTIDAD "agua_"' in cab and '"default_entity_id' in src, \
        "el firmware no fija default_entity_id = <dominio>.agua_<objeto> (FR-HA-A2)"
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
    """Cada entidad de la vista Agua la anuncia el firmware (<dominio>.agua_<objeto>, FR-HA-A2) o la
    define el paquete ha/paquetes/agua.yaml a partir de ellas."""
    fw = entidades_firmware()
    assert ("valve", "valvula") in fw and ("sensor", "medidor_total") in fw  # el análisis del .c funciona
    paq = ids_del_paquete(cargar(HA / "paquetes" / "agua.yaml"))
    for eid in ids_en(agua):
        if eid in paq:
            continue
        dom, obj = eid.split(".", 1)
        assert obj.startswith("agua_"), f"{eid}: ni del firmware (<dominio>.agua_<objeto>) ni del paquete"
        assert (dom, obj[len("agua_"):]) in fw, f"{eid}: el firmware no la anuncia por discovery"


def test_agua_paquete_usa_el_medidor(agua):
    p = cargar(HA / "paquetes" / "agua.yaml")
    fuentes = {d["source"] for d in recorrer(p) if "source" in d}
    assert fuentes == {"sensor.agua_medidor_total"}
    assert ("sensor", "medidor_total") in entidades_firmware()
    texto = (HA / "paquetes" / "agua.yaml").read_text(encoding="utf-8")
    for eid in re.findall(r"(?:states|has_value)\('(sensor\.\w+)'\)", texto):
        assert eid in ids_del_paquete(p), eid
    vistos = ids_en(agua)
    assert "sensor.consumo_agua_hoy_gal" in vistos, "consumo del día en galones"
    assert not [v for v in vistos if v.endswith("_l")], "ningún sensor con sufijo _l (regla del propietario, P-07)"
    assert "template" not in p and "3.78541" not in texto, "el total ya llega en galones: sin conversión en HA"
    c = (RAIZ / "components" / "ha_discovery" / "ha_discovery.c").read_text(encoding="utf-8")
    assert 'VJ("total_gal")' in c and "total_l\"" not in c and "caudal_lh" not in c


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
    """Toda tarjeta que muestra la válvula es una tile con los 4 gestos explícitos: ninguno, o
    perform-action con confirmación (el de fábrica abre more-info, que cierra sin confirmar)."""
    cerrar = 0
    for t in tarjetas(agua):
        if "valve.agua_valvula" not in ids_en({k: v for k, v in t.items() if not k.endswith("_action")}):
            continue
        assert t["type"] == "tile" and t.get("entity") == "valve.agua_valvula", \
            f"la válvula solo en tile (una fila de {t['type']} cierra sin confirmar)"
        assert "features" not in t, "sin controles de la tile que cierren sin confirmar"
        for k in ("tap_action", "icon_tap_action", "hold_action", "double_tap_action"):
            a = t.get(k)
            assert a is not None, f"{k} explícito (el de fábrica abre los controles sin confirmar)"
            if a["action"] == "none":
                continue
            assert a["action"] == "perform-action", f"{k}: {a['action']} deja cerrar sin confirmar"
            assert a.get("confirmation", {}).get("text"), f"{k}: sin confirmación"
            if a["perform_action"] == "valve.close_valve":
                cerrar += 1
                assert t.get("color") == "red", "cerrar: acento rojo"
                assert "card_mod" not in t and "style" not in t, "nunca relleno sólido ni CSS externo"
    assert cerrar >= 1, "falta la acción de cerrar con confirmación"


@pytest.mark.parametrize("vista", ["agua", "tiempo"])
def test_solo_tarjetas_nativas(vista, request):
    for t in tarjetas(request.getfixturevalue(vista)):
        assert t["type"] in NATIVAS and not t["type"].startswith("custom:"), t["type"]


def ids_del_paquete(p):
    ids = {f"input_text.{k}" for k in p.get("input_text", {})}
    for bloque in p.get("template", []):
        for dom in ("sensor", "binary_sensor"):
            ids |= {f"{dom}.{slug(e['name'])}" for e in bloque.get(dom, [])}
    for k, m in p.get("utility_meter", {}).items():
        # con name distinto de la clave, HA puede tomar el entity_id del nombre: se exige que coincidan
        assert "name" not in m or slug(m["name"]) == k, f"utility_meter {k}: name {m['name']!r} ≠ clave"
        ids.add(f"sensor.{k}")
    ids |= {f"sensor.{slug(e['name'])}" for e in p.get("sensor", [])}
    return ids


def entidades_ws69(p):
    return {e["unique_id"]: e for b in p["template"] if "triggers" in b and "WS69" in str(b["conditions"])
            for dom in ("sensor", "binary_sensor") for e in b.get(dom, [])}


def test_tiempo_entidades_del_paquete(tiempo, paquete):
    definidas = ids_del_paquete(paquete)
    for eid in ids_en(tiempo):
        assert eid in definidas, f"{eid}: el paquete no la define"
    usadas = {e for d in recorrer(paquete) for k in ("source", "entity_id") if isinstance(e := d.get(k), str)}
    texto = (HA / "paquetes" / "estacion_tiempo.yaml").read_text(encoding="utf-8")
    usadas |= set(re.findall(r"(?:states|has_value)\('((?:sensor|binary_sensor|input_text)\.\w+)'\)", texto))
    assert usadas
    for eid in usadas:
        assert eid in definidas, f"{eid}: referida en el paquete pero no definida"


def test_tiempo_unidades(paquete):
    por = entidades_ws69(paquete)
    assert por["est_temperatura"]["unit_of_measurement"] == "°C"
    assert por["est_viento"]["unit_of_measurement"] == "km/h"
    assert por["est_rafaga"]["unit_of_measurement"] == "km/h"
    lluvia = por["est_lluvia_total"]
    assert lluvia["unit_of_measurement"] == "in" and "device_class" not in lluvia  # HA métrico lo pasaría a mm


class Este:
    def __init__(self, state, visto=0):
        self.state = state
        self.attributes = {"visto": visto}


class Disparo:
    def __init__(self, tid, payload=None):
        self.id = tid
        if payload is not None:
            self.payload_json = payload


AHORA = 1_800_000_000.0
IDS = {"input_text.est_ws69_id": "101", "input_text.est_wh32b_id": "202"}


def _env():
    return jinja2.Environment()


def render(plantilla, **ctx):
    return _env().from_string(plantilla).render(states=lambda e: IDS.get(e, "unknown"), **ctx).strip()


def bloque(paquete, modelo):
    (b,) = [b for b in paquete["template"] if "triggers" in b and modelo in str(b["conditions"])]
    return b


def evaluar(b, uid, trig, este):
    """Simula un disparo: condición → variables → availability → state/attributes (orden de HA)."""
    ctx = {"trigger": trig, "this": este}
    if render(b["conditions"][0]["value_template"], **ctx) != "True":
        return None                                            # no actualiza nada
    p = trig.payload_json if trig.id == "msg" else {}
    ctx.update(p=p, ahora=AHORA, vigencia_s=b["variables"]["vigencia_s"])
    e = [x for dom in ("sensor", "binary_sensor") for x in b.get(dom, []) if x["unique_id"] == uid][0]
    if render(e["availability"], **ctx) != "True":
        return "unavailable"
    return render(e["state"], **ctx)


WS69 = {"model": "Fineoffset-WS69", "id": 101, "battery_ok": 0, "temperature_C": 29.4, "humidity": 76,
        "wind_dir_deg": 146, "wind_avg_m_s": 1.0, "wind_max_m_s": 2.5, "rain_mm": 25.4}
WH32B = {"model": "Fineoffset-WH32B", "id": 202, "battery_ok": 1, "temperature_C": 27.0, "humidity": 60,
         "pressure_hPa": 1012.3}


def test_plantillas_rtl_433(paquete):
    w, h = bloque(paquete, "WS69"), bloque(paquete, "WH32B")
    nuevo = Este("unknown")
    m = Disparo("msg", WS69)
    assert evaluar(w, "est_temperatura", m, nuevo) == "29.4"
    assert evaluar(w, "est_humedad", m, nuevo) == "76"
    assert evaluar(w, "est_viento", m, nuevo) == "3.6"
    assert evaluar(w, "est_rafaga", m, nuevo) == "9.0"
    assert evaluar(w, "est_viento_dir", m, nuevo) == "146"
    assert evaluar(w, "est_lluvia_total", m, nuevo) == "1.0"
    assert evaluar(w, "est_pila", m, nuevo) == "True"
    assert evaluar(w, "est_pila", Disparo("msg", dict(WS69, battery_ok=1)), nuevo) == "False"
    assert evaluar(h, "est_presion", Disparo("msg", WH32B), nuevo) == "1012.3"
    # mensajes ajenos (otro modelo, otro ID, sin JSON): no disparan nada, así no refrescan el dato
    assert evaluar(w, "est_temperatura", Disparo("msg", WH32B), Este("28.0", AHORA - 400)) is None
    assert evaluar(w, "est_temperatura", Disparo("msg", dict(WS69, id=5)), nuevo) is None
    assert evaluar(w, "est_temperatura", Disparo("msg"), nuevo) is None
    assert evaluar(h, "est_presion", Disparo("msg", WS69), nuevo) is None
    # reloj: dato reciente se mantiene; sin mensaje propio en 5 min (WS69) / 10 min (WH32B), no disponible
    assert evaluar(w, "est_temperatura", Disparo("reloj"), Este("28.0", AHORA - 120)) == "28.0"
    assert evaluar(w, "est_pila", Disparo("reloj"), Este("on", AHORA - 120)) == "True"
    assert evaluar(w, "est_temperatura", Disparo("reloj"), Este("28.0", AHORA - 301)) == "unavailable"
    assert evaluar(h, "est_presion", Disparo("reloj"), Este("1010.0", AHORA - 500)) == "1010.0"
    assert evaluar(h, "est_presion", Disparo("reloj"), Este("1010.0", AHORA - 601)) == "unavailable"


def test_plantillas_compilan(paquete):
    env = _env()
    for d in recorrer(paquete):
        for v in d.values():
            if isinstance(v, str) and "{{" in v:
                env.parse(v)


def test_pila_baja_por_el_canal_de_mensajes(paquete):
    (auto,) = [a for a in paquete["automation"] if a["id"] == "est_pila_baja"]
    assert auto["triggers"][0]["entity_id"] == "binary_sensor.estacion_pila_del_sensor"
    (rama,) = auto["actions"]
    assert "script.villa_mensaje" in rama["if"][0]["value_template"], "solo si HARNESS ya lo publicó"
    assert rama["then"][0]["action"] == "script.villa_mensaje"
    assert rama["else"][0]["action"] == "persistent_notification.create"
    assert len(auto["variables"]["mensaje"]) <= 120


# --- Avisos de los eventos del nodo (ha/paquetes/avisos_nodo.yaml; FR-VIG-02 a FR-VIG-05) ---

class DisparoMqtt:
    def __init__(self, topic, payload):
        self.topic = topic
        if payload is not None:
            self.payload_json = payload


ZONA_RD = ZoneInfo("America/Santo_Domingo")


def _env_ha():
    env = _env()
    # como HA con time_zone America/Santo_Domingo: timestamp_custom da la hora local (§1.6)
    env.filters["timestamp_custom"] = lambda t, f: datetime.fromtimestamp(float(t), ZONA_RD).strftime(f)
    return env


def aviso(topic, payload):
    """Evalúa la automatización como HA: condición y luego las variables en orden. None si no avisa."""
    auto = cargar(HA / "paquetes" / "avisos_nodo.yaml")["automation"][0]
    env = _env_ha()
    ahora = type("Ahora", (), {"timestamp": lambda self: AHORA})()
    ctx = {"trigger": DisparoMqtt(topic, payload), "now": lambda: ahora}
    if env.from_string(auto["conditions"][0]["value_template"]).render(**ctx).strip() != "True":
        return None
    for k, v in auto["variables"].items():
        r = env.from_string(v).render(**ctx).strip()
        ctx[k] = payload if k == "p" else (float(r) if k == "t_evento" else r)
    return ctx["mensaje"]


TOPICO = "sitio1/zona1/agua-a1b2c3/evento"
TS = 1_800_000_000                # 2027-01-15 08:00 UTC = 04:00 en hora de RD (= AHORA)


def test_aviso_casa_cerrada_con_valor_y_hora():          # FR-VIG-02
    m = aviso(TOPICO, {"tipo": "casa_cerrada", "v": True, "antes": False, "ts": TS, "edad_s": 0})
    assert "ACTIVADA" in m and "DESACTIVADA" not in m and "15/01 04:00" in m
    assert "08:00" not in m                                # nunca la hora UTC a la vista (§1.6)
    m = aviso(TOPICO, {"tipo": "casa_cerrada", "v": False, "antes": True, "ts": TS, "edad_s": 0})
    assert "DESACTIVADA" in m


def test_aviso_sondas_inactivas():                        # FR-VIG-03
    assert "inactivas: 8 " in aviso(TOPICO, {"tipo": "sondas_config", "inactivas": [8], "ts": TS, "edad_s": 0})
    assert "inactivas: ninguna" in aviso(TOPICO, {"tipo": "sondas_config", "inactivas": [], "ts": TS, "edad_s": 0})


def test_aviso_consumo_permitido_con_hora_de_fin():        # FR-VIG-04
    m = aviso(TOPICO, {"tipo": "consumo_permitido", "hasta_min": 40, "ts": TS, "edad_s": 3})
    assert "hasta las 04:40" in m and "04:00" in m and "08:" not in m


def test_aviso_falla_nvs_con_motivo():                     # FR-VIG-05
    assert "NVS, init" in aviso(TOPICO, {"tipo": "falla_nvs", "motivo": "init", "ts": TS, "edad_s": 0})


@pytest.mark.parametrize("tipo", ["bomba_seco", "bomba_bloqueada", "ciclado_anormal", "bateria_baja", "bateria_critica"])
def test_aviso_de_bomba_y_bateria_con_el_texto_aprobado(tipo):        # A-52
    t = yaml.safe_load((HA / "avisos_texto.yaml").read_text(encoding="utf-8"))["eventos"][tipo]
    base = t["texto"].replace("{hora}", "15/01 04:00")
    assert aviso(TOPICO, {"tipo": tipo, "ts": TS, "edad_s": 0}) == "Agua: " + base[0].lower() + base[1:] + " " + t["que_hacer"]


def test_aviso_de_palanca_con_el_texto_aprobado():                    # decisión del propietario, 27-dic
    t = yaml.safe_load((HA / "avisos_texto.yaml").read_text(encoding="utf-8"))["eventos"]["movimiento_manual"]["texto"]
    assert aviso(TOPICO, {"tipo": "movimiento_manual", "ts": TS, "edad_s": 0}) == t.replace("{hora}", "15/01 04:00")


def test_sin_ts_la_hora_sale_de_edad_s():
    m = aviso(TOPICO, {"tipo": "falla_nvs", "motivo": "escritura", "edad_s": 600})
    assert "15/01 03:50" in m and "07:50" not in m          # AHORA (04:00 en hora de RD) − 10 min


def test_no_avisa_de_otros_eventos_ni_nodos():
    assert aviso(TOPICO, {"tipo": "fuga", "ts": TS, "edad_s": 0}) is None
    assert aviso("sitio1/zona1/clima-a1b2c3/evento", {"tipo": "falla_nvs", "motivo": "init"}) is None
    assert aviso(TOPICO, None) is None


def test_avisos_por_el_canal_de_mensajes_uno_por_evento():
    auto = cargar(HA / "paquetes" / "avisos_nodo.yaml")["automation"][0]
    assert auto["mode"] == "queued"
    assert auto["triggers"][0]["topic"] == "+/+/+/evento" and auto["triggers"][0]["qos"] == 1
    (accion,) = auto["actions"]
    assert accion["action"] == "script.agua_aviso" and accion["data"]["mensaje"] == "{{ mensaje }}"
    assert _env_ha().from_string(accion["data"]["hora"]).render(t_evento=TS) == "04:00"
    for p in ({"tipo": "consumo_permitido", "hasta_min": 999, "ts": TS, "edad_s": 0},
              {"tipo": "sondas_config", "inactivas": [1, 2, 3, 4, 5, 6, 7, 8], "ts": TS, "edad_s": 0}):
        assert len(aviso(TOPICO, p)) <= 120
