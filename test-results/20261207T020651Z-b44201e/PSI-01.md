# PSI-01 — Presión en psi y p_min_psi

- imagen: `0.0.0-b44201e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (02:09:31.553 → 02:09:43.250 UTC)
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
- tras p_min_psi=10,5: 7; rechazos de 2 y 76: 2; config/state con los rechazos: 0; tras volver a 7: 7
- consola A4: []

**Resultado: FAIL** — AssertionError: tras p_min_psi=10,5: {'t_carrera_max_s': 30, 'ejercicio_dias': 30, 'ejercicio_hora': 3, 'casa_cerrada': True, 'zumbador_activo': True, 'zumbador_min': 5, 'nivel_critico_pct': 10, 'nivel_rearme_pct': 30, 't_rearme_min': 10, 'intentos_max': 3, 'p_min_psi': 7, 't_seco_s': 10, 'ciclado_max': 6, 'ciclado_ventana_min': 60, 'galones_por_pulso': 1, 'consumo_alerta_l': 20, 'consumo_ventana_min': 60, 'consumo_margen_min': 120, 'consumo_diario_l': 50}
assert ({'casa_cerrada': True, 'ciclado_max': 6, 'ciclado_ventana_min': 60, 'consumo_alerta_l': 20, ...} and 7 == 10.5)
 +  where 7 = <built-in method get of dict object at 0x7388bafb7e40>('p_min_psi')
 +    where <built-in method get of dict object at 0x7388bafb7e40> = {'casa_cerrada': True, 'ciclado_max': 6, 'ciclado_ventana_min': 60, 'consumo_alerta_l': 20, ...}.get
