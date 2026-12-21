"""A-19 · FR-VIG-09 · la frase humana cuando el nodo pierde visibilidad (el «hub», P07-4).

Solo host y biblioteca estándar (más PyYAML para leer la tabla): sin red ni hardware. El hub llama a
`aplicar` con cada mensaje MQTT que ya publica el nodo (FSD §13.1) y luego a `evaluar`; devuelve la frase que
HA reenvía a Telegram y a la tablet. **El nodo y su firmware no cambian.** Solo informa: este módulo no tiene
ninguna salida hacia la válvula ni hacia la bomba (la prueba lo comprueba).

Fuente única de las frases: la lista `frases_visibilidad` de ha/avisos_texto.yaml (igual, fila por fila, a la
tabla del FSD; lo comprueba scripts/ci/avisos_texto_check.py). Aquí no hay ningún texto de frase.

Reglas (FR-VIG-09):
  - Con dos causas a la vez sale la de número menor, con una excepción (P48): si el nodo dice `lector`=`falla`, la 5 y la 6
    ganan a la 3 y la 4, porque lo cuentan todo. Se mantiene con `sin_dato` y tras un reinicio del hub; la 1 y la 2 ganan igual.
  - La 11 (P48) sale con el agua cerrada por `sondas` y la lectura de vuelta (`vref` y `lector` en `ok`, `ciego`=false). Es un
    estado, no un evento: se rehace con los retenidos. Sin `visibilidad` no hay prueba de que volvió y sale la 10.
    Pide LECTURA_S seguidos, sin tope; mientras, sigue la frase que había.
  - La 10 y la 11 solo salen con `estado`=`cerrada`: con la palanca abierta o la válvula en `falla` no son ciertas.
  - Una sola frase por episodio: la misma causa no repite; si la causa cambia, la frase nueva reemplaza a la anterior.
  - Cuando ya no hay ninguna causa, el episodio termina. El nodo no publica el fin de `ciego` ni el de `falla_vref`
    (FR-SON-06; solo log), así que el hub infiere solo lo que se puede probar:
      · `ciego` por sondas termina cuando quedan menos de 2 sin lectura;
      · el lector, con `nivel` válido. Las lecturas inválidas nunca EMPIEZAN esa causa (U18-1): sin `falla_adc` es la fila 9;
      · la referencia, solo cuando `cerrada_por` pasa a `ninguno` con la casa cerrada y sin palanca (U18-3): el nodo no
        abre mientras hay `g_ciego` (V08, V10, V14, V16, V23, V30). `estado` tiene que ser `abriendo` o `abierta`: con `cerrada` fue la palanca (V15).
        No la terminan: el paso a `fuga` (V17, U18-5), abrir con la casa abierta, ni la republicación de `fuga/<n>` (con
        la referencia caída el nodo clasifica con la nominal y las sondas siguen en `seca`).
    Sin prueba de fin la causa se mantiene (lado seguro).
  - Con el tópico retenido `visibilidad` (A-22) el nodo dice cómo está: `falla` empieza la causa de la referencia o del
    lector y `ok` la termina; mientras diga `falla`, ninguna inferencia de arriba la termina. `sin_dato` (nodo recién
    arrancado) no empieza ni termina nada. Un evento nuevo empieza la causa aunque el retenido diga `ok` (puede ser de
    un nodo que volvió a un firmware sin el tópico); uno viejo de la cola, no. Sin el tópico, todo sigue como arriba.
  - `hub/frase` lleva en `activas` las causas que solo llegan en eventos no retenidos, también las tapadas por otra de
    número menor (U18-4). Al arrancar, `estado_desde_retenido` las siembra. Si cambian sin que cambie la fila, `evaluar`
    devuelve la misma frase con el MISMO `episodio`: hay que publicarla (HA no repite el Telegram).
  - Ventana de estabilización: una causa nueva se publica solo tras ESTABILIZACION_S segundos sin cambiar (una ráfaga de
    reconexión da una sola frase, la más grave) y, si no se estabiliza, a los TOPE_S sale la más grave vista en ese rato. Hay que llamar a `evaluar` con un
    reloj (cada ≤ 5 s), no solo al llegar un mensaje. Con `mono` (time.monotonic) la ventana no depende de un salto
    del reloj de pared, que solo se usa para `episodio` y `t`.
  - `episodio` = milisegundos, estrictamente creciente: nunca se repite, aunque dos frases salgan en el mismo segundo.
  - La hora de la frase es la de llegada del mensaje al hub, nunca la del nodo (FR-VIG-09 e).

Qué mensajes lee `aplicar` (tema relativo al nodo, payload ya convertido de JSON):
  fuga/<n>        estado: abierta | corto | indeterminada = sin lectura; seca | mojada = con lectura; inactiva = no cuenta
  config/state    casa_cerrada (retenido: el hub sabe la casa cerrada desde el arranque, sin ningún evento)
  evento          tipo: ciego (implica casa cerrada, FR-SON-06) | falla_vref | falla_adc (empiezan la causa), casa_cerrada (campo v),
                  movimiento_manual (la palanca: no es señal de fin)
  visibilidad     vref y lector: ok | falla | sin_dato; ciego: bool (A-22; lo publica el nodo desde esa versión)
  nivel           valido: con true cierra la causa del lector; con false no empieza nada (U18-1). `presion` no se usa
  valvula/state   estado, cerrada_por, bloqueo_fuga
  bateria, red    estado de la batería y presencia de la red (batería crítica solo cuenta sin luz de la red)
  nivel_invalido  lo calcula HA (FR-VIG-07), llega como bool; lo manda quien llama con `aplicar(..., "nivel_invalido", {"v": bool})`
"""
import os

import yaml

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TEXTOS = os.path.join(_RAIZ, "ha", "avisos_texto.yaml")
ESTABILIZACION_S = 12      # sin cambio de causa antes de publicar (cabe en el ≤ 1 min de FR-VIG-09 c)
LECTURA_S = 15             # la 11 («ya puedo leer») pide 15 s seguidos y no tiene tope: un cable flojo no la repite (P48)
TOPE_S = 45                # si la causa no se estabiliza, a los 45 s se publica la más grave vista
COLA_S = 10                # `ok` pide 15 s de lecturas buenas: un evento con más edad y `ok` ya publicado es de algo que terminó
_SIN_LECTURA = ("abierta", "corto", "indeterminada")
_CON_LECTURA = ("seca", "mojada")
_GRAVEDAD = (1, 2, 5, 6, 3, 4, 7, 8, 9, 10, 11, None)       # el orden de `causa`, con la excepción del lector (P48)
_NO_ES_CIERRE = ("ninguno", "orden", "ejercicio")


def frases(ruta=None):
    """{id: {"causa", "frase"}} desde ha/avisos_texto.yaml (la única fuente)."""
    with open(ruta or _TEXTOS, encoding="utf-8") as f:
        filas = yaml.safe_load(f)["frases_visibilidad"]
    return {int(x["id"]): {"causa": x["causa"], "frase": x["frase"]} for x in filas}


def vacio():
    """Estado inicial del hub: no sabe nada. Sin datos no hay causa (no se inventa una falla)."""
    return {"casa_cerrada": None, "sondas": {}, "vref": False, "vref_cerrada": None, "adc": False, "ciego": False,
            "manual": False, "memo_fin": None, "nivel_valido": None,
            "bloqueo_fuga": False, "valvula": None, "cerrada_por": "ninguno", "bateria": "ok", "red": "presente",
            "nivel_invalido": False, "lector_manda": False, "vis_vref": None, "vis_lector": None, "vis_ciego": None}


def _sin_lectura(est):
    return sum(1 for s in est["sondas"].values() if s in _SIN_LECTURA)


def _evento_viejo(payload):
    edad = payload.get("edad_s")
    return type(edad) in (int, float) and edad >= COLA_S


def _aplicar_visibilidad(est, payload):
    """Cada campo por separado; uno que falta o viene mal no cambia nada."""
    vref, lector, ciego = payload.get("vref"), payload.get("lector"), payload.get("ciego")
    if isinstance(ciego, bool):
        est["vis_ciego"] = est["ciego"] = ciego
    if vref in ("ok", "falla", "sin_dato"):
        est["vis_vref"] = vref
        if vref != "sin_dato":
            est["memo_fin"] = None                       # ya no hace falta inferir: la palanca no deshace nada
        if vref == "ok":
            est["vref"], est["vref_cerrada"] = False, None
        elif vref == "falla" and not est["vref"]:
            est["vref"], est["vref_cerrada"] = True, est["casa_cerrada"]
    if est["vref"] and ciego is True:
        est["vref_cerrada"] = True                       # g_ciego solo existe con la casa cerrada (FR-SON-06)
    if lector in ("ok", "falla", "sin_dato"):
        est["vis_lector"] = lector
        if lector != "sin_dato":
            est["adc"] = est["lector_manda"] = lector == "falla"


def aplicar(estado, tema, payload):
    """Estado nuevo con un mensaje del nodo. No modifica el de entrada. Un mensaje raro se ignora."""
    est = {**estado, "sondas": dict(estado["sondas"])}
    if not isinstance(payload, dict):
        return est
    if tema.startswith("fuga/"):
        n, e = tema[5:], payload.get("estado")
        if n.isdigit() and e in (*_SIN_LECTURA, *_CON_LECTURA, "inactiva"):
            est["sondas"][n] = e
            # Fin de `ciego` por sondas: quedan < 2 sin lectura. La referencia NO termina aquí (A3): con ella caída las
            # sondas siguen en `seca`, y el nodo republica todas las `fuga/<n>` al reconectar.
            if _sin_lectura(est) < 2 and not est["vref"]:
                est["ciego"] = False
    elif tema == "visibilidad":
        _aplicar_visibilidad(est, payload)
    elif tema == "evento":
        t = payload.get("tipo")
        if t == "ciego" and est["vis_ciego"] is not None:
            pass                             # el retenido lo dice en el mismo segundo, y también dice cuándo termina
        elif t == "ciego":
            est["ciego"] = True
            est["casa_cerrada"] = True       # sin casa cerrada no hay `ciego` (FR-SON-06)
            if est["vref"]:
                est["vref_cerrada"] = True
        elif t == "falla_vref" and est["vis_vref"] == "ok" and _evento_viejo(payload):
            pass
        elif t == "falla_adc" and est["vis_lector"] == "ok" and _evento_viejo(payload):
            pass
        elif t == "falla_vref":
            est["vref"] = True
            est["vref_cerrada"] = estado["casa_cerrada"]     # True | False | None: la fila 3 pide casa cerrada al EMPEZAR
        elif t == "falla_adc":
            if payload.get("ads") not in ("0x48", "0x49"):   # esos solo leen sondas: salen por `fuga/<n>`
                est["adc"] = True
        elif t == "casa_cerrada" and isinstance(payload.get("v"), bool):
            est["casa_cerrada"] = payload["v"]
        elif t == "movimiento_manual":
            if est["memo_fin"]:              # el evento llegó después del estado: ese «fin» era la palanca, se deshace
                est.update(est["memo_fin"])
                if est["sondas"] and _sin_lectura(est) < 2 and not est["vref"]:
                    est["ciego"] = False     # las sondas ya volvieron: el evento atrasado no revive un `ciego` terminado
                est["memo_fin"] = None
            else:
                est["manual"] = True
    elif tema == "config/state":
        if isinstance(payload.get("casa_cerrada"), bool):
            est["casa_cerrada"] = payload["casa_cerrada"]
    elif tema == "nivel":
        if isinstance(payload.get("valido"), bool):
            est["nivel_valido"] = payload["valido"]
            if payload["valido"] and est["vis_lector"] != "falla":
                est["adc"] = False           # el lector volvió a dar el nivel: fin de la causa del lector
    elif tema == "valvula/state":
        por, val = payload.get("cerrada_por"), payload.get("estado")
        por = por if isinstance(por, str) else estado["cerrada_por"]
        val = val if isinstance(val, str) else estado["valvula"]
        if (por, val) != (estado["cerrada_por"], estado["valvula"]):
            est["memo_fin"] = None           # una republicación igual no borra la memoria de la palanca (B13)
        # `abriendo` solo lo pone el motor, y con la casa cerrada no abre si hay `g_ciego`: prueba el fin venga de donde venga
        motor = val == "abriendo" and estado["valvula"] not in (None, "abriendo", "abierta")
        otro = estado["cerrada_por"] != "ninguno" and val in (None, "abriendo", "abierta") and not estado["manual"]
        if por == "ninguno" and estado["casa_cerrada"] is True and estado["vis_vref"] != "falla" and (motor or otro):
            if not motor:                    # pudo ser la palanca, con el evento todavía por llegar
                est["memo_fin"] = {k: est[k] for k in ("vref", "vref_cerrada", "ciego")}
            est["vref"], est["vref_cerrada"] = False, None
            if _sin_lectura(est) < 2:
                est["ciego"] = False
        est["cerrada_por"], est["valvula"] = por, val
        est["manual"] = False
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
    """Número de fila (1…11) de la causa que manda, o None si no hay ninguna. Gana la menor, salvo el lector (P48)."""
    cerrada = estado["casa_cerrada"] is True
    n = _sin_lectura(estado)
    if cerrada and n >= 2:
        return 1
    if n >= 1:
        return 2                      # ver fsd_pending: con ≥ 2 sondas y la casa abierta el FSD no tiene frase propia
    if estado["vref"] and not (estado["adc"] and estado["lector_manda"]):
        return 3 if (cerrada and estado["vref_cerrada"] is not False) else 4
    if estado["adc"]:
        return 5 if cerrada else 6
    if estado["bloqueo_fuga"] and estado["cerrada_por"] == "fuga":
        return 7
    if estado["bateria"] == "critica" and estado["red"] == "ausente":
        return 8
    if estado["nivel_invalido"]:
        return 9
    if estado["valvula"] != "cerrada":
        return None                   # la 10 y la 11 dicen que el agua está cerrada: en falla, abierta o moviéndose, no
    if (estado["cerrada_por"] == "sondas" and estado["vis_ciego"] is False
            and estado["vis_vref"] == estado["vis_lector"] == "ok" and not estado["bloqueo_fuga"]
            and any(x in _CON_LECTURA for x in estado["sondas"].values())):
        return 11                     # con `bloqueo_fuga` hubo una fuga sin resolver: «pida abrirla» no sería cierto
    if estado["cerrada_por"] not in _NO_ES_CIERRE or estado["ciego"]:
        return 10
    return None


def activas(estado):
    """Causas que solo llegan en eventos no retenidos; van en `hub/frase` para sembrarlas tras un reinicio (U18-4).
    `ciego` no va: la fila 1 se rehace con los `fuga/<n>` retenidos y sembrarlo depende del orden de llegada (U18-6)."""
    return {k: estado[k] for k in ("vref", "vref_cerrada", "adc", "lector_manda")}


def _activas_del_retenido(payload):
    """`activas` del retenido, ya comprobadas; None si no las trae o vienen mal (retenido de una versión anterior)."""
    a = payload.get("activas")
    if (isinstance(a, dict) and isinstance(a.get("vref"), bool) and isinstance(a.get("adc"), bool)
            and (a.get("vref_cerrada") is None or isinstance(a["vref_cerrada"], bool))):
        return {**{k: a.get(k) for k in ("vref", "vref_cerrada", "adc")}, "lector_manda": a.get("lector_manda") is True}
    return None


def _id_del_retenido(payload):
    i = payload.get("id")
    return i if type(i) is int and 1 <= i <= 11 else None


def estado_desde_retenido(estado, payload):
    """Estado sembrado con el `hub/frase` retenido al arrancar: la referencia y el lector no se pierden con el reinicio
    del hub (N2, U-17), aunque otra causa los tapara (U18-4). Con los retenidos da lo mismo
    sembrar antes o después (U18-6); con eventos en la cola hay que sembrar primero. Solo agrega causas: nunca borra una que ya llegó en un evento."""
    est = {**estado, "sondas": dict(estado["sondas"])}
    if not isinstance(payload, dict):
        return est
    i = _id_del_retenido(payload)
    a = _activas_del_retenido(payload) or {"vref": i in (3, 4), "vref_cerrada": i == 3, "adc": i in (5, 6)}
    if a["vref"] and not est["vref"] and est["vis_vref"] != "ok":
        est["vref"], est["vref_cerrada"] = True, a["vref_cerrada"]
    if a["adc"] and est["nivel_valido"] is not True and est["vis_lector"] != "ok":   # con el nivel ya válido, el lector volvió
        est["adc"] = True
        if a.get("lector_manda"):                         # el lector ya le ganaba a la referencia (P48)
            est["lector_manda"] = True
    return est


def previo_desde_retenido(payload):
    """`previo` sembrado con el `hub/frase` retenido al arrancar el hub (no repite la frase vigente ni deja una vieja)."""
    if isinstance(payload, dict) and type(payload.get("episodio")) is int:
        return {**_VACIO_PREVIO, "id": _id_del_retenido(payload), "episodio": payload["episodio"],
                "activas": _activas_del_retenido(payload)}
    return None


_VACIO_PREVIO = {"id": None, "episodio": 0, "candidato": "-", "desde": None, "t0": None, "igual": None, "peor": None,
                 "activas": activas(vacio())}
_TABLA = []


def _salida(prev, act, tabla, ahora):
    i = prev["id"]
    return {"id": i, "causa": tabla[i]["causa"] if i else None, "frase": tabla[i]["frase"] if i else "",
            "episodio": prev["episodio"], "t": int(ahora), "activas": act}


def evaluar(estado, previo, ahora, tabla=None, mono=None):
    """(salida, previo_nuevo). `salida` es None si no hay nada que decir ahora; si no, un dict
    {"id", "causa", "frase", "episodio", "t", "activas"} con `id` = None y `frase` = "" cuando el episodio terminó.
    Toda salida se publica retenida. Si solo cambiaron las `activas`, sale en el acto con la frase y el `episodio` que ya
    estaban: no es una frase nueva, pero un reinicio dentro de la ventana no pierde la causa (U18-4).
    `previo` lo guarda quien llama y lo devuelve en la vuelta siguiente (solo números y textos); llamar con un reloj.
    `ahora` = reloj de pared (para `episodio` y `t`); `mono` = time.monotonic() para la ventana (si falta, `ahora`)."""
    prev = {**_VACIO_PREVIO, **(previo or {})}
    if tabla is None:
        if not _TABLA:
            _TABLA.append(frases())
        tabla = _TABLA[0]
    reloj = ahora if mono is None else mono
    fila, act = causa(estado), activas(estado)
    cambio = act != prev["activas"]
    prev["activas"] = act
    if fila == prev["id"]:                                # nada nuevo; la ventana se olvida tras ESTABILIZACION_S sin cambios
        prev["candidato"] = "-"
        if prev["igual"] is None:
            prev["igual"] = reloj
        if reloj - prev["igual"] >= ESTABILIZACION_S:
            prev["t0"] = None
        sale = "-"
    else:
        prev["igual"] = None
        if prev["t0"] is None:
            prev["t0"], prev["peor"] = reloj, fila        # primer cambio desde la última frase
        if fila != prev["candidato"]:                     # causa nueva: empieza la ventana de estabilización
            prev["candidato"], prev["desde"] = fila, reloj
        sale = fila if reloj - prev["desde"] >= (LECTURA_S if fila == 11 else ESTABILIZACION_S) else "-"
    if prev["t0"] is not None:
        prev["peor"] = min(prev["peor"], fila, key=_GRAVEDAD.index)
        if sale == "-" and reloj - prev["t0"] >= TOPE_S:  # no se estabiliza: la más grave vista, no la que pase en ese instante
            sale, prev["t0"] = prev["peor"], None
            if sale in (prev["id"], 11):                  # la 11 nunca sale por el tope
                sale = "-"
    if sale == "-":
        return (_salida(prev, act, tabla, ahora) if cambio else None), prev
    ep = max(int(ahora * 1000), prev["episodio"] + 1)     # estrictamente creciente: nunca se repite
    prev.update({"id": sale, "episodio": ep, "candidato": "-", "t0": None, "igual": None})
    return _salida(prev, act, tabla, ahora), prev
