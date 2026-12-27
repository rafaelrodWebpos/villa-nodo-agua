"""Deja la ES32-A (SLOT2) en OPERATIVO contra el broker del banco, con el AP y el broker ENCENDIDOS.

Para TC-DIAG-B1 y TC-VAL-B2, que arrancan de OPERATIVO (la regresión corta termina en PORTAL con la NVS
en blanco). Es la misma ruta de JRN-01.2 y JRN-01.3 (aprovisionar por el portal, subir el AP y el broker,
reset, T11) pero sin apagar al final. Si algo falla, apaga lo que encendió. `apagar_banco` lo cierra.

Las piezas del banco (aprovisionar, esperar_lineas, suscriptor) se inyectan: tests/host/test_operativo.py
corre esto con un banco falso, sin hardware.
"""
import json
import os
import time

BROKER_BANCO = "192.168.4.1"   # el broker mosquitto del banco visto desde su AP (igual que JRN-01.2)
T11_ESPERA_S = 90              # desde el reset hasta OPERATIVO: el peor caso medido (60 s) × 1,5
LINEA_T08 = "con: CONECTANDO_WIFI -> CONECTANDO_BROKER (wifi_up)"
LINEA_T11 = "con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)"


def dejar_operativo(tb, slot, nodo, c, tmp_dir, aprovisionar, esperar_lineas, suscriptor, ahora=time.time):
    base = f"sitio1/zona1/{nodo}"
    ssid, clave = aprovisionar(tb, slot, nodo, c, tmp_dir, mqtt_host=BROKER_BANCO)
    ap_on = broker_on = False
    try:
        c.step("Arrancar el broker del banco")
        tb.mqtt_start(); broker_on = True
        c.step("Reset de la ES32-A y AP del banco arriba (canal 1); debe llegar a OPERATIVO")
        t0 = ahora()
        tb.serial_reset(slot)
        tb.ap_start(ssid, clave, channel=1); ap_on = True
        puente = os.environ.get("BANCO_MQTT_PORT", "1883") != "1883"      # TC-PUB-A7: el puente lo abre después la prueba
        linea = LINEA_T08 if puente else LINEA_T11
        vistas = esperar_lineas(tb, slot, t0, [linea], timeout=T11_ESPERA_S)
        if not any(linea in e.get("text", "") for e in vistas):
            raise AssertionError(f"sin «{linea}» en {T11_ESPERA_S} s")
        if puente:
            c.note("- ES32-A con red y apuntando al puente de TC-PUB-A7; AP y broker del banco ENCENDIDOS", "")
            return nodo
        c.step("Comprobar el status retenido del nodo en el broker (online)")
        with suscriptor(tb, [f"{base}/status"]) as sub:
            time.sleep(3)
            ret = [m for m in sub.mensajes() if m["topic"] == f"{base}/status" and m["payload"]]
        if not ret or not ret[-1]["retain"] or json.loads(ret[-1]["payload"]).get("estado") != "online":
            raise AssertionError("el status retenido del nodo no dice online")
    except BaseException:
        apagar_banco(tb, ap_on, broker_on)
        raise
    c.note(f"- firmware de la ES32-A (status retenido): {json.loads(ret[-1]['payload']).get('fw') or 'NO LEÍDO'}", "")
    c.note("- ES32-A en OPERATIVO; AP y broker del banco ENCENDIDOS (se apagan con `--apagar`)", "")
    return nodo


def apagar_banco(tb, ap=True, broker=True):
    """Apaga el AP y el broker del banco, cada uno aunque el otro falle."""
    errores = []
    for activo, accion in ((ap, tb.ap_stop), (broker, tb.mqtt_stop)):
        if activo:
            try:
                accion()
            except Exception as e:  # noqa: BLE001
                errores.append(repr(e))
    if errores:
        raise RuntimeError("no se pudo apagar: " + "; ".join(errores))
