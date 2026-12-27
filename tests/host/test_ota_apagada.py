"""TC-OTA-A0 — la OTA sigue apagada: ningún sdkconfig*.defaults del repo pone CONFIG_NODO_OTA=y (salvo los de las
dos variantes de banco de la OTA, que la CI de la imagen vigila aparte con ota_candados.py),
el Kconfig la deja en «default n» y ningún fuente la activa con un #define. Se quita cuando el
propietario la active tras la auditoría de seguridad (FSD §3.4, puerta S3)."""
import pathlib
import re
import sys

raiz = pathlib.Path(__file__).resolve().parents[2]
fallos = []
VARIANTES_OTA = {"sdkconfig.ota-banco.defaults", "sdkconfig.ota-mala.defaults"}     # de banco, a mano, nunca con tag
for f in raiz.glob("sdkconfig*.defaults"):
    if f.name not in VARIANTES_OTA and re.search(r"^CONFIG_NODO_OTA=y", f.read_text(), re.M):
        fallos.append(f"{f.name} activa CONFIG_NODO_OTA")
k = (raiz / "main" / "Kconfig.projbuild").read_text()
m = re.search(r"config NODO_OTA\n(.*?)(?=\n    config |\nendmenu)", k, re.S)
if not m or "default n" not in m.group(1):
    fallos.append("Kconfig: NODO_OTA ausente o sin «default n»")
for f in list((raiz / "main").glob("*.[ch]")) + list((raiz / "components").rglob("*.[ch]")):
    if re.search(r"#\s*define\s+CONFIG_NODO_OTA\b", f.read_text(errors="replace")):
        fallos.append(f"{f.relative_to(raiz)} define CONFIG_NODO_OTA")
for x in fallos:
    print("FALLO:", x)
print(f"TC-OTA-A0: {len(fallos)} fallos")
sys.exit(1 if fallos else 0)
