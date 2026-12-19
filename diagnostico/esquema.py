"""Formato de los procedimientos A-34 (formato: 1) y su validador.

Un archivo YAML por síntoma en <nodo>/diagnostico/procedimientos/<CODIGO>.yaml. El mismo archivo lo
usan las reglas de la Pi (deteccion), la app (pasos) y el banco (prueba_banco). Campos:

  formato: 1
  codigo: AGU-NIV-01                       # NOD-SIS-nn; igual al nombre del archivo
  nodo: nodo-agua
  sintoma: "texto corto"
  tipo: falta | sobra | fuera_rango | atascada
  patron: fija | intermitente | deriva     # el que este procedimiento atiende
  modo: correctivo | preventivo            # deriva ⇔ preventivo
  riesgo: baja_tension | solo_tecnico      # solo_tecnico si algún paso toca 120/240 V
  deteccion: {regla: umbral|estado|atascada|deriva, senal: ..., <parámetros de la regla>,
              intermitente: {...}?, prevalece_sobre: [codigos]?, alternativas_sin_valor: [codigos]?}
  causas:                                  # en orden de revisión: lo más probable y barato primero
    - {id: borne_flojo, texto: "..."}
  pasos:                                   # el primero es el inicio; una sola acción por paso
    - id: 1
      accion: "..."
      debes_ver: "..."                     # siempre, con el valor esperado
      esperado: {min: 22.8, max: 25.2, unidad: V}     # opcional: la app compara la medición
      riesgo: solo_tecnico                 # opcional; exige confirmar_breaker: true
      si: 2                                # id de paso | salida
      no: {causa: sin_24v, remedio: "...", ir: cierre}
  cierre: {debes_ver: "..."}               # prueba de que quedó bien
  piezas: ["multímetro", ...]
  prueba_banco: {id: TB-DIAG-NIV-01, provoca: "...", ajustes: {...}?}

YAML 1.1 (PyYAML) lee la clave `no:` como el booleano False: cargar() la devuelve a "no".
Salida de un paso: un entero (otro paso), {causa, remedio, ir: cierre} o {procedimiento: CODIGO}.
Reglas fijas (A-34 §7): presión en psi, nunca bar; nada que encienda la sauna; abrir la válvula
general solo con confirmar: true; 120/240 V solo con la marca solo_tecnico y el breaker confirmado.
"""
import os
import re

try:
    from .motor import PATRONES, REGLAS, TIPOS
except ImportError:                      # usado como script, con diagnostico/ en sys.path
    from motor import PATRONES, REGLAS, TIPOS

CODIGO = re.compile(r"^[A-Z]{3}-[A-Z]{3}-\d{2}$")
UNIDADES = {"V", "mA", "Ω", "psi", "cm", "%", "gal", "°C", "MΩ"}
RAIZ = {"formato", "codigo", "nodo", "sintoma", "tipo", "patron", "modo", "riesgo", "deteccion",
        "causas", "pasos", "cierre", "piezas", "prueba_banco"}
PASO = {"id", "accion", "debes_ver", "esperado", "riesgo", "confirmar_breaker", "confirmar", "si", "no"}
BAR = re.compile(r"\d\s*bar\b|\bbares?\b", re.I)
SAUNA = re.compile(r"(enci[eé]nd|encend|prend|arranc)\w*\s+(la\s+)?(sauna|estufa)", re.I)
VALVULA = re.compile(r"\babr\w*\s+(la\s+)?v[aá]lvula", re.I)


def _textos(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _textos(v)
    elif isinstance(x, list):
        for v in x:
            yield from _textos(v)


def validar(p, nombre_archivo=None, codigos=None):
    """Lista de errores (vacía = válido). `codigos`: todos los códigos conocidos, para los saltos
    {procedimiento: ...}, prevalece_sobre y alternativas."""
    e = []
    if not isinstance(p, dict):
        return ["el documento no es un mapa"]
    faltan = RAIZ - set(p) - {"piezas"}
    sobran = set(p) - RAIZ
    e += [f"falta «{k}»" for k in sorted(faltan)] + [f"campo desconocido «{k}»" for k in sorted(sobran)]
    if faltan:
        return e
    if p["formato"] != 1:
        e.append("formato debe ser 1")
    if not CODIGO.match(str(p["codigo"])):
        e.append(f"código inválido: {p['codigo']}")
    if nombre_archivo and nombre_archivo != f"{p['codigo']}.yaml":
        e.append(f"el archivo debe llamarse {p['codigo']}.yaml")
    if p["tipo"] not in TIPOS:
        e.append(f"tipo inválido: {p['tipo']}")
    if p["patron"] not in PATRONES:
        e.append(f"patrón inválido: {p['patron']}")
    if p["modo"] not in ("correctivo", "preventivo"):
        e.append(f"modo inválido: {p['modo']}")
    elif (p["modo"] == "preventivo") != (p["patron"] == "deriva"):
        e.append("modo preventivo si y solo si el patrón es deriva")
    if p["riesgo"] not in ("baja_tension", "solo_tecnico"):
        e.append(f"riesgo inválido: {p['riesgo']}")
    conocidos = set(codigos or []) | {p["codigo"]}

    d = p["deteccion"]
    if not isinstance(d, dict) or d.get("regla") not in REGLAS:
        e.append(f"deteccion.regla debe ser una de {sorted(REGLAS)}")
    else:
        e += [f"deteccion sin «{k}» (regla {d['regla']})" for k in REGLAS[d["regla"]] if k not in d]
        if d["regla"] == "umbral" and "bajo" not in d and "alto" not in d:
            e.append("deteccion umbral sin «bajo» ni «alto»")
        for k in ("prevalece_sobre", "alternativas_sin_valor"):
            e += [f"deteccion.{k}: código desconocido {c}" for c in d.get(k, []) if codigos and c not in conocidos]

    causas = p["causas"]
    ids_causa = [c.get("id") for c in causas if isinstance(c, dict)]
    if not causas or len(ids_causa) != len(causas) or any(not c.get("texto") for c in causas):
        e.append("causas: lista de {id, texto}, al menos una")
    if len(set(ids_causa)) != len(ids_causa):
        e.append("causas con id repetido")

    pasos = p["pasos"]
    if not pasos:
        return e + ["sin pasos"]
    ids = [x.get("id") for x in pasos]
    if len(set(ids)) != len(ids) or not all(isinstance(i, int) for i in ids):
        e.append("ids de paso enteros y sin repetir")
    usadas, grafo = set(), {}
    hay_tecnico = False
    for x in pasos:
        pid = x.get("id")
        e += [f"paso {pid}: campo desconocido «{k}»" for k in sorted(set(x) - PASO)]
        for k in ("accion", "debes_ver", "si", "no"):
            if k not in x or x[k] in (None, ""):
                e.append(f"paso {pid}: falta «{k}»")
        if "esperado" in x:
            q = x["esperado"]
            if not (isinstance(q, dict) and isinstance(q.get("min"), (int, float))
                    and isinstance(q.get("max"), (int, float)) and q["min"] <= q["max"]):
                e.append(f"paso {pid}: esperado debe ser {{min ≤ max, unidad}}")
            elif q.get("unidad") not in UNIDADES:
                e.append(f"paso {pid}: unidad «{q.get('unidad')}» no está en {sorted(UNIDADES)}")
        if x.get("riesgo") == "solo_tecnico":
            hay_tecnico = True
            if x.get("confirmar_breaker") is not True:
                e.append(f"paso {pid}: solo_tecnico exige confirmar_breaker: true")
        if VALVULA.search(str(x.get("accion", ""))) and x.get("confirmar") is not True:
            e.append(f"paso {pid}: abrir una válvula exige confirmar: true")
        grafo[pid] = []
        for rama in ("si", "no"):
            s = x.get(rama)
            if isinstance(s, bool) or s is None:
                continue
            if isinstance(s, int):
                if s not in ids:
                    e.append(f"paso {pid}.{rama}: salta al paso {s}, que no existe")
                grafo[pid].append(s)
            elif isinstance(s, dict) and "causa" in s:
                if s["causa"] not in ids_causa:
                    e.append(f"paso {pid}.{rama}: causa «{s['causa']}» no está en causas")
                if not s.get("remedio"):
                    e.append(f"paso {pid}.{rama}: la causa necesita su remedio")
                if s.get("ir", "cierre") != "cierre":
                    e.append(f"paso {pid}.{rama}: tras una causa se va al cierre (ir: cierre)")
                usadas.add(s["causa"])
            elif isinstance(s, dict) and "procedimiento" in s:
                if codigos and s["procedimiento"] not in conocidos:
                    e.append(f"paso {pid}.{rama}: procedimiento {s['procedimiento']} desconocido")
            else:
                e.append(f"paso {pid}.{rama}: salida inválida")
    if hay_tecnico and p["riesgo"] != "solo_tecnico":
        e.append("hay pasos solo_tecnico: riesgo del procedimiento debe ser solo_tecnico")
    e += [f"la causa «{c}» no sale en ningún paso" for c in ids_causa if c not in usadas]
    # todos los pasos alcanzables desde el primero y sin ciclos (todo camino termina)
    vistos, en_curso = set(), set()

    def dfs(n):
        if n in en_curso:
            e.append(f"ciclo en los pasos (vuelve al paso {n})")
            return
        if n in vistos or n not in grafo:
            return
        en_curso.add(n)
        for m in grafo[n]:
            dfs(m)
        en_curso.discard(n)
        vistos.add(n)
    dfs(ids[0])
    e += [f"paso {i} inalcanzable desde el paso {ids[0]}" for i in ids if i not in vistos]

    if not isinstance(p["cierre"], dict) or not p["cierre"].get("debes_ver"):
        e.append("cierre: {debes_ver: ...}")
    pb = p["prueba_banco"]
    if not isinstance(pb, dict) or not re.match(r"^TB-DIAG-[A-Z]{3}-\d{2}$", str(pb.get("id", ""))) \
            or not pb.get("provoca"):
        e.append("prueba_banco: {id: TB-DIAG-XXX-nn, provoca: ...}")
    for t in _textos(p):
        if BAR.search(t):
            e.append(f"presión en bar (va en psi): «{t[:60]}»")
        if SAUNA.search(t):
            e.append(f"un paso no puede encender la sauna: «{t[:60]}»")
    return e


def _clave_no(x):
    """La clave `no:` de YAML 1.1 llega como False; la devuelve a "no" (y `si:` como True a "si")."""
    if isinstance(x, dict):
        return {({False: "no", True: "si"}.get(k, k) if isinstance(k, bool) else k): _clave_no(v)
                for k, v in x.items()}
    if isinstance(x, list):
        return [_clave_no(v) for v in x]
    return x


def cargar(carpeta=None):
    """(procedimientos, errores) de todos los YAML de la carpeta, validados juntos.
    Necesita PyYAML (la Pi del hub, la laptop y la CI lo tienen; el motor no)."""
    import yaml
    carpeta = carpeta or os.path.join(os.path.dirname(os.path.abspath(__file__)), "procedimientos")
    nombres = sorted(n for n in os.listdir(carpeta) if n.endswith(".yaml"))
    docs = {}
    for n in nombres:
        with open(os.path.join(carpeta, n), encoding="utf-8") as f:
            docs[n] = _clave_no(yaml.safe_load(f))
    codigos = [d.get("codigo") for d in docs.values() if isinstance(d, dict)]
    errores = [f"{n}: {x}" for n, d in docs.items() for x in validar(d, n, codigos)]
    errores += [f"código repetido: {c}" for c in sorted(set(codigos)) if codigos.count(c) > 1]
    ids = [d["prueba_banco"]["id"] for d in docs.values()
           if isinstance(d, dict) and isinstance(d.get("prueba_banco"), dict) and "id" in d["prueba_banco"]]
    errores += [f"prueba de banco repetida: {i}" for i in sorted(set(ids)) if ids.count(i) > 1]
    return list(docs.values()), errores
