# Plantilla: condiciones para instalar un nodo

Una lista única por nodo, con todo lo que debe cumplirse antes de grabarlo, instalar su software y ponerlo en marcha. Sale de la del
agua (`condiciones-instalar-agua.md`). Se copia como `condiciones-instalar-<nodo>.md`; el detalle y el texto que manda siguen en el
documento de origen de cada fila. No cambia el FSD, el plan ni las puertas.

## Cómo llenarla

- **Quién la cumple:** el rol que la hace (propietario, sesión del nodo, sesión del tablero, auditor independiente) y dónde: laptop, banco, Pi o casa.
- **Evidencia:** lo que se puede abrir y comprobar (prueba del plan, archivo en `test-results/`, PR, hoja de datos, firma de la puerta). Sin evidencia no está cumplida.
- **Bloquea:** «sí» si no se puede pasar de fase sin ella; «no» si se puede cumplir después, y entonces se dice hasta cuándo.
- **Estado:** `sin hacer`, `en laptop` (escrito o probado solo en la laptop), `en banco`, `cumplida` o `no aplica` (con el motivo). Se pone la fecha.
- **Decide el propietario:** «sí» cuando la fila pide una decisión suya (seguridad, dinero, riesgo aceptado, cambio del FSD o de una puerta); ahí se anota qué decidió y cuándo.
- No se borran filas: la que no aplica queda como `no aplica`. No se escriben datos de la casa ni de la red.

## Cabecera

Nodo: … · Fecha: … · `main`: … · FSD: … · Nivel de riesgo: CRÍTICO / IMPORTANTE / CONFORT · **Nada de lo de abajo está instalado** (o qué sí).

## 1. Antes de grabar el nodo

| # | Condición | Quién la cumple | Evidencia | Bloquea | Estado | Decide el propietario |
|---|---|---|---|---|---|---|
| F1 | Cada actuador aguanta el peor ciclo que puede pedirle el firmware (reintentos, reinicios, fallas a la vez), con su hoja de datos; si no, hay tope | | | sí | | |
| F2 | El nodo se recupera solo de un cuelgue y de un reinicio a mitad de una acción, probado en la placa real | | | sí | | |
| F3 | Imagen de banco del código actual, migración de la configuración guardada (NVS) desde la versión anterior y vuelta atrás controlada | | | sí | | |
| F4 | Arranque sin configuración guardada o con la NVS dañada: estado seguro y aviso | | | sí | | |
| F5 | Pruebas de banco de cada sensor, actuador y entrada según su nivel de riesgo | | | sí | | |
| F6 | Puertas del nodo abiertas y ninguna prueba crítica de banco sin correr | | | sí | | |
| F7 | 24 h (TC-WDT-01) sobre la primera versión completa; se repite tras un cambio grande | | | sí | | |
| F8 | Auditoría de seguridad independiente de la fase (nodo y configuración de producción), y la revisión reforzada S4 si aplica al nodo | | | sí | | |
| F9 | OTA apagada hasta su auditoría y su puerta; sus rechazos (acción en curso, alarma activa) decididos | | | sí | | |
| F10 | Placa final con firma, Secure Boot v2 y cifrado de flash (no en placas del banco) | | | sí | | |
| F11 | Una condición que va y viene (sensor o señal intermitente) probada, y decidido si lleva tope de re-armado y de avisos | | | sí | | |

## 2. Antes de instalar software en la Pi (avisos y procesos del nodo)

| # | Condición | Quién la cumple | Evidencia | Bloquea | Estado | Decide el propietario |
|---|---|---|---|---|---|---|
| H1 | Lo que ese software lee del nodo ya está probado en el banco | | | sí | | |
| H2 | Un aviso que no sale se guarda y se reintenta; los críticos no se descartan | | | sí | | |
| H3 | El proceso corre como servicio, se recupera solo (reinicio, broker caído, sin retenidos) y no da un «ya pasó» falso | | | sí | | |
| H4 | El broker guarda los retenidos en disco y cada tópico lo publica solo quien debe (ACL) | | | sí | | |
| H5 | Hallazgos de las auditorías de ese software: corregidos, o abiertos con su motivo | | | según hallazgo | | |
| H6 | Paquetes y vistas de HA que van juntos, instalados juntos; cambios de unidad o de historial avisados antes | | | sí | | |
| H7 | Antes de activar un detector o umbral sobre el hub real: ruido del sensor real medido | | | sí | | |

## 3. En la puesta en marcha (casa)

| # | Condición | Quién la cumple | Evidencia | Bloquea | Estado | Decide el propietario |
|---|---|---|---|---|---|---|
| C1 | Avisos en el teléfono y en la tablet dentro de su plazo, también con internet cortado, HA reiniciado y el proceso del nodo en la Pi apagado; los ayudantes de HA conservan su valor | | | sí | | |
| C2 | Cada canal y cada salida uno por uno; si una señal cae en otro canal, no se instala | | | sí | | |
| C3 | Pruebas `field` del plan y la lista de instalación | | | sí | | |
| C4 | Cableado definitivo con borneras o conector con traba | | | sí | | |
| C5 | Comportamiento sin luz y autonomía de la batería medida | | | según nodo | | |
| C6 | El vigilante externo avisa cuando el nodo, la Pi, la red o internet caen, dentro de su plazo (se anota el plazo) | | | sí | | |

## Ya resuelto

Decisiones y puntos cerrados, con fecha, para no volver a preguntarlos.
