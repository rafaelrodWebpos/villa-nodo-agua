"""A-34: valida diagnostico/textos_fallas.yaml contra historico_fallas.yaml. Cada una de las fallas de la hoja
tiene los dos textos: `propietario` (exactamente 2 líneas, sin jerga) y `tecnico` (pasos, herramienta y tiempo
estimado, igual al de la hoja). No hay textos de fallas que la hoja no tenga, ni datos de la casa
(repo público), ni unidades prohibidas (psi y °C, nunca bar)."""
import pathlib, re, sys, yaml
R = pathlib.Path(__file__).resolve().parents[2]
hoja = {f["codigo"]: f for f in yaml.safe_load(open(R / "diagnostico/historico_fallas.yaml", encoding="utf-8"))["fallas"]}
t = yaml.safe_load(open(R / "diagnostico/textos_fallas.yaml", encoding="utf-8"))["textos"]
JERGA = re.compile(r"\bmA\b|I²C|\bADS|\bGPIO|\bopto|\bNVS\b|\bSDA\b|\bSCL\b|lazo|\bADC\b|firmware|\bV24\b|\bbus\b", re.I)
err = []
for c in sorted(set(hoja) - set(t)): err.append(f"{c}: la falla no tiene textos en textos_fallas.yaml")
for c in sorted(set(t) - set(hoja)): err.append(f"{c}: tiene textos pero no está en historico_fallas.yaml")
for c, d in t.items():
    d = d or {}
    p = d.get("propietario")
    if not (isinstance(p, list) and len(p) == 2 and all(isinstance(x, str) and len(x.strip()) >= 15 for x in p)):
        err.append(f"{c}: `propietario` debe ser exactamente 2 líneas con texto")
    else:
        for x in p:
            if JERGA.search(x): err.append(f"{c}: jerga en el texto del propietario: {JERGA.search(x).group(0)}")
    tec = d.get("tecnico")
    if not isinstance(tec, dict): err.append(f"{c}: falta `tecnico`"); continue
    pasos = tec.get("pasos")
    if not (isinstance(pasos, list) and len(pasos) >= 2 and all(isinstance(x, str) and x.strip() for x in pasos)):
        err.append(f"{c}: `tecnico.pasos` necesita al menos 2 pasos con texto")
    elif not any("qué debes ver" in x.lower() for x in pasos):
        err.append(f"{c}: ningún paso dice «qué debes ver»")
    her = tec.get("herramienta")
    if not (isinstance(her, list) and her and all(isinstance(x, str) and x.strip() for x in her)):
        err.append(f"{c}: `tecnico.herramienta` no puede estar vacía")
    tm = tec.get("tiempo_min")
    if c in hoja and tm != hoja[c]["tiempo_solucion_min"]:
        err.append(f"{c}: `tecnico.tiempo_min` {tm} no es el de la hoja {hoja[c]['tiempo_solucion_min']}")
    cuerpo = " ".join(map(str, (p or []) + (pasos or []) + (her or [])))
    if re.search(r"\bbar(es)?\b|\bkpa\b|\bmpa\b|°F|\butc\b", cuerpo, re.I): err.append(f"{c}: unidad o zona prohibida (psi y °C; hora de RD)")
    if re.search(r"[0-9a-f]{2}(:[0-9a-f]{2}){5}|\d+\.\d+\.\d+\.\d+", cuerpo, re.I): err.append(f"{c}: dato de la casa en un repo público")
print(f"{len(t)} fallas con texto; {len(hoja)} en la hoja; {len(err)} errores")
for x in err: print("::error title=textos_fallas::" + x)
sys.exit(1 if err else 0)
