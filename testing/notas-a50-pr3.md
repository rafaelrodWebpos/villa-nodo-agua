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

Límites:
- `NO_FREE_PAGES` también puede salir por una NVS llena o por una imagen con otra tabla de particiones: el código no los separa del daño.
- Una clave `estado` dañada con el resto de la NVS sana vuelve atrás; no se trata como daño aceptable.
- Sin NVS no hay configuración de Wi-Fi. Es probable que el nodo no llegue a OPERATIVO y vuelva atrás a los 30 min aunque el daño se «acepte». No se ha comprobado.
- Si la imagen nueva no entiende `estado`, la protección arranca con valores de fábrica y una escritura suya podría pisar los bloqueos antes de volver atrás. Evitarlo exige tocar `proteccion_tarea.c`.

## Reglas que faltan en el FSD
- FR-OTA-A2 con el tope de 30 min, los 120 s, la espera de 5 min por la válvula y el caso FR-PER-04.
- Salud previa (FR-OTA-S4 de seguridad): agua no guarda ese registro. Hoy se exigen sanos los tres ADS y la referencia, así que una pieza ya rota antes de la OTA haría volver atrás una imagen buena.
- Qué hacer con la NVS dañada después de confirmar: ¿se borra en el arranque siguiente, como hoy?
- Si no hay imagen anterior, el nodo sigue con la nueva sin confirmar.
