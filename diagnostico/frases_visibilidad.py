"""A-19 · FR-VIG-09 · la frase humana cuando el nodo pierde visibilidad (el «hub», P07-4).

Solo host y biblioteca estándar (más PyYAML para leer la tabla): sin red ni hardware. El hub llama a
`aplicar` con cada mensaje MQTT que ya publica el nodo (FSD §13.1) y luego a `evaluar`; devuelve la frase que
HA reenvía a Telegram y a la tablet. **El nodo y su firmware no cambian.** Solo informa: este módulo no tiene
ninguna salida hacia la válvula ni hacia la bomba (la prueba lo comprueba).

Fuente única de las frases: la lista `frases_visibilidad` de ha/avisos_texto.yaml (igual, fila por fila, a la
tabla del FSD; lo comprueba scripts/ci/avisos_texto_check.py). Aquí no hay ningún texto de frase.

Reglas (FR-VIG-09):
  - Con dos causas a la vez sale la de número menor.
  - Una sola frase por episodio: la misma causa no repite; si la causa cambia, la frase nueva reemplaza a la anterior.
  - Cuando ya no hay ninguna causa, el episodio termina. El nodo no publica el fin de `ciego` ni el de `falla_vref`
    (FR-SON-06; solo log), así que el hub infiere solo lo que se puede probar: `ciego` por sondas termina cuando
    quedan menos de 2 sin lectura; el lector, con `nivel` válido; la referencia NO se da por terminada con la
    republicación de `fuga/<n>` (con la referencia caída el nodo clasifica con la nominal y las sondas siguen en
    `seca`): lado seguro, la causa se mantiene y la tablet muestra desde cuándo (`episodio`) hasta una señal real
    (`cerrada_por` pasa de `sondas` a otra cosa) o hasta que el nodo publique el fin (fsd_pending).
  - Ventana de estabilización: una causa nueva se publica solo tras ESTABILIZACION_S segundos sin cambiar (una ráfaga de
    reconexión da una sola frase, la más grave) y, si no se estabiliza, a los TOPE_S. Hay que llamar a `evaluar` con un
    reloj (cada ≤ 5 s), no solo al llegar un mensaje.
  - `episodio` = milisegundos, estrictamente creciente: nunca se repite, aunque dos frases salgan en el mismo segundo.
  - La hora de la frase es la de llegada del mensaje al hub, nunca la del nodo (FR-VIG-09 e).

Qué mensajes lee `aplicar` (tema relativo al nodo, payload ya convertido de JSON):
  fuga/<n>        estado: abierta | corto | indeterminada = sin lectura; seca | mojada = con lectura; inactiva = no cuenta
  config/state    casa_cerrada (retenido: el hub sabe la casa cerrada desde el arranque, sin ningún evento)
  evento          tipo: ciego (implica casa cerrada, FR-SON-06) | falla_vref | falla_adc (empiezan la causa), casa_cerrada (campo v)
  nivel           valido (false = el lector no da el nivel; true cierra la causa del lector)
  valvula/state   cerrada_por, bloqueo_fuga
  bateria, red    estado de la batería y presencia de la red (batería crítica solo cuenta sin luz de la red)
  nivel_invalido  lo calcula HA (FR-VIG-07), llega como bool; lo manda quien llama con `aplicar(..., "nivel_invalido", {"v": bool})`
"""
import os

import yaml

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TEXTOS = os.path.join(_RAIZ, "ha", "avisos_texto.yaml")
ESTABILIZACION_S = 12      # sin cambio de causa antes de publicar (cabe en el ≤ 1 min de FR-VIG-09 c)
TOPE_S = 45                # si la causa no se estabiliza, se publica la que haya a los 45 s
_SIN_LECTURA = ("abierta", "corto", "indeterminada")
_CON_LECTURA = ("seca", "mojada")
_NO_ES_CIERRE = ("ninguno", "orden", "ejercicio")


def frases(ruta=None):
    """{id: {"causa", "frase"}} desde ha/avisos_texto.yaml (la única fuente)."""
    with open(ruta or _TEXTOS, encoding="utf-8") as f:
        filas = yaml.safe_load(f)["frases_visibilidad"]
    return {int(x["id"]): {"causa": x["causa"], "frase": x["frase"]} for x in filas}


def vacio():
    """Estado inicial del hub: no sabe nada. Sin datos no hay causa (no se inventa una falla)."""
    return {"casa_cerrada": None, "sondas": {}, "vref": False, "adc": False, "ciego": False,
            "bloqueo_fuga": False, "cerrada_por": "ninguno", "bateria": "ok", "red": "presente",
            "nivel_invalido": False}


def _sin_lectura(est):
    return sum(1 for s in est["sondas"].values() if s in _SIN_LECTURA)


def aplicar(estado, tema, payload):
    """Estado nuevo con un mensaje del nodo. No modifica el de entrada. Un mensaje raro se ignora."""
    est = {**estado, "sondas": dict(estado["sondas"])}
    if not isinstance(payload, dict):
        return est
    if tema.startswith("fuga/"):
        n, e = tema[5:], payload.get("estado")
        if n.isdigit() and isinstance(e, str):
            est["sondas"][n] = e
            # Fin de `ciego` por sondas: quedan < 2 sin lectura. La referencia NO termina aquí (A3): con ella caída las
            # sondas siguen en `seca`, y el nodo republica todas las `fuga/<n>` al reconectar.
            if _sin_lectura(est) < 2 and not est["vref"]:
                est["ciego"] = False
    elif tema == "evento":
        t = payload.get("tipo")
        if t == "ciego":
            est["ciego"] = True
            est["casa_cerrada"] = True       # sin casa cerrada no hay `ciego` (FR-SON-06)
        elif t == "falla_vref":
            est["vref"] = True
        elif t == "falla_adc":
            est["adc"] = True
        elif t == "casa_cerrada" and isinstance(payload.get("v"), bool):
            est["casa_cerrada"] = payload["v"]
    elif tema == "config/state":
        if isinstance(payload.get("casa_cerrada"), bool):
            est["casa_cerrada"] = payload["casa_cerrada"]
    elif tema == "nivel":
        if payload.get("valido") is True:
            est["adc"] = False           # el lector volvió a dar el nivel: fin de la causa del lector
    elif tema == "valvula/state":
        if isinstance(payload.get("cerrada_por"), str):
            if estado["cerrada_por"] == "sondas" and payload["cerrada_por"] != "sondas":
                est["vref"] = False          # única señal real del fin de la referencia: el nodo reabrió (V14/V29)
                if _sin_lectura(est) < 2:
                    est["ciego"] = False
            est["cerrada_por"] = payload["cerrada_por"]
        if isinstance(payload.get("bloqueo_fuga"), bool):
            est["bloqueo_fuga"] = payload["bloqueo_fuga"]
    elif tema == "bateria":
        if isinstance(payload.get("estado"), str):
            est["bateria"] = payload["estado"]
    elif tema == "red":
        if isinstance(payload.get("estado"), str):
            est["red"] = payload["estado"]
    elif tema == "nivel_invalido":
        est["nivel_invalido"] = bool(payload.get("v"))
    return est


def causa(estado):
    """Número de fila (1…10) de la causa que manda, o None si no hay ninguna. Gana la menor."""
    cerrada = estado["casa_cerrada"] is True
    n = _sin_lectura(estado)
    if cerrada and n >= 2:
        return 1
    if n >= 1:
        return 2                      # ver fsd_pending: con ≥ 2 sondas y la casa abierta el FSD no tiene frase propia
    if estado["vref"]:
        return 3 if cerrada else 4
    if estado["adc"]:
        return 5 if cerrada else 6
    if estado["bloqueo_fuga"] and estado["cerrada_por"] == "fuga":
        return 7
    if estado["bateria"] == "critica" and estado["red"] == "ausente":
        return 8
    if estado["nivel_invalido"]:
        return 9
    if estado["cerrada_por"] not in _NO_ES_CIERRE or estado["ciego"]:
        return 10
    return None


def previo_desde_retenido(payload):
    """`previo` sembrado con el `hub/frase` retenido al arrancar el hub (no repite la frase vigente ni deja una vieja)."""
    if isinstance(payload, dict) and isinstance(payload.get("episodio"), int):
        i = payload.get("id")
        return {**_VACIO_PREVIO, "id": i if isinstance(i, int) else None, "episodio": payload["episodio"]}
    return None


_VACIO_PREVIO = {"id": None, "episodio": 0, "candidato": "-", "desde": None, "t0": None, "igual": None}
_TABLA = []


def evaluar(estado, previo, ahora, tabla=None):
    """(salida, previo_nuevo). `salida` es None si no hay nada que decir ahora; si no, un dict
    {"id", "causa", "frase", "episodio", "t"} con `id` = None y `frase` = "" cuando el episodio terminó.
    `previo` lo guarda quien llama y lo devuelve en la vuelta siguiente (solo números y textos); llamar con un reloj."""
    prev = {**_VACIO_PREVIO, **(previo or {})}
    if tabla is None:
        if not _TABLA:
            _TABLA.append(frases())
        tabla = _TABLA[0]
    fila = causa(estado)
    if fila == prev["id"]:                                # nada nuevo; `t0` se olvida tras ESTABILIZACION_S sin cambios
        prev["candidato"] = "-"
        if prev["igual"] is None:
            prev["igual"] = ahora
        if ahora - prev["igual"] >= ESTABILIZACION_S:
            prev["t0"] = None
        return None, prev
    prev["igual"] = None
    if prev["t0"] is None:
        prev["t0"] = ahora                                # primer cambio desde la última frase
    if fila != prev["candidato"]:                         # causa nueva: empieza la ventana de estabilización
        prev["candidato"], prev["desde"] = fila, ahora
    if ahora - prev["desde"] < ESTABILIZACION_S and ahora - prev["t0"] < TOPE_S:
        return None, prev
    ep = max(int(ahora * 1000), prev["episodio"] + 1)     # estrictamente creciente: nunca se repite
    prev.update({"id": fila, "episodio": ep, "candidato": "-", "t0": None, "igual": None})
    if fila is None:
        return {"id": None, "causa": None, "frase": "", "episodio": ep, "t": int(ahora)}, prev
    return {"id": fila, "causa": tabla[fila]["causa"], "frase": tabla[fila]["frase"],
            "episodio": ep, "t": int(ahora)}, prev
