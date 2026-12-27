"""A-45 · avisos del hub del cierre por consumo: `nivel_baja_sin_causa` (FR-VIG-11) y `consumo_nocturno`
(FR-VIG-12).

Solo biblioteca estándar: sin red ni hardware; todavía no está conectado a la Pi (como avisos_lectura.py). Se llama
cada minuto con el historial de señales y devuelve los avisos nuevos y el estado, que el que llama guarda tal cual
(solo números, textos y booleanos) y devuelve en la vuelta siguiente. Ninguno mueve la válvula ni la bomba.

Historial: muestras {"t": segundos epoch, "senal": nombre, "valor": ...} como en motor.py:
  nivel_cm                  `nivel.v`, solo con valido=true
  medidor_gal               `medidor.total_gal`
  casa_cerrada              bool (`config/state`)
  consumo_permitido_hasta   ver `avisos_lectura.muestra_consumo_permitido`
  evento                    el `tipo` de cada evento del nodo

Una misma causa, un solo aviso: lo que el nodo ya detectó (`consumo_anormal`, con corte o solo aviso) lo dice HA
(FR-VIG-13); el hub se calla si ese evento llegó dentro de la ventana que iba a avisar.

nivel_baja_sin_causa (FR-VIG-11): casa cerrada, sin periodo permitido, y el nivel sostenido baja ≥ 5 cm en 2 h.
  Cada punto es la mediana de 60 s; «sostenido» son dos puntos seguidos, para que un dato suelto (alto o bajo) no
  cuente. Solo entran medidas posteriores al cierre de la casa y al fin del último periodo permitido, y la última no
  puede tener más de 5 min. Un aviso por episodio: termina al abrir la casa o tras 24 h sin la condición.
consumo_nocturno (FR-VIG-12): casa abierta, entre las 00:00 y las 05:00 (hora de RD), el medidor sube durante más
  de 60 min sin un hueco mayor de 15 min. Lo que entra en un periodo permitido no cuenta. Un aviso por noche.
"""
import datetime
import os
import statistics
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import motor  # noqa: E402

RD = ZoneInfo("America/Santo_Domingo")
H, DIA = motor.H, motor.DIA
# Umbrales de fábrica; el hub los puede cambiar por casa (`ajustes`)
AJUSTES = {"baja_cm": 5.0, "ventana_s": 2 * H, "dato_viejo_s": 300, "episodio_fin_s": DIA,
           "noche_desde_h": 0, "noche_hasta_h": 5, "seguido_s": H, "hueco_s": 900}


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


def _seguido(historial, ahora, a):
    """Evidencia si de madrugada, con la casa abierta, lleva entrando agua más de `seguido_s`; None si no."""
    local = datetime.datetime.fromtimestamp(ahora, RD)
    if not a["noche_desde_h"] <= local.hour < a["noche_hasta_h"]:
        return None
    ini = local.replace(hour=a["noche_desde_h"], minute=0, second=0, microsecond=0).timestamp()
    casa, periodos = _casa(historial), _periodos(historial)
    previo, primero, ultimo, gal = None, None, None, 0.0
    for t, v in motor.serie(historial, "medidor_gal"):
        if t > ahora:
            break
        if not motor._es_numero(v):
            continue
        sube = previo is not None and v > previo
        delta, previo = (v - previo if sube else 0.0), v      # un contador que vuelve atrás solo cambia la base
        if not sube or t < ini or motor.valor_en(casa, t) is not False or _permitido(periodos, t):
            continue
        if ultimo is None or t - ultimo > a["hueco_s"]:
            primero, gal = t, 0.0
        ultimo, gal = t, gal + delta
    if ultimo is None or motor.valor_en(casa, ahora) is not False or ahora - ultimo > a["hueco_s"] \
            or ultimo - primero <= a["seguido_s"]:
        return None
    return {"minutos": int((ultimo - primero) // 60), "gal": round(gal, 1), "desde": primero,
            "noche": local.date().isoformat()}


def evaluar(historial, ahora, estado=None, ajustes=None):
    """(avisos, estado_nuevo). Un aviso es {aviso, t, evidencia}."""
    a = {**AJUSTES, **(ajustes or {})}
    estado = {k: dict(v) for k, v in (estado or {}).items()}
    avisos = []

    ep = estado.setdefault("nivel_baja_sin_causa", {"activo": False, "libre_desde": None})
    ev = _baja(historial, ahora, a)
    if motor.valor_en(_casa(historial), ahora) is False:
        ep["activo"], ep["libre_desde"] = False, None
    elif ev is not None:
        ep["libre_desde"] = None
        if not ep["activo"]:
            ep["activo"] = True                      # aunque lo haya dicho el nodo: el episodio ya está contado
            if not _nodo_ya_aviso(historial, ahora - a["ventana_s"], ahora):
                avisos.append({"aviso": "nivel_baja_sin_causa", "t": ahora, "evidencia": ev})
    elif ep["activo"]:
        if ep["libre_desde"] is None:
            ep["libre_desde"] = ahora
        if ahora - ep["libre_desde"] >= a["episodio_fin_s"]:
            ep["activo"], ep["libre_desde"] = False, None

    noche = estado.setdefault("consumo_nocturno", {"noche": None})
    ev = _seguido(historial, ahora, a)
    if ev is not None and ev["noche"] != noche["noche"]:
        noche["noche"] = ev["noche"]
        if not _nodo_ya_aviso(historial, ev["desde"], ahora):
            avisos.append({"aviso": "consumo_nocturno", "t": ahora, "evidencia": ev})
    return avisos, estado
