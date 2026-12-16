"""Valida ha/avisos_texto.yaml: un texto por cada evento del nodo de agua del FSD §13.1 (la lista de «tipo» de
la fila `evento`), ni uno más; sus campos; los marcadores {…} son campos del evento; hora de RD ({hora}); y
unidades: psi, nunca bar (regla 7 de Rafael). Falla si un evento del FSD no tiene texto."""
import pathlib, re, sys, yaml
R = pathlib.Path(__file__).resolve().parents[2]
fsd = (R / "docs/Functionality/FSD-nodo-agua.md").read_text(encoding="utf-8")
fila = next((l for l in fsd.splitlines() if l.startswith("| `evento` |")), "")
del_fsd = set(re.findall(r'"([a-z_]+)"', fila.split('"tipo":', 1)[1].split("…", 1)[0])) if '"tipo":' in fila else set()
t = yaml.safe_load(open(R / "ha/avisos_texto.yaml", encoding="utf-8"))["eventos"]
MARCAS = {"hora", "v", "inactivas", "hasta", "motivo", "l", "ventana_min"}
err = []
if len(del_fsd) < 15: err.append(f"no pude leer la lista de eventos del FSD §13.1 ({len(del_fsd)} encontrados)")
for e in sorted(del_fsd - set(t)): err.append(f"el evento {e} del FSD no tiene texto en ha/avisos_texto.yaml")
for e in sorted(set(t) - del_fsd): err.append(f"{e} tiene texto pero no es un evento del FSD §13.1")
for e, d in t.items():
    for k in ("urgencia", "texto", "que_hacer", "mantenimiento"):
        if not (d or {}).get(k): err.append(f"{e}: falta {k}")
    if (d or {}).get("urgencia") not in ("hoy", "visita", "info"): err.append(f"{e}: urgencia debe ser hoy, visita o info")
    cuerpo = " ".join(str((d or {}).get(k, "")) for k in ("texto", "que_hacer", "mantenimiento"))
    for m in re.findall(r"\{([^}]*)\}", cuerpo):
        if m not in MARCAS: err.append(f"{e}: marcador {{{m}}} no es un campo del evento")
    if "{hora}" not in (d or {}).get("texto", ""): err.append(f"{e}: el texto no lleva la {{hora}} (hora de RD)")
    if re.search(r"\bbares?\b|\bkpa\b|\bmpa\b|°F|\butc\b", cuerpo, re.I): err.append(f"{e}: unidad o zona prohibida (°C y psi; hora de RD)")
    if re.search(r"[0-9a-f]{2}(:[0-9a-f]{2}){5}|\d+\.\d+\.\d+\.\d+", cuerpo, re.I): err.append(f"{e}: dato de la casa en un repo público")
print(f"{len(t)} textos; {len(del_fsd)} eventos en el FSD; {len(err)} errores")
for x in err: print("::error title=avisos_texto::" + x)
sys.exit(1 if err else 0)
