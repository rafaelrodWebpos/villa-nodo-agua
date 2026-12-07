"""Regla del propietario (2026-12-07): las MAC nunca van al repo público. Busca MAC (con «:» o
«-») en todos los archivos versionados; solo valen los marcadores AA:BB:CC:DD:EE:FF y
XX:XX:XX:XX:XX:XX (este no es hexadecimal y no entra en el patrón). El historial no se reescribe:
se revisa el árbol actual.

Excepción temporal: la línea `    mac: …` de dut.identity en testing/test-plan.yaml (publicada
por H-20; conftest.dut_mac la lee), hasta que el propietario decida si sale del plan.
Uso: python3 macs_repo.py [raíz]"""
import pathlib, re, subprocess, sys

root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
MAC = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}(?![0-9A-Fa-f])")
MARCADORES = {"aa:bb:cc:dd:ee:ff"}
EXCEPCION = ("testing/test-plan.yaml", re.compile(r"^    mac: \S+$"))

archivos = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True,
                          check=True).stdout.decode().split("\0")
mal = []
for nombre in filter(None, archivos):
    f = root / nombre
    if not f.is_file():
        continue
    datos = f.read_bytes()
    if b"\0" in datos[:8192]:
        continue                                  # binario
    for n, ln in enumerate(datos.decode("utf-8", errors="ignore").splitlines(), 1):
        for m in MAC.finditer(ln):
            mac = m.group(0).lower().replace("-", ":")
            if mac in MARCADORES:
                continue
            if nombre == EXCEPCION[0] and EXCEPCION[1].match(ln):
                continue
            mal.append(f"{nombre}:{n}: MAC real en el repo (cámbiala por XX:XX:XX:XX:XX:XX)")
print("MAC en el repo:", "sin hallazgos" if not mal else f"{len(mal)} hallazgo(s)")
for m in mal[:50]: print("  ", m)
sys.exit(1 if mal else 0)
