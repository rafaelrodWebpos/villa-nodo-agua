# A-22 · Plan: el hub de frases (U18-1…U18-6) y el fin de `falla_vref`

Plan, no código (21-dic-2026, hora de RD). Números TC y FR nuevos: los reserva el PM; aquí van como «TC-?? (pendiente de número)».

**Nivel de riesgo:** CRÍTICO (sondas de fuga y válvula) · **Regla que lo permite:** 4.1. El hub se prueba en host; el banco solo hace falta para la parte del nodo.

## 1. Orden de las piezas

| # | Pieza | Riesgo | Qué necesita | Desbloquea |
|---|---|---|---|---|
| 1 | Hub en host: U18-1…U18-6, B13, B14 y B15 (`diagnostico/`, `ha/`) | ALTO | CI y revisor; «autorizo» para unir | La pieza 4 |
| 2 | Ronda del FSD: tópico nuevo del nodo, `hub/frase` en §13.1, filas 5 y 6 | Bajo en texto; con revisor | Revisor que abre Rafael; decisiones de §5 | La pieza 3 |
| 3 | Firmware: el nodo publica el estado de la referencia | ALTO | FSD unido, «autorizo», banco | El bloqueo 0 de `condiciones-instalacion-hub-frases.md` |
| 4 | Proceso del hub en la Pi (hoy es una biblioteca) y uso del tópico nuevo | ALTO | 1 y 3 unidas; puerta propia | TC-VIG-A7 en la villa |

La pieza 1 no espera a nadie. Las piezas 2 a 4 van en ese orden.

## 2. Hub: qué cambia por condición

| Condición | Hoy | Cambio | Prueba que falla con el código de hoy |
|---|---|---|---|
| **U18-1** lector | `nivel` y `presion` en `valido`=false empiezan la causa del lector y sale la fila 5 con el agua abierta | Solo la empiezan `falla_adc` o la siembra. Las lecturas inválidas no la empiezan; `nivel` válido la termina | Casa cerrada, las dos inválidas y ningún evento: ninguna frase del lector |
| **U18-2** «Sin confirmar desde…» | Sale a los 3 días en cualquier fila | Solo filas 3, 4, 5 y 6, y pasados **7 días**. El sensor de HA lleva el `id` de la fila | Fila 7 con 4 y con 30 días: sin el aviso; fila 3 con 6 días: sin el aviso, con 8: con él |
| **U18-3** fin con la casa cerrada | Solo cuenta el paso desde `sondas` | Cualquier paso de `cerrada_por` a `ninguno`, con la casa cerrada y sin palanca. Si `estado` dice `cerrada`, fue la palanca (V15): no es fin | Desde `orden`, `bateria`, `ejercicio` y `sondas`: termina; la republicación con `orden`: no |
| **U18-4** causas tapadas | El retenido lleva un solo `id` | `hub/frase` lleva `activas` (`vref`, `vref_cerrada`, `adc`). Si cambian sin cambiar la fila, se vuelve a publicar con el **mismo** `episodio`: HA no repite el Telegram | Referencia tapada por una sonda, reinicio del hub, sonda arreglada: queda la fila 4, no el fin |
| **U18-5** paso a fuga | `sondas` → `fuga` termina la referencia | Solo `ninguno` puede terminarla | V17 con la referencia caída: sigue la fila 3, también al quitar el bloqueo |
| **U18-6** orden de los retenidos | `ciego` sembrado al final se queda pegado | `ciego` no se siembra (la fila 1 se rehace con `fuga/<n>`); el lector no se siembra si `nivel` ya llegó válido | Los dos órdenes dan la misma causa |
| **B13** | Una republicación borra la memoria de la palanca | La memoria se borra solo si cambia `cerrada_por` o `estado` | Estado, republicación y luego `movimiento_manual`: la causa vuelve |
| **B14** | Tres mutantes sin prueba | Pruebas de la siembra con `vref_cerrada` y de `manual` que se limpia; el de `ciego` desaparece porque ya no se siembra | Mutar cada línea hace fallar una prueba |
| **B15** | Al deshacer el fin no vuelve `vref_cerrada` | Se repone | Palanca después del fin: vuelve la fila 3 |

Casos lentos e intermitentes (regla 7.5): evento de la palanca que llega tarde, mensaje QoS 1 repetido, reinicio del hub dentro de la ventana de 12 s, referencia que va y viene mientras otra causa la tapa, y salto del reloj de la Pi al sincronizar la hora.

**B17 (plazo de 50 s) no se cambia aquí:** se mide en TC-VIG-A7.

## 3. Nodo: qué publica al terminar `falla_vref`

Hoy `components/proteccion/proteccion.c` ya emite el cambio (`PEV_FALLA_VREF` con a = 0), pero `main/proteccion_tarea.c` solo lo escribe en el log. Lo mismo pasa con el fin de `ciego`.

| Opción | A favor | En contra |
|---|---|---|
| A. Evento nuevo de fin | Cambio chico | Si el nodo se reinicia con la falla activa, no hay fin que publicar y la frase se queda pegada |
| B. `falla_vref` con un campo de fin | No agrega tipo | Quien ya escucha `falla_vref` leería un fin como una falla nueva. **Descartada** |
| **C. Tópico retenido con el estado vigente (recomendada)** | Cubre reinicio del nodo, del hub y de la Pi, porque FR-PUB-02 lo republica al reconectar | Toca §13.1 |

Propuesta para la ronda del FSD (nombre por acordar):

`visibilidad` · QoS 1 · retenido · `{"vref":"ok"|"falla"|"sin_dato","lector":"ok"|"falla"|"sin_dato","ciego":false,"ts":…}`

- Se publica al entrar en OPERATIVO (FR-PUB-02) y en cada cambio, en ≤ 1 s (FR-PUB-01).
- `sin_dato` dura desde el arranque hasta que el nodo puede decidir. El hub no termina ninguna causa con `sin_dato`.
- `falla` sale con la regla de hoy (5 s seguidos, FR-SON-04). **`ok` sale tras 15 s seguidos de referencia buena** (3 × 5 s, regla 7.1). Hoy el nodo da por buena la referencia con una sola lectura; publicarlo así haría que un cable flojo diera un fin y una falla cada pocos segundos.
- Esos 15 s son solo de lo publicado: `g_ciego`, V24, V25 y el LED **no cambian**.
- Los eventos `falla_vref`, `falla_adc` y `ciego` siguen igual.
- El hub toma este tópico como verdad. Lo que hoy infiere de `cerrada_por` queda de respaldo.

## 4. Pruebas

| Caso | Nivel | Qué comprueba |
|---|---|---|
| TC-VIG-A8 (ampliado) | host | Todo lo de §2, con mutaciones |
| TC-?? núcleo del nodo | host | `falla` a los 5 s; `ok` a los 15 s y no antes; parpadeo cada 2 s sin ningún `ok`; `sin_dato` al arrancar; reinicio con la referencia ya buena → `ok`; ninguna transición de la válvula cambia frente a hoy |
| TC-?? publicador | host | El JSON; se republica al entrar en OPERATIVO; el orden con la cola de eventos |
| TC-?? hub con el tópico | host | Fin con la casa abierta; `sin_dato` no termina; retenido antes y después de los eventos; el tópico ausente (nodo con firmware viejo) deja el comportamiento de §2 |
| TC-SON-A4 (ampliado) | banco | Al devolver A3 a 3,3 V, `visibilidad` pasa a `ok` a los 15 s, una sola vez, con el nodo real |
| TC-VIG-A7 | villa | La misma frase en el teléfono y en la tablet, y que se quite sola |

## 5. Qué necesita del banco y de Rafael

- **Hub (piezas 1 y 4 en host): nada del banco.**
- **Firmware:** la ES32-A (SLOT2) con la imagen nueva y una corrida corta. El reflasheo queda para la montaña (decisión de Rafael, 20-dic), así que **esta parte no se puede cerrar antes del martes por la noche**; en casa se adelantan el FSD, el código y las pruebas de host.
- `bench-vref-lazos` figura `available: no` en `testing/test-plan.yaml`: hoy el banco no puede bajar A3 por un canal propio. Antes de pedir una pieza se busca cómo hacerlo con lo que hay. Al ser señal crítica sin pasar con equipo real, la regla 4.11 permite insistir, justificado por escrito al PM.
- Un cambio de publicador MQTT no pide por sí solo las 24 h (regla 4.2 habla de cambio **grande** de MQTT): regresión corta. Lo confirma el PM.

**Decisiones para la ronda del FSD** (no frenan la pieza 1):
1. Tópico retenido `visibilidad` (recomendado) o evento de fin.
2. 15 s de referencia buena antes de publicar `ok` (recomendado) u otro valor.
3. Filas 5 y 6: con el lector caído el nodo también declara `falla_vref` y gana la fila 3 o 4, así que la 5 y la 6 casi nunca salen. Con el campo `lector` el hub podría dar prioridad a la 5 y la 6 (recomendado).

## 6. Límites conocidos hasta que exista la pieza 3

- Con la casa abierta, o si la palanca movió la válvula, no hay prueba del fin: la causa se mantiene (lado seguro) y a los 7 días la tablet dice «Sin confirmar desde…».
- Si el fin ocurrió con el hub apagado, el hub puede no verlo y mantener la causa.
- Si el lector vuelve pero el transductor de nivel sigue dañado, la causa del lector se mantiene, aunque `presion` ya sea válida. Con el campo `lector` se resuelve.
