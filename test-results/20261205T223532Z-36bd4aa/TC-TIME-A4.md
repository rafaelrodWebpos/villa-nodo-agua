# TC-TIME-A4 — Hora por el respaldo con la Pi sin NTP

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (22:55:45.265 → 22:55:55.648 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1, con salida a Internet); esperar T11
- Esperar «sntp: sincronizado» (≤ 120 s)
- log: `TC-TIME-A4-serie.log` (92 líneas)

## Resultado

- secuencia desde wifi_up: ['inicio 192.168.4.1', 'inicio 192.168.4.1', 'inicio 192.168.4.1', 'fallo', 'inicio pool.ntp.org', 'sinc']
- sincronizado a 32.42 s de wifi_up (≤ 75 s)

**Resultado: PASS** — principal 192.168.4.1, fallo, respaldo pool.ntp.org; sincronizado a 32.42 s
