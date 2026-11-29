# TC-ORD-A4 — Órdenes con retain

- imagen: `0.0.0-2bbc93e-bench` (variante bench, run CI 46171976513)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (07:12:59.855 → 07:13:11.402 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Publicar las tres órdenes con retain antes de que el nodo se conecte
- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- log: `TC-ORD-A4-serie.log` (90 líneas)
- log: `TC-ORD-A4-mqtt.log` (54 líneas)

## Resultado

- líneas «ignorada (retain)»: 3
- eventos con efecto: 0
- config/state: casa_cerrada=True

**Resultado: PASS** — las tres órdenes retenidas se ignoraron; casa_cerrada sigue true
