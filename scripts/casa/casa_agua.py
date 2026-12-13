#!/usr/bin/env python3
"""Valida la sección `nodo_agua` del archivo de una casa (casa/casa.ejemplo.yaml) contra los rangos
del firmware y saca lo que hay que poner en el portal y los `config/set` (§16). No cambia el
firmware: los rangos de config/set se leen de components/configuracion/configuracion.c y los del
portal son los de components/portal/portal_nodo.c (tests/host/test_casa_agua.py comprueba que
coinciden). Salida sin secretos: el archivo de la casa no lleva claves de Wi-Fi ni de MQTT."""
import json
import pathlib
import re
import sys

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
ID = re.compile(r"^[a-z0-9_-]{1,32}$")          # id_ok() de portal_validar.c
N_SONDAS = 8
PORTAL = {                                       # portal_nodo.c: (tipo, mín, máx)
    "rango_transductor_cm": (int, 50, 1000),
    "altura_util_cm": (int, 50, 1000),
    "i_marcha_a": (float, 0.2, 10.0),
}
I_SECO = (0.2, 20.0)
REARME_MARGEN = 10                               # nivel_rearme_pct ≥ nivel_critico_pct + 10
# Esquema de zonas de la casa (villa-nodo-tablero config/esquema/zonas.yaml, FSD del tablero §29.1):
# tipo de lista cerrada → clase por defecto; la clase puede ir explícita.
TIPOS = {"dormitorio_principal": "privada", "dormitorio": "restringida", "oficina": "privada",
         "tecnico": "privada", "servicio": "restringida", "comun": "comun", "bienestar": "restringida",
         "exterior": "exterior"}
CLASES = {"privada", "restringida", "comun", "exterior"}


DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]   # weekday() de Python
VENTANA_FABRICA = {"semana": 1, "dia": "sabado", "inicio": "08:00", "duracion_min": 120}   # P41
HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def ventana(casa):
    """La ventana de mantenimiento de la casa (P41): la de `nodo_agua.mantenimiento` o la de fábrica."""
    return {**VENTANA_FABRICA, **(casa.get("nodo_agua", {}).get("mantenimiento") or {})}


def periodo_max_dias(v, desde=2027, anios=8):
    """Días del periodo más largo entre dos ventanas seguidas (P41: el `ejercicio_dias` que fija HA)."""
    import datetime
    d = DIAS.index(v["dia"])
    fechas = []
    for a in range(desde, desde + anios):
        for m in range(1, 13):
            primero = datetime.date(a, m, 1)
            fechas.append(primero + datetime.timedelta(days=(d - primero.weekday()) % 7 + 7 * (v["semana"] - 1)))
    return max((b - a).days for a, b in zip(fechas, fechas[1:]))


def _validar_ventana(m):
    if m is None:
        return []
    if not isinstance(m, dict):
        return ["mantenimiento: debe ser un mapa"]
    err = []
    extra = set(m) - set(VENTANA_FABRICA)
    if extra:
        err.append(f"mantenimiento: campos desconocidos {sorted(extra)}")
    v = {**VENTANA_FABRICA, **m}
    if not isinstance(v["semana"], int) or isinstance(v["semana"], bool) or not 1 <= v["semana"] <= 4:
        err.append(f"mantenimiento.semana: {v['semana']!r} fuera de 1–4")
    if v["dia"] not in DIAS:
        err.append(f"mantenimiento.dia: {v['dia']!r} no es un día ({', '.join(DIAS)})")
    hm = HHMM.match(str(v["inicio"])) if isinstance(v["inicio"], str) else None
    if not hm:
        err.append(f"mantenimiento.inicio: {v['inicio']!r} no es HH:MM (entre comillas)")
    dur = v["duracion_min"]
    if not isinstance(dur, int) or isinstance(dur, bool) or not 30 <= dur <= 240:
        err.append(f"mantenimiento.duracion_min: {dur!r} fuera de 30–240")
    elif hm and int(hm[1]) * 60 + int(hm[2]) + dur > 24 * 60:
        err.append("mantenimiento: la ventana debe terminar el mismo día (inicio + duracion_min ≤ 24:00)")
    return err


def clase(zona):
    """Clase de una zona: la explícita o la de su tipo."""
    return zona.get("clase") or TIPOS.get(zona.get("tipo"))


def params_firmware(fuente=RAIZ / "components/configuracion/configuracion.c"):
    """{nombre: (tipo, fábrica, mín, máx)} de CFG_PARAMS."""
    pat = re.compile(r'\{\s*"(\w+)",\s*CFG_(ENTERO|DECIMAL|BOOL),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)\s*\}')
    return {m[1]: (m[2], float(m[3]), float(m[4]), float(m[5])) for m in pat.finditer(fuente.read_text())}


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def validar(casa, params=None):
    """Lista de errores (vacía = válida)."""
    params = params or params_firmware()
    err = []
    if not isinstance(casa, dict):
        return ["el archivo no es un mapa"]
    sitio = casa.get("sitio")
    if not isinstance(sitio, str) or not ID.match(sitio):
        err.append("sitio: debe cumplir ^[a-z0-9_-]{1,32}$")
    ids = [z.get("id") for z in casa.get("zonas") or [] if isinstance(z, dict)]
    if len(ids) != len(set(ids)):
        err.append("zonas: hay ids repetidos")
    for i in ids:
        if not isinstance(i, str) or not ID.match(i):
            err.append(f"zonas: id {i!r} no cumple ^[a-z0-9_-]{{1,32}}$")
    for z in casa.get("zonas") or []:
        if not isinstance(z, dict) or not z.get("nombre"):
            err.append(f"zonas: {z!r} sin nombre")
        elif z.get("tipo") not in TIPOS:
            err.append(f"zonas.{z.get('id')}: tipo {z.get('tipo')!r} no está en el esquema")
        elif clase(z) not in CLASES:
            err.append(f"zonas.{z.get('id')}: clase {z.get('clase')!r} no está en el esquema")
    na = casa.get("nodo_agua")
    if not isinstance(na, dict):
        return err + ["falta la sección nodo_agua"]
    if na.get("zona") not in ids:
        err.append(f"nodo_agua.zona {na.get('zona')!r} no está en zonas")

    p = na.get("portal") or {}
    for k, (t, lo, hi) in PORTAL.items():
        v = p.get(k)
        if not _num(v) or (t is int and int(v) != v) or not lo <= v <= hi:
            err.append(f"portal.{k}: {v!r} fuera de {lo}–{hi}" + (" (entero)" if t is int else ""))
    seco = p.get("i_seco_a")
    if seco is not None:
        if not _num(seco) or not I_SECO[0] <= seco <= I_SECO[1]:
            err.append(f"portal.i_seco_a: {seco!r} fuera de {I_SECO[0]}–{I_SECO[1]}")
        elif _num(p.get("i_marcha_a")) and seco <= p["i_marcha_a"]:
            err.append("portal.i_seco_a: debe ser mayor que i_marcha_a")
    extra = set(p) - set(PORTAL) - {"i_seco_a"}
    if extra:
        err.append(f"portal: campos desconocidos {sorted(extra)}")

    sondas = na.get("sondas") or []
    ns = [s.get("n") for s in sondas if isinstance(s, dict)]
    if sorted(ns) != list(range(1, N_SONDAS + 1)):
        err.append(f"sondas: deben ser exactamente 1–{N_SONDAS}, una vez cada una")
    for s in sondas:
        if isinstance(s, dict) and s.get("zona") is not None and s.get("zona") not in ids:
            err.append(f"sondas[{s.get('n')}].zona {s.get('zona')!r} no está en zonas")

    cfg = na.get("config") or {}
    for k, v in cfg.items():
        if k not in params:
            err.append(f"config.{k}: no es un parámetro de config/set")
            continue
        t, _, lo, hi = params[k]
        if t == "BOOL":
            if not isinstance(v, bool):
                err.append(f"config.{k}: debe ser true/false")
        elif not _num(v) or (t == "ENTERO" and int(v) != v) or not lo <= v <= hi:
            err.append(f"config.{k}: {v!r} fuera de {lo:g}–{hi:g}" + (" (entero)" if t == "ENTERO" else ""))
    err += _validar_ventana(na.get("mantenimiento"))
    crit = cfg.get("nivel_critico_pct", params.get("nivel_critico_pct", (0, 0))[1])
    rear = cfg.get("nivel_rearme_pct", params.get("nivel_rearme_pct", (0, 0))[1])
    if _num(crit) and _num(rear) and rear < crit + REARME_MARGEN:
        err.append(f"config: nivel_rearme_pct ({rear}) debe ser ≥ nivel_critico_pct + {REARME_MARGEN}")
    return err


def mensajes(casa):
    """(portal, [payload de config/set]) para una casa ya validada."""
    na = casa["nodo_agua"]
    p = na["portal"]
    activas = {s["n"]: s.get("zona") is not None for s in na["sondas"]}
    portal = {"sitio": casa["sitio"], "zona": na["zona"],
              "rango_transductor_cm": p["rango_transductor_cm"], "altura_util_cm": p["altura_util_cm"],
              "i_marcha_a": p["i_marcha_a"], "i_seco_a": p.get("i_seco_a"),
              **{f"sonda_activa_{n}": activas[n] for n in sorted(activas)}}
    cfg = dict(na.get("config") or {})
    # P41: con otra ventana, ejercicio_dias = el periodo más largo entre dos ventanas (con la de fábrica, 35)
    dias = periodo_max_dias(ventana(casa))
    fabrica = params_firmware().get("ejercicio_dias", (0, 35))[1]
    if "ejercicio_dias" not in cfg and dias != fabrica:
        cfg["ejercicio_dias"] = dias
    return portal, [{"param": k, "v": v} for k, v in cfg.items()]


def main(argv):
    if len(argv) < 2:
        print(__doc__.splitlines()[0])
        print("uso: casa_agua.py <casa.yaml> [--mensajes]")
        return 2
    casa = yaml.safe_load(pathlib.Path(argv[1]).read_text(encoding="utf-8"))
    err = validar(casa)
    for e in err:
        print(f"ERROR {e}")
    if err:
        return 1
    print("nodo_agua: válido")
    if "--mensajes" in argv:
        portal, cfg = mensajes(casa)
        print("portal:", json.dumps(portal, ensure_ascii=False))
        topico = f"{casa['sitio']}/{casa['nodo_agua']['zona']}/agua-<id>/config/set"
        for m in cfg:
            print(f"{topico} {json.dumps(m)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
