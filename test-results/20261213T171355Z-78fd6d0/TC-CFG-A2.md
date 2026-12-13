# TC-CFG-A2 — config/set

- imagen: `0.0.0-7de661e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/` y `homeassistant/+/agua-xxxxxx/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (13:20:02.940-04:00 → 13:20:13.660-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- t_seco_s=15
- Rechazos: t_seco_s=0, 9999; xyz=1; sonda_activa[1], mqtt_host, wifi_ssid, i_marcha_a, i_seco_a, rango, altura
- casa_cerrada: true → false, false → false, false → true
- Reiniciar el nodo y esperar T11: config/state debe traer t_seco_s=15
- log: `TC-CFG-A2-serie.log` (382 líneas)
- log: `TC-CFG-A2-mqtt.log` (158 líneas)

## Resultado

- config/state tras t_seco_s=15: t_seco_s=15
- rechazos: 10 de 10; config/state publicados con los rechazos: 0
- eventos casa_cerrada: [(False, True), (True, False)]; config/state: 3
- tras el reinicio: t_seco_s=15, casa_cerrada=True

**Resultado: PASS** — t_seco_s=15 aceptado y persistente; 10 rechazos sin cambio; casa_cerrada con 2 eventos y 3 config/state
