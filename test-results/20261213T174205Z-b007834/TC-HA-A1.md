# TC-HA-A1 — Home Assistant: entidades de §14

- imagen: `0.0.0-7de661e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/` y `homeassistant/+/agua-xxxxxx/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (13:42:44.577-04:00 → 13:42:56.060-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Home Assistant de prueba 2026.10.4 en la laptop (instancia nueva)

- Reset y AP arriba; esperar T11 y el dispositivo en Home Assistant
- Reinicio 1 de 3; esperar el status de T11
- reinicio 1: status de T11 a 11.1 s del reset, uptime_s=5
- Reinicio 2 de 3; esperar el status de T11
- reinicio 2: status de T11 a 10.7 s del reset, uptime_s=4
- Reinicio 3 de 3; esperar el status de T11
- reinicio 3: status de T11 a 10.7 s del reset, uptime_s=4
- log: `TC-HA-A1-serie.log` (589 líneas)

## Resultado

- conexión: 1 dispositivo(s), 23 entidades
- reinicio 1: 1 dispositivo(s), 23 entidades
- reinicio 2: 1 dispositivo(s), 23 entidades
- reinicio 3: 1 dispositivo(s), 23 entidades

## Entidades (último reinicio)

- `valve.agua_valvula` = closing
- `switch.agua_bomba` = off
- `binary_sensor.agua_fuga_1` = on
- `binary_sensor.agua_fuga_2` = on
- `binary_sensor.agua_fuga_3` = on
- `binary_sensor.agua_fuga_4` = on
- `binary_sensor.agua_fuga_5` = on
- `binary_sensor.agua_fuga_6` = on
- `binary_sensor.agua_fuga_7` = on
- `binary_sensor.agua_fuga_8` = on
- `binary_sensor.agua_flotador` = off
- `binary_sensor.agua_red` = off
- `sensor.agua_nivel` = unknown
- `sensor.agua_nivel_pct` = unknown
- `sensor.agua_presion` = 244.83282107
- `sensor.agua_corriente_bomba` = 0.93
- `sensor.agua_vbat` = 5.12
- `sensor.agua_estado_bateria` = critica
- `sensor.agua_medidor_total` = 0.0
- `sensor.agua_medidor_caudal` = 0
- `button.agua_rearmar_bomba` = unknown
- `button.agua_ejercicio` = unknown
- `event.agua_evento` = 2026-12-13T17:43:59.517+00:00

**Resultado: PASS** — 1 dispositivo «Agua sitio1 zona1» con 23 entidades tras conectar y tras 3 reinicios
