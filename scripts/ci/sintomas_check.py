"""A-34: valida diagnostico/sintomas.yaml con los campos de HARNESS (villa-nodo-clima-piloto,
testing/sintomas.md): codigo, firma, causa_probable, primer_paso_fisico (foto o mirar), prueba; más
siguiente_paso con el multímetro.
Cada entrada tiene sus campos, un id único y pruebas que existen: un TC del plan, un ID con
contrato en el FSD o un código AGU-* de diagnostico/procedimientos."""
import pathlib, re, sys, yaml
R = pathlib.Path(__file__).resolve().parents[2]
s = yaml.safe_load(open(R / "diagnostico/sintomas.yaml", encoding="utf-8"))
plan = {t["id"] for t in yaml.safe_load(open(R / "testing/test-plan.yaml", encoding="utf-8"))["tests"]}
fsd = (R / "docs/Functionality/FSD-nodo-agua.md").read_text(encoding="utf-8")
proc = {p.stem for p in (R / "diagnostico/procedimientos").glob("*.yaml")}
err, ids = [], []
for e in s.get("sintomas", []):
    i = e.get("codigo", "?"); ids.append(i)
    for k in ("codigo", "senal", "firma", "causa_probable", "primer_paso_fisico", "siguiente_paso", "prueba"):
        if not e.get(k): err.append(f"{i}: falta {k}")
    for k in ("primer_paso_fisico", "siguiente_paso"):
        if "qué debes ver" not in (e.get(k) or ""): err.append(f"{i}: {k} no dice «qué debes ver»")
    if re.search(r"multímetro|tester|ohmios|V CC", e.get("primer_paso_fisico") or ""):
        err.append(f"{i}: el primer paso es foto o mirar, sin herramientas (formato de HARNESS)")
    for t in e.get("prueba") or []:
        if not (t in plan or t in proc or re.search(r"^\| [^|]*\b" + re.escape(t) + r"\b[^|]*\|", fsd, re.M)):
            err.append(f"{i}: la prueba {t} no existe en el plan, el FSD ni los procedimientos")
dup = sorted({x for x in ids if ids.count(x) > 1})
if dup: err.append(f"ids repetidos: {dup}")
# F3: la columna «Procedimiento A-34» de §4.5–§4.8 solo cita síntomas que existen y cita los 7.
sec = fsd[fsd.index("### 4.5 Modos de falla"):fsd.index("## ", fsd.index("### 4.8 Modos de falla"))] if "### 4.8 Modos de falla" in fsd else ""
cit = set(re.findall(r"AGU-SIN-\d\d", sec))
for rango in re.findall(r"AGU-SIN-(\d\d)…(\d\d)", sec):
    cit |= {f"AGU-SIN-{n:02d}" for n in range(int(rango[0]), int(rango[1]) + 1)}
for c in sorted(cit - set(ids)): err.append(f"el FSD cita {c} y no está en sintomas.yaml")
for c in sorted(set(ids) - cit): err.append(f"{c} no está en la columna «Procedimiento A-34» de los modos de falla")
print(f"{len(ids)} síntomas; {len(err)} errores")
for x in err: print("::error title=sintomas::" + x)
sys.exit(1 if err else 0)
