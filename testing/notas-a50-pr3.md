# A-50 PR 3 — confirmar la imagen nueva o volver atrás (WIP, a medias)

Todo va detrás de `CONFIG_NODO_OTA` (sigue en `n`). Base: `34d0c48`. No unir así: hay una prueba en rojo y el firmware no se ha compilado.

## Hecho
- `components/ota/ota_confirma.{h,c}`: lógica pura. Confirma cuando se cumplen a la vez: bloqueos restaurados, OPERATIVO alcanzado (vale haberlo alcanzado una vez), 120 s seguidos con la protección en ciclo (un hueco de más de 3 s empieza de nuevo) y las partes exigidas sanas. Tope: 30 min desde el arranque. Pasado el tope ya no confirma. Si la válvula se mueve, la vuelta atrás espera hasta 5 min.
- `main/ota_confirma_tarea.{h,c}`: adaptador. Decide la tarea «gestor». Guarda el medidor antes de volver atrás.
- `main/main.c`: conexión con lo anterior. Con la imagen PENDIENTE no se borra la NVS aunque no se deje iniciar. El latido sale del gancho `conectado`; `proteccion_tarea.c` y `components/proteccion` no se tocaron.
- Pruebas de host TC-OTA-A2 (lógica) y TC-OTA-A3 (adaptador con la protección real y NVS, reloj y bootloader falsos).

## Resultado de las pruebas (una sola corrida, solo estas dos)
- TC-OTA-A2: pasa.
- TC-OTA-A3: **falla una comprobación**, la de FR-MED-03 («el medidor se guardó 0 veces antes de volver»). Causa probable, sin comprobar: `medidor_guardar_ya` no escribe si no hay pulsos nuevos y la prueba no los genera (las variables quedan de un arranque simulado al siguiente). Falta sumar pulsos en ese caso y repetir.

## No se probó
- Firmware: no se compiló de ninguna de las dos formas (`NODO_OTA=n` ni `=y`). Tampoco se comprobó que con `n` la imagen quede igual.
- El resto de las pruebas de host, los mutantes, `plan_check.py`, `ota_candados.py`, `candados.py` y `fsd_pending_check`.
- Nada en placa: ni el rollback real ni la NVS real.

## Falta
1. Arreglar la prueba en rojo; correr todo el ctest y unos mutantes.
2. Compilar de las dos formas y comparar la imagen con `n` contra la base.
3. Entradas TC-OTA-A2 y TC-OTA-A3 en `test-plan.yaml`. JRN-03.2 todavía dice «≤ 300 s».
4. Revisar qué hace `app_main` después de una NVS que no inicia (Wi-Fi, portal), ver abajo.

## NVS dañada o NVS que la imagen no sabe leer
Solo con la imagen PENDIENTE. En ningún caso se borra: la anterior quizá sí la lee.

| Qué se ve | Se toma como | Resultado |
|---|---|---|
| `nvs_flash_init` da `NO_FREE_PAGES`, `FLASH_OP_FAIL` o `FLASH_OP_TIMEOUT` | Dañada | Se acepta si la protección arrancó con la bomba cortada (FR-PER-04) y se cumple lo demás |
| `nvs_flash_init` da `NEW_VERSION_FOUND` | Sana, con otro formato | Defecto de la imagen: vuelve atrás |
| Cualquier otro error al iniciar | No se sabe | Vuelve atrás (lado seguro) |
| Inicia, pero `estado` tiene versión o tamaño desconocidos, no se lee en 3 intentos, o falta estando `consumo` o `rearme_rem` | La imagen no la entiende | Vuelve atrás |
| Inicia y se lee, pero la protección no aplica un bloqueo guardado | Defecto de la imagen | Vuelve atrás |

## Opciones para decidir (27-dic)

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
- Si no hay imagen anterior, el nodo sigue con la nueva sin confirmar. La propuesta B.2 no lo dice.
