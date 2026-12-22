"""TC-VIG-A12 · FR-VIG-10 · ha/paquetes/mantenimiento_agua.yaml: un aviso que espera en la cola no se pierde si HA se corta.
HA pequeño con reloj de 1 s: las colas de los scripts viven en memoria y un corte las borra; los estados vuelven con la última
foto de `save_persistent_states`. Comprobado también en HA real (contenedor) antes de unir."""
import ast
import functools
import pathlib
import sys
from datetime import datetime, timezone

import jinja2.nativetypes
import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_vistas import cargar  # noqa: E402

PAQ = cargar(RAIZ / "ha/paquetes/mantenimiento_agua.yaml")
AVISO, ENVIO = PAQ["script"]["agua_aviso"], PAQ["script"]["agua_aviso_envio"]
(REENVIO,) = [a for a in PAQ["automation"] if a["id"] == "agua_aviso_reenvio"]
(SENSOR,) = [t for t in PAQ["template"] if t["triggers"][0].get("event_type") == "agua_aviso_pendiente"]
LISTA = "sensor.agua_avisos_pendientes"


ENV = jinja2.nativetypes.NativeEnvironment()
ENV.filters["bool"] = lambda x: str(x).lower() in ("true", "on", "1")
plantilla = functools.lru_cache(None)(ENV.from_string)


class Obj:
    def __init__(self, **k):
        self.__dict__.update(k)


class Corte(Exception):
    pass


class Fin(Exception):
    """`stop`: termina el script entero, también desde un `if`."""


class Ha:
    """`tarda`: segundos de villa_mensaje; `corta_en`: el paso (contado) en que se va la corriente."""

    def __init__(self, tarda=5, sensor=True, corta_en=None):
        self.t, self.tarda, self.sensor, self.corta_en = 1_800_000_000.0, tarda, sensor, corta_en
        self.lista = self.disco = None
        self.cola, self.telegram, self.paso, self.falla, self.canal = [], [], 0, 0, "off"
        self.notas, self.registro, self.vencidas = {}, [], 0

    def r(self, x, ctx):
        if isinstance(x, dict):
            return {k: self.r(v, ctx) for k, v in x.items()}
        if not isinstance(x, str) or "{" not in x:
            return x
        out = plantilla(x).render(
            now=lambda: datetime.fromtimestamp(self.t, timezone.utc), states=lambda e: self.canal,
            as_timestamp=lambda d: d.timestamp(),
            state_attr=lambda e, a: {LISTA: {"lista": self.lista}}[e][a], is_state=lambda e, v: v == ("on" if self.cola else "off"), **ctx)
        if isinstance(out, str):
            out = out.strip()
            try:
                return ast.literal_eval(out)
            except (ValueError, SyntaxError):
                return out
        return out

    def corre(self, pasos, ctx):
        for a in pasos:
            self.paso += 1
            if self.paso == self.corta_en:
                raise Corte
            if "variables" in a:
                for k, v in a["variables"].items():
                    ctx[k] = self.r(v, ctx)
            elif "stop" in a:
                raise Fin
            elif "event" in a:
                assert a["event"] == "agua_aviso_pendiente"
                if self.sensor:
                    d = Obj(**self.r(a["event_data"], ctx))
                    self.lista = self.r(SENSOR["sensor"][0]["attributes"]["lista"], {"trigger": Obj(event=Obj(data=d))})
                    assert isinstance(self.lista, list)
            elif "wait_template" in a:
                assert a["continue_on_timeout"] is True and a["timeout"] >= 3
                ctx["wait"] = Obj(completed=self.r(a["wait_template"], ctx) is True)
                self.vencidas += not ctx["wait"].completed
            elif "condition" in a:
                if self.r(a["value_template"], ctx) is not True:
                    return
            elif "if" in a:
                self.corre(a["then"] if self.r(a["if"][0]["value_template"], ctx) is True else a.get("else", []), ctx)
            elif "repeat" in a:
                items = self.r(a["repeat"]["for_each"], ctx)
                assert isinstance(items, list)
                for i, it in enumerate(items):
                    rep = Obj(item=Obj(**it) if isinstance(it, dict) else it, index=i + 1, first=i == 0, last=i == len(items) - 1)
                    self.corre(a["repeat"]["sequence"], {**ctx, "repeat": rep})
            elif a["action"] == "homeassistant.save_persistent_states":
                assert a["continue_on_error"] is True
                self.disco = list(self.lista) if self.lista is not None else None
            elif a["action"] == "script.turn_on":
                assert a["target"]["entity_id"] == "script.agua_aviso_envio"
                self.cola.append(self.r(a["data"]["variables"], ctx))
            elif a["action"] == "script.villa_mensaje":
                if self.falla:
                    self.falla -= 1
                    raise RuntimeError("villa_mensaje")
                self.t += self.tarda
                self.telegram.append(self.r(a["data"], ctx))
            elif a["action"] == "system_log.write":
                assert a["continue_on_error"] is True and a["data"]["level"] == "error"
                self.registro.append(a["data"]["message"])
            elif a["action"] == "persistent_notification.dismiss":
                self.notas.pop(self.r(a["data"], ctx)["notification_id"], None)
            else:
                assert a["action"] == "persistent_notification.create"
                d = self.r(a["data"], ctx)
                self.notas[d["notification_id"]] = d["message"]

    def aviso(self, mensaje, **k):
        self.t += 0.01
        self.corre(AVISO["sequence"], {"mensaje": mensaje, **k})

    def vacia(self, n=None):
        while self.cola and n != 0:
            ctx = self.cola[0]
            try:
                self.corre(ENVIO["sequence"], dict(ctx))
            except (RuntimeError, Fin):
                pass
            self.cola.pop(0)
            n = None if n is None else n - 1

    def reenvia(self, id_="1"):
        if self.r(REENVIO["conditions"][0]["value_template"], {"trigger": Obj(id=id_)}) is True:
            self.corre(REENVIO["actions"], {"trigger": Obj(id=id_)})

    def arranca(self):
        self.cola, self.lista, self.corta_en = [], self.disco, None
        self.t += 60
        self.reenvia("arranque")

    def textos(self):
        return [m["detalle"] for m in self.telegram]


@pytest.mark.parametrize("salieron", range(6))
def test_un_corte_con_avisos_en_la_cola_no_pierde_ni_repite(salieron):
    ha = Ha()
    todos = [f"Aviso {i}: it's «{i}» {{{{ 1 }}}} \"x\"" for i in range(5)]
    for m in todos:
        ha.aviso(m, hora="04:01")
    ha.vacia(salieron)
    ha.arranca()
    ha.vacia()
    assert ha.textos() == todos and {m["hora"] for m in ha.telegram} == {"04:01"}
    ha.arranca()
    ha.vacia()
    assert ha.textos() == todos and ha.lista == ha.disco == []


def test_un_corte_en_cualquier_paso():
    """Un solo aviso y el corte antes de cada paso: si llegó a guardarse sale al volver; si se repite, es solo por un corte
    entre el envío y el borrado."""
    ha = Ha()
    ha.aviso("Fuga")
    guardado, repetidos, total = ha.paso, 0, 0
    ha.vacia()
    total = ha.paso
    for n in range(1, total + 1):
        ha = Ha(corta_en=n)
        with pytest.raises(Corte):
            ha.aviso("Fuga")
            ha.vacia()
        en_disco, enviados = bool(ha.disco), len(ha.telegram)
        ha.arranca()
        ha.vacia()
        assert en_disco or enviados or n < guardado
        assert len(ha.telegram) == (1 if en_disco else 0) + enviados <= 2
        repetidos += len(ha.telegram) == 2
    assert 1 <= repetidos <= 3


def test_un_reenvio_con_la_cola_llena_no_repite():
    ha = Ha()
    for i in range(3):
        ha.aviso(f"Aviso {i}")
    ha.reenvia()                                                 # la vuelta de cada 10 min no llena más la cola
    assert len(ha.cola) == 3
    ha.reenvia("arranque")                                       # al arrancar sí: puede haber entrado ya un aviso nuevo
    assert len(ha.cola) == 6
    ha.vacia()
    assert ha.textos() == ["Aviso 0", "Aviso 1", "Aviso 2"]


def test_tras_24_h_sin_salir_va_1_vez_al_dia_y_nunca_se_descarta():
    ha = Ha()                                                    # 1_800_000_000 = 08:00 en el reloj de la prueba
    ha.falla = 10_000
    ha.aviso("Fuga")
    ha.vacia()

    def intenta():
        antes = len(ha.cola)
        ha.reenvia()
        si = len(ha.cola) > antes
        ha.vacia()
        return si

    ha.t += 23 * 3600                                            # 07:00 del día siguiente: todavía cada 10 min
    assert intenta()
    ha.t += 2 * 3600                                             # 09:00, más de 24 h: ya no
    assert not intenta()
    ha.t += 3 * 3600                                             # 12:00: la vuelta del día
    assert intenta()
    ha.t += 600                                                  # 12:10: no otra vez
    assert not intenta()
    ha.t += 30 * 86400
    ha.falla = 0
    ha.reenvia("arranque")
    ha.vacia()
    assert ha.textos() == ["Fuga"] and ha.lista == []


def test_un_envio_que_falla_sale_en_la_vuelta_de_cada_10_min():
    ha = Ha()
    ha.falla = 1
    ha.aviso("Aviso 0")
    ha.aviso("Aviso 1")
    ha.vacia()
    assert ha.textos() == ["Aviso 1"]
    ha.reenvia()
    ha.vacia()
    assert ha.textos() == ["Aviso 1", "Aviso 0"] and ha.lista == []
    assert REENVIO["triggers"] == [{"trigger": "homeassistant", "event": "start", "id": "arranque"}, {"trigger": "time_pattern", "minutes": "/10"}]


def test_sin_la_lista_el_aviso_sale_igual():
    ha = Ha(sensor=False)
    ha.aviso("Fuga")
    ha.vacia()
    assert ha.textos() == ["Fuga"]


@pytest.mark.parametrize("canal", ["unknown", "unavailable"])        # falta el script, o no carga
def test_sin_villa_mensaje_sigue_pendiente_y_sale_al_volver(canal):
    ha = Ha()
    ha.canal = canal
    ha.aviso("Fuga", hora="04:01")
    ha.aviso("Batería", hora="04:02")
    ha.vacia()
    ha.reenvia()
    ha.vacia()
    assert ha.telegram == [] and len(ha.lista) == 2 and len(ha.notas) == 2   # una nota por aviso, sin repetirse
    assert any(n.startswith("Fuga (04:01. No salió") for n in ha.notas.values())
    ha.arranca()                                                 # ni un corte lo borra
    ha.vacia()
    assert ha.telegram == [] and len(ha.disco) == 2
    ha.canal = "off"
    ha.reenvia()
    ha.vacia()
    assert ha.textos() == ["Fuga", "Batería"] and ha.lista == ha.disco == [] and ha.notas == {}
    assert [m["hora"] for m in ha.telegram] == ["04:01", "04:02"]


def test_llena_y_sin_canal_el_nuevo_queda_como_notificacion():
    ha = Ha(tarda=0)
    ha.canal = "unknown"
    for i in range(301):
        ha.aviso(f"Aviso {i}")
    ha.vacia()
    assert len(ha.lista) == 300 and len(ha.notas) == 301
    fin = [n for n in ha.notas.values() if n.startswith("Aviso 300 ")]
    assert len(fin) == 1 and fin[0].endswith("falta script.villa_mensaje. No se reintenta.)")
    assert any(n.endswith("villa_mensaje. Se reintenta solo.)") for n in ha.notas.values())


def test_con_la_lista_llena_no_se_pierden_los_viejos():
    """El canal se cuelga y entran 320: los 300 primeros quedan guardados, el resto sale sin guardar y lo dice el registro."""
    ha = Ha(tarda=0)
    todos = [f"Aviso {i}" for i in range(320)]
    for m in todos:
        ha.aviso(m)
    assert [x["mensaje"] for x in ha.lista] == todos[:300] and len(ha.registro) == 20
    assert len(ha.cola) <= ENVIO["max"] and ha.vencidas == 0      # llena, no espera los 10 s de cada uno
    ha.vacia()
    assert ha.textos() == todos and ha.lista == []
    ha.aviso("Otro")                                             # vaciada, vuelve a guardar
    assert len(ha.lista) == 1 and len(ha.registro) == 20
    ha = Ha(tarda=0)
    for m in todos:
        ha.aviso(m)
    ha.arranca()
    ha.vacia()
    assert ha.textos() == todos[:300]


def test_la_hora_es_la_del_aviso_no_la_del_reenvio():
    ha = Ha()
    ha.aviso("Fuga", hora="")
    h = datetime.fromtimestamp(ha.t, timezone.utc).strftime("%H:%M")
    ha.arranca()
    ha.t += 3600
    ha.vacia()
    assert [m["hora"] for m in ha.telegram] == [h]


def test_quien_avisa_no_espera_el_envio():
    assert AVISO["mode"] == ENVIO["mode"] == "queued" and AVISO["max"] >= 400 and ENVIO["max"] >= 400
    assert "villa_mensaje" not in str(AVISO["sequence"])
    for s in (AVISO, ENVIO):
        assert "variables" not in s                              # HA las calcularía al llegar, no al tocarle el turno
    for f in ("avisos_nodo", "avisos_lectura", "frases_visibilidad", "mantenimiento_agua"):
        p = cargar(RAIZ / f"ha/paquetes/{f}.yaml")
        assert str({k: v for k, v in (p.get("script") or {}).items() if k != "agua_aviso_envio"}).count("script.villa_mensaje'") == 0
        assert "script.villa_mensaje'" not in str(p.get("automation"))
