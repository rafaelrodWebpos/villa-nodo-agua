"""Regla del propietario (§3.1, §3.3): ningún ID de nodo real en el repo público. El ID sale de los 3
últimos bytes de la MAC (FR-ID-01: «agua-» + 6 hex), así que es un trozo de MAC.

Modos:
- `--diff BASE`: revisa solo las líneas que agrega el PR (BASE...HEAD). Un ID real nuevo pone la CI
  en rojo.
- sin argumentos: revisa el árbol actual; un ID real pone la CI en rojo. Cubre también la evidencia
  que va directo a main sin PR. El árbol se limpió el 12-dic-2026 (Rafael, opción 1); el historial
  queda como está.
- `--redactar ARCHIVO...`: cambia en el sitio cada ID real por `<prefijo>-xxxxxx`. Lo usan los
  scripts del banco al traer la evidencia; benchlib usa `redactar()` al escribirla.

Valen los marcadores de las pruebas y del FSD: ddeeff (de AA:BB:CC:DD:EE:FF), 000bf0, a1b2c3 y
xxxxxx (no es hex).
Uso: python3 ids_nodo.py [--diff BASE] [raíz]"""
import pathlib, re, subprocess, sys

PREFIJOS = "agua|clima|sauna|piscina|jacuzzi|tablero|gas|bomba|nodo"
# Separador «-» (ID, tópicos, unique_id «agua-<id>_<sensor>») o «_» (entity_id de HA, que cambia
# «-» por «_»: sensor.agua_<id>_presion). Aviso de HARNESS, 12-dic-2026.
ID = re.compile(rf"(?<![0-9A-Za-z])(?:{PREFIJOS})[-_]([0-9a-fA-F]{{6}})(?![0-9A-Za-z])")
MARCADORES = {"ddeeff", "000bf0", "a1b2c3"}


def redactar(texto):
    """Cada ID real pasa a «<prefijo>-xxxxxx»; los marcadores se quedan."""
    return ID.sub(lambda m: m.group(0) if m.group(1).lower() in MARCADORES
                  else m.group(0)[:-6] + "xxxxxx", texto)


def ids_reales(texto):
    return [m.group(0) for m in ID.finditer(texto) if m.group(1).lower() not in MARCADORES]


def lineas_agregadas(root, base):
    diff = subprocess.run(["git", "-C", str(root), "diff", "--unified=0", "--no-color", f"{base}...HEAD"],
                          capture_output=True, check=True).stdout.decode("utf-8", errors="ignore")
    archivo = None
    for ln in diff.splitlines():
        if ln.startswith("+++ "):
            archivo = ln[6:] if ln.startswith("+++ b/") else None
        elif ln.startswith("+") and archivo:
            yield archivo, ln[1:]


def arbol(root):
    nombres = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True,
                             check=True).stdout.decode().split("\0")
    for nombre in filter(None, nombres):
        f = root / nombre
        if f.is_file():     # sin saltar «binarios»: un log serie con NUL también se revisa
            yield nombre, f.read_bytes().decode("utf-8", errors="ignore")


def main(argv):
    if argv[:1] == ["--redactar"]:
        for nombre in argv[1:]:
            f = pathlib.Path(nombre)
            texto = f.read_bytes().decode("utf-8", errors="surrogateescape")   # también logs serie con NUL
            nuevo = redactar(texto)
            if nuevo != texto:
                f.write_bytes(nuevo.encode("utf-8", errors="surrogateescape"))
        return 0
    base = None
    if argv[:1] == ["--diff"]:
        base, argv = argv[1], argv[2:]
    root = pathlib.Path(argv[0] if argv else ".")
    if base:
        mal = [f"{a}: {i}" for a, ln in lineas_agregadas(root, base) for i in ids_reales(ln)]
        print("IDs de nodo nuevos en el PR:", "sin hallazgos" if not mal else f"{len(mal)} hallazgo(s)")
        for m in mal[:50]:
            print("  ", m, "(cámbialo por agua-xxxxxx o redáctalo)")
        return 1 if mal else 0
    por_archivo = {n: len(ids_reales(t)) for n, t in arbol(root)}
    con = {n: c for n, c in por_archivo.items() if c}
    if not con:
        print("IDs de nodo en el árbol: sin hallazgos")
        return 0
    print(f"IDs de nodo en el árbol: {sum(con.values())} en {len(con)} archivo(s)")
    for n in sorted(con)[:50]:
        print(f"   {n}: {con[n]} (cámbialo por agua-xxxxxx: python3 scripts/ci/ids_nodo.py --redactar {n})")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
