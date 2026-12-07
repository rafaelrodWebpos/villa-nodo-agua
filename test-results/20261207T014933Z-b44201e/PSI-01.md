# PSI-01 — Presión en psi y p_min_psi

- imagen: `0.0.0-b44201e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (01:52:33.185 → 01:52:43.995 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Esperar una publicación de presion (cada 60 s) y el Discovery
- config/set p_min_psi = 10,5; luego 2 y 76 (fuera de rango); luego 7
- log: `PSI-01-serie.log` (91 líneas)
- log: `PSI-01-mqtt.log` (61 líneas)

## Resultado

- presion: 1 publicaciones; última: {"u": "psi", "valido": false}
- Discovery de la presión: unit_of_measurement = psi
- config/state inicial: p_min_psi = 7; p_min_bar presente: False
- tras p_min_psi=10,5: 10.5; rechazos de 2 y 76: 3; config/state con los rechazos: 0; tras volver a 7: None
- consola A4: []

**Resultado: FAIL** — AssertionError: rechazos 3/2; config/state 0
assert (3 == 2)
 +  where 3 = len([(1796608392.82231, {'edad_s': 0, 'motivo': 'payload', 'orden': 'config/set', 'tipo': 'orden_rechazada'}), (1796608394...chazada'}), (1796608396.7326548, {'edad_s': 0, 'motivo': 'ocupado', 'orden': 'config/set', 'tipo': 'orden_rechazada'})])
