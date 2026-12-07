# JRN-01.3 — Conectar al broker y publicar status

- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/`

- Precondiciones: AP y broker del banco apagados
- Arrancar el broker, borrar los retenidos del nodo y suscribirse a sitio1/zona1/# y a su Discovery
- Resetear el DUT y levantar el AP desechable (canal 1)
- Suscriptor nuevo: status y Discovery deben estar retenidos
- log: `JRN-01.3-serie.log` (144 líneas)
- log: `JRN-01.3-mqtt.log` (101 líneas)

## Resultado

- primer mensaje: `sitio1/zona1/agua-7f9af8/status` qos=1 a +16.81 s del reset
- payload: `{"estado":"online","fw":"0.0.0-b44201e-bench","rssi":-24,"reset":"usb","uptime_s":11,"lecturas":0,"err_sensor":0,"ota":"ninguno","hora_valida":false,"eventos_perdidos":0,"caidas_red":0,"caidas_broker":0,"ultima_caida":null}`
- mensajes del nodo en la ventana: 30
- status online: 1; Last Will offline: 0 (informativo: un segundo arranque daría 2 y 1)

**Resultado: FAIL** — AssertionError: status no cumple §9.3: ['campo extra caidas_red', 'campo extra caidas_broker', 'campo extra ultima_caida'] (FR-MQTT-08)
assert not ['campo extra caidas_red', 'campo extra caidas_broker', 'campo extra ultima_caida']
