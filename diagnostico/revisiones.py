"""A-34 · motor de revisiones sugeridas (primer ladrillo del artefacto de mantenimiento).

Recibe un aviso del nodo de agua y las lecturas de los sensores, y devuelve la lista ORDENADA de fallas
probables de diagnostico/historico_fallas.yaml con su primera revisión. Solo host: biblioteca estándar +
PyYAML, sin red ni hardware, y todavía no está conectado a nada (ni a HA ni al nodo).

Cómo ordena:
  1. Candidatas = las fallas cuyo campo `eventos` incluye el aviso. Si ninguna lo incluye, dice «no sé»
     (`conocido=False`, lista vacía): nunca inventa una revisión.
  2. Cada `indicio` {lectura, op, valor} de la falla suma 1 si la lectura lo cumple, resta 1 si la lectura
     está y no lo cumple, y no cuenta si la lectura no llegó (regla 7.2: un dato que falta no es un dato).
  3. Orden: más puntos primero; si empatan, la de reparación más corta (`tiempo_solucion_min`), y luego
     el orden de la hoja. Una lectura suelta no descarta nada: solo baja la falla en la lista.

Operadores: < <= > >= == != en (valor está en la lista) fuera (valor fuera del rango [bajo, alto]).
Lecturas: los nombres de los `indicios` de la hoja; de dónde sale cada una (tópico del FSD §13.1, cuenta del hub
o «pendiente») está en diagnostico/lecturas_motor.yaml.
"""
import pathlib

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[1]
HOJA = RAIZ / "diagnostico" / "historico_fallas.yaml"
# Avisos que salen de una lectura (`valido=false`, deriva…) y no son un evento del FSD §13.1.
AVISOS_DE_LECTURA = {"nivel_invalido", "presion_invalida", "nivel_atascado", "nivel_deriva",
                     "nivel_baja_sin_causa", "consumo_nocturno"}
OPS = ("<", "<=", ">", ">=", "==", "!=", "en", "fuera")


def cargar_hoja(ruta=HOJA):
    with open(ruta, encoding="utf-8") as f:
        return yaml.safe_load(f)["fallas"]


def _cumple(valor, op, ref):
    """True/False si la lectura cumple el indicio; None si no se puede comparar (tipo raro)."""
    try:
        if op == "<": return valor < ref
        if op == "<=": return valor <= ref
        if op == ">": return valor > ref
        if op == ">=": return valor >= ref
        if op == "==": return valor == ref
        if op == "!=": return valor != ref
        if op == "en": return valor in ref
        if op == "fuera": return valor < ref[0] or valor > ref[1]
    except TypeError:
        return None
    return None


def puntaje(falla, lecturas):
    """(puntos, a_favor, en_contra) de una falla con las lecturas dadas."""
    fav, con = [], []
    for ind in falla.get("indicios", []):
        nombre = ind["lectura"]
        if nombre not in lecturas or lecturas[nombre] is None:
            continue
        ok = _cumple(lecturas[nombre], ind["op"], ind["valor"])
        if ok is True:
            fav.append(nombre)
        elif ok is False:
            con.append(nombre)
    return len(fav) - len(con), fav, con


def sugerir(evento, lecturas=None, fallas=None):
    """Revisiones sugeridas para `evento` con las `lecturas` (dict). Devuelve:
    {"conocido": bool, "evento": str, "sugerencias": [ {codigo, puntos, a_favor, en_contra,
    primera_revision, causa_probable, tiempo_solucion_min, lado_seguro, procedimiento} ... ]}"""
    lecturas = lecturas or {}
    fallas = cargar_hoja() if fallas is None else fallas
    cand = []
    for orden, f in enumerate(fallas):
        if evento in f.get("eventos", []):
            pts, fav, con = puntaje(f, lecturas)
            cand.append((-pts, f["tiempo_solucion_min"][0], orden, pts, fav, con, f))
    cand.sort(key=lambda c: c[:3])
    sug = [{"codigo": f["codigo"], "puntos": pts, "a_favor": fav, "en_contra": con,
            "primera_revision": f["primera_revision"], "causa_probable": list(f["causa_probable"]),
            "tiempo_solucion_min": list(f["tiempo_solucion_min"]), "lado_seguro": f["lado_seguro"],
            "procedimiento": f.get("procedimiento")}
           for _, _, _, pts, fav, con, f in cand]
    return {"conocido": bool(sug), "evento": evento, "sugerencias": sug}


def validar_hoja(fallas, eventos_fsd):
    """Errores de los campos `eventos` e `indicios` de la hoja (lo usa scripts/ci/historico_check.py)."""
    err = []
    validos = set(eventos_fsd) | AVISOS_DE_LECTURA
    for f in fallas:
        i = f.get("codigo", "?")
        ev = f.get("eventos")
        if not isinstance(ev, list) or not ev:
            err.append(f"{i}: falta `eventos` (lista de avisos que pueden venir de esta falla)")
        for e in ev or []:
            if e not in validos:
                err.append(f"{i}: el aviso {e} no es un evento del FSD ni un aviso de lectura conocido")
        ind = f.get("indicios")
        if not isinstance(ind, list) or not ind:
            err.append(f"{i}: falta `indicios`")
        for x in ind or []:
            if not isinstance(x, dict) or set(x) != {"lectura", "op", "valor"}:
                err.append(f"{i}: un indicio debe tener solo lectura, op y valor: {x}")
            elif x["op"] not in OPS:
                err.append(f"{i}: operador {x['op']} desconocido")
            elif x["op"] == "fuera" and not (isinstance(x["valor"], list) and len(x["valor"]) == 2):
                err.append(f"{i}: `fuera` pide [bajo, alto]")
            elif x["op"] == "en" and not isinstance(x["valor"], list):
                err.append(f"{i}: `en` pide una lista")
    return err
