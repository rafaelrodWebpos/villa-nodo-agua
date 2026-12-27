#!/usr/bin/env python3
"""A-50 PR 2 · candados de la OTA sobre la imagen ya construida y sobre el repo (plan-a50-ota.md §3).

  python3 scripts/ci/ota_candados.py <dir de build> <nombre de la app> <variante>

1. CONFIG_NODO_OTA=y solo en las variantes ota-banco y ota-mala, y siempre con la imagen de banco.
2. Sin la OTA, el programa (.elf) no contiene la descarga.
3. La imagen de producción no contiene ninguna llave ni certificado de banco (archivos *banco*/*bench* .pem, .der o .crt).
4. El repo no tiene llaves privadas, y la llave de banco y la de producción son distintas.
Sale 0 si todo cumple; 1 con cada falla escrita.
"""
import base64
import binascii
import pathlib
import re
import subprocess
import sys

VARIANTES_OTA = ("ota-banco", "ota-mala")
DESCARGA = (b"esp_https_ota_begin", b"esp_https_ota_perform", b"ota_descarga")   # símbolos de la descarga
PRIVADA = re.compile(rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----\s*[A-Za-z0-9+/]{40}")


def _activo(sdkconfig, nombre):
    return re.search(rf"^{nombre}=y", sdkconfig, re.M) is not None


def cuerpos(ruta):
    """Las formas en que una llave o certificado puede quedar dentro de un programa: DER y base64 (una línea)."""
    crudo = ruta.read_bytes()
    bloques = re.findall(rb"-----BEGIN [^-]+-----(.*?)-----END [^-]+-----", crudo, re.S)
    if not bloques:
        return [crudo]                                           # ya es DER
    out = []
    for b in bloques:
        texto = b"".join(b.split())
        out.append(texto[:64])                                   # la primera línea del PEM
        try:
            out.append(base64.b64decode(texto, validate=True))
        except (binascii.Error, ValueError):
            pass
    return out


def _materiales(raiz, archivos, marcas):
    return [raiz / a for a in archivos
            if a.lower().endswith((".pem", ".der", ".crt")) and any(m in a.lower() for m in marcas)]


def revisar(sdkconfig, elf, imagen, variante, raiz, archivos):
    """Lista de fallas. `archivos`: rutas versionadas del repo, relativas a `raiz`."""
    fallas = []
    ota = _activo(sdkconfig, "CONFIG_NODO_OTA")
    banco = _activo(sdkconfig, "CONFIG_NODO_BENCH_BUILD")
    if ota and variante not in VARIANTES_OTA:
        fallas.append(f"la variante «{variante}» lleva la OTA encendida (solo {', '.join(VARIANTES_OTA)})")
    if ota and not banco:
        fallas.append("OTA encendida en una imagen que no es de banco")
    if not ota:
        fallas += [f"sin OTA, el programa contiene la descarga ({s.decode()})" for s in DESCARGA if s in elf]
    de_banco = _materiales(raiz, archivos, ("banco", "bench"))
    if not banco:
        for ruta in de_banco:
            if any(c and c in imagen for c in cuerpos(ruta)):
                fallas.append(f"la imagen de producción contiene {ruta.relative_to(raiz)}")
    for a in archivos:
        ruta = raiz / a
        if ruta.is_file() and PRIVADA.search(ruta.read_bytes()):
            fallas.append(f"llave privada en el repo: {a}")
    prod = [c for r in _materiales(raiz, archivos, ("produccion", "production")) for c in cuerpos(r)]
    if any(c in prod for r in de_banco for c in cuerpos(r)):
        fallas.append("la llave de banco y la de producción son la misma")
    return fallas


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    b, app, variante = pathlib.Path(argv[0]), argv[1], argv[2]
    raiz = pathlib.Path(__file__).resolve().parents[2]
    archivos = subprocess.run(["git", "ls-files", "-z"], cwd=raiz, capture_output=True, text=True,
                              check=True).stdout.split("\0")
    fallas = revisar((b / "sdkconfig").read_text(), (b / f"{app}.elf").read_bytes(), (b / f"{app}.bin").read_bytes(),
                     variante, raiz, [a for a in archivos if a])
    for f in fallas:
        print("FALLA", f)
    print(f"candados de la OTA ({variante}): {len(fallas)} fallas")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
