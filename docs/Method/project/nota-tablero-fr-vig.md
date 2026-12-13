# Nota para el repo del tablero — FR-VIG-01 a 05

Estos requisitos del FSD del nodo de agua no los cumple el firmware, sino Home Assistant y un
servicio externo. El nodo ya publica todo lo que hace falta. Aquí solo se dice qué pide cada uno y
qué tópico lee; la implementación va en el repo del tablero (decisión del PM, 2026-12-02).

Tópicos bajo `sitio1/zona1/<nodo>/`. El evento es JSON, con `tipo`, `ts` y, si sale de la
cola, `edad_s` (FR-PUB-04).

| Requisito | Qué pide | Lee | Campos |
|---|---|---|---|
| FR-VIG-01 | Si un servicio externo a la casa pasa 3 min sin recibir el latido de que el nodo publica `status` en vivo, aviso al teléfono en ≤ 4 min desde el último latido (FSD 0.8.23, P36; antes 15 y ≤ 20 min, igual que el tablero 0.26.0), por un canal que no dependa de la Pi ni del internet de la casa. La caída de la Pi, el switch, el router o el internet da el mismo aviso | `status` (en vivo, sin retain) | `uptime_s` cambia en cada publicación |
| FR-VIG-02 | Aviso de HA con el valor nuevo y la hora en ≤ 1 min, también cuando lo cambió una escena | `evento` con `tipo` = `casa_cerrada` | `v`, `antes`, `ts` |
| FR-VIG-03 | Aviso de HA con la lista de sondas inactivas y la hora en ≤ 1 min | `evento` con `tipo` = `sondas_config` | `inactivas`, `ts` |
| FR-VIG-04 | Aviso de HA con la hora de fin del periodo y la del evento en ≤ 1 min | `evento` con `tipo` = `consumo_permitido` | `hasta_min`, `ts` |
| FR-VIG-05 | Aviso de HA con el motivo y la hora en ≤ 1 min | `evento` con `tipo` = `falla_nvs` | `motivo`, `ts` |

En FR-VIG-01 hay que tener en cuenta FR-SEC-A2: el nodo solo puede conectarse al broker, al SNTP
y a los hosts de OTA, así que no puede mandar él mismo un latido a un servicio externo. Dónde se
genera el latido lo deciden el tablero y el propietario. Los contratos de verificación están en el FSD, junto a cada requisito.
