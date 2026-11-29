# TC-PUB-A2 — Retenidos y medidas

- imagen: `0.0.0-2bbc93e-bench` (variante bench, run CI 46171976513)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (07:18:01.947 → 07:18:12.540 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- 5 min en OPERATIVO
- Reiniciar el broker y esperar la reconexión
- log: `TC-PUB-A2-serie.log` (165 líneas)
- log: `TC-PUB-A2-mqtt.log` (121 líneas)

## Resultado

- publicaciones en 5 min: {'nivel': 5, 'presion': 5, 'corriente_bomba': 5, 'medidor': 5}
- tópicos tras reiniciar el broker: ['bomba/state', 'config/state', 'corriente_bomba', 'flotador', 'fuga/1', 'fuga/2', 'fuga/3', 'fuga/4', 'fuga/5', 'fuga/6', 'fuga/7', 'fuga/8', 'medidor', 'nivel', 'presion', 'red', 'status', 'valvula/state']
- faltan: []

**Resultado: PASS** — 18 tópicos retenidos reaparecen; medidas {'nivel': 5, 'presion': 5, 'corriente_bomba': 5, 'medidor': 5}
