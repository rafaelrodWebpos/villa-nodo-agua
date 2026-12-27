"""A-45 · avisos del hub del cierre por consumo: `nivel_baja_sin_causa` (FR-VIG-11) y `consumo_nocturno`
(FR-VIG-12).

Solo biblioteca estándar: sin red ni hardware (como avisos_lectura.py). Lo llama el hub (avisos_hub.py) cada minuto
con el historial de señales y devuelve los avisos nuevos y el estado, que el que llama guarda tal cual
(solo números, textos y booleanos) y devuelve en la vuelta siguiente. Ninguno mueve la válvula ni la bomba.

Estado guardado dañado (una regla que no es un diccionario, sin una clave o con un valor de otro tipo): esa regla
empieza de cero y se registra con `logging`; cuesta, como mucho, un aviso repetido. Leer el archivo del disco (que no
abra o no sea JSON) es del que llama: también empieza con estado vacío y lo registra. El que llama guarda el estado en
cuanto sale un aviso, para no repetirlo al reiniciar.

Historial: muestras {"t": segundos epoch, "senal": nombre, "valor": ...} como en motor.py:
  nivel_cm                  `nivel.v`, solo con valido=true
  medidor_gal               `medidor.total_gal`
  casa_cerrada              bool (`config/state`)
  consumo_permitido_hasta   ver `avisos_lectura.muestra_consumo_permitido`
  evento                    el `tipo` de cada evento del nodo

Lo que el que llama tiene que conservar si recorta el historial (la casa pasa 4 días cerrada y estos estados solo se
publican al cambiar; si falta la última muestra, vale «no sé» y la regla se calla):
  - la última muestra de `casa_cerrada`, y de cualquier otro estado que solo se publica al cambiar, anterior al
    recorte, por vieja que sea;
  - los periodos de `consumo_permitido_hasta` vigentes y los que terminaron dentro de lo que queda del historial;
  - de lo demás (nivel, medidor, eventos), por lo menos `ventana_s` y lo que va desde las 00:00 de esa noche.

Una misma causa, un solo aviso: lo que el nodo ya detectó (`consumo_anormal`, con corte o solo aviso) lo dice HA
(FR-VIG-13); el hub se calla si ese evento llegó dentro de la ventana que iba a avisar. Si el nivel
sigue bajando cuando ese evento ya salió de la ventana, el hub sí avisa: el agua se sigue yendo.

nivel_baja_sin_causa (FR-VIG-11): casa cerrada, sin periodo permitido, y el nivel sostenido baja ≥ 5 cm en 2 h.
  Cada punto es la mediana de 60 s; «sostenido» son dos puntos seguidos, para que un dato suelto (alto o bajo) no
  cuente. Solo entran medidas posteriores al cierre de la casa y al fin del último periodo permitido, y la última no
  puede tener más de 5 min. Un aviso por episodio y un recordatorio cada 24 h mientras siga bajando;
  el episodio termina al abrir la casa o tras 24 h sin la condición.
consumo_nocturno (FR-VIG-12): casa abierta, entre las 00:00 y las 05:00 (hora de RD), el medidor sube durante más
  de 60 min sin un hueco mayor de 15 min. Lo que entra en un periodo permitido no cuenta. Un aviso por noche. Un cero
  suelto del contador no es entrada; un reinicio a cero de verdad sigue contando desde cero.
"""
import datetime
import logging
import os
import statistics
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import motor  # noqa: E402

RD = ZoneInfo("America/Santo_Domingo")
H, DIA = motor.H, motor.DIA
# Umbrales de fábrica; el hub los puede cambiar por casa (`ajustes`)
AJUSTES = {"baja_cm": 5.0, "ventana_s": 2 * H, "dato_viejo_s": 300, "episodio_fin_s": DIA, "recordatorio_s": DIA,
           "noche_desde_h": 0, "noche_hasta_h": 5, "seguido_s": H, "hueco_s": 900}


def _hora(v):
    return v is None or motor._es_numero(v)


# Por regla: estado inicial y lo que debe cumplir cada clave guardada (`avisado` puede faltar)
ESTADO = {
    "nivel_baja_sin_causa": ({"activo": False, "libre_desde": None, "avisado": None},
                             {"activo": lambda v: isinstance(v, bool), "libre_desde": _hora, "avisado": _hora}),
    "consumo_nocturno": ({"noche": None}, {"noche": lambda v: v is None or isinstance(v, str)}),
}


def _cargar(estado, reglas):
    """El estado guardado de `reglas`, comprobado: lo dañado se cambia por el inicial y se registra. Lo de las demás
    reglas pasa como está."""
    if estado is not None and not isinstance(estado, dict):
        logging.warning("avisos_consumo_hub: estado guardado dañado (%r); empieza vacío", estado)
        estado = None
    out = dict(estado or {})
    for regla in reglas:
        inicial, claves = ESTADO[regla]
        guardado = (estado or {}).get(regla, inicial)
        if isinstance(guardado, dict):
            guardado = {**({"avisado": None} if "avisado" in claves else {}), **guardado}
        if not isinstance(guardado, dict) or not all(k in guardado and ok(guardado[k]) for k, ok in claves.items()):
            logging.warning("avisos_consumo_hub: estado guardado de %s dañado (%r); empieza vacío", regla, guardado)
            guardado = inicial
        out[regla] = dict(guardado)
    return out


def _verdad(v):
    return v.strip().lower() in ("true", "on") if isinstance(v, str) else v is True


def _casa(historial):
    return [(t, _verdad(v)) for t, v in motor.serie(historial, "casa_cerrada")]


def _periodos(historial):
    """[(desde, fin)] de los periodos permitidos declarados."""
    return [(t, v) for t, v in motor.serie(historial, "consumo_permitido_hasta") if motor._es_numero(v)]


def _permitido(periodos, t):
    return any(a <= t < b for a, b in periodos)


def _nodo_ya_aviso(historial, desde, ahora):
    return any(v == "consumo_anormal" and desde <= t <= ahora for t, v in motor.serie(historial, "evento"))


def _baja(historial, ahora, a):
    """Evidencia si el nivel sostenido bajó lo bastante; None si no, o si no hay con qué saberlo."""
    casa = _casa(historial)
    if motor.valor_en(casa, ahora) is not True:
        return None
    desde = ahora - a["ventana_s"]
    cerrada_desde = None
    for t, v in casa:
        if t <= ahora:
            cerrada_desde = (cerrada_desde if cerrada_desde is not None else t) if v else None
    periodos = _periodos(historial)
    if _permitido(periodos, ahora):
        return None
    desde = max([desde, cerrada_desde] + [b for _, b in periodos if b <= ahora])
    minutos = {}
    for t, v in motor.serie(historial, "nivel_cm"):
        if desde <= t <= ahora and motor._es_numero(v):
            minutos.setdefault(int(t // 60), []).append((t, v))
    puntos = [(m[-1][0], statistics.median(v for _, v in m)) for _, m in sorted(minutos.items())]
    if len(puntos) < 4 or ahora - puntos[-1][0] > a["dato_viejo_s"]:
        return None
    # referencia: el punto sostenido más alto de antes de los dos últimos
    antes = max(min(x, y) for (_, x), (_, y) in zip(puntos[:-2], puntos[1:-2]))
    ahora_cm = max(puntos[-2][1], puntos[-1][1])
    if antes - ahora_cm < a["baja_cm"]:
        return None
    return {"baja_cm": round(antes - ahora_cm, 1), "nivel_cm": round(ahora_cm, 1)}


def _entradas(historial):
    """[(t, galones)] de cada subida del medidor. Si baja, la cuenta sigue desde el valor nuevo (reinicio a cero); si
    después vuelve a donde estaba, la bajada era una lectura suelta y solo cuenta lo que pasa del valor de antes."""
    out, previo, antes = [], None, []                 # antes: valores de los que bajó, de mayor a menor
    for t, v in motor.serie(historial, "medidor_gal"):
        if not motor._es_numero(v) or (previo is None and v <= 0):      # un cero al empezar no sirve de base
            continue
        base = previo
        if previo is not None and v < previo:
            antes.append(previo)
        while antes and v >= antes[-1]:
            base = antes.pop()
        if base is not None and v > base:
            out.append((t, v - base))
        previo = v
    return out


def _seguido(historial, ahora, a):
    """Evidencia si de madrugada, con la casa abierta, lleva entrando agua más de `seguido_s`; None si no."""
    local = datetime.datetime.fromtimestamp(ahora, RD)
    if not a["noche_desde_h"] <= local.hour < a["noche_hasta_h"]:
        return None
    ini = local.replace(hour=a["noche_desde_h"], minute=0, second=0, microsecond=0).timestamp()
    casa, periodos = _casa(historial), _periodos(historial)
    primero, ultimo, gal = None, None, 0.0
    for t, delta in _entradas(historial):
        if t > ahora:
            break
        if t < ini or motor.valor_en(casa, t) is not False or _permitido(periodos, t):
            continue
        if ultimo is None or t - ultimo > a["hueco_s"]:
            primero, gal = t, 0.0
        ultimo, gal = t, gal + delta
    if ultimo is None or motor.valor_en(casa, ahora) is not False or ahora - ultimo > a["hueco_s"] \
            or ultimo - primero <= a["seguido_s"]:
        return None
    return {"minutos": int((ultimo - primero) // 60), "gal": round(gal, 1), "desde": primero,
            "noche": local.date().isoformat()}


def _evaluar_baja(historial, ahora, estado, a):
    """Lleva el episodio en `estado`; devuelve la evidencia si toca avisar, None si no."""
    ep = estado["nivel_baja_sin_causa"]
    ev = _baja(historial, ahora, a)
    if motor.valor_en(_casa(historial), ahora) is False:
        ep["activo"], ep["libre_desde"] = False, None
    elif ev is not None:
        ep["libre_desde"] = None
        # `abs`: un aviso dado con el reloj adelantado queda «en el futuro» y no debe callar los siguientes; un salto
        # pequeño hacia atrás tampoco lo repite
        toca = not ep["activo"] or ep["avisado"] is None or abs(ahora - ep["avisado"]) >= a["recordatorio_s"]
        # El episodio solo cuenta como avisado si el aviso sale: si el nodo ya habló, se vuelve a mirar cada minuto
        if toca and not _nodo_ya_aviso(historial, ahora - a["ventana_s"], ahora):
            ep["activo"], ep["avisado"] = True, ahora
            return ev
    elif ep["activo"]:
        if ep["libre_desde"] is None:
            ep["libre_desde"] = ahora
        if ahora - ep["libre_desde"] >= a["episodio_fin_s"]:
            ep["activo"], ep["libre_desde"] = False, None
    return None


def _evaluar_noche(historial, ahora, estado, a):
    """Lo mismo para `consumo_nocturno`: una vez por noche."""
    noche = estado["consumo_nocturno"]
    ev = _seguido(historial, ahora, a)
    if ev is not None and ev["noche"] != noche["noche"]:
        noche["noche"] = ev["noche"]
        if not _nodo_ya_aviso(historial, ev["desde"], ahora):
            return ev
    return None


def evaluar(historial, ahora, estado=None, ajustes=None, solo=None):
    """(avisos, estado_nuevo). Un aviso es {aviso, t, evidencia}. `solo`: evalúa nada más esa regla (el hub las llama
    aparte, para que una que falle no tumbe la otra)."""
    a = {**AJUSTES, **(ajustes or {})}
    estado = _cargar(estado, [r for r in ESTADO if solo in (None, r)])
    avisos = []
    for aviso, regla in (("nivel_baja_sin_causa", _evaluar_baja), ("consumo_nocturno", _evaluar_noche)):
        if solo in (None, aviso):
            ev = regla(historial, ahora, estado, a)
            if ev is not None:
                avisos.append({"aviso": aviso, "t": ahora, "evidencia": ev})
    return avisos, estado
