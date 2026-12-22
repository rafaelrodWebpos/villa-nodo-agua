"""Valida ha/avisos_texto.yaml: un texto por cada evento del nodo de agua del FSD §13.1 (la lista de «tipo» de
la fila `evento`), ni uno más; sus campos; los marcadores {…} son campos del evento; hora de RD ({hora}); y
unidades: psi, nunca bar (regla 7 de Rafael). Falla si un evento del FSD no tiene texto."""
import pathlib, re, sys, yaml
R = pathlib.Path(__file__).resolve().parents[2]
fsd = (R / "docs/Functionality/FSD-nodo-agua.md").read_text(encoding="utf-8")
fila = next((l for l in fsd.splitlines() if l.startswith("| `evento` |")), "")
del_fsd = set(re.findall(r'"([a-z_]+)"', fila.split('"tipo":', 1)[1].split("…", 1)[0])) if '"tipo":' in fila else set()
doc = yaml.safe_load(open(R / "ha/avisos_texto.yaml", encoding="utf-8"))
t = doc["eventos"]
# Avisos de lectura (A-03): la tabla «Avisos de lectura» de §13.1, filas que empiezan con «| `aviso` | HA|hub …»
sec = fsd.split("**Avisos de lectura (A-03).**", 1)[1].split("### 13.2", 1)[0] if "**Avisos de lectura (A-03).**" in fsd else ""
lectura_fsd = set(re.findall(r"^\| `([a-z_]+)` \|", sec, re.M))
tl = doc.get("avisos_lectura") or {}
MARCAS = {"hora", "v", "inactivas", "hasta", "motivo", "gal", "ventana_min"}
err = []
if len(del_fsd) < 15: err.append(f"no pude leer la lista de eventos del FSD §13.1 ({len(del_fsd)} encontrados)")
for e in sorted(del_fsd - set(t)): err.append(f"el evento {e} del FSD no tiene texto en ha/avisos_texto.yaml")
for e in sorted(set(t) - del_fsd): err.append(f"{e} tiene texto pero no es un evento del FSD §13.1")
if len(lectura_fsd) < 4: err.append(f"no pude leer la tabla de avisos de lectura de §13.1 ({len(lectura_fsd)} encontrados)")
for e in sorted(lectura_fsd - set(tl)): err.append(f"el aviso de lectura {e} del FSD no tiene texto en avisos_lectura")
for e in sorted(set(tl) - lectura_fsd): err.append(f"{e} tiene texto en avisos_lectura pero no está en la tabla de §13.1")
for e in sorted(lectura_fsd & del_fsd): err.append(f"{e} es aviso de lectura y también un `tipo` del evento del nodo")
sys.path.insert(0, str(R / "diagnostico"))
import revisiones
if lectura_fsd != revisiones.AVISOS_DE_LECTURA: err.append(f"AVISOS_DE_LECTURA de diagnostico/revisiones.py {sorted(revisiones.AVISOS_DE_LECTURA)} no es la tabla del FSD {sorted(lectura_fsd)}")
for e, d in list(t.items()) + list(tl.items()):
    for k in ("urgencia", "texto", "que_hacer", "mantenimiento"):
        if not (d or {}).get(k): err.append(f"{e}: falta {k}")
    if (d or {}).get("urgencia") not in ("hoy", "visita", "info"): err.append(f"{e}: urgencia debe ser hoy, visita o info")
    cuerpo = " ".join(str((d or {}).get(k, "")) for k in ("texto", "que_hacer", "mantenimiento"))
    for m in re.findall(r"\{([^}]*)\}", cuerpo):
        if m not in MARCAS: err.append(f"{e}: marcador {{{m}}} no es un campo del evento")
    if "{hora}" not in (d or {}).get("texto", ""): err.append(f"{e}: el texto no lleva la {{hora}} (hora de RD)")
    if re.search(r"\bbar(es)?\b|\bkpa\b|\bmpa\b|°F|\butc\b", cuerpo, re.I): err.append(f"{e}: unidad o zona prohibida (°C y psi; hora de RD)")
    if re.search(r"[0-9a-f]{2}(:[0-9a-f]{2}){5}|\d+\.\d+\.\d+\.\d+", cuerpo, re.I): err.append(f"{e}: dato de la casa en un repo público")
# A-19 (P46, FR-VIG-09): las 13 frases (la 11, P48, dice que la lectura volvió): la lista del yaml es igual a la tabla del FSD (§25)
fv = doc.get("frases_visibilidad") or []
i = fsd.find("| # | Causa | Lo que ya publica")
tabla = {int(n): f for n, f in re.findall(r"^\| (\d+) \| .+? \| .+? \| «(.+?)» \|$", fsd[i:i + 8000], re.M)} if i >= 0 else {}
if len(tabla) != 13: err.append(f"no pude leer la tabla de 13 frases del FSD §25 ({len(tabla)} encontradas)")
if [r.get("id") for r in fv] != list(range(1, 14)): err.append(f"frases_visibilidad debe traer los números 1 a 13 en orden, trae {[r.get('id') for r in fv]}")
for r in fv:
    n, fr = r.get("id"), str(r.get("frase", ""))
    for k in ("causa", "descripcion", "frase"):
        if not r.get(k): err.append(f"frase {n}: falta {k}")
    if n in tabla and fr != tabla[n]: err.append(f"frase {n}: no es igual a la fila {n} de la tabla del FSD")
    inicio, dicho = (r"^Ya puedo leer ", "Ya puedo leer…") if n == 11 else (r"^No tengo visibilidad de(l| si)? ", "No tengo visibilidad de…")
    if not re.match(inicio, fr): err.append(f"frase {n}: debe empezar con «{dicho}»")
    if fr.count(";") != 1 or " hasta " not in fr: err.append(f"frase {n}: debe ser «X; … hasta Z»")
    if not fr.endswith(".") or fr.count(".") != 1: err.append(f"frase {n}: debe ser una sola frase que termine en punto")
    if len(fr) > 260: err.append(f"frase {n}: demasiado larga ({len(fr)} caracteres)")
    if re.search(r"\d|0x|\bbar(es)?\b|\bkpa\b|\bmpa\b|\bvoltios?\b|\bmA\b|g_ciego|litros?|\b_?[a-z]+_[a-z_]+\b|\{", fr, re.I): err.append(f"frase {n}: lleva un código, número, unidad prohibida o marcador")
# P50: la tabla «Agua que puede estar abierta» del FSD es igual a `frase_agua_abierta` del yaml
k = fsd.find("| # | Frase con el agua que puede estar abierta |")
abierta = {int(n): f for n, f in re.findall(r"^\| (\d+) \| «(.+?)» \|$", fsd[k:k + 2000], re.M)} if k >= 0 else {}
if set(abierta) != {1, 3, 5, 7, 8}: err.append(f"la tabla de agua abierta del FSD debe traer las filas 1, 3, 5, 7 y 8, trae {sorted(abierta)}")
del_yaml = {r.get("id"): r["frase_agua_abierta"] for r in fv if "frase_agua_abierta" in r}
if del_yaml != abierta: err.append("frase_agua_abierta del yaml no es igual a la tabla de agua abierta del FSD")
for n, fr in del_yaml.items():
    if not re.match(r"^No tengo visibilidad de(l| si)? ", fr) or not fr.endswith("; ojo: el agua puede estar abierta, revisa la válvula."): err.append(f"frase de agua abierta {n}: debe ser «No tengo visibilidad de…; ojo: el agua puede estar abierta, revisa la válvula.»")
    if len(fr) > 260 or re.search(r"\d|cerrad[ao]|cierro", fr): err.append(f"frase de agua abierta {n}: larga, con números o dice que el agua está cerrada")
# P55: la tabla «Lista de la tablet» del FSD es igual a `en_lista` del yaml
q = fsd.find("| # | En la lista de la tablet |")
lista = {int(n): f for n, f in re.findall(r"^\| (\d+) \| ([^|«]+?) \|$", fsd[q:q + 1500], re.M)} if q >= 0 else {}
if set(lista) != {1, 2, 3, 4, 5, 6, 8, 9, 12, 13}: err.append(f"la tabla de la lista de la tablet debe traer las filas 1 a 6, 8, 9, 12 y 13, trae {sorted(lista)}")
if {r.get("id"): r["en_lista"] for r in fv if "en_lista" in r} != lista: err.append("en_lista del yaml no es igual a la tabla de la lista de la tablet del FSD")
for n, fr in lista.items():
    if len(fr) > 70 or not fr.endswith(".") or fr.count(".") != 1 or re.search(r"\d|_|cerrad[ao]|abiert[ao]|cierro", fr): err.append(f"lista de la tablet {n}: larga, con números o códigos, o habla de si el agua está abierta o cerrada")
print(f"{len(t)} textos + {len(tl)} de lectura; {len(fv)} frases de visibilidad; {len(del_fsd)} eventos en el FSD; {len(err)} errores")
for x in err: print("::error title=avisos_texto::" + x)
sys.exit(1 if err else 0)
