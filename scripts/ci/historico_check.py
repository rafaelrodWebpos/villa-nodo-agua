"""A-34: valida diagnostico/historico_fallas.yaml contra sintomas.yaml, los procedimientos AGU-NIV y el plan.
Cada falla tiene sus campos, un código que existe, causas, pruebas del plan que existen, un tiempo [mín, máx]
y cubre los 7 síntomas AGU-SIN y los 6 procedimientos AGU-NIV (uno puede ir como `procedimiento` de su
síntoma: AGU-NIV-01 es el procedimiento de AGU-SIN-01)."""
import pathlib, re, sys, yaml
R = pathlib.Path(__file__).resolve().parents[2]
h = yaml.safe_load(open(R / "diagnostico/historico_fallas.yaml", encoding="utf-8"))
sin = {e["codigo"] for e in yaml.safe_load(open(R / "diagnostico/sintomas.yaml", encoding="utf-8"))["sintomas"]}
proc = {p.stem for p in (R / "diagnostico/procedimientos").glob("*.yaml")}
plan = {t["id"] for t in yaml.safe_load(open(R / "testing/test-plan.yaml", encoding="utf-8"))["tests"]}
# Modos de falla de la plantilla del propietario: la fila nn de FSD §4.5 es el código AGU-MF-nn (decisión 16-dic-2026).
fsd = (R / "docs/Functionality/FSD-nodo-agua.md").read_text(encoding="utf-8")
sec = fsd.split("### 4.5 ", 1)[1].split("\n### ", 1)[0]
filas = {int(m.group(1)) for m in re.finditer(r"^\| (\d+) \|", sec, re.M)}
campos = ("codigo", "modo_falla", "modo_de_falla", "senal", "ve_el_propietario", "causa_probable", "primera_revision",
          "tiempo_solucion_min", "lado_seguro", "pruebas_plan")
err, ids = [], []
for f in h.get("fallas", []):
    i = f.get("codigo", "?"); ids.append(i)
    for k in campos:
        if not f.get(k): err.append(f"{i}: falta {k}")
    m = re.fullmatch(r"AGU-MF-(\d{2})", str(f.get("modo_falla", "")))
    if f.get("modo_falla") and not m: err.append(f"{i}: modo_falla debe ser AGU-MF-nn (nn de dos cifras)")
    elif m and int(m.group(1)) not in filas: err.append(f"{i}: {f['modo_falla']} no es una fila de la tabla de modos de falla de FSD §4.5")
    if i not in sin | proc: err.append(f"{i}: no existe en sintomas.yaml ni en procedimientos/")
    p = f.get("procedimiento")
    if p is not None and p not in proc: err.append(f"{i}: el procedimiento {p} no existe")
    t = f.get("tiempo_solucion_min") or []
    if not (len(t) == 2 and all(isinstance(x, int) and x > 0 for x in t) and t[0] <= t[1]):
        err.append(f"{i}: tiempo_solucion_min debe ser [mín, máx] en minutos, enteros y mín ≤ máx")
    for x in f.get("pruebas_plan") or []:
        if x not in plan: err.append(f"{i}: la prueba {x} no está en el plan")
    for x in f.get("causa_probable") or []:
        if not isinstance(x, str) or not x.strip(): err.append(f"{i}: causa vacía")
sys.path.insert(0, str(R / "diagnostico"))
import revisiones  # A-34: `eventos` e `indicios` de cada falla (los usa el motor de revisiones)
eventos_fsd = yaml.safe_load(open(R / "ha/avisos_texto.yaml", encoding="utf-8"))["eventos"]
err += revisiones.validar_hoja(h.get("fallas", []), eventos_fsd)
dup = sorted({x for x in ids if ids.count(x) > 1})
if dup: err.append(f"códigos repetidos: {dup}")
citados = set(ids) | {f.get("procedimiento") for f in h.get("fallas", [])}
for c in sorted((sin | proc) - citados): err.append(f"{c} no está en la hoja")
if len(filas) < 20: err.append(f"FSD §4.5: se esperaban las 20 filas de la plantilla, hay {len(filas)}")
print(f"{len(ids)} fallas; {len(err)} errores")
for x in err: print("::error title=historico::" + x)
sys.exit(1 if err else 0)
