"""A-34: valida diagnostico/sintomas.yaml (firma → causa → primer paso físico → prueba).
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
    i = e.get("id", "?"); ids.append(i)
    for k in ("id", "senal", "firma", "causa_probable", "primer_paso_fisico", "pruebas"):
        if not e.get(k): err.append(f"{i}: falta {k}")
    if "qué debes ver" not in (e.get("primer_paso_fisico") or ""): err.append(f"{i}: el primer paso no dice «qué debes ver»")
    for t in e.get("pruebas") or []:
        if not (t in plan or t in proc or re.search(r"^\| [^|]*\b" + re.escape(t) + r"\b[^|]*\|", fsd, re.M)):
            err.append(f"{i}: la prueba {t} no existe en el plan, el FSD ni los procedimientos")
dup = sorted({x for x in ids if ids.count(x) > 1})
if dup: err.append(f"ids repetidos: {dup}")
print(f"{len(ids)} síntomas; {len(err)} errores")
for x in err: print("::error title=sintomas::" + x)
sys.exit(1 if err else 0)
