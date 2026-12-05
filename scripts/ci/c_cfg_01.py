"""TC-CFG-01 · C-CFG-01 (other, CI): ningún campo de configuración de §17 tiene un
valor inicial no vacío en Kconfig, sdkconfig*.defaults ni el código, y ningún
tópico tiene un prefijo literal. FSD 0.8.20 (FR-POR-A1, FR-TIME-A1): sntp_host es una cadena
más y el único servidor de hora compilado es pool.ntp.org. Uso: python3 c_cfg_01.py [raíz]"""
import pathlib, re, sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
CAMPOS = re.compile(r"WIFI|SSID|PASS|MQTT|BROKER|USER|ZONA|SITIO|NTP", re.I)   # los 7 de §17 y sntp_host (§19)
MIME = ("text/", "application/", "image/", "multipart/")                   # literales con «/» que no son tópicos
# FSD §12.1 y §13.1: sufijos tras <sitio>/<zona>/<nodo>, no prefijos (lista cerrada; «fuga/0» es la
# plantilla de fuga/<n>, n = 1…8)
SUFIJOS = ("cmd/ota", "medidor/set", "valvula/state", "valvula/set", "bomba/state", "bomba/set",
           "config/set", "config/state", "fuga/0")
mal = []

# 1. Kconfig: opciones de §17 con un default de cadena no vacío
for k in list(root.glob("main/Kconfig*")) + list(root.glob("components/*/Kconfig*")):
    sim = None
    for n, ln in enumerate(k.read_text().splitlines(), 1):
        m = re.match(r"\s*(?:menu)?config\s+(\w+)", ln)
        if m: sim = m.group(1)
        m = re.match(r'\s*default\s+"([^"]*)"', ln)
        if m and sim and CAMPOS.search(sim) and m.group(1):
            mal.append(f"{k}:{n}: {sim} con valor inicial no vacío")
# 2. sdkconfig*.defaults
for d in root.glob("sdkconfig*.defaults"):
    for n, ln in enumerate(d.read_text().splitlines(), 1):
        m = re.match(r'(CONFIG_\w+)="([^"]*)"', ln)
        if m and CAMPOS.search(m.group(1)) and m.group(2):
            mal.append(f"{d}:{n}: {m.group(1)} con valor inicial no vacío")
# 3. Código: literales con «/» que parecen un prefijo de tópico
for f in list(root.glob("main/**/*.[ch]")) + list(root.glob("components/**/*.[ch]")):
    for n, ln in enumerate(f.read_text(errors="ignore").splitlines(), 1):
        if ln.lstrip().startswith("#include"):
            continue
        for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', ln):
            if re.match(r"[A-Za-z0-9_-]+/", lit) and not lit.startswith(MIME) and lit not in SUFIJOS:
                mal.append(f"{f}:{n}: literal con prefijo de tópico «{lit}»")
# 4. Código: ningún servidor de hora compilado salvo pool.ntp.org (FR-TIME-A1)
for f in list(root.glob("main/**/*.[ch]")) + list(root.glob("components/**/*.[ch]")):
    for n, ln in enumerate(f.read_text(errors="ignore").splitlines(), 1):
        for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', ln):
            if re.search(r"ntp", lit, re.I) and re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", lit) and lit != "pool.ntp.org":
                mal.append(f"{f}:{n}: servidor de hora compilado «{lit}»")
            if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", lit) and not ln.startswith("#define PORTAL_IP_TXT"):
                mal.append(f"{f}:{n}: IP compilada «{lit}» (solo vale la del propio portal, §11.1)")
        if re.search(r"esp_sntp_setservername\s*\(\s*\d+\s*,\s*\"", ln):
            mal.append(f"{f}:{n}: servidor de hora literal en esp_sntp_setservername")
print("C-CFG-01:", "sin hallazgos" if not mal else f"{len(mal)} hallazgo(s)")
for m in mal: print("  ", m)
sys.exit(1 if mal else 0)
