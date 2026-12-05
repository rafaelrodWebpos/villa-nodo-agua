#!/usr/bin/env python3
"""Paquete de Home Assistant de las sondas de fuga, sacado del archivo de la casa (D25).
Pone a cada `binary_sensor.agua_fuga_<n>` el nombre de su zona y los atributos `zona_id`,
`zona_tipo` y `zona_clase`, para que las automatizaciones usen el tipo y la clase de la zona,
nunca el nombre de un cuarto. Las sondas no instaladas (zona null) no se tocan.
El paquete generado es de la casa: va a `packages/` de HA, nunca al repo.
  python3 scripts/casa/ha_agua.py <casa.yaml> <salida.yaml>"""
import pathlib
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import casa_agua  # noqa: E402

CABECERA = ("# GENERADO por villa-nodo-agua scripts/casa/ha_agua.py desde el archivo de la casa.\n"
            "# No editar a mano: cambiar el archivo de la casa y volver a generar.\n")


def paquete(casa):
    zonas = {z["id"]: z for z in casa["zonas"]}
    custom = {}
    for s in sorted(casa["nodo_agua"]["sondas"], key=lambda s: s["n"]):
        z = zonas.get(s.get("zona"))
        if z is None:
            continue
        custom[f"binary_sensor.agua_fuga_{s['n']}"] = {
            "friendly_name": f"Fuga · {z['nombre']}",
            "zona_id": z["id"], "zona_tipo": z.get("tipo"), "zona_clase": casa_agua.clase(z)}
    return {"homeassistant": {"customize": custom}}


def main(argv):
    if len(argv) != 3:
        print(__doc__.splitlines()[-1].strip())
        return 2
    casa = yaml.safe_load(pathlib.Path(argv[1]).read_text(encoding="utf-8"))
    err = casa_agua.validar(casa)
    for e in err:
        print(f"ERROR {e}")
    if err:
        return 1
    texto = CABECERA + yaml.safe_dump(paquete(casa), allow_unicode=True, sort_keys=False)
    pathlib.Path(argv[2]).write_text(texto, encoding="utf-8")
    print(f"{argv[2]}: {len(paquete(casa)['homeassistant']['customize'])} sondas")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
