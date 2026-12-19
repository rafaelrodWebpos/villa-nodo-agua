# A-17 · Comparación de FR-CAI-A1…A4 y FR-TIME-A1/A2 (agua 0.8.32) con clima 0.9.14

Hecha el 19-dic-2026, antes de escribir A1–A3 en el FSD 0.8.33. Fuente de clima: `docs/Functionality/FSD-nodo-clima.md` 0.9.14 (FR-MQTT-10/11, FR-TIME-01/07/08). La herencia de agua sigue en clima 0.9.9 (`fsd_inherits` del plan), que **no** trae estos requisitos: por eso agua los escribió propios en 0.8.20 (G2, G6).

| Agua | Clima 0.9.14 | Diferencia |
|---|---|---|
| FR-CAI-A1 (campos `caidas_red`, `caidas_broker`, `ultima_caida` al final del `status`) | §9.3 y FR-MQTT-08 | Ninguna de fondo. Agua aclara que van **después** de `eventos_perdidos` (FR-PUB-05), campo que clima no tiene. |
| FR-CAI-A2 (qué es una caída y qué no suma) | FR-MQTT-10 | Mismo criterio (T16, T22 por `wifi_down` = red; T15, T22 por `mqtt_down` = broker). Solo cambian los **nombres**: agua cita FR-CON-A1 y la reasociación de FR-CON-A2; clima cita FR-CON-08 y T27. |
| FR-CAI-A3 (contadores en RAM, 0 solo tras un arranque, tope 2³² − 1) | FR-MQTT-10 (última parte) | Ninguna. Agua lo separa en su propio ID. |
| FR-CAI-A4 (`ultima_caida`: tipo, `inicio_uptime_s`, `duracion_s`, `inicio`) | FR-MQTT-11 | Ninguna de fondo. Agua cita FR-TIME-A4 (reloj monótono) en lugar de «reloj monótono» sin más. |
| FR-TIME-A1 (principal `sntp_host` o `mqtt_host`; respaldo `pool.ntp.org`; ≤ 30 s con el principal, ≤ 75 s con el respaldo) | FR-TIME-07 + FR-TIME-01 (enmendado en 0.9.14) | Ninguna: mismos servidores y plazos. Agua dice «sustituye a clima:FR-TIME-01», que desde 0.9.14 ya dice lo mismo. |
| FR-TIME-A2 (un servidor por intento, alternando; sigue sin parar si ninguno contesta) | FR-TIME-08 | Ninguna de fondo. |
| FR-TIME-A3, A4, A5 (sin hora la protección sigue igual; todos los plazos con reloj monótono; ejercicio) | no existen en clima | **Propios de agua** (la protección de fugas y válvula no puede depender de la hora). No se heredan. |

## Conclusión

- No hay diferencia de comportamiento en FR-CAI-A1…A4 ni en FR-TIME-A1/A2: son el mismo diseño. Las únicas diferencias son nombres de requisitos del gestor de conectividad y el campo `eventos_perdidos`.
- Decisión del propietario (17-dic, A2): se **heredan** de clima. Lo que se hizo en el FSD 0.8.33: se anotó la equivalencia con clima (P44) y los requisitos de agua **se dejan con su ID**, porque el plan de pruebas y las filas de §13.3 y §17.1 los citan.
- **Queda en `fsd_pending`** (no se resuelve solo): subir `fsd_inherits` de 0.9.9 a 0.9.14 y borrar el texto propio. Cambia la herencia de todo el plan (clima 0.9.10–0.9.14) y necesita su revisión independiente.

## Ampliación 19-dic (FSD 0.8.36): todo lo que cambió en clima de la 0.9.9 a la 0.9.14

Pedido por el PM (ronda 0.8.36, punto c): ¿hace falta subir la herencia de agua a 0.9.14? Se leyó el diff completo de `FSD-nodo-clima.md` entre el commit ddf8016 (0.9.9) y la 0.9.14.

| Cambio en clima | Versión | Lo que tiene agua | ¿Obliga a subir la herencia? |
|---|---|---|---|
| E13 también por USB-Serial/JTAG | 0.9.10 | Ya se hereda aparte (`fsd_inherits_e13`) | No |
| FR-POR-10: el DNS del portal usa `IP_PKTINFO` en vez de `SO_BINDTODEVICE` (H-83) | 0.9.11 | El portal de agua aún no está en firmware; la regla SEC-06 es la misma | Sí, pero se decide cuando se escriba el portal: queda anotado abajo |
| FR-CON-08 (`IP_LOST` y 60 s sin IP), FR-CON-09 y T27 (`broker_ausente`) | 0.9.12, 0.9.13 | FR-CON-A1 y FR-CON-A2 de agua (H-93, P25), con los mismos plazos; `IP_LOST` solo con IP (0.9.13) ya está en FR-CON-A1 | No: mismo comportamiento, otros nombres |
| FR-MQTT-10/11, campos `caidas_red`, `caidas_broker`, `ultima_caida` | 0.9.14 | FR-CAI-A1…A4 (comparados arriba) | No |
| FR-TIME-01 enmendado, FR-TIME-07/08, `sntp_host` en el portal (FR-POR-03 a 9 campos, FR-POR-04, C-CFG-01 a 8 cadenas) | 0.9.14 | FR-TIME-A1/A2 y el campo `sntp_host` en el portal de agua (§17/§19) | No: mismo diseño |
| FR-MQTT-08 con 12 campos | 0.9.14 | Agua define su propio `status` (§13.1) con sus campos | No |
| Tabla de estados: columna `broker_ausente`, T01–T27 | 0.9.12 | Agua hereda T01–T26 y escribe la reasociación aparte (FR-CON-A2) | Solo al subir; sin efecto en el comportamiento |

**Conclusión.** No hay ninguna diferencia de comportamiento que agua no tenga ya escrita. La subida de `fsd_inherits` a 0.9.14 es de forma (nombres, T27 y 12 campos del `status` de clima) y cambia la base de todas las citas `clima:`: necesita su propia ronda con revisión independiente. Se deja en `fsd_pending`, ahora con esta lista. Antes de escribir el portal de agua en firmware hay que decidir FR-POR-10 (DNS con `IP_PKTINFO`), que es el único punto de la lista con efecto en código.
