"""A-19 · FR-VIG-09 · la frase humana cuando el nodo pierde visibilidad (el «hub», P07-4).

Solo host y biblioteca estándar (más PyYAML para leer la tabla): sin red ni hardware. El hub llama a
`aplicar` con cada mensaje MQTT que ya publica el nodo (FSD §13.1) y luego a `evaluar`; devuelve la frase que
HA reenvía a Telegram y a la tablet. **El nodo y su firmware no cambian.** Solo informa: este módulo no tiene
ninguna salida hacia la válvula ni hacia la bomba (la prueba lo comprueba).

Fuente única de las frases: la lista `frases_visibilidad` de ha/avisos_texto.yaml (igual, fila por fila, a la
tabla del FSD; lo comprueba scripts/ci/avisos_texto_check.py). Aquí no hay ningún texto de frase.

Reglas (FR-VIG-09):
  - Con dos causas a la vez sale primero la 7, la fuga (P50), y después la de número menor, con una excepción (P48): si el nodo
    dice `lector`=`falla`, la 5 y la 6 ganan a la 3 y la 4, porque lo cuentan todo. Se mantiene con `sin_dato` y tras un reinicio
    del hub; la 1 y la 2 ganan igual. La 7 sale con `bloqueo_fuga`=true, sea cual sea `cerrada_por`.
  - Con la válvula sin cerrar, la 1, 3, 5, 7 y 8 llevan otra frase: «ojo: el agua puede estar abierta» (P50, `frase_agua_abierta`).
    El cambio entre las dos cuenta como frase nueva. En `cerrando`, la 1, la 3 y la 7 esperan a `cerrada` o `falla`, 45 s como mucho.
  - La 8 dura hasta que el nodo reabre (V23), o hasta que vuelve la luz si la válvula ya no está cerrada.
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
        la referencia caída el nodo clasifica con la nominal y las sondas siguen en `seca`). Si la «casa abierta» llega
        justo DESPUÉS de ese estado (al reconectar, sin `visibilidad`), el fin se deshace: la marca dura hasta otro cambio
        de la válvula o hasta el segundo `nivel` (≥ 60 s), lo que llegue antes (N1).
    Sin prueba de fin la causa se mantiene (lado seguro).
  - Sonda floja (decisión del 22-dic): si la fila 2 de LA MISMA sonda (la única sin lectura) vuelve, tras un fin o tras la 8,
    10 u 11, antes de SONDA_S desde su último Telegram, sale con `callada`=true (la tablet la muestra, HA no manda Telegram),
    y la 11 que la sigue, igual si ya sonó una 11 en ese mismo cierre. Si sigue callada al cumplirse la hora, o quedan sin
    lectura otras sondas además de esa, sale otra vez y suena. Una causa más grave no se calla.
    `sonda_avisada` (ms) y `sonda` van en `hub/frase` para los reinicios.
  - Parpadeo lento (H-113, propuesta en fsd_pending): cualquier frase de lectura (`_CON_LIMITE`) que ya sonó hace menos de SONDA_S
    y vuelve, sale con `callada`=true: una vez por hora, por frase y estricta (que suene otra más grave no reinicia la hora).
    Suena igual: si es de un cierre de las sondas que todavía no ha sonado; la de agua abierta, si después sonó una que la da
    por cerrada; y, si sigue puesta, al cumplirse la hora desde la última vez. Cada sonda suelta lleva su propia cuenta, y una
    fuga o un cierre nuevo la empiezan otra vez.
    La 11 («ya puedo leer») sale en la tablet como siempre y suena solo tras LECTURA_AVISO_S seguidos sin falla, una vez por hora como
    mucho y si después de la anterior sonó otra frase (Rafael, 26-dic). Cuando suena, cualquier falla vuelve a ser noticia. Excepción:
    si nada ha sonado de ese cierre por las sondas (la falla duró menos de 12 s), la 11 es su único aviso y suena en el acto.
    Si una falla de lectura que sonó termina sin que aplique la 11 (casa abierta, o agua cerrada por una orden), el teléfono recibe
    `buena_noticia` del yaml en el campo `aviso`, con el mismo trato que la 11 y compartiendo su hora. Para la tablet el episodio
    ya terminó: `id` null y `frase` vacía, como siempre.
    La 7 nunca se calla. La 8 suena en cada corte de luz nuevo con la batería crítica, como mucho una vez por hora (si falta,
    al cumplirse, si sigue sin luz y crítica), y siempre con un cierre nuevo por batería; no al reaparecer en el mismo corte. Si la válvula entra en falla con la batería
    así, «el agua puede estar abierta» suena (una vez por hora).
    La hora de cada una va en `avisadas` de `hub/frase`, para los reinicios. `desde` (ms) es desde cuándo está puesta la frase
    (la tablet) y `sonada` (ms) cuándo sonó de verdad (HA la manda si estaba caído).
  - La 11 se mantiene mientras `visibilidad` diga `sin_dato` menos de SIN_DATO_S (un reinicio del nodo no la repite).
  - Con el tópico retenido `visibilidad` (A-22) el nodo dice cómo está: `falla` empieza la causa de la referencia o del
    lector y `ok` la termina; mientras diga `falla`, ninguna inferencia de arriba la termina. `sin_dato` (nodo recién
    arrancado) no empieza ni termina nada. Un evento nuevo empieza la causa aunque el retenido diga `ok` (puede ser de
    un nodo que volvió a un firmware sin el tópico); uno viejo de la cola, no. Sin el tópico, todo sigue como arriba.
  - `hub/frase` lleva en `activas` las causas que solo llegan en eventos no retenidos, también las tapadas por otra de
    número menor (U18-4). Al arrancar, `estado_desde_retenido` las siembra. Si cambian sin que cambie la fila, `evaluar`
    devuelve la misma frase con el MISMO `episodio`: hay que publicarla (HA no repite el Telegram).
  - `hub/frase` lleva en `tapadas` los textos cortos (`en_lista` del yaml) de las causas que tapa la 7, y solo mientras la que está
    puesta es la 7 (P55). Son para la lista de la tablet: si cambian, sale la misma frase con el MISMO `episodio` y no hay otro
    Telegram. Una causa entra al verse y sale cuando lleva más de VISTA_S sin verse: un cable flojo no la hace parpadear.
  - Ventana de estabilización: una causa nueva se publica solo tras ESTABILIZACION_S segundos sin cambiar (una ráfaga de
    reconexión da una sola frase, la más grave) y, si no se estabiliza, a los TOPE_S sale la más grave de las vistas en los
    últimos VISTA_S, si todavía es cierta con la casa y la válvula de ese momento. Hay que llamar a `evaluar` con un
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
import re

import yaml

_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_TEXTOS = os.path.join(_RAIZ, "ha", "avisos_texto.yaml")
ESTABILIZACION_S = 12      # sin cambio de causa antes de publicar (cabe en el ≤ 1 min de FR-VIG-09 c)
LECTURA_S = 15             # la 11 («ya puedo leer») pide 15 s seguidos y no tiene tope: un cable flojo no la repite (P48)
LECTURA_AVISO_S = 600      # la 11 va a Telegram tras 10 min seguidos sin falla (Rafael, 26-dic); ajustable: HUB_LECTURA_BUENA_S
TOPE_S = 45                # si la causa no se estabiliza, a los 45 s se publica la más grave vista; también lo que se espera en `cerrando`
VISTA_S = 15               # el tope solo mira las causas vistas en los últimos 15 s (regla i)
SONDA_S = 3600             # la sonda floja: un Telegram de la fila 2 por hora mientras vaya y venga
SIN_DATO_S = 60            # la 11 aguanta un `sin_dato` corto del nodo
COLA_S = 10                # `ok` pide 15 s de lecturas buenas: un evento con más edad y `ok` ya publicado es de algo que terminó
_SIN_LECTURA = ("abierta", "corto", "indeterminada")
_CON_LECTURA = ("seca", "mojada")
_GRAVEDAD = (7, 1, 12, 2, 13, 5, 6, 3, 4, 8, 9, 10, 11, None)       # quién gana: la fuga primero (P50) y el lector a la referencia (P48)
_EPISODIO_MAX = 9_999_999_000_000   # `input_number.agua_frase_episodio` llega a 9999999999999 (hoy ~1,8e12 ms)
_UNA_SONDA = (2, 13)                                         # la regla de 1 vez por hora (sonda floja)
_DICEN_CERRADA = ("1", "3", "5", "10", "13")                 # sin la «a» de agua abierta
_CON_LIMITE = (1, 2, 3, 4, 5, 6, 9, 10, 11, 12, 13)          # todas menos la fuga y la batería: H-113
_FALLAS_DE_SONDAS = (1, 2, 3, 4, 5, 6, 12, 13)               # las que desmiente `buena_noticia`; la 9 no: habla solo de la cisterna
_CIERRES = (1, 3, 5, 13)                                     # frases con las que se avisa un cierre de las sondas
_ESPERAN_CERRANDO = (1, 3, 7)                                # dicen «mantengo el agua cerrada»: en `cerrando` todavía no es cierto
_NO_ES_CIERRE = ("ninguno", "orden", "ejercicio")


def frases(ruta=None):
    """{id: {"causa", "frase", "abierta", "lista"}} desde ha/avisos_texto.yaml (la única fuente). `abierta`: la de agua abierta, o None.
    `lista`: el texto corto para cuando la tapa la fuga, o None si no va en la lista (la 7, la 10 y la 11)."""
    with open(ruta or _TEXTOS, encoding="utf-8") as f:
        filas = yaml.safe_load(f)["frases_visibilidad"]
    return {int(x["id"]): {"causa": x["causa"], "frase": x["frase"], "abierta": x.get("frase_agua_abierta"),
                         "lista": x.get("en_lista")} for x in filas}


def buena_noticia(ruta=None):
    """El texto para el teléfono cuando la falla termina y la 11 no aplica. No está en la tabla: no es una causa."""
    with open(ruta or _TEXTOS, encoding="utf-8") as f:
        return yaml.safe_load(f)["buena_noticia"]["frase"]


def vacio():
    """Estado inicial del hub: no sabe nada. Sin datos no hay causa (no se inventa una falla)."""
    return {"casa_cerrada": None, "sondas": {}, "vref": False, "adc": False, "ciego": False,
            "manual": False, "memo_fin": None, "memo_niveles": 0, "nivel_valido": None,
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
            est["vref"] = False
        elif vref == "falla":
            est["vref"] = True
    if lector in ("ok", "falla", "sin_dato"):
        est["vis_lector"] = lector
        if lector != "sin_dato":
            est["adc"] = est["lector_manda"] = lector == "falla"


def _deshacer_fin(est):
    """Ese «fin» no lo era (palanca o casa abierta que llegaron tarde)."""
    est.update({k: est[k] or x for k, x in est["memo_fin"].items()})     # una falla llegada después se queda
    if est["sondas"] and _sin_lectura(est) < 2 and not est["vref"]:
        est["ciego"] = False             # las sondas ya volvieron: el dato atrasado no revive un `ciego` terminado
    est["memo_fin"] = None


def _casa(est, cerrada):
    if not cerrada and est["casa_cerrada"] is True and est["memo_fin"]:
        _deshacer_fin(est)               # abrir con la casa abierta no prueba nada (N1)
    est["casa_cerrada"] = cerrada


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
        elif t == "falla_vref" and est["vis_vref"] == "ok" and _evento_viejo(payload):
            pass
        elif t == "falla_adc" and est["vis_lector"] == "ok" and _evento_viejo(payload):
            pass
        elif t == "falla_vref":
            est["vref"] = True
        elif t == "falla_adc":
            if payload.get("ads") not in ("0x48", "0x49"):   # esos solo leen sondas: salen por `fuga/<n>`
                est["adc"] = True
        elif t == "casa_cerrada" and isinstance(payload.get("v"), bool):
            _casa(est, payload["v"])
        elif t == "movimiento_manual":
            if est["memo_fin"]:              # el evento llegó después del estado: ese «fin» era la palanca, se deshace
                _deshacer_fin(est)
            else:
                est["manual"] = True
    elif tema == "config/state":
        if isinstance(payload.get("casa_cerrada"), bool):
            _casa(est, payload["casa_cerrada"])
    elif tema == "nivel":
        if est["memo_fin"]:                  # la «casa abierta» atrasada llega en la ráfaga, no un minuto después (N1)
            est["memo_niveles"] += 1
            if est["memo_niveles"] >= 2:
                est["memo_fin"] = None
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
                est["memo_fin"] = {k: est[k] for k in ("vref", "ciego")}
                est["memo_niveles"] = 0
            est["vref"] = False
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


def _casa_cerrada(estado):
    """`ciego` del nodo solo existe con la casa cerrada (FR-SON-06): vale aunque `config/state` no haya llegado (regla k)."""
    return estado["casa_cerrada"] is True or estado["vis_ciego"] is True


def _cerrada_por_sondas(estado):
    return estado["valvula"] == "cerrada" and estado["cerrada_por"] == "sondas"


def _leen_bien(estado):
    """El nodo dice que lee bien. Sin `visibilidad`, o con `sin_dato`, no se sabe."""
    return (estado["vis_ciego"] is False and estado["vis_vref"] == estado["vis_lector"] == "ok"
            and any(x in _CON_LECTURA for x in estado["sondas"].values()))


def causas(estado):
    """Todas las filas (1…13) que se dan ahora, sin orden."""
    cerrada, valvula, por = _casa_cerrada(estado), estado["valvula"], estado["cerrada_por"]
    n, filas = _sin_lectura(estado), set()
    if n >= 2:
        # 12 («solo aviso») solo sabiendo que la casa está abierta; con el agua cerrada por las sondas, la 1
        if cerrada or _cerrada_por_sondas(estado):
            filas.add(1)
        else:
            filas.add(12 if estado["casa_cerrada"] is False else 2)
    elif n:                           # 13: con el agua cerrada por las sondas, «sigo vigilando con las demás» no vale
        filas.add(13 if _cerrada_por_sondas(estado) else 2)
    if estado["vref"] and not (estado["adc"] and estado["lector_manda"]):
        filas.add(3 if cerrada else 4)
    elif estado["adc"]:
        filas.add(5 if cerrada else 6)
    if estado["bloqueo_fuga"]:
        filas.add(7)
    if (estado["bateria"] == "critica" and estado["red"] == "ausente") or (por == "bateria" and valvula in ("cerrada", "cerrando")):
        filas.add(8)
    if estado["nivel_invalido"]:
        filas.add(9)
    if valvula != "cerrada":
        return filas                  # la 10 y la 11 dicen que el agua está cerrada: en falla, abierta o moviéndose, no
    if por == "sondas" and _leen_bien(estado):
        filas.add(11)
    elif por not in _NO_ES_CIERRE or estado["ciego"]:
        filas.add(10)
    return filas


def causa(estado):
    """La fila que manda, o None si no hay ninguna causa (P48, P50)."""
    return min(causas(estado), key=_GRAVEDAD.index, default=None)


def _abierta(fila, estado, tabla, espera_vencida):
    """¿La frase de `fila` es la de agua abierta? None: hay que esperar a que la válvula termine de cerrar (regla j)."""
    if fila is None or not tabla[fila].get("abierta") or estado["valvula"] == "cerrada":
        return False
    if estado["valvula"] == "cerrando":
        return (True if espera_vencida else None) if fila in _ESPERAN_CERRANDO else False
    return True


def _tapadas(prev, estado, tabla, reloj):
    """Textos de las causas que tapa la fuga (P55), de la más grave a la menos; vacía si la frase puesta no es la 7."""
    if prev["id"] != 7:
        return []
    filas = set(prev["vistas"])
    if prev["lector_visto"] is not None and reloj - prev["lector_visto"] <= VISTA_S:
        filas |= {5, 6}                                  # `causas` solo da la referencia; la lista no calla el nivel ni la presión
    if estado["casa_cerrada"] is not None or estado["vis_ciego"] is True:      # sin saber la casa no se descarta ninguna
        filas -= {4, 6, 12} if _casa_cerrada(estado) else ({3, 5} if _cerrada_por_sondas(estado) else {1, 3, 5})
    if filas & {1, 12}:
        filas -= {2, 13}                                 # ya lo dicen la 1 y la 12
    if filas & {5, 6}:
        filas -= {3, 4, 9}                               # ya lo dicen la 5 y la 6
    textos = [tabla[f]["lista"] for f in sorted(filas, key=_GRAVEDAD.index) if tabla[f].get("lista")]
    return list(dict.fromkeys(textos))                   # la 3 y la 4 (y la 5 y la 6) dicen lo mismo


def activas(estado):
    """Causas que solo llegan en eventos no retenidos; van en `hub/frase` para sembrarlas tras un reinicio (U18-4).
    `ciego` no va: la fila 1 se rehace con los `fuga/<n>` retenidos y sembrarlo depende del orden de llegada (U18-6)."""
    return {k: estado[k] for k in ("vref", "adc", "lector_manda")}


def declarada(estado, fila):
    """¿El nodo declara AHORA la causa de `fila` en `visibilidad`? Entonces la tablet no dice «Sin confirmar» (N3)."""
    return ((fila in (3, 4) and estado["vis_vref"] == "falla")
            or (fila in (5, 6) and estado["vis_lector"] == "falla"))


def _activas_del_retenido(payload):
    """`activas` del retenido, ya comprobadas; None si no las trae o vienen mal (retenido de una versión anterior)."""
    a = payload.get("activas")
    if (isinstance(a, dict) and isinstance(a.get("vref"), bool) and isinstance(a.get("adc"), bool)):
        return {"vref": a["vref"], "adc": a["adc"], "lector_manda": a.get("lector_manda") is True}
    return None


def _tapadas_del_retenido(payload):
    t = payload.get("tapadas")
    return [x for x in t if isinstance(x, str)] if isinstance(t, list) else []


def _id_del_retenido(payload):
    i = payload.get("id")
    return i if type(i) is int and 1 <= i <= 13 else None


def estado_desde_retenido(estado, payload):
    """Estado sembrado con el `hub/frase` retenido al arrancar: la referencia y el lector no se pierden con el reinicio
    del hub (N2, U-17), aunque otra causa los tapara (U18-4). Con los retenidos da lo mismo
    sembrar antes o después (U18-6); con eventos en la cola hay que sembrar primero. Solo agrega causas: nunca borra una que ya llegó en un evento."""
    est = {**estado, "sondas": dict(estado["sondas"])}
    if not isinstance(payload, dict):
        return est
    i = _id_del_retenido(payload)
    a = _activas_del_retenido(payload) or {"vref": i in (3, 4), "adc": i in (5, 6)}
    if a["vref"] and est["vis_vref"] != "ok":
        est["vref"] = True
    if a["adc"] and est["nivel_valido"] is not True and est["vis_lector"] != "ok":   # con el nivel ya válido, el lector volvió
        est["adc"] = True
        if a.get("lector_manda"):                         # el lector ya le ganaba a la referencia (P48)
            est["lector_manda"] = True
    return est


def _avisadas_del_retenido(payload):
    a = payload.get("avisadas")
    return {k: v for k, v in a.items() if _CLAVE.fullmatch(k) and isinstance(v, list) and 1 <= len(v) <= 2
            and all(type(t) is int for t in v)} if isinstance(a, dict) else {}


def previo_desde_retenido(payload):
    """`previo` sembrado con el `hub/frase` retenido al arrancar el hub (no repite la frase vigente ni deja una vieja)."""
    if isinstance(payload, dict) and type(payload.get("episodio")) is int:
        return {**_VACIO_PREVIO, "id": _id_del_retenido(payload), "abierta": payload.get("agua_abierta") is True,
                "episodio": payload["episodio"],
                "desde_frase": payload["desde"] if type(payload.get("desde")) is int else payload["episodio"],
                "activas": _activas_del_retenido(payload), "tapadas": _tapadas_del_retenido(payload), "sembrar": True,
                "declarada": payload.get("declarada") is True, "callada": payload.get("callada") is True,
                "cierre_sonado": payload.get("cierre_sonado") is True, "avisadas": _avisadas_del_retenido(payload),
                "sonada": payload["sonada"] if type(payload.get("sonada")) is int else 0,
                "bat_falla_sonada": payload.get("bat_falla_sonada") is True, "diez_sonada": payload.get("diez_sonada") is True,
                "bat_sonada": payload.get("bat_sonada") is True, "bat_cierre_sonado": payload.get("bat_cierre_sonado") is True,
                "falla_sonada": payload.get("falla_sonada") is True, "aviso": bool(payload.get("aviso")),
                "sonda_avisada": payload["sonda_avisada"] if type(payload.get("sonda_avisada")) is int else 0,
                "sonda": payload["sonda"] if isinstance(payload.get("sonda"), str) else None}
    return None


_VACIO_PREVIO = {"id": None, "abierta": False, "episodio": 0, "candidato": "-", "desde": None, "t0": None, "igual": None,
                 "vistas": {}, "cerrando": None, "cerrando_visto": None, "activas": activas(vacio()),
                 "tapadas": [], "sembrar": False, "lector_visto": None, "declarada": False,
                 "callada": False, "sonda_avisada": 0, "sonda": None,
                 "desde_frase": 0, "sonada": 0,
                 "floja": None,             # [sonda, reloj] de la última vez que hubo una sola sin lectura
                 "sin_dato_desde": None, "lee_desde": None, "otra_desde": None, "cierre_sonado": False,
                 "bat_sonada": False, "bat_cierre_sonado": False,      # la 8: esta batería y este cierre ya se avisaron
                 "bat_falla_sonada": False, "diez_sonada": False,      # la 8 con la válvula en falla; la 10 de este cierre
                 "falla_sonada": False,     # lo último que oyó el teléfono sobre las sondas es una falla
                 "aviso": False,            # la salida vigente lleva `buena_noticia`
                 "avisadas": {}}            # clave de la frase → hora (ms) de las dos últimas veces que sonó
_CLAVE = re.compile(r"([1-9]|1[0-3])a?(:[0-9]+)?|c")
_TABLA = []
_BUENA = []


def _salida(prev, act, tabla, ahora):
    i, ab = prev["id"], prev["abierta"]
    if prev["aviso"] and not _BUENA:
        _BUENA.append(buena_noticia())
    return {"id": i, "causa": tabla[i]["causa"] if i else None, "frase": tabla[i]["abierta" if ab else "frase"] if i else "",
            "episodio": prev["episodio"], "desde": prev["desde_frase"] or prev["episodio"], "t": int(ahora), "agua_abierta": ab, "activas": act,
            "tapadas": prev["tapadas"], "declarada": prev["declarada"],
            "callada": prev["callada"], "sonda_avisada": prev["sonda_avisada"], "sonda": prev["sonda"],
            "cierre_sonado": prev["cierre_sonado"], "sonada": prev["sonada"], "bat_sonada": prev["bat_sonada"],
            "bat_cierre_sonado": prev["bat_cierre_sonado"], "bat_falla_sonada": prev["bat_falla_sonada"],
            "diez_sonada": prev["diez_sonada"], "avisadas": prev["avisadas"],
            "falla_sonada": prev["falla_sonada"], "aviso": _BUENA[0] if prev["aviso"] else ""}


def clave(fila, abierta, sin):
    """Con qué nombre se recuerda que una frase sonó: «1», «1a» (la de agua abierta) o «2:3» (la sonda 3). None: sin límite."""
    if fila not in _CON_LIMITE:
        return None
    if fila in _UNA_SONDA:
        return f"{fila}:{next(iter(sin))}" if len(sin) == 1 else None
    return f"{fila}{'a' if abierta else ''}"


def _de_la_hora(avisadas, k, ms):
    return [t for t in avisadas.get(k, []) if 0 <= ms - t < SONDA_S * 1000]


def anotar(avisadas, k, ms):
    """`avisadas` con la frase `k` sonando ahora: las dos últimas veces de cada una, sin las de hace más de una hora."""
    quedan = {x: _de_la_hora(avisadas, x, ms) for x in avisadas}
    return {**{x: v for x, v in quedan.items() if v}, k: [*quedan.get(k, []), ms][-2:]}


def _cierre_logrado(prev, k, ms, estado):
    """El dueño oyó «cerrando», después «puede estar abierta», y ahora sí cerró (B5). Una vez por hora: clave «c»."""
    sono = _de_la_hora(prev["avisadas"], k, ms)
    abierta = _de_la_hora(prev["avisadas"], f"{k}a", ms)
    return bool(sono and abierta and abierta[-1] > sono[-1] and not _de_la_hora(prev["avisadas"], "c", ms)
                and _cerrada_por_sondas(estado) and estado["valvula"] in ("cerrada", "cerrando"))


def _repetida(prev, k, ms, estado):
    """¿La frase `k` ya sonó en la última hora y no dice nada nuevo?"""
    sono = _de_la_hora(prev["avisadas"], k, ms)
    if not sono:
        return False
    despues = [x for x, v in prev["avisadas"].items() if v[-1] > sono[-1]]
    if "a" in k:                                 # noticia solo si lo último que oyó el dueño es que el agua está cerrada
        return not any("a" not in x and x.split(":")[0] in _DICEN_CERRADA for x in despues)
    if _cerrada_por_sondas(estado) and not prev["cierre_sonado"]:
        return False                             # el aviso de ESTE cierre todavía no ha sonado
    if _cierre_logrado(prev, k, ms, estado):
        return False
    if k == "10" and estado["cerrada_por"] != "sondas" and not prev["diez_sonada"]:
        return False                             # un cierre sin causa conocida puede ser otro (la válvula abrió antes)
    return True                                  # una vez por hora y por frase, estricta: que suene otra no la reinicia


def _la_mas_grave_vista(vistas, estado):
    """Regla (i): de las causas de los últimos VISTA_S (`vistas`), la más prioritaria que no contradiga la casa ni la válvula de ahora."""
    cerrada = _casa_cerrada(estado)
    filas = [f for f in vistas if f != 11
             and not (f in (3, 5) and not cerrada) and not (f in (4, 6, 12) and cerrada)
             and not (f == 1 and not cerrada and not _cerrada_por_sondas(estado))
             and not (f in (2, 12) and _cerrada_por_sondas(estado))
             and not (f in (10, 13) and estado["valvula"] != "cerrada")]
    return min(filas, key=_GRAVEDAD.index, default=None)


def _oyo_abierta(prev, ms, estado):
    """Lo último que oyó el dueño es «puede estar abierta» y el cierre va: el «ya puedo leer» no espera (B10). Clave «c»."""
    ultimas = {k: _de_la_hora(prev["avisadas"], k, ms) for k in prev["avisadas"]}
    ultimas = {k: v[-1] for k, v in ultimas.items() if v and k != "c"}
    return bool(ultimas and "a" in max(ultimas, key=ultimas.get) and not _de_la_hora(prev["avisadas"], "c", ms)
                and _cerrada_por_sondas(estado) and estado["valvula"] in ("cerrada", "cerrando"))


def _toca_la_11(prev, ms):
    """¿Puede sonar otra vez la 11? Una por hora, y solo si después de la última el teléfono dijo otra cosa."""
    return not _de_la_hora(prev["avisadas"], "11", ms) and set(prev["avisadas"]) != {"11"}


def evaluar(estado, previo, ahora, tabla=None, mono=None, espera_buena=LECTURA_AVISO_S):
    """(salida, previo_nuevo). `salida` es None si no hay nada que decir ahora; si no, un dict
    {"id", "causa", "frase", "episodio", "t", "agua_abierta", "activas", "tapadas", "declarada", "callada", "sonda_avisada", "sonda"} con `id` = None y `frase` = "" cuando el episodio terminó.
    Toda salida se publica retenida. Si solo cambiaron las `activas`, las `tapadas` o `declarada`, sale en el acto con la frase y el `episodio` que ya
    estaban: no es una frase nueva, pero un reinicio dentro de la ventana no pierde la causa (U18-4).
    `previo` lo guarda en memoria quien llama y lo devuelve en la vuelta siguiente; llamar con un reloj.
    `ahora` = reloj de pared (para `episodio` y `t`); `mono` = time.monotonic() para la ventana (si falta, `ahora`)."""
    prev = {**_VACIO_PREVIO, **(previo or {})}
    if tabla is None:
        if not _TABLA:
            _TABLA.append(frases())
        tabla = _TABLA[0]
    reloj = ahora if mono is None else mono
    act = activas(estado)
    cambio = act != prev["activas"]
    prev["activas"] = act
    if estado["valvula"] == "cerrando":
        if prev["cerrando"] is None or reloj - prev["cerrando_visto"] > TOPE_S:
            prev["cerrando"] = reloj
        prev["cerrando_visto"] = reloj
    elif estado["valvula"] not in ("falla", "desconocida"):   # un reintento del mismo cierre, en 45 s, no empieza otra espera
        prev["cerrando"] = None
    vencida = prev["cerrando"] is not None and reloj - prev["cerrando"] >= TOPE_S
    prev["vistas"] = {**{f: t for f, t in prev["vistas"].items() if reloj - t <= VISTA_S}, **{f: reloj for f in causas(estado)}}
    if estado["adc"]:
        prev["lector_visto"] = reloj
    if prev["sembrar"]:                  # tras reiniciar el hub, la lista no se vacía mientras llegan los retenidos: vale VISTA_S
        prev["vistas"] = {**{f: reloj for f, x in tabla.items() if x.get("lista") in prev["tapadas"]}, **prev["vistas"]}
        prev["sembrar"] = False
    fila = causa(estado)
    if "sin_dato" in (estado["vis_vref"], estado["vis_lector"]):
        prev["sin_dato_desde"] = reloj if prev["sin_dato_desde"] is None else prev["sin_dato_desde"]
        if (prev["id"] == 11 and fila == 10 and estado["cerrada_por"] == "sondas" and not estado["vis_ciego"]
                and reloj - prev["sin_dato_desde"] < SIN_DATO_S):
            fila = 11
    else:
        prev["sin_dato_desde"] = None
    bien = fila == 11 or (fila is None and _leen_bien(estado))
    prev["lee_desde"] = None if not bien else reloj if prev["lee_desde"] is None else prev["lee_desde"]
    ab = _abierta(fila, estado, tabla, vencida)
    sale = "-"
    if (fila, ab) == (prev["id"], prev["abierta"]):       # nada nuevo; la ventana se olvida tras ESTABILIZACION_S sin cambios
        prev["candidato"] = "-"
        if prev["igual"] is None:
            prev["igual"] = reloj
        if reloj - prev["igual"] >= ESTABILIZACION_S:
            prev["t0"] = None
    else:
        prev["igual"] = None
        if prev["t0"] is None:
            prev["t0"] = reloj                            # primer cambio desde la última frase
        if (fila, ab) != prev["candidato"]:               # causa nueva: empieza la ventana de estabilización
            prev["candidato"], prev["desde"] = (fila, ab), reloj
        if ab is not None and reloj - prev["desde"] >= (LECTURA_S if fila == 11 else ESTABILIZACION_S):
            sale = fila
    if sale == "-" and prev["t0"] is not None and reloj - prev["t0"] >= TOPE_S:      # no se estabiliza (regla i)
        grave = _la_mas_grave_vista(prev["vistas"], estado)
        ab = _abierta(grave, estado, tabla, vencida)
        if grave is not None and ab is not None:          # el fin y la 11 nunca salen por el tope
            prev["t0"] = None
            if (grave, ab) != (prev["id"], prev["abierta"]):
                sale = grave
    ms = int(ahora * 1000)
    en_la_hora = prev["sonda_avisada"] > 0 and 0 <= ms - prev["sonda_avisada"] < SONDA_S * 1000
    sin = {k for k, v in estado["sondas"].items() if v in _SIN_LECTURA}
    if len(sin) == 1:
        prev["floja"] = [next(iter(sin)), reloj]
    elif not sin and prev["floja"] and reloj - prev["floja"][1] <= VISTA_S:
        sin = {prev["floja"][0]}         # parpadea y la frase sale cuando ya lee: sigue siendo esa sonda (M1)
    if estado["cerrada_por"] != "sondas":
        prev["cierre_sonado"] = False
    cierre_bat = estado["cerrada_por"] == "bateria" and estado["valvula"] in ("cerrada", "cerrando")
    corte = estado["bateria"] == "critica" and estado["red"] == "ausente"
    if not corte:
        prev["bat_sonada"] = False       # volvió la luz (o se repuso la batería): el próximo corte es otro
    if estado["cerrada_por"] != "bateria" or estado["valvula"] == "abierta":
        prev["bat_cierre_sonado"] = False
    if estado["valvula"] == "abierta":
        prev["diez_sonada"] = False
    if estado["valvula"] != "falla":
        prev["bat_falla_sonada"] = False
    # «puede estar abierta» suena al entrar en falla (M3); con la válvula vibrando, una vez por hora, clave «8a» (M4)
    bat_falla = estado["valvula"] == "falla" and not prev["bat_falla_sonada"] and not _de_la_hora(prev["avisadas"], "8a", ms)
    cierre_bat_nuevo = cierre_bat and not prev["bat_cierre_sonado"]
    # la 8: un cierre por batería suena siempre; un corte nuevo, como mucho una vez por hora (si falta, al cumplirse)
    bat_noticia = cierre_bat_nuevo or (corte and not prev["bat_sonada"] and not _de_la_hora(prev["avisadas"], "8", ms))
    if prev["callada"] and prev["id"] in _UNA_SONDA and sin - {prev["sonda"]}:     # ya no es solo la sonda floja
        prev["otra_desde"] = reloj if prev["otra_desde"] is None else prev["otra_desde"]
    else:
        prev["otra_desde"] = None
    k = clave(prev["id"], prev["abierta"], sin)
    if k in prev["avisadas"]:                    # la hora de la frase puesta manda sobre la de la sonda
        en_plazo = bool(_de_la_hora(prev["avisadas"], k, ms))
    else:
        en_plazo = en_la_hora
    otra = prev["otra_desde"] is not None and reloj - prev["otra_desde"] >= ESTABILIZACION_S
    if otra and k is not None and _repetida(prev, k, ms, estado):     # ahora es otra sonda, pero también se avisó ya
        otra, prev["otra_desde"] = False, None
        prev["sonda_avisada"], prev["sonda"] = prev["avisadas"][k][-1], next(iter(sin))
    recupera = fila == 11 and _oyo_abierta(prev, ms, estado)
    buena = fila == 11 and (not prev["cierre_sonado"] or recupera
                            or (reloj - prev["lee_desde"] >= espera_buena and _toca_la_11(prev, ms)))
    otra_vez = buena if prev["id"] == 11 else otra or not en_plazo
    if prev["id"] in _CIERRES and _cerrada_por_sondas(estado) and not prev["cierre_sonado"]:
        otra_vez = True                  # salió callada mientras cerraba: el aviso de ESTE cierre todavía no ha sonado (A1)
    if prev["id"] == 8:
        otra_vez = bat_noticia or bat_falla
        if sale == "-" and otra_vez and (fila, ab) == (8, prev["abierta"]):
            sale = 8                     # otro corte, o la válvula en falla, con la 8 todavía puesta
    if sale == "-" and prev["callada"] and otra_vez and (fila, ab) == (prev["id"], prev["abierta"]):
        sale = fila                      # sigue ahí al cumplirse la hora, o ya son otras sondas: ahora sí suena
    if (sale == "-" and fila is None and prev["id"] is None and bien and prev["falla_sonada"]
            and reloj - prev["lee_desde"] >= espera_buena and not _de_la_hora(prev["avisadas"], "11", ms)):
        prev["episodio"] = max(ms, (prev["episodio"] if prev["episodio"] < _EPISODIO_MAX else 0) + 1)
        prev["avisadas"], prev["sonda_avisada"], prev["sonda"] = {"11": [ms]}, 0, None      # comparte la hora con la 11
        prev["falla_sonada"], prev["aviso"], prev["callada"] = False, True, False
        prev["sonada"] = prev["episodio"]
        return _salida(prev, act, tabla, ahora), prev
    if sale == "-":
        antes, prev["tapadas"] = prev["tapadas"], _tapadas(prev, estado, tabla, reloj)
        cambio = cambio or prev["tapadas"] != antes
        dec = declarada(estado, prev["id"])
        cambio = cambio or dec != prev["declarada"]
        prev["declarada"] = dec
        return (_salida(prev, act, tabla, ahora) if cambio else None), prev
    # estrictamente creciente: nunca se repite. Un `episodio` retenido que no cabe en HA no se arrastra
    ultimo = prev["episodio"] if prev["episodio"] < _EPISODIO_MAX else 0
    ep = max(int(ahora * 1000), ultimo + 1)
    una = next(iter(sin)) if len(sin) == 1 else None
    vuelve = sale in _UNA_SONDA and prev["id"] in (None, 8, 10, 11) and una is not None and una == prev["sonda"]
    if sale == 13 and not prev["cierre_sonado"]:
        vuelve = False                   # el aviso de ESTE cierre todavía no ha sonado
    k = clave(sale, ab, sin)
    logrado = k is not None and _cierre_logrado(prev, k, ms, estado)     # antes de anotar que suena
    if sale == 11:
        prev["callada"] = not buena
    elif sale == 8:                      # al entrar en crítico o con un cierre nuevo por batería, no al reaparecer (A2)
        prev["callada"] = not (bat_noticia or (bat_falla and ab))
    else:
        prev["callada"] = (en_la_hora and vuelve) or (k is not None and _repetida(prev, k, ms, estado))
    if sale is not None and not prev["callada"]:
        cierre_nuevo = _cerrada_por_sondas(estado) and not prev["cierre_sonado"] and sale in _CIERRES
        if sale == 7 or cierre_nuevo or (sale == 8 and cierre_bat_nuevo):   # tras una fuga o un cierre nuevo, todo vuelve a ser noticia; la 11 conserva su hora
            once = _de_la_hora(prev["avisadas"], "11", ms)
            prev["avisadas"] = {**({"11": once} if once else {}), (str(sale) if sale in (7, 8) else k): [ms]}
        elif sale == 11:                 # tras «ya puedo leer», cualquier falla es noticia
            usada = [ms] if recupera else _de_la_hora(prev["avisadas"], "c", ms)
            prev["avisadas"], prev["sonda_avisada"], prev["sonda"] = {"11": [ms], **({"c": usada} if usada else {})}, 0, None
        elif k or sale == 8:             # la batería no borra la memoria de las otras
            prev["avisadas"] = anotar(prev["avisadas"], k or "8", ms)
    if not prev["callada"]:
        if logrado:
            prev["avisadas"] = anotar(prev["avisadas"], "c", ms)
        if sale == 8 and estado["valvula"] == "falla":
            prev["avisadas"] = anotar(prev["avisadas"], "8a", ms)
    if sale in _UNA_SONDA and not prev["callada"]:
        prev["sonda_avisada"], prev["sonda"] = ep, una
    if (sale in (1, 3, 5, 11, 13) and not prev["callada"] and estado["cerrada_por"] == "sondas"
            and estado["valvula"] in ("cerrada", "cerrando")):
        prev["cierre_sonado"] = True
    # cuándo sonó de verdad la frase que sale: HA la manda, aunque venga callada, si es más nueva que lo último que envió (M2)
    if not prev["callada"]:
        prev["sonada"] = ep if sale is not None else 0
    else:
        prev["sonada"] = max(prev["avisadas"].get(k or str(sale), [0])[-1], prev["sonda_avisada"] if vuelve else 0)
    if sale == 10 and not prev["callada"]:
        prev["diez_sonada"] = True
    if sale == 8 and not prev["callada"]:
        prev["bat_sonada"], prev["bat_cierre_sonado"] = True, prev["bat_cierre_sonado"] or cierre_bat
        prev["bat_falla_sonada"] = estado["valvula"] == "falla"
    prev["aviso"] = False
    if not prev["callada"] and (sale == 11 or sale in _FALLAS_DE_SONDAS):
        prev["falla_sonada"] = sale != 11
    prev["otra_desde"] = None
    if (sale, ab) != (prev["id"], prev["abierta"]):      # si solo vuelve a sonar la que estaba, la ventana sigue su cuenta
        prev.update({"candidato": "-", "t0": None, "igual": None})
        prev["desde_frase"] = ep         # «desde» de la tablet: cuándo se puso esta frase, no cuándo sonó (B1)
    prev.update({"id": sale, "abierta": ab, "episodio": ep})
    prev["tapadas"] = _tapadas(prev, estado, tabla, reloj)
    prev["declarada"] = declarada(estado, sale)
    return _salida(prev, act, tabla, ahora), prev
