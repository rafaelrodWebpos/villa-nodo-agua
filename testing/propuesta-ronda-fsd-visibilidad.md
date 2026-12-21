# Propuesta para la ronda 0.8.37 del FSD: saber cuándo vuelven a leer bien las sondas

Propuesta, no FSD (21-dic-2026, hora de RD). El FSD vigente (0.8.36) **no cambia** hasta que Rafael conteste. Números medidos en `main` y en las ramas abiertas el 21-dic: FR-IO-07 y AGU-MF-20 en adelante están libres; se vuelven a medir al escribir la ronda.

**Nivel de riesgo:** CRÍTICO (sondas de fuga y válvula) · **Regla que lo permite:** 4.1. Esta ronda es solo texto: no usa el banco.

---

## Parte 1 · Para Rafael: cuatro puntos de sí o no

**Lo que pasa hoy.** Cuando el nodo no puede confiar en las sondas de fuga, te lo dice. Cuando vuelve a confiar en ellas, no se lo dice a nadie: el aviso se quedaría pegado en la tablet. Por eso el sistema de avisos no se puede instalar todavía.

**Lo que no cambia con ninguna respuesta:** cuándo se cierra el agua, cuándo se puede abrir, la bomba y la luz del nodo. Aquí solo se decide qué te dice y cuándo.

### Punto 1. ¿El nodo deja siempre a la vista si está leyendo bien?
El nodo tendría un letrero fijo con uno de tres estados: «bien», «en falla» o «todavía no sé».
- **Sí (recomendado):** quien llegue tarde o se reinicie (el nodo, la Pi o los avisos) lee el letrero y sabe cómo está todo.
- **No:** el nodo avisaría una sola vez que ya volvió. Si en ese momento la Pi está apagada, el aviso se queda pegado.

### Punto 2. ¿Esperar 15 segundos seguidos de lecturas buenas antes de decir «bien»?
- **Sí (recomendado):** un cable flojo que va y viene no te llena el teléfono de avisos. El aviso tarda unos 30 segundos en quitarse.
- **No:** diría «bien» con la primera lectura buena, y un cable flojo podría mandarte avisos una y otra vez.

El nodo sigue avisando la falla a los 5 segundos, como hoy.

### Punto 3. Si se daña la pieza que lee el nivel, la presión y la referencia de las sondas, ¿que salga el aviso que lo cuenta todo?
Al dañarse esa pieza salen dos causas a la vez. Hoy gana el aviso que solo habla de las sondas y no te enteras de que tampoco hay nivel, ni presión, ni arranque automático de la bomba.
- **Sí (recomendado):** saldría «No tengo visibilidad del nivel, la presión ni las sondas; por seguridad cierro el agua y no vuelvo a arrancar la bomba sola hasta que vuelva la lectura.» Con la casa abierta saldría la frase equivalente. Los textos ya están aprobados.
- **No:** sigue saliendo solo el aviso de las sondas.

### Punto 4. Cuando las sondas vuelvan y el agua siga cerrada, ¿un aviso que diga eso?
El nodo no abre el agua solo después de un cierre así: espera que alguien lo pida. Hoy, al volver las sondas, el aviso cambiaría a «No tengo visibilidad de **por qué cerré el agua**…», que no es cierto: sí se sabe por qué.
- **Sí (recomendado):** saldría «Ya puedo leer las sondas de fuga; por seguridad mantengo el agua cerrada hasta que alguien revise y pida abrirla.»
- **No:** se queda el texto de hoy.

**Para contestar** en el chat del PM basta con: `1 sí, 2 sí, 3 sí, 4 sí` (o «no» en el que quieras).

---

## Parte 2 · Para el revisor: texto exacto

Cada bloque dice de qué punto depende. Con un «no», ese bloque no entra.

### 2.1 §13.1, fila nueva después de `bateria` (puntos 1 y 2)
| Tópico | Dir. | Payload (ejemplo) | QoS | Retain |
|---|---|---|---|---|
| `visibilidad` | → | `{"vref":"ok"\|"falla"\|"sin_dato","lector":"ok"\|"falla"\|"sin_dato","ciego":false,"ts":…}` | 1 | sí |

`hub/frase` lo publica el hub, no el nodo, y tampoco está en §13.1. Se añade en esta ronda con su contrato vigente: `{"id":1…10 o null,"causa":…,"frase":…,"episodio":<ms>,"t":<s>,"activas":{…}}`, QoS 1, retenido (PR #221).

### 2.2 Requisito nuevo en §12 (puntos 1 y 2)
> - **FR-IO-07** [Must] [user, pendiente de confirmar]: el nodo deberá publicar en `visibilidad` el estado vigente de la referencia de los lazos (`vref`), del convertidor 0x4A (`lector`) y de `g_ciego` (`ciego`). `vref` deberá pasar a `falla` cuando se declare `falla_vref` (FR-SON-04), y `lector`, cuando el 0x4A no responda (FR-IO-06). Cada uno deberá pasar a `ok` solo tras **15 s seguidos** de lecturas buenas; una lectura mala o más de 5 s sin lecturas reinicia la cuenta. Desde el arranque hasta poder decidir deberá valer `sin_dato`. `ciego` es el valor instantáneo de `g_ciego`, así que puede ser `false` hasta 15 s antes de que `vref` diga `ok`. Este requisito no cambia `g_ciego`, la válvula, la bomba, el LED ni ningún evento.

**De dónde salen los números:** 15 s = 3 × los 5 s de FR-SON-04. 5 s sin lecturas = 20 lecturas perdidas de 250 ms.

### 2.3 Cambios de una línea (punto 1)
- **FR-PUB-01:** «…flotador, red, batería **y visibilidad** deberá publicarse en ≤ 1 s…».
- **FR-SON-06:** «El fin del episodio no se publica (queda en el log del nodo)» pasa a «El fin del episodio no tiene evento; se ve en `visibilidad` (`ciego`=false)».
- **FR-VIG-09:** a lo que el nodo ya publica se añade `visibilidad`, y: «Con `visibilidad` presente, el hub deberá tomarla como verdad para empezar y terminar las causas de la referencia y del lector. `sin_dato` no termina ninguna causa».
- **FR-PUB-02** no cambia: ya obliga a publicar todos los retenidos al entrar en OPERATIVO.

### 2.4 Tabla de frases de FR-VIG-09
- **Punto 3.** «Si dos causas se dan a la vez, sale la de número menor» pasa a: «…sale la de número menor, **con una excepción: con `lector`=`falla`, la 5 y la 6 ganan a la 3 y la 4**. La 1 y la 2 siguen ganando».
- **Punto 4.** Fila nueva 11: «Volvió la lectura y el agua sigue cerrada por `sondas`» · `cerrada_por`=`sondas` y `visibilidad` con `vref` y `lector` en `ok` y `ciego`=false · la frase del punto 4. Con menos de dos sondas sin lectura gana a la 10; si queda una sonda sin lectura, sigue ganando la 2.
- La frase 11 no empieza por «No tengo visibilidad de…». FR-VIG-09 fija ese patrón, así que la ronda anota la excepción. También cambian `ha/avisos_texto.yaml` y las comprobaciones que hoy esperan 10 frases.

### 2.5 Contratos de verificación
| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-IO-07 | Lógica pura: arranque sano; referencia mala 6 s y buena después; alternando 2 s y 2 s; una lectura mala cada 14 s; 2 s y 20 s sin lecturas; 0x4A caído e intermitente; casa abierta; desborde del reloj de ms | `falla` con el evento; `ok` a los 15 s (+0,3 s) de la última lectura mala; `sin_dato` hasta poder decidir | `ok` antes de 15 s seguidos; un movimiento de la válvula distinto al de hoy | host |
| FR-IO-07, FR-PUB-01, FR-PUB-02 | La tarea del publicador sobre un MQTT falso: cada campo cambia por separado; cambio sin red; reconexión sin cambios | Una publicación retenida, QoS 1, en ≤ 1 s; al reconectar sale antes que la cola de eventos | Repetirse sin cambio; perder un cambio ocurrido sin red | host |
| FR-IO-07 | `casa_cerrada`=false; el banco baja A3 a 2,5 V durante 6 s y la devuelve a 3,3 V (se añade a TC-SON-A4) | `vref`=`falla` a 5 s ± 1 s y `ok` a 15 s ± 1 s de volver, una vez cada uno | Ningún `ok`; `ok` repetido | bench |
| FR-VIG-09 | Hub: fin con la casa abierta; `sin_dato`; retenidos en cualquier orden; nodo sin `visibilidad`; 0x4A caído con la referencia en falla (punto 3); vuelve la lectura con el agua cerrada (punto 4) | La frase de la tabla; el fin sale solo | Terminar con `sin_dato`; una frase pegada tras `ok` | host y field (TC-VIG-A7) |

### 2.6 Modos de falla de esta ronda
Plantilla del propietario, recorrida completa. Caja negra (A-32): sin cambio en todas las filas. Códigos nuevos: AGU-MF-20 a AGU-MF-36, uno por fila que aplica.

| # | Código | Modo | Cómo lo detecta | Qué hace solo | Qué avisa | Cómo se recupera | Cubre |
|---|---|---|---|---|---|---|---|
| 1 | AGU-MF-20 | Corte de luz largo | El nodo sigue con batería; la Pi puede apagarse | Protege igual | Al volver la Pi, la frase según el retenido | Solo | FR-PUB-02 |
| 2 | AGU-MF-21 | Corte breve o en bucle | `sin_dato` en cada arranque | `sin_dato` no termina ninguna causa | Una frase por episodio | `ok` o `falla` al decidir | FR-IO-07, FR-VIG-09 |
| 3 | AGU-MF-22 | Corte parcial (0x4A caído) | `lector`=`falla` en ≤ 2 s; `vref` a los 5 s | Cierra con la casa cerrada (FR-SON-05) | Frase 5 o 6 (punto 3) | 15 s de lecturas buenas | FR-IO-06, FR-IO-07 |
| 4 | AGU-MF-23 | Batería baja o agotada | Sin cambio | Sin cambio | Frase 8 | Sin cambio | FR-ENE-04 |
| 5 | AGU-MF-24 | Sin Wi-Fi o sin IP | El cambio no sale | Protege igual | Vigilante (FR-VIG-01) | Al reconectar sale el estado vigente | FR-PUB-02 |
| 6 | AGU-MF-25 | Broker caído o lento | Como la 5 | Igual | Como la 5 | Como la 5 | FR-PUB-02 |
| 7 | AGU-MF-26 | Pi o HA caídos | El retenido espera en el broker, o lo repone el nodo al reconectar | Protege igual | Vigilante | El hub lee el retenido | FR-VIG-09 |
| 8 | AGU-MF-27 | Sin internet | Sin cambio | Sin cambio | Tablets sí; Telegram, al volver | Solo | FR-VIG-09 |
| 9 | AGU-MF-28 | Sin hora o reloj que salta | Los 15 s van por el reloj monótono | — | `ts` ausente | — | FR-TIME-A3, A4 |
| 10 | — | NVS dañada | No aplica: nada de esto se guarda en NVS | — | — | — | — |
| 11 | AGU-MF-29 | Reinicio por watchdog o en bucle | Como la 2; con reinicios de menos de 5 s queda en `sin_dato` | La causa anterior se mantiene | La frase vigente | Al dejar de reiniciarse | FR-IO-07 |
| 12 | AGU-MF-30 | Sensor flojo o con ruido | La cuenta de 15 s empieza de nuevo | Sigue en `falla` | Una sola frase | 15 s seguidos | FR-IO-07 |
| 13 | — | Actuador que no responde | No aplica: no mueve nada | — | `falla_valvula`, como hoy | — | FR-VAL-04 |
| 14 | AGU-MF-31 | Dos fuentes que se contradicen | Evento viejo de la cola frente al retenido | Manda `visibilidad` | Una frase | Solo | FR-VIG-09 |
| 15 | — | Orden duplicada o vieja | No aplica: no añade órdenes | — | — | — | — |
| 16 | AGU-MF-32 | Evento crítico perdido | Si se pierde `falla_vref`, el estado sale igual | — | La frase sale del estado | Al reconectar | FR-PUB-02, 04 |
| 17 | AGU-MF-33 | Dos automatizaciones que se pisan | Una sola frase, con el orden de §2.4 | — | — | — | FR-VIG-09 |
| 18 | AGU-MF-34 | OTA mala o vuelta a una versión anterior | El retenido viejo de `visibilidad` queda en el broker | Un evento nuevo empieza la causa aunque el retenido diga `ok`; un `falla` viejo la mantiene (lado seguro) | La frase vigente | Borrar el retenido al volver de versión | FR-VIG-09 |
| 19 | AGU-MF-35 | Salitre o humedad | Cable que falla a ratos: como la 12 | — | Una frase, no una ráfaga | Mantenimiento | FR-IO-07 |
| 20 | AGU-MF-36 | Casa cerrada 4 días | El fin llega solo, sin nadie en la villa | El agua sigue cerrada hasta que alguien pida abrir | Frase 3 o 5 y luego la 11 (punto 4) | Alguien revisa y abre | FR-VIG-09 |

Si la tarea de medidas se detiene del todo sin reiniciar el nodo, `visibilidad` conserva el último valor, igual que hoy `nivel` y `fuga/<n>`. El revisor decide si eso va a `fsd_pending`.

### 2.7 Qué está hecho y qué falta
| Pieza | Estado |
|---|---|
| Nodo: `visibilidad` con los 15 s | Código y pruebas de host en el PR #222, sin unir; probado con 15 s |
| Hub: leer `visibilidad` | Código y pruebas de host en un PR aparte, encima del #221, sin unir |
| Puntos 3 y 4 | Sin código: esperan la respuesta |
| Banco con el nodo real | En la montaña |

**Queda fuera de esta ronda:** la frase para dos o más sondas sin lectura con la casa abierta (hoy sale la 2). Sigue en `fsd_pending`.
