# TC-CAI-A4 — Contadores a cero tras un reinicio

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (22:44:52.535 → 22:45:06.652 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- AP (precondición): apagado 30 s
- «reiniciar» por la consola (USB-Serial/JTAG)
- AP: apagado 30 s
- log: `TC-CAI-A4-serie.log` (384 líneas)
- log: `TC-CAI-A4-mqtt.log` (188 líneas)

## Resultado

- antes del reinicio: caidas_red=1
- boot: reset=sw
- primer status tras el reinicio: caidas_red=0, caidas_broker=0, ultima_caida=None, reset=sw
- tras otro corte de 30 s: caidas_red=1

**Resultado: PASS** — 0, 0, null y reset=sw tras «reiniciar»; un corte nuevo cuenta 1
