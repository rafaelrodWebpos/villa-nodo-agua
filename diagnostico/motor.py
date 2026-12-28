"""Motor de reglas del diagnóstico guiado A-34 (fase F1).

Local y sin internet: solo la biblioteca estándar de Python. Corre en la Pi del hub (y, por ahora,
en este repo; más adelante se muda al repo del hub). Los procedimientos llegan ya cargados como
diccionarios (los YAML de diagnostico/procedimientos/, ver esquema.py): el motor no lee archivos.

Historial de señales: lista de muestras {"t": segundos, "senal": nombre, "valor": ...}. Una muestra
vale desde su t hasta la muestra siguiente de la misma señal (o hasta `ahora`). Señales del
nodo-agua que usan los procedimientos de nivel:

  nivel_ma    corriente del lazo en mA (float) o "invalido" si el nodo dice valido=false sin la mA
  nivel_cm    nivel en cm (float), solo con lectura válida
  medidor_gal   total acumulado del medidor DAE en galones (float)
  adc_0x4a    "ok" | "falla" (`visibilidad.lector`; sin él, el evento falla_adc con ads 0x4a)
  lluvia, red contexto opcional para la intermitencia (bool / "presente" | "ausente")

Clasifica:
  tipo     falta | sobra | fuera_rango | atascada   (lo dice el procedimiento)
  patron   fija | intermitente | deriva             (lo calcula el motor con el historial)
"""
import bisect
import math

H = 3600.0
DIA = 86400.0

TIPOS = ("falta", "sobra", "fuera_rango", "atascada")
PATRONES = ("fija", "intermitente", "deriva")
REGLAS = {   # regla → parámetros obligatorios de `deteccion`
    "umbral": ("senal", "duracion_s"),
    "estado": ("senal", "valor", "duracion_s"),
    "atascada": ("senal", "contra", "ventana_h", "cambio_max_cm", "consumo_min_gal"),
    "deriva": ("senal", "contra", "dias_min", "caida_min_cm_dia", "consumo_max_gal"),
}
INTERMITENTE_FABRICA = {"cambios_por_hora": 3, "episodios_min": 2, "ventana_h": 24}


# --------------------------------------------------------------------------- historial
def serie(historial, senal):
    """[(t, valor)] de una señal, ordenada por t."""
    return sorted(((float(m["t"]), m["valor"]) for m in historial if m["senal"] == senal),
                  key=lambda x: x[0])


def valor_en(s, t):
    """Valor de la serie `s` vigente en t (la última muestra con t_i ≤ t), o None."""
    i = bisect.bisect_right(s, t, key=lambda x: x[0])      # la serie viene ordenada por t
    return s[i - 1][1] if i else None


def tramos(s, cond, ahora):
    """[(t_ini, t_fin, cumple)] con valor constante de cond(valor) (muestra = escalón)."""
    out = []
    for i, (t, v) in enumerate(s):
        fin = s[i + 1][0] if i + 1 < len(s) else ahora
        c = bool(cond(v))
        if out and out[-1][2] == c:
            out[-1] = (out[-1][0], fin, c)
        else:
            out.append((t, fin, c))
    return out


def episodios(s, cond, duracion_s, ahora):
    """Episodios confirmados: la condición se cumple seguida ≥ duracion_s.
    Devuelve [(t_ini, t_fin, activo)] con activo=True si sigue al final del historial."""
    eps = []
    for t0, t1, c in tramos(s, cond, ahora):
        if c and t1 - t0 >= duracion_s:
            eps.append((t0, t1, t1 >= ahora and s and s[-1][0] <= ahora and cond(s[-1][1])))
    return eps


def cambios(s, cond):
    """Instantes en que cond(valor) cambia entre muestras seguidas (válido ↔ inválido)."""
    out, prev = [], None
    for t, v in s:
        c = bool(cond(v))
        if prev is not None and c != prev:
            out.append(t)
        prev = c
    return out


def max_cambios_en_una_hora(ts):
    mx, j = 0, 0
    for i in range(len(ts)):
        while ts[i] - ts[j] > H:
            j += 1
        mx = max(mx, i - j + 1)
    return mx


def patron_de(s, cond, duracion_s, ahora, inter):
    """fija | intermitente | None, con su evidencia."""
    ini = ahora - float(inter["ventana_h"]) * H
    eps = [e for e in episodios(s, cond, duracion_s, ahora) if e[1] >= ini]
    cam = [t for t in cambios(s, cond) if t >= ini]
    mx = max_cambios_en_una_hora(cam)
    ev = {"episodios": len(eps), "cambios": len(cam), "max_cambios_hora": mx}
    if mx > inter["cambios_por_hora"] or len(eps) >= inter["episodios_min"]:
        return "intermitente", eps, ev
    if eps and eps[-1][2]:
        return "fija", eps, ev
    return None, eps, ev


def contexto(historial, eps):
    """Fracción de episodios que empezaron con lluvia o sin red (pista de humedad o de corte)."""
    out = {}
    for senal, activo in (("lluvia", lambda v: v is True), ("red", lambda v: v == "ausente")):
        s = serie(historial, senal)
        if s and eps:
            n = sum(1 for e in eps if activo(valor_en(s, e[0])))
            out[senal] = round(n / len(eps), 2)
    return out


# --------------------------------------------------------------------------- reglas
def _cond_umbral(det):
    bajo, alto = det.get("bajo"), det.get("alto")
    inval = det.get("invalido_cuenta", False)

    def cond(v):
        if v == "invalido":
            return inval
        if v is None:
            return False
        return (bajo is not None and v < bajo) or (alto is not None and v > alto)
    return cond


def _regla_umbral(historial, det, ahora):
    s = serie(historial, det["senal"])
    cond = _cond_umbral(det)
    inter = {**INTERMITENTE_FABRICA, **det.get("intermitente", {})}
    patron, eps, ev = patron_de(s, cond, float(det["duracion_s"]), ahora, inter)
    if not patron:
        return None
    ultimo = next((v for t, v in reversed(s) if cond(v)), None)
    ev["valor"] = ultimo
    ev["contexto"] = contexto(historial, eps)
    return {"patron": patron, "desde": eps[0][0] if eps else None, "evidencia": ev,
            "sin_valor": ultimo == "invalido"}


def _regla_estado(historial, det, ahora):
    s = serie(historial, det["senal"])
    cond = (lambda v: v == det["valor"])
    inter = {**INTERMITENTE_FABRICA, **det.get("intermitente", {})}
    patron, eps, ev = patron_de(s, cond, float(det["duracion_s"]), ahora, inter)
    if not patron:
        return None
    ev["contexto"] = contexto(historial, eps)
    return {"patron": patron, "desde": eps[0][0] if eps else None, "evidencia": ev}


def _es_numero(v):
    """Número finito (no bool, ni NaN ni inf: el json de Python acepta NaN)."""
    try:
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    except OverflowError:                       # un entero de cientos de cifras no cabe en un float
        return False


def _series_consumo(historial):
    """Las tres series del filtro de tramos, armadas UNA vez (con muestras cada minuto, armarlas en cada
    corte haría la evaluación cuadrática): casa_cerrada, bomba_permiso y, de `consumo_permitido_hasta`
    (fin en segundos del periodo permitido de riego o relleno, con el margen de P32: una muestra por evento
    `consumo_permitido`, fin = hora del evento + hasta_min × 60, que ya incluye el margen), el mayor fin visto
    hasta cada evento (un periodo solo se alarga)."""
    mayor, pp = None, []
    for ti, v in serie(historial, "consumo_permitido_hasta"):
        if _es_numero(v):
            mayor = v if mayor is None else max(mayor, v)
            pp.append((ti, mayor))
    return {"cc": serie(historial, "casa_cerrada"), "bp": serie(historial, "bomba_permiso"), "pp": pp}


def _sin_consumo_en(ss, t):
    """True si en t la casa no pudo estar gastando agua de la cisterna: `casa_cerrada` en true o el permiso de
    la bomba en `cortada` (decisión del propietario, 16-dic-2026), y fuera de un periodo permitido de consumo
    (riego o relleno de la piscina: la boya rellena la cisterna durante y después, y el nivel queda quieto sin
    falla; A-07). Una señal que falta cuenta como que no."""
    cc = valor_en(ss["cc"], t)
    bp = valor_en(ss["bp"], t)
    if isinstance(cc, str):                          # HA lo da como texto: «true», «on»
        cc = cc.strip().lower() in ("true", "on")
    fin = valor_en(ss["pp"], t)
    return (cc is True or bp == "cortada") and not (fin is not None and t < fin)


def _sin_consumo(historial, t):
    return _sin_consumo_en(_series_consumo(historial), t)


def _tramos_sin_consumo(historial, ini, fin):
    """[(a, b)] dentro de [ini, fin] donde `_sin_consumo` se cumple, cortando en cada cambio de las dos señales, en cada evento
    `consumo_permitido` y en cada fin de periodo."""
    ss = _series_consumo(historial)
    cortes = sorted({ini, fin} | {t for sen in ("cc", "bp", "pp") for t, _ in ss[sen] if ini < t < fin}
                    | {v for _, v in ss["pp"] if ini < v < fin})
    out = []
    for a, b in zip(cortes, cortes[1:]):
        if _sin_consumo_en(ss, a):
            if out and out[-1][1] == a:
                out[-1] = (out[-1][0], b)
            else:
                out.append((a, b))
    return out


def _regla_atascada_sin_consumo(historial, det, ahora):
    """Como `atascada`, pero solo cuenta los tramos sin consumo de la casa (casa_cerrada o bomba cortada): ahí,
    si entran galones y el nivel no se mueve, el sensor está atascado. Con la casa abierta y la bomba permitida el
    nivel puede quedar quieto porque entra lo mismo que se gasta (el flotador rellena a la par). La entrada y el
    movimiento del nivel se suman tramo por tramo; el movimiento de un tramo es su máximo menos su mínimo."""
    ini = ahora - float(det["ventana_h"]) * H
    niv = serie(historial, det["senal"])
    med = serie(historial, det["contra"])
    if not niv or not med or niv[0][0] > ini or med[0][0] > ini:
        return None                                  # sin historial que cubra la ventana
    cambio = consumo = 0.0
    horas = 0.0
    for a, b in _tramos_sin_consumo(historial, ini, ahora):
        vals = [v for t, v in niv if a <= t <= b and isinstance(v, (int, float))]
        if len(vals) < max(1, int((b - a) // H)):
            continue                                 # sin lecturas válidas del nivel en el tramo (≥ 1 por hora): no cuenta
        v0 = valor_en(niv, a)
        if isinstance(v0, (int, float)):
            vals.append(v0)
        m0, m1 = valor_en(med, a), valor_en(med, b)
        if m0 is None or m1 is None:
            continue                                 # tramo sin datos: no cuenta
        cambio += max(vals) - min(vals)
        consumo += m1 - m0
        horas += (b - a) / H
    if horas and cambio <= det["cambio_max_cm"] and consumo >= det["consumo_min_gal"]:
        return {"patron": "fija", "desde": ini,
                "evidencia": {"cambio_cm": round(cambio, 2), "entrada_gal": round(consumo, 1),
                              "horas_sin_consumo": round(horas, 1), "ventana_h": det["ventana_h"]}}
    return None


def _regla_atascada(historial, det, ahora):
    if det.get("solo_sin_consumo"):
        return _regla_atascada_sin_consumo(historial, det, ahora)
    ini = ahora - float(det["ventana_h"]) * H
    niv = serie(historial, det["senal"])
    med = serie(historial, det["contra"])
    if not niv or not med or niv[0][0] > ini or med[0][0] > ini:
        return None                                  # sin historial que cubra la ventana
    vals = [v for t, v in niv if t >= ini and isinstance(v, (int, float))]
    v0 = valor_en(niv, ini)
    if isinstance(v0, (int, float)):
        vals.append(v0)
    m0, m1 = valor_en(med, ini), valor_en(med, ahora)
    if not vals or m0 is None or m1 is None:
        return None
    cambio, consumo = max(vals) - min(vals), m1 - m0
    if cambio <= det["cambio_max_cm"] and consumo >= det["consumo_min_gal"]:
        return {"patron": "fija", "desde": ini,
                "evidencia": {"cambio_cm": round(cambio, 2), "consumo_gal": round(consumo, 2),
                              "ventana_h": det["ventana_h"]}}
    return None


def _regla_deriva(historial, det, ahora):
    """Caída del nivel sin consumo, semana tras semana. Cada par de muestras seguidas de nivel en el
    que el medidor no avanzó más de consumo_max_gal y el nivel no subió más de subida_max_cm (un
    llenado) aporta su diferencia con signo a la semana de la segunda muestra: dentro de un tramo la
    suma se telescopa y el ruido de la sonda se cancela. La tasa es en cm por cada 24 h sin consumo.
    Hay deriva si TODAS las semanas completas (semana_dias, 7 de fábrica) pasan caida_min_cm_dia.
    Con `solo_sin_consumo` (hub, A-08) solo cuentan los pares dentro de un tramo sin consumo de la casa
    (`_tramos_sin_consumo`): casa cerrada o bomba cortada, y fuera de un periodo permitido; y cada semana
    necesita al menos `horas_min_semana` horas así (una hora suelta, llevada a 24 h, amplificaría el ruido)."""
    niv = [(t, v) for t, v in serie(historial, det["senal"]) if isinstance(v, (int, float))]
    med = serie(historial, det["contra"])
    if len(niv) < 2 or not med:
        return None
    t_ini = niv[0][0]
    dias = (ahora - t_ini) / DIA
    if dias < det["dias_min"]:
        return None
    if det.get("ventana_dias"):          # ventana móvil (hub, FR-VIG-08): solo los últimos N días, contados hacia atrás
        if dias < float(det["ventana_dias"]):
            return None                  # sin historial que cubra la ventana
        t_ini = ahora - float(det["ventana_dias"]) * DIA
        dias = float(det["ventana_dias"])
    tol = float(det["consumo_max_gal"])
    subida = float(det.get("subida_max_cm", 1.0))
    semana = float(det.get("semana_dias", 7)) * DIA          # el banco la acorta (ajustes)
    semanas = {}
    tramos = _tramos_sin_consumo(historial, t_ini, ahora) if det.get("solo_sin_consumo") else None
    for a, b in zip(niv, niv[1:]):
        if tramos is not None and not any(ta <= a[0] and b[0] <= tb for ta, tb in tramos):
            continue                     # el par no cae entero en un tramo sin consumo de la casa (A-08): no cuenta
        if a[0] < t_ini:
            continue                     # el par que cruza el inicio de la ventana móvil no cuenta (con hueco largo mezclaría días de antes)
        ma, mb = valor_en(med, a[0]), valor_en(med, b[0])
        if ma is None or mb is None or mb - ma > tol or b[1] - a[1] > subida:
            continue
        k = int((b[0] - t_ini) // semana)
        c, h = semanas.get(k, (0.0, 0.0))
        semanas[k] = (c + a[1] - b[1], h + (b[0] - a[0]) / H)
    completas = list(range(int((ahora - t_ini) // semana)))
    if not completas:
        return None
    tasas = []
    for k in completas:
        c, h = semanas.get(k, (0.0, 0.0))
        # con `horas_min_semana` (hub, A-08) una semana con menos horas sin consumo no prueba nada: cuenta como sin caída
        tasas.append(c / h * 24 if h and h >= float(det.get("horas_min_semana", 0)) else 0.0)
    if min(tasas) >= det["caida_min_cm_dia"]:
        return {"patron": "deriva", "desde": t_ini,
                "evidencia": {"cm_dia_por_semana": [round(x, 2) for x in tasas], "dias": round(dias, 1)}}
    return None


_REGLAS = {"umbral": _regla_umbral, "estado": _regla_estado,
           "atascada": _regla_atascada, "deriva": _regla_deriva}


# --------------------------------------------------------------------------- diagnóstico
def _clave(det):
    """Procedimientos con la misma detección (p. ej. AGU-NIV-01 fija y AGU-NIV-02 intermitente)
    se evalúan una sola vez y se reparten por patrón."""
    return tuple(sorted((k, repr(v)) for k, v in det.items()
                        if k not in ("prevalece_sobre", "alternativas_sin_valor")))


def diagnosticar(historial, procedimientos, ahora=None):
    """Lista de diagnósticos, en el orden de los procedimientos. Cada uno:
    {codigo, tipo, patron, desde, evidencia, causas, primer_paso, alternativas}."""
    if ahora is None:
        ahora = max((float(m["t"]) for m in historial), default=0.0)
    grupos = {}
    for p in procedimientos:
        grupos.setdefault(_clave(p["deteccion"]), []).append(p)
    hallados = []
    for grupo in grupos.values():
        det = grupo[0]["deteccion"]
        r = _REGLAS[det["regla"]](historial, det, ahora)
        if not r:
            continue
        p = next((x for x in grupo if x["patron"] == r["patron"]), grupo[0])
        hallados.append((p, r))
    quitar = {c for p, _ in hallados for c in p["deteccion"].get("prevalece_sobre", [])}
    out = []
    for p, r in hallados:
        if p["codigo"] in quitar:
            continue
        out.append({
            "codigo": p["codigo"], "nodo": p["nodo"], "sintoma": p["sintoma"],
            "tipo": p["tipo"], "patron": r["patron"], "modo": p["modo"],
            "desde": r["desde"], "evidencia": r["evidencia"],
            "causas": [c["id"] for c in p["causas"]],
            "primer_paso": p["pasos"][0]["id"],
            "alternativas": p["deteccion"].get("alternativas_sin_valor", []) if r.get("sin_valor") else [],
        })
    orden = {p["codigo"]: i for i, p in enumerate(procedimientos)}
    return sorted(out, key=lambda d: orden[d["codigo"]])


# --------------------------------------------------------------------------- MQTT → historial
def desde_mqtt(mensajes, rango_cm):
    """Historial a partir de mensajes del nodo-agua: [{"t", "topic" (sufijo o completo), "payload"}].
    `nivel` válido da nivel_cm y la mA (4 + 16 × cm / rango); sin validez da "invalido", salvo que
    el mensaje traiga `ma` (pendiente en el FSD). adc_0x4a sale de `visibilidad.lector` (`falla`/`ok`),
    que cambia en cada caída del convertidor; el evento `falla_adc` no se repite si va y viene (P59).
    Sin `visibilidad` (historial de un firmware anterior): el evento pone falla y el siguiente `nivel`
    válido lo devuelve a ok. `medidor.total_gal` (galones) da medidor_gal."""
    h, adc_falla = [], False
    con_lector = any(m["topic"].rsplit("/", 1)[-1] == "visibilidad" and m["payload"].get("lector") in ("ok", "falla")
                     for m in mensajes)
    for m in sorted(mensajes, key=lambda x: x["t"]):
        t, top, p = float(m["t"]), m["topic"].rsplit("/", 1)[-1], m["payload"]
        if top == "nivel":
            if p.get("valido"):
                h.append({"t": t, "senal": "nivel_cm", "valor": float(p["v"])})
                ma = p.get("ma", 4.0 + 16.0 * float(p["v"]) / float(rango_cm))
                h.append({"t": t, "senal": "nivel_ma", "valor": float(ma)})
                if adc_falla and not con_lector:
                    h.append({"t": t, "senal": "adc_0x4a", "valor": "ok"})
                    adc_falla = False
            else:
                h.append({"t": t, "senal": "nivel_ma",
                          "valor": float(p["ma"]) if "ma" in p else "invalido"})
        elif top == "visibilidad" and p.get("lector") in ("ok", "falla"):
            h.append({"t": t, "senal": "adc_0x4a", "valor": p["lector"]})
        elif top == "evento" and p.get("tipo") == "falla_adc" and str(p.get("ads", "")).lower() == "0x4a":
            h.append({"t": t, "senal": "adc_0x4a", "valor": "falla"})
            adc_falla = True
        elif top == "medidor" and ("total_gal" in p or "total_l" in p):
            # P-07: el contrato trae galones; un historial viejo (antes de P-07) traía la unidad anterior en `total_l`
            gal = float(p["total_gal"]) if "total_gal" in p else float(p["total_l"]) / 3.78541
            h.append({"t": t, "senal": "medidor_gal", "valor": gal})
    return h


# --------------------------------------------------------------------------- guía paso a paso
class Guia:
    """Recorre un procedimiento con respuestas Sí/No (o con una medición que se compara con
    `esperado`). Al final, `informe()` es lo que se guarda en la caja negra (A-32)."""

    def __init__(self, procedimiento):
        self.p = procedimiento
        self.pasos = {x["id"]: x for x in procedimiento["pasos"]}
        self.actual = procedimiento["pasos"][0]["id"]
        self.hechos = []
        self.resultado = None       # {"causa", "remedio"} | {"procedimiento"} | {"cierre": True}

    @property
    def paso(self):
        return self.pasos.get(self.actual) if self.actual is not None else None

    def responder(self, si=None, medicion=None, breaker_apagado=False):
        x = self.paso
        if x is None:
            raise RuntimeError("el procedimiento ya terminó")
        if x.get("confirmar_breaker") and not breaker_apagado:
            raise PermissionError("paso solo técnico: confirma el breaker apagado antes")
        if medicion is not None and "esperado" in x:
            e = x["esperado"]
            si = e["min"] <= medicion <= e["max"]
        if si is None:
            raise ValueError("falta la respuesta (si) o la medición")
        self.hechos.append({"paso": x["id"], "si": bool(si), "medicion": medicion})
        salida = x["si"] if si else x["no"]
        if isinstance(salida, int):
            self.actual = salida
            return self.paso
        self.actual = None
        if "procedimiento" in salida:
            self.resultado = {"procedimiento": salida["procedimiento"]}
        else:
            self.resultado = {"causa": salida["causa"], "remedio": salida.get("remedio", "")}
        return None

    def informe(self):
        return {"codigo": self.p["codigo"], "tipo": self.p["tipo"], "pasos": self.hechos,
                "resultado": self.resultado, "cierre": self.p["cierre"]}
