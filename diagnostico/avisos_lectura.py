"""A-05 · avisos de lectura del hub: `nivel_atascado` y `nivel_deriva` (FSD §13.1, FR-VIG-08).

Solo host y biblioteca estándar: sin red ni hardware. Lo llama el hub (avisos_hub.py) cada minuto con el
historial de señales y devuelve los avisos nuevos y el estado de los episodios, que el que llama guarda tal cual (un
dict con solo números, textos y booleanos) y devuelve en la vuelta siguiente.

Historial: lista de muestras {"t": segundos, "senal": nombre, "valor": ...} como en motor.py:
  nivel_cm, medidor_gal          lo que publica el nodo (`nivel` con valido=true, `medidor.total_gal`)
  casa_cerrada                 bool (evento `casa_cerrada`)
  bomba_permiso                "cortada" | "permitida" (`bomba/state`, campo `permiso`)
  consumo_permitido_hasta      fin (segundos, mismo reloj) de un periodo permitido de riego o relleno: una muestra
                               por evento `consumo_permitido`; ver `muestra_consumo_permitido`

Reglas (umbrales de fábrica de diagnostico/procedimientos/AGU-NIV-05 y AGU-NIV-06; el ajuste por casa es de la
configuración del hub, no del nodo):
  nivel_atascado  el nivel cambia ≤ 2 cm en 24 h mientras entran ≥ 50 gal, contando SOLO los tramos con
                  casa_cerrada=true o con el permiso de la bomba en `cortada` (decisión del propietario, 16-dic-2026:
                  con la casa abierta y la bomba permitida el flotador rellena a la par del gasto y el nivel
                  queda quieto sin falla) y FUERA de un periodo permitido de consumo (riego o relleno de la
                  piscina, `medidor/set`, con el margen `consumo_margen_min` de P32; A-07). Termina cuando la condición
                  falta 24 h seguidas.
  nivel_deriva    el nivel baja ≥ 0,5 cm por cada 24 h sin entrada, todas las semanas de los ÚLTIMOS 14 días
                  (ventana móvil), contando solo los tramos sin consumo de la casa (como nivel_atascado: casa
                  cerrada o bomba cortada, fuera de un periodo permitido; A-08) y con al menos 24 h así por
                  semana (una semana con menos no prueba nada). Termina cuando la condición falta 7 días seguidos; un episodio nuevo avisa
                  de nuevo. Un solo aviso por episodio.
Con menos historial que la ventana no avisa.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import motor  # noqa: E402
from esquema import cargar  # noqa: E402

H, DIA = motor.H, motor.DIA
# aviso → (procedimiento de donde salen los umbrales, parámetros del hub, fin del episodio en segundos)
AVISOS = {
    "nivel_atascado": ("AGU-NIV-05", {"solo_sin_consumo": True}, 24 * H),
    "nivel_deriva": ("AGU-NIV-06", {"ventana_dias": 14, "solo_sin_consumo": True, "horas_min_semana": 24}, 7 * DIA),
}


def muestra_consumo_permitido(t_evento, hasta_min):
    """Muestra del historial para un evento `consumo_permitido` recibido en `t_evento` (segundos): su fin es
    `t_evento + hasta_min × 60`; `hasta_min` ya incluye el margen de P32 (FR-MED-10)."""
    if isinstance(hasta_min, bool) or not isinstance(hasta_min, (int, float)) or not math.isfinite(hasta_min) \
            or not 0 <= hasta_min <= 4320 or not math.isfinite(t_evento):
        return None                      # evento raro (NaN, texto, negativo, más de 3 días): no cuenta
    return {"t": float(t_evento), "senal": "consumo_permitido_hasta", "valor": float(t_evento) + float(hasta_min) * 60.0}


def _detecciones(procedimientos=None):
    procs = procedimientos if procedimientos is not None else cargar()[0]
    por_codigo = {p["codigo"]: p for p in procs}
    return {aviso: {**por_codigo[cod]["deteccion"], **extra} for aviso, (cod, extra, _) in AVISOS.items()}


def condicion(historial, ahora, procedimientos=None, solo=None):
    """{aviso: evidencia o None}: si la condición de cada aviso (o de `solo` uno) se cumple AHORA (sin episodios)."""
    out = {}
    for aviso, det in _detecciones(procedimientos).items():
        if solo not in (None, aviso):
            continue
        r = motor._REGLAS[det["regla"]](historial, det, ahora)
        out[aviso] = r["evidencia"] if r else None
    return out


def evaluar(historial, ahora, estado=None, procedimientos=None, solo=None):
    """(avisos, estado_nuevo). Un aviso {aviso, t, evidencia} sale solo al empezar un episodio. `solo`: el nombre de un aviso,
    para que el hub llame a cada uno aparte (A-46)."""
    estado = {k: dict(v) for k, v in (estado or {}).items()}
    avisos = []
    for aviso, ev in condicion(historial, ahora, procedimientos, solo).items():
        ep = estado.setdefault(aviso, {"activo": False, "libre_desde": None})
        fin = AVISOS[aviso][2]
        if ev is not None:
            ep["libre_desde"] = None
            if not ep["activo"]:
                ep["activo"] = True
                avisos.append({"aviso": aviso, "t": ahora, "evidencia": ev})
        elif ep["activo"]:
            if ep["libre_desde"] is None:
                ep["libre_desde"] = ahora
            if ahora - ep["libre_desde"] >= fin:
                ep["activo"], ep["libre_desde"] = False, None
    return avisos, estado
