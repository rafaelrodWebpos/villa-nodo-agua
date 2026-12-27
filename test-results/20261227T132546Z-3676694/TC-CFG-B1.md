# TC-CFG-B1 — Configuración conservada al grabar encima

- imagen vieja: `0.0.0-e814789-bench`; imagen nueva: `0.0.0-ddc93aa-bench`

- NVS en blanco en SLOT2
- imagen: `0.0.0-e814789-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/` y `homeassistant/+/agua-xxxxxx/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.x.2` (09:42:54.816-04:00 → 09:43:05.313-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Imagen vieja: ejercicio_dias=40 y consumo_diario_l=80 (unidad anterior) por config/set
- Grabar encima la imagen nueva, sin borrar la NVS; esperar T11
- Imagen nueva: nivel_flotador_pct=40 por config/set; reiniciar y esperar T11
- log: `TC-CFG-B1-serie.log` (425 líneas)
- log: `TC-CFG-B1-mqtt.log` (200 líneas)
- Dejar la ES32-A como estaba: NVS en blanco y PORTAL (SLOT2)

## Resultado

- imagen vieja tras config/set: {'ejercicio_dias': 40, 'consumo_diario_gal': None, 'nivel_flotador_pct': None}
- imagen nueva grabada encima: {'ejercicio_dias': 40, 'consumo_diario_gal': 21, 'nivel_flotador_pct': 20} (status online con la versión nueva: True)
- tras nivel_flotador_pct=40: {'ejercicio_dias': 40, 'consumo_diario_gal': 21, 'nivel_flotador_pct': 40}; tras reiniciar: {'ejercicio_dias': 40, 'consumo_diario_gal': 21, 'nivel_flotador_pct': 40}

**Resultado: PASS** — la imagen nueva conserva ejercicio_dias=40 y convierte consumo_diario_l=80 (unidad anterior) a consumo_diario_gal=21, toma nivel_flotador_pct=20 de fábrica, y nivel_flotador_pct=40 sobrevive al reinicio; la ES32-A queda en PORTAL
