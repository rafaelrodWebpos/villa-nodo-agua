# A-50 PR 3 — confirmar la imagen nueva o volver atrás

Todo va detrás de `CONFIG_NODO_OTA` (sigue en `n`). Reglas: `propuesta-fsd-a50-a47.md` B.2. Las opciones a) a d) de abajo ya están decididas.

## Decidido por el propietario (27-dic) y dónde quedó

| Decisión | Dónde |
|---|---|
| **b1.** Si la imagen pendiente no entiende la NVS, vuelve atrás ahí mismo, antes de `proteccion_iniciar` | `ota_confirma_tarea_nvs`. No escribe ni borra nada |
| b1, segunda parte: la NVS se entiende pero la protección no aplica un bloqueo | Vuelve en la primera foto, sin esperar 30 min (`ota_confirma_evaluar`). Si la válvula se mueve, espera hasta 5 min |
| **b3.** El formato de `estado` está congelado | TC-PER-A7: espacio, clave, 7 bytes, versión, orden y número de cada valor |
| **c1.** Una pieza ya rota al aceptar `cmd/ota` no cuenta | `components/ota/ota_salud.{h,c}`: solo lectura; desde el 28-dic, formato 2 (el de seguridad más las sondas). NVS: espacio `ota`, clave `salud` |
| **d1.** NVS dañada tras confirmar: se borra en el arranque siguiente | Sin cambios, es lo de hoy. **El nodo pierde también el Wi-Fi, el broker, la configuración y el total del medidor**: queda en el portal, con la bomba cortada, hasta que alguien lo configure en persona |
| **a1.** La 3B se queda como está y el FSD lo dice | Texto propuesto en `propuesta-fsd-a50-a47.md`, B.2 bis, [derived]: no se le preguntó aparte |
| **b2.** Arreglar `nvs_leer`/`nvs_escribir` en `proteccion_tarea.c` | **No está aquí**: va en otro PR, antes de instalar |

### Para el PR 4 (`cmd/ota`)
- Hasta que ese PR escriba el registro, siempre se exige todo.
- Escribirlo con los bits `OTA_P_*` y la misma función de salud de este adaptador. Si se acepta una OTA recién arrancado, sin
  salud leída todavía, hay que guardar **todas** las piezas como sanas: guardar 0 dejaría pasar una imagen con todos los
  sensores muertos (en seguridad fue AUD-02).
- Borrarlo al confirmar y al arrancar tras una vuelta atrás (FR-OTA-S10 de seguridad). Si no se puede guardar, `error:nvs`.

## Hecho
- `components/ota/ota_confirma.{h,c}`: lógica pura. Confirma cuando se cumplen a la vez: bloqueos restaurados, 120 s seguidos en OPERATIVO con la protección en ciclo (un hueco de más de 3 s empieza de nuevo) y las partes exigidas sanas. Tope: 30 min desde el arranque. Pasado el tope ya no confirma. Si la válvula se mueve, la vuelta atrás espera hasta 5 min.
- `main/ota_confirma_tarea.{h,c}`: adaptador. Decide la tarea «gestor». Guarda el medidor antes de volver atrás.
- `main/main.c`: conexión con lo anterior. Con la imagen PENDIENTE no se borra la NVS aunque no se deje iniciar. El latido sale del gancho `conectado`; `proteccion_tarea.c` y `components/proteccion` no se tocaron.
- TC-OTA-A2 (lógica) y TC-OTA-A3 (adaptador) en `test-plan.yaml`.

## Revisión independiente de #317 (28-dic): qué cambió

Rama `agua/ota-revision`, encadenada a #317. Texto propuesto: `propuesta-fsd-a50-a47.md`, B.2 ter. Donde choque con lo de abajo, vale esto.

| Hallazgo | Qué se hizo |
|---|---|
| **M1** | Cada sonda activa debe leerse `seca` o `mojada`. El registro de salud pasa a 12 partes (ADS, referencia y 8 sondas), formato 2, 41 bytes |
| **M2** | Salud durante los 120 s, con 5 s perdonados en total. La mira «gestor» cada 100 ms; las medidas cambian cada 250 ms |
| **B1** | Reintenta cada 10 s hasta los 30 min; ahí vuelve atrás. Antes, tras 3 fallos se quedaba sin confirmar hasta el próximo reinicio |
| **B2, el cierre** | Marca la imagen, vuelve a mirar la válvula y solo entonces reinicia. ESP-IDF comprueba entera la imagen anterior al marcar, y ese rato era parte del hueco |
| **B2, sonda mojada** | **No programado**: cambia la decisión 1A. Pregunta con opciones en B.2 ter |
| **B3** | «ota: rollback» se escribe cuando ya está marcada; antes solo dice «pide volver atrás» |
| **B4** | TC-OTA-A9: lee `main.c` con la OTA encendida y apagada, y comprueba que ve 14 errores puestos a propósito |
| **B5** | Era un error: BLOQUEADA solo se quita en persona (B07) y CORTADA se rearma sola (B05). Ahora cuenta como bloqueo perdido |

Para el PR 4: el registro se escribe en formato 2 con la misma `salud()` de este adaptador; un ADS caído deja también sus sondas como
malas, y una sonda inactiva va como sana. Sin salud leída todavía, se guardan las 12 como sanas.

Lo que queda:
- El hueco de B2 no es cero: queda lo que tarda `esp_restart` en parar el nodo, sin medir. Un cierre cortado ahí lo termina la imagen
  anterior al arrancar (V31), si ya lo conoce.
- Una sonda que se rompe por su cuenta en los 30 min de prueba hace volver atrás una imagen buena, igual que ya pasaba con un ADS.
- Una caída corta de un ADS (unos 3 s) se perdona una vez en cada 120 s.
- No se compara el motivo de una bomba CORTADA: de `orden` (no se rearma sola) a `seco` (sí) no se detecta.
- TC-OTA-A9 lee el fuente, no lo ejecuta.

**Cruce con #323 (b2).** Fusionadas las dos ramas en un árbol aparte. Al empezar había dos choques y se arreglaron aquí: las dos usaban el
ID TC-PER-A6 (la de aquí, el formato de `estado`, pasa a ser **TC-PER-A7**) y `test_ota_confirma_tarea` no compilaba ni corría con la
protección de b2. Con los arreglos, sus pruebas de OTA y de NVS pasan juntas. **#317 solo, sin esta rama, choca con #323.**

**Pruebas de esta rama:**
- Host: 160 de 160 con ctest, y los comandos de Python de la CI.
- Mutantes de lo nuevo: 49, mueren los 49. Dos vivían (el ADS que se cae cuando sus sondas ya estaban mal) y ahora mueren con dos casos nuevos; otro
  señaló una condición que sobraba y se quitó.
- Firmware `=n`, `=y` y banco `=y`: compilan. `ota_candados`: 0 fallas en `=n` y en `ota-banco`; rechaza `=y` en producción, como debe.
- `=n` contra la cabeza de #317: el código máquina es idéntico, instrucción por instrucción.
- Nada en placa: ni la pila, ni la vuelta atrás real, ni sus tiempos.

## Resultado de las pruebas de #317 (antes de la revisión)
- Host: 159 de 159 con ctest, y las comprobaciones de Python de la CI.
- «El medidor se guardó 0 veces» era la prueba: `medidor_guardar_ya` no escribe si no hay pulsos nuevos y la prueba no los generaba. Ahora sin pulsos comprueba 0 escrituras; con 7, una, y la imagen anterior lee 7. Quitar el guardado hace fallar la prueba.
- Mutantes de la primera parte: 38, mueren 37. El que vivía (qué ADS corresponde a cada sonda) muere ahora con las pruebas de c1.
- Mutantes de b1, b3 y c1: 40, mueren los 40.
- Firmware con `=n`, `=y` y banco con `=y`: compilan. `build_checks` bien en los tres. `ota_candados`: 0 fallas en `=n` y en `ota-banco`; `=y` sobre producción lo rechaza, como debe.
- Con `=n` contra `origin/main` del 27-dic: mismo tamaño. Cambian 38 instrucciones y todas cargan una constante, el número de línea que escribe `ESP_ERROR_CHECK`. No hay código de la confirmación en la imagen.

## No se probó
- La vuelta atrás desde `app_main`, antes de la protección, en una placa: tampoco cuánta pila gasta ahí.
- Nada en placa: ni el rollback real, ni la NVS real, ni los tiempos.
- `main.c` no se ejecuta en host: TC-OTA-A9 comprueba el orden de las llamadas leyendo el fuente.
- Las pruebas de `tests/ha` y el escáner de fugas.

## Falta
- JRN-03.2 (banco) todavía dice «≤ 300 s»; se cambia al pasar B.2 al FSD.
- TC-PUB-A7 hay que repetirla: cambió `main.c`.

## NVS dañada o NVS que la imagen no sabe leer
Solo con la imagen PENDIENTE. En ningún caso se borra: la anterior quizá sí la lee.

| Qué se ve | Se toma como | Resultado |
|---|---|---|
| `nvs_flash_init` da `NO_FREE_PAGES`, `FLASH_OP_FAIL` o `FLASH_OP_TIMEOUT` | Dañada | Se acepta si la protección arrancó con la bomba cortada (FR-PER-04) y se cumple lo demás |
| `nvs_flash_init` da `NEW_VERSION_FOUND` | Sana, con otro formato | Defecto de la imagen: vuelve atrás al arrancar |
| Cualquier otro error al iniciar | No se sabe | Vuelve atrás al arrancar (lado seguro) |
| Inicia, pero `estado` tiene versión o tamaño desconocidos, no se lee en 3 intentos, o falta estando `consumo` o `rearme_rem` | La imagen no la entiende | Vuelve atrás al arrancar |
| Inicia y se lee, pero la protección no aplica un bloqueo guardado | Defecto de la imagen | Vuelve atrás en la primera foto |

## Opciones que se presentaron (27-dic)

Quedan como se escribieron antes de decidir: «hoy» es antes de b1, b3 y c1.

Leído en el código de esta rama; nada de esto está en placa. «Anterior» = la imagen que corría antes de la OTA.

### a) La 3B casi no se puede cumplir: el Wi-Fi está en la misma NVS
**Comprobado:** hay una sola partición `nvs` (`partitions.csv`). El Wi-Fi y el broker están en ella (`nodo`/`cfg`, `config_valida()` en `main.c`).
Si la NVS no inicia, `config_valida()` da falso y el nodo se queda en PORTAL. Reconfigurarlo tampoco sirve: `persistir()` falla y vuelve a
PORTAL. Sin OPERATIVO no hay confirmación: a los 30 min vuelve atrás.

| Opción | Efecto |
|---|---|
| **a1 (recomendada).** Dejarlo así y decirlo en el FSD: el daño por sí solo no causa la vuelta, pero sin red no se confirma | No cambia el código. Se pierde la imagen nueva, no la protección. La anterior borra la NVS como hoy y hay que ir al portal en persona, que con la NVS dañada hace falta de todos modos |
| a2. Con la NVS dañada, confirmar sin OPERATIVO tras 120 s de protección sana | Cumple la 3B, pero acepta una imagen que nunca demostró que se conecta. Si su red está mal, solo se arregla con cable |
| a3. Guardar una copia del Wi-Fi en otra partición | Cumple la 3B con red. Cambia la tabla de particiones (grabar por cable) y deja la clave en dos sitios |

### b) Lo más serio: perder los bloqueos al ir y volver de imagen
**Comprobado en `main/proteccion_tarea.c`:** `nvs_leer()` (línea 385) no distingue «`estado` no existe» de «existe y no lo entiendo o no lo pude
leer». En los dos casos arranca con `bloqueo_fuga` = 0 y la bomba PERMITIDA, sin `falla_nvs`. Salen tres problemas:
- **b-i.** La imagen nueva no entiende `estado`: trabaja hasta 30 min sin los bloqueos y, con el primer cambio, `persistir()` (líneas 717 y 736)
  escribe encima. La anterior ya no los recupera.
- **b-ii.** La imagen nueva sí lo entiende, lo reescribe con una versión 3 y luego vuelve atrás por otra causa (por ejemplo, sin red). La que
  no entiende la versión 3 es la **anterior**: arranca sin bloqueos.
- **b-iii.** También hoy, sin OTA: un fallo al leer `estado` arranca con la bomba PERMITIDA y sin aviso (contra FR-PER-02).

| Opción | Qué cambia | Cubre | Pruebas físicas que se repiten |
|---|---|---|---|
| **b1 (recomendada, ya).** Si al arrancar la imagen pendiente no entiende la NVS, volver atrás en ese momento, antes de `proteccion_iniciar` | Solo `main.c` y `ota_confirma_tarea.c`. Nada llega a escribir. Si la que falla es solo la lectura de la protección, se ve en su primera foto y también se vuelve ahí, sin esperar 30 min; queda una ventana corta | b-i | TC-PUB-A7, que este PR ya obliga a repetir |
| **b2 (recomendada, antes de instalar en la villa).** Arreglar la lectura y la escritura en `proteccion_tarea.c` | (1) `nvs_leer()`: si `estado` existe y no se lee tras 3 intentos, o no se entiende, arrancar con `bloqueo_fuga` = 1, bomba CORTADA (`orden`) y `falla_nvs`. (2) `nvs_escribir()`: en ese caso no escribir hasta un rearme en persona. (3) `proteccion_iniciar()`: pasar ese motivo al evento | b-i, b-ii y b-iii | Con manos: TC-VAL-B2 (batería, palanca y sondas) y TC-DIAG-B1.NIV-04. Sin manos: TC-MED-C15 y TC-DIAG-B1.NIV-01 |
| **b3 (recomendada, ya).** Regla: `estado` no cambia de versión ni de tamaño; un dato nuevo va en una clave nueva, como `cierre`, `consumo` y `rearme_rem` | Texto del FSD y una prueba de host que congele el formato | b-ii, si se respeta | Ninguna |
| b4. No hacer nada | Nada | Nada | Ninguna |

Recomendación: **b1 y b3 en este PR; b2 en un PR aparte**, junto con el próximo cambio que ya toque `proteccion_tarea.c`, para repetir las
pruebas una sola vez. No instalar sin b2: b-iii existe aunque la OTA siga apagada. En b2 falta decidir si poner `bloqueo_fuga` = 1 es lo que
se quiere: cierra el agua sin que haya habido una fuga. **Nada de esto está programado.**

### c) Un sensor ya roto haría volver atrás una imagen buena
**Comprobado:** seguridad (FR-OTA-S4) guarda en la NVS qué partes están sanas al aceptar `cmd/ota`, y la imagen nueva exige solo esas. Sin
registro, o con uno que no vale, las exige todas. Agua no tiene registro: hoy exige siempre los tres ADS1115 y la referencia. Las sondas
desactivadas no cuentan.

| Opción | Efecto |
|---|---|
| **c1 (recomendada).** Copiar FR-OTA-S4: el registro se escribe al aceptar `cmd/ota` (PR 4) y aquí se lee | Una pieza ya rota no cuenta; una que se rompe con la imagen nueva sí. El núcleo ya recibe la lista de partes exigidas; falta escribir y leer el registro. Sin registro se exige todo, como en seguridad |
| c2. No exigir sensores | Nunca vuelve atrás por un sensor, pero confirma una imagen que dejó de leerlos y no ve fugas |
| c3. Rechazar la OTA si hay una pieza rota | Simple, pero no se podría actualizar para corregir justo esa falla |

### d) NVS dañada después de confirmar
**Comprobado:** con la imagen ya válida, el arranque siguiente hace lo de hoy: con `NO_FREE_PAGES` o `NEW_VERSION_FOUND` borra la NVS; con un
error de la flash no la borra y arranca por FR-PER-04. Por a), con a1 este caso casi no se da.

| Opción | Efecto |
|---|---|
| **d1 (recomendada).** Borrarla en el arranque siguiente, como hoy | Sin cambios de código. Se pierden los bloqueos, pero la bomba queda CORTADA y sale `falla_nvs`. El portal vuelve a poder guardar |
| d2. Solo avisar | Conserva unos datos que nadie puede leer. El nodo se queda en PORTAL sin poder guardar el Wi-Fi, en cada arranque, hasta borrarla por cable |

## Otros límites
- `NO_FREE_PAGES` también puede salir por una NVS llena o por una imagen con otra tabla de particiones: el código no los separa del daño.
- Una clave `estado` dañada con el resto de la NVS sana vuelve atrás; no se trata como daño aceptable, porque la protección no avisa.
- «Bien seguido» se tomó como dice la propuesta B.2: 120 s seguidos **en OPERATIVO**. En seguridad el PUBACK vale con haberlo tenido una vez;
  aquí un corte de más de 3 s empieza la cuenta de nuevo.
- Si no hay imagen anterior, el nodo sigue con la nueva sin confirmar. La propuesta B.2 no lo dice. Si además no entiende
  `estado`, la protección arranca con la bomba PERMITIDA y sin el bloqueo de fuga: es b-iii y lo cierra b2.
- `nvs_flash_init` se intenta una sola vez: un error suelto que no sea de daño (por ejemplo, sin memoria) vuelve atrás.
