#!/usr/bin/env python3
"""A-53: estado de las sondas según los mensajes retenidos del broker del banco. Solo lee.

  python3 scripts/bench/leer_sondas.py          # usa TESTBENCH_URL; necesita paho (imagen del banco)

Escribe en la salida {"online": bool, "sondas": {"1": "seca", …}}, sin el nombre del nodo ni la dirección.
Código 2 si no se pudo leer (broker apagado o filtrado, o contesta más de un nodo).
"""
import json
import os
import sys
import time
from urllib.parse import urlparse

FILTROS = ["+/+/+/status", "+/+/+/fuga/+"]


def resumir(mensajes):
    """mensajes: [(tópico, payload en texto)] retenidos. None si no hay exactamente un nodo."""
    nodos, online, sondas = set(), False, {}
    for topico, carga in mensajes:
        partes = topico.split("/")
        try:
            estado = json.loads(carga).get("estado")
        except (ValueError, AttributeError):
            continue
        nodos.add("/".join(partes[:3]))
        if partes[3:] == ["status"]:
            online = estado == "online"
        elif len(partes) == 5 and partes[3] == "fuga" and partes[4] in "12345678" and isinstance(estado, str):
            sondas[partes[4]] = estado
    return {"online": online, "sondas": sondas} if len(nodos) == 1 else None


def main():
    import paho.mqtt.client as mqtt
    recibidos = []
    cli = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv311)
    cli.on_message = lambda _c, _u, m: recibidos.append((m.topic, m.payload.decode("utf-8", "replace"))) if m.retain else None
    cli.on_connect = lambda c, *_a: c.subscribe([(f, 1) for f in FILTROS])
    try:
        cli.connect(urlparse(os.environ["TESTBENCH_URL"]).hostname, 1883, keepalive=30)
    except (OSError, KeyError, ValueError) as e:
        print(f"no se pudo leer el broker ({type(e).__name__})", file=sys.stderr)
        return 2
    cli.loop_start()
    time.sleep(3)
    cli.loop_stop()
    cli.disconnect()
    res = resumir(recibidos)
    if res is None:
        print("los retenidos no son de un solo nodo (o no hay ninguno)", file=sys.stderr)
        return 2
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
