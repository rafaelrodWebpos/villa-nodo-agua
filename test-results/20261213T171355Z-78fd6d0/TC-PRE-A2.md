# TC-PRE-A2 — Presión en psi y p_min_psi

- imagen: `0.0.0-7de661e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/` y `homeassistant/+/agua-xxxxxx/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (13:18:33.310-04:00 → 13:18:44.718-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Esperar una publicación de presion (cada 60 s) y el Discovery
- config/set p_min_psi = 10,5; luego 2 y 76 (fuera de rango); luego 7
- log: `TC-PRE-A2-serie.log` (100 líneas)
- log: `TC-PRE-A2-mqtt.log` (61 líneas)

## Resultado

- presion: 1 publicaciones; última: {"v": 35.42, "u": "psi", "valido": true}
- Discovery de la presión: unit_of_measurement = psi
- config/state inicial: p_min_psi = 7; p_min_bar presente: False
- tras p_min_psi=10,5: 10.5; rechazos de 2 y 76: 2; config/state con los rechazos: 0; tras volver a 7: 7
- consola A4: []

**Resultado: PASS** — presion en psi (1 publicaciones), HA en psi, p_min_psi 7 → 10,5 → 7, 2 y 76 rechazados
