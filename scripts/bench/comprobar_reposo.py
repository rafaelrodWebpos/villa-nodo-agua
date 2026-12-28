#!/usr/bin/env python3
"""A-41 · el banco quedó en reposo: AP y broker apagados, nadie en el panel y el SLOT2 libre. Solo lee la API.
Sale 0 y dice «banco en reposo»; 1 si algo quedó puesto; 2 si no se pudo leer. No imprime la dirección ni el token."""
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.request


def que_falta(ap, broker, panel, devs, slot="SLOT2", libre=False):
    """Con `libre` (antes de una prueba) el AP y el broker pueden estar puestos."""
    mal = []
    if not libre and ap.get("active") is not False:
        mal.append("el AP no consta apagado")
    if not libre and broker.get("running") is not False:
        mal.append("el broker no consta apagado")
    if panel.get("active"):
        mal.append("queda una prueba abierta en el panel")
    devs = devs if isinstance(devs, list) else devs.get("devices", devs.get("slots", []))
    s = next((d for d in devs if d.get("label") == slot), None)
    if not s or not s.get("present"):
        mal.append(f"{slot} no está presente")
    elif s.get("state") != "idle" or s.get("debugging"):
        mal.append(f"{slot} está ocupado")
    return mal


def contenedores(salida):
    """Falta que se ve en `docker ps`: un contenedor del piloto usa el mismo banco (lo mismo que mira dejar_operativo.sh)."""
    return ["corre un contenedor del piloto"] if "piloto" in salida.lower() else []


def main():
    libre = "--libre" in sys.argv[1:]
    raiz = pathlib.Path(__file__).resolve().parents[2]
    try:
        env = dict(re.findall(r"^(TESTBENCH_\w+)=[\"']?(.*?)[\"']?\s*$", (raiz / ".env").read_text(), re.M))
        env.update({k: v for k, v in os.environ.items() if k.startswith("TESTBENCH_")})

        def api(ruta):
            req = urllib.request.Request(env["TESTBENCH_URL"].rstrip("/") + "/api/" + ruta, headers={"X-Harness-Token": env["TESTBENCH_TOKEN"]})
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.load(r)
        mal = que_falta(api("wifi/ap_status"), api("mqtt/status"), api("test/progress"), api("devices"), libre=libre)
        if libre:
            mal += contenedores(subprocess.run(["docker", "ps", "--format", "{{.Image}} {{.Names}}"], capture_output=True,
                                               text=True, timeout=30, check=True).stdout)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        print(f"NO SE PUDO LEER el banco ({type(e).__name__})")
        return 2
    print(("banco libre" if libre else "banco en reposo") if not mal else "falta: " + "; ".join(mal))
    return 1 if mal else 0


if __name__ == "__main__":
    sys.exit(main())
