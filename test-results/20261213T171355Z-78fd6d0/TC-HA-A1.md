# TC-HA-A1 — Home Assistant: entidades de §14

- imagen: `0.0.0-7de661e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/` y `homeassistant/+/agua-xxxxxx/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (13:17:38.601-04:00 → 13:17:49.678-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado


**Resultado: SKIP** — not done: no hay Home Assistant de prueba (scripts/ha/ha_prueba.py up)
