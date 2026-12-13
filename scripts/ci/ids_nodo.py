"""Regla del propietario (§3.1, §3.3): ningún ID de nodo real en el repo público. El ID sale de los 3
últimos bytes de la MAC (FR-ID-01: «agua-» + 6 hex), así que es un trozo de MAC.

Dos modos:
- `--diff BASE`: revisa solo las líneas que agrega el PR (BASE...HEAD). Un ID real nuevo pone la CI
  en rojo.
- sin argumentos: cuenta los IDs reales del árbol actual y avisa (::warning) sin fallar. La evidencia
  vieja de test-results/ los trae; limpiarla (y el historial) es decisión del propietario.

Valen los marcadores de las pruebas y del FSD: ddeeff (de AA:BB:CC:DD:EE:FF), 000bf0, a1b2c3 y
xxxxxx (no es hex).
Uso: python3 ids_nodo.py [--diff BASE] [raíz]"""
import pathlib, re, subprocess, sys

PREFIJOS = "agua|clima|sauna|piscina|jacuzzi|tablero|gas|bomba|nodo"
ID = re.compile(rf"(?<![0-9A-Za-z])(?:{PREFIJOS})-([0-9a-fA-F]{{6}})(?![0-9A-Za-z])")
MARCADORES = {"ddeeff", "000bf0", "a1b2c3"}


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
        if f.is_file():
            datos = f.read_bytes()
            if b"\0" not in datos[:8192]:
                yield nombre, datos.decode("utf-8", errors="ignore")


def main(argv):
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
    fuera = sorted(n for n in con if not n.startswith("test-results/"))
    print(f"::warning title=IDs de nodo::{sum(con.values())} ID(s) real(es) en {len(con)} archivo(s) "
          f"({len(con) - len(fuera)} de test-results/); limpiarlos es decisión del propietario")
    for n in fuera[:50]:
        print("   fuera de test-results/:", n)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
