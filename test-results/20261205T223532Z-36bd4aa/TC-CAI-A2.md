# TC-CAI-A2 — Caídas sin reinicio, sin hora

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `link-local 169.254.x.x` (22:37:30.581 → 22:37:46.495 UTC)
- El banco se une al AP abierto agua-7f9af8 (intento 2)
- sta_join intento 2: ip del banco `192.168.4.2` (22:37:48.586 → 22:38:04.411 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- AP: apagado 90 s
- broker: apagado 60 s
- Dos ciclos de status más (130 s)
- log: `TC-CAI-A2-serie.log` (217 líneas)
- log: `TC-CAI-A2-mqtt.log` (149 líneas)

## Resultado

- tras el AP: caidas_red=1, caidas_broker=0, ultima_caida={'tipo': 'red', 'inicio': None, 'inicio_uptime_s': 12, 'duracion_s': 138} (tiempo del banco 138.9 s)
- tras el broker: caidas_red=1, caidas_broker=1, ultima_caida={'tipo': 'broker', 'inicio': None, 'inicio_uptime_s': 152, 'duracion_s': 63} (tiempo del banco 63.2 s)
- status de los ciclos siguientes: 2; 1/1/{'tipo': 'broker', 'inicio': None, 'inicio_uptime_s': 152, 'duracion_s': 63}; 1/1/{'tipo': 'broker', 'inicio': None, 'inicio_uptime_s': 152, 'duracion_s': 63}

**Resultado: PASS** — red 138 s y broker 63 s; 2 ciclos con los mismos valores
