# TC-CAI-A3 — Caídas con la hora del nodo

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (22:47:41.967 → 22:47:53.726 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1, con salida a Internet); esperar T11
- Esperar hora_valida = true (≤ 150 s)
- AP: apagado 120 s
- broker: apagado 120 s
- log: `TC-CAI-A3-serie.log` (206 líneas)
- log: `TC-CAI-A3-mqtt.log` (145 líneas)

## Resultado

- red: {'tipo': 'red', 'inicio': 1796510950, 'inicio_uptime_s': 61, 'duracion_s': 139}; inicio − corte = 1.4 s
- broker: {'tipo': 'broker', 'inicio': 1796511129, 'inicio_uptime_s': 240, 'duracion_s': 123}; inicio − corte = 1.0 s
- contadores al final: caidas_red=1, caidas_broker=1

**Resultado: PASS** — red 139 s (inicio +1.4 s), broker 123 s (inicio +1.0 s)
