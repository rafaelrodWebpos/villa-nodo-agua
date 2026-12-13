# JRN-01.3 — Conectar al broker y publicar status

- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/`

- Precondiciones: AP y broker del banco apagados
- Arrancar el broker, borrar los retenidos del nodo y suscribirse a sitio1/zona1/# y a su Discovery
- Resetear el DUT y levantar el AP desechable (canal 1)
- Suscriptor nuevo: status y Discovery deben estar retenidos
- log: `JRN-01.3-serie.log` (156 líneas)
- log: `JRN-01.3-mqtt.log` (77 líneas)

## Resultado

- primer mensaje: `sitio1/zona1/agua-xxxxxx/status` qos=1 a +16.72 s del reset
- payload: `{"estado":"online","fw":"0.0.0-7de661e-bench","rssi":-33,"reset":"usb","uptime_s":10,"lecturas":0,"err_sensor":0,"ota":"ninguno","hora_valida":false,"eventos_perdidos":0,"caidas_red":0,"caidas_broker":0,"ultima_caida":null}`
- mensajes del nodo en la ventana: 30
- status online: 1; Last Will offline: 0 (informativo: un segundo arranque daría 2 y 1)
- Discovery retenido: 23 de 23; faltan []; sobran []

**Resultado: PASS** — T11, status online con los 9 campos (fw=0.0.0-7de661e-bench, reset=usb) retenido; 23 configuraciones de Discovery retenidas, sin duplicados
