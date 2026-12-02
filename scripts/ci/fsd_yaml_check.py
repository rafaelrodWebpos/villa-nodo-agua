"""El bloque YAML de cabecera de cada FSD (vigente y borradores) tiene que cargar.
El FSD vigente además tiene que llevar la misma fsd_version que testing/test-plan.yaml."""
import pathlib
import re
import sys

import yaml

FSD = pathlib.Path("docs/Functionality/FSD-nodo-agua.md")
fallos = []
for p in [FSD, *sorted(pathlib.Path("docs/borradores").glob("FSD-*.md"))]:
    m = re.search(r"```yaml\n(.*?)```", p.read_text(encoding="utf-8"), re.S)
    try:
        d = yaml.safe_load(m.group(1)) if m else None
    except yaml.YAMLError as e:
        fallos.append(f"{p}: el bloque YAML no carga: {e}")
        continue
    if not isinstance(d, dict) or "fsd_version" not in d:
        fallos.append(f"{p}: sin bloque YAML con fsd_version")
        continue
    if p == FSD:
        plan = yaml.safe_load(open("testing/test-plan.yaml", encoding="utf-8"))
        if str(plan.get("fsd_version")) != str(d["fsd_version"]):
            fallos.append(f"{p}: fsd_version {d['fsd_version']} ≠ test-plan {plan.get('fsd_version')}")
    print(f"{p}: YAML ok, fsd_version {d['fsd_version']}")
for f in fallos:
    print("FALLO", f)
sys.exit(1 if fallos else 0)
