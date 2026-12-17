# TC-PUB-A2 — Retenidos y medidas

- imagen: `0.0.0-c6aa677-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-xxxxxx/` y `homeassistant/+/agua-xxxxxx/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (20:44:21.559-04:00 → 20:44:38.960-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- 5 min en OPERATIVO
- Reiniciar el broker y esperar la reconexión
- log: `TC-PUB-A2-serie.log` (181 líneas)
- log: `TC-PUB-A2-mqtt.log` (135 líneas)

## Resultado

- publicaciones en 5 min: {'nivel': 5, 'presion': 5, 'corriente_bomba': 5, 'medidor': 5}
- tópicos tras reiniciar el broker: ['bateria', 'bomba/state', 'config/state', 'corriente_bomba', 'flotador', 'fuga/1', 'fuga/2', 'fuga/3', 'fuga/4', 'fuga/5', 'fuga/6', 'fuga/7', 'fuga/8', 'medidor', 'nivel', 'presion', 'red', 'status', 'valvula/state']
- faltan: []

**Resultado: PASS** — 18 tópicos retenidos reaparecen; medidas {'nivel': 5, 'presion': 5, 'corriente_bomba': 5, 'medidor': 5}
