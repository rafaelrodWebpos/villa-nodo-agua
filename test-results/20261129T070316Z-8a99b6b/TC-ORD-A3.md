# TC-ORD-A3 — Órdenes mal formadas

- imagen: `0.0.0-2bbc93e-bench` (variante bench, run CI 46171976513)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (07:11:24.635 → 07:11:35.781 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Publicar en valvula/set: xxxxxxxxxxxxxxxxxxxx…
- Publicar en valvula/set: {
- Publicar en valvula/set: {"accion":"x"}
- Publicar en valvula/set: {"accion":5}
- Publicar en bomba/set: xxxxxxxxxxxxxxxxxxxx…
- Publicar en bomba/set: {
- Publicar en bomba/set: {"accion":"x"}
- Publicar en bomba/set: {"accion":5}
- log: `TC-ORD-A3-serie.log` (105 líneas)
- log: `TC-ORD-A3-mqtt.log` (70 líneas)

## Resultado

- orden_rechazada: [('valvula/set', 'payload'), ('valvula/set', 'payload'), ('valvula/set', 'accion'), ('valvula/set', 'payload'), ('bomba/set', 'payload'), ('bomba/set', 'payload'), ('bomba/set', 'accion'), ('bomba/set', 'payload')]
- estados publicados tras las órdenes: 2
- líneas A6: 8

**Resultado: FAIL** — AssertionError: una orden mal formada cambió un estado: ['{"estado":"falla","bloqueo_fuga":false,"cerrada_por":"sondas"}', '{"estado":"cerrando","bloqueo_fuga":false,"cerrada_por":"sondas"}']
assert not [{'payload': '{"estado":"falla","bloqueo_fuga":false,"cerrada_por":"sondas"}', 'qos': 1, 'retain': False, 't': 1795936...do":"cerrando","bloqueo_fuga":false,"cerrada_por":"sondas"}', 'qos': 1, 'retain': False, 't': 1795936338.7725697, ...}]
