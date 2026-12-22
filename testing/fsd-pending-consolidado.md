# `fsd_pending` consolidado (nodo-agua)

**Base:** `testing/test-plan.yaml`, bloque `fsd_pending` (**41 entradas**), y FSD **0.8.41**, main `e9d655a`, 22-dic-2026. Documento de trabajo:
**no cambia el FSD, el plan ni las puertas**; el bloque queda como está hasta que una ronda lo consuma.
**Nivel de riesgo:** BAJO (documento) · **Regla que lo permite:** 4.1.

El número **[n]** es la posición de la entrada en el bloque, en ese commit. «Resuelta» quiere decir que el FSD o el código de main ya la cubren;
casi nada de eso está instalado: lo que falta para instalar está en `condiciones-instalar-agua.md`.

## Resumen

| Grupo | Entradas | Quién lo cierra |
|---|---|---|
| A. Decisiones del propietario (decididas) | 9 | PR de hub y de firmware; texto en la próxima ronda del FSD |
| B. Texto del FSD o del plan | 7 | la próxima ronda del FSD (revisor, solo el diff) |
| C. Código, CI o configuración | 7 | PR aparte |
| D. Esperan una medida | 3 | banco o puesta en marcha |
| E. Resueltas (se pueden quitar del bloque) | 15 | nadie; solo limpiar |

## A. Decisiones del propietario (decididas el 22-dic)

Las 9 están **decididas** por Rafael, directo en la sesión de AGUA. Falta el código y el texto del FSD de las que cambian conducta.

| [n] | Tema | Decidido por Rafael (directo, 22-dic) |
|---|---|---|
| 40 | Un reinicio por otra causa a mitad de un cierre deja la válvula a medio camino | Sí: termina el cierre al arrancar (PR aparte de firmware, riesgo alto, sin instalar) |
| 38 | OTA con una sonda retenida como mojada (P53) | La OTA la rechaza (antes de activar la OTA) |
| 41 | Un aviso que siempre falla se reintenta cada 10 min sin fin | Tras 24 h sin salir, 1 vez al día; nunca se descarta |
| 21 | Sonda con el cable flojo: puede dar un Telegram por minuto | El hub limita a 1 Telegram por hora mientras vaya y venga; el primero sale en el acto |
| 29 | Dos o más sondas sin lectura con la casa abierta: sale la frase de «una sonda» | Frase propia para 2 o más sondas con la casa abierta |
| 19 | Tras un cierre por `ciego` queda una sola sonda sin lectura: la fila 2 dice «sigo vigilando con las demás» con el agua cerrada | Redacción que diga que el agua sigue cerrada |
| 33 | `sin_dato` de más de 12 s con el agua cerrada: sale la 10 y otra vez la 11 (un reinicio normal dura unos 4 s) | No se repite la 11 si el dato vuelve en menos de 1 min |
| 16 | Deriva de la batería (FR-ENE-07) | El umbral se decide después de medir el consumo con el multímetro |
| 15 | FR-VIG-09: (b) aviso cuando HA o la Pi están caídos (solo avisa el vigilante externo, sin frase); (c) aplicar la frase a seguridad, clima, tablero y sauna | Frases fuera del agua: después de instalar el agua |

**Estado del código (22-dic, tarde):** [41], [21] y [33] en el #243; [29] y [19] (frases 12 y 13) y el texto del FSD 0.8.42 en la
rama `agua/frases-12-13`. [40] y [38] y el FSD 0.8.43 en el PR de firmware #245 (riesgo alto, sin instalar; la OTA aún sin conectar).

**Tope del motor (decisión de Rafael, 22-dic, vía PM):** con la fuente floja y una causa activa (fuga, batería crítica o sondas sin
lectura), el nodo sigue reintentando cerrar en cada arranque, sin tope. Es la conducta que ya había; sin cambio de código.

**Decidido además por Rafael (directo, 22-dic):** cerrar el #224 (propuesta de la ronda 0.8.37); lo reemplazan #241 y #242. Cerrado.

## B. Texto del FSD o del plan

| [n] | Tema | Qué escribir | Nota |
|---|---|---|---|
| 9 | Línea «autoprueba» de la consola (§18) | Requisito con `v=1, motivo, res, pieza…`; TC-DIAG-A1 y A2 siguen con `verifies: []` | El código ya la escribe (`diag_autoprueba.c`); el FSD no la nombra |
| 7 | Corriente en el tópico `nivel` | Campo `ma` cuando `valido`=false, para separar AGU-NIV-01 de 03 (TC-DIAG-B1, `verifies: []`) | También pide cambio de firmware |
| 8 | Fila de puesta en marcha por canal analógico | §3.5, fila `field`: 8 sondas, nivel, presión, Vbat y Vref, uno por uno | Procedimiento ya en el Manual §6.1 |
| 11 | Eventos de los primeros segundos del arranque | Guardarlos y publicarlos al conectar, con su edad (A-19). H-?? (pendiente de número) | Firmware |
| 6 | Medidor DAE | Declarar TC-MED-A13 y A14 en el plan | Es del plan, no del FSD |
| 4 | Avisos de lectura | Escribir que el `ts` de un retroceso pasa a ser el punto de partida; y separar los ayudantes por nodo si hay dos nodos de agua | La segunda parte es de HA |
| 12 | Herencia de clima 0.9.14 | Subir `fsd_inherits` desde 0.9.9 y heredar FR-CAI y FR-TIME | Se comparó (19-dic): sin diferencia de comportamiento; solo FR-POR-10, cuando se escriba el portal |

## C. Código, CI o configuración

| [n] | Tema | Qué hacer | Riesgo del PR |
|---|---|---|---|
| 37 | La tarea de la pinza no está vigilada: si se cuelga, no se detecta la marcha en seco | El mismo trato que P54; y repetir NFR-WDT-A1 en banco | ALTO (firmware) |
| 39 | Falta un síntoma para un solo convertidor muerto | Agregarlo en `diagnostico/sintomas.yaml` | BAJO |
| 2 | El `ciego` todavía no le llega al propietario: el proceso del hub ya está escrito (H2), pero no instalado | Instalarlo cuando se cumplan sus condiciones | ALTO (cosa de seguridad) |
| 35 | `check_config` de los paquetes de HA con la imagen de Home Assistant | Agregarlo a la CI | BAJO |
| 3 | El medidor pasa de L a gal en HA con el mismo `unique_id` | Anotar en `ha/README.md` cómo arreglar las estadísticas, o cambiar el `unique_id` | MEDIO |
| 14 | Textos de `eventos` y aviso `nivel_invalido` | El hub ya elige la frase por fila; los textos de eventos no cambiaron, y falta llevar `nivel_invalido` al hub (condición H3) | MEDIO |
| 10 | Comentario de `ES_GPIO_MEDIDOR` (`es.h:26`) todavía dice «reed» | Solo el comentario, en el próximo PR de firmware | ALTO (firmware) |

## D. Esperan una medida

| [n] | Tema | Qué se mide |
|---|---|---|
| 1 | `ciego` sin tope de re-armado | Prueba de banco antes de la villa; después, decidir tope (Rafael, 19-dic) |
| 13 | `ciego` sin campos y sin holgura de re-armado | Se decide con la misma prueba. El cableado al hub ya está |
| 5 | La regla de deriva y el ruido de la sonda de nivel | Medir el ruido real en la puesta en marcha antes de conectar `nivel_deriva` |

## E. Resueltas

| [n] | Cómo se resolvió |
|---|---|
| 17 | `hub/frase` está escrito en §13.1 |
| 18, 20 | FR-IO-07 y `visibilidad` (#222, #225, #227) y FR-PUB-06 (#231); faltan las pruebas de banco |
| 22 a 27 | U18-1 a U18-6 hechas en la laptop. Revisión independiente del 22-dic: cerradas (`revision-u18-2026-12-22.md`); el texto del bloque del plan no se ha cambiado |
| 28 | B13 a B15 hechas y revisadas (mismo informe); B17 (plazo) se mide en TC-VIG-A7 |
| 30 | FSD 0.8.40, P54 (#236) |
| 31, 32 | FSD 0.8.38, P50 y FR-VIG-10, con el código del hub y de HA (#233) |
| 34 | P52 en el firmware (#232) |
| 36 | P53 (#235) y P55, la lista de la tablet (#237). Queda como límite: una fuga nueva con HA apagado y el evento perdido puede no dar aviso de HA |

## Orden sugerido

1. **Antes de instalar:** [40] y [38] con Rafael, la prueba de banco de [1] y [13], y la [37].
2. **Próxima ronda del FSD** (una sola versión): B [9], [7], [8], [11] y [4], con modos de falla completos.
3. **Limpiar el bloque:** quitar las 15 del grupo E en ese mismo PR (con `yaml.safe_load` antes de agregar el plan).

## Desde la versión anterior (FSD 0.8.30)

Sus decisiones A1 (casa abierta una semana) y A3 (autonomía) ya no están en el bloque: A3 quedó en 96 h (P45). Sus seis resueltas ya se habían quitado.
