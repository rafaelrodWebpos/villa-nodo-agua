# A-50 · Plan: llevar la OTA firmada al nodo de agua y probarla

Solo plan: no cambia código, FSD, puertas ni nada instalado. Escrito el 27-dic-2026.

**Decisión del propietario (27-dic):** el desarrollo de agua no se cierra con la OTA apagada; se prueba antes. **P57 no cambia**
(FSD:849): apagada (`NODO_OTA=n`) hasta la auditoría de seguridad y la puerta S3; la cadena de firma se prueba antes en una placa de
prueba; la primera instalación en la casa va por cable.

**De dónde sale cada cita.** Sin prefijo: este repo en `3676694`. `SEG:` villa-nodo-seguridad en `e9d8348`. `CLI:` villa-nodo-clima-piloto
en `e7bb24c`. «Leído» no es «probado»: aquí no se corrió nada.

## 1. Qué hay hoy y qué falta

| Pieza | Estado | Dónde |
|---|---|---|
| Política: orden, URL (GitHub, este repo), versión, tipo de fallo | Existe, solo lógica pura | `components/ota/ota_politica.c:48, 140, 151, 236, 250` |
| Guarda: válvula en movimiento o sonda mojada | Existe; nadie la llama. `prot_ota_ocupado` (incluye la retenida como mojada), tampoco | `ota_guarda.c:7`; `components/proteccion/include/proteccion.h:263` |
| Turno: una descarga a la vez; un aborto no deja la imagen arrancable | Existe, lógica pura | `components/ota/ota_turno.c` |
| Diagnóstico: campo `ota` de `status` | Existe, sin conectar: `main.c` publica «ninguno» fijo | `ota_diag.c`; `main/main.c:621` |
| Dos particiones de 3 MB y vuelta atrás del bootloader | Existen | `partitions.csv`; `sdkconfig.defaults:33` |
| **Descarga** | **No existe** (el PM tenía razón): el componente solo compila esos cuatro archivos | `components/ota/CMakeLists.txt:4` |
| **Orden `cmd/ota`** | **No existe**: el nodo se suscribe a cuatro órdenes y esa no está. HA sí tiene el guion | `main/publicador_tarea.c:377`; `ha/paquetes/mantenimiento_agua.yaml:147` |
| **Firma** | **No existe**: ni configuración, ni llave pública, ni paso en el release, que publica la app sin firmar. El FSD pide definirla en una enmienda antes de la Fase 3 | `sdkconfig.defaults`; `.github/workflows/build.yml`; FSD §22 |
| **Confirmar la imagen nueva** | **Incompleto**: se da por buena al llegar al broker, sin mirar si restauró los bloqueos, que es lo que pide FR-OTA-A2 | `main/main.c:664-666` |
| **Volver atrás sola** | **No existe** el tope de tiempo: una imagen que no llega al broker solo vuelve atrás si algo la reinicia | búsqueda de `rollback` y `T23` en `main/` y `components/` |

Pruebas: las 8 de host (TC-OTA-01 a 05, 16, A0 y A1) están conectadas a la CI (`tests/host/CMakeLists.txt:270-289`), pero el plan aún dice
`not_run`. JRN-03.1 a 03.3 están escritas y en xfail (`tests/bench/test_jrn03.py`). Ninguna cubre firma, corte de luz ni fuga en la descarga.

## 2. Qué se reutiliza

### Estado real en villa-nodo-seguridad
| Tema | Estado | Prueba de ello |
|---|---|---|
| **H-18** (variante de banco con la OTA encendida, MQTT y origen de banco) | **Sin hacer.** `ota-buena` no aparece en ninguna rama; `main.c` no tiene red ni tareas de protección; el origen de banco está en «no» | `SEG:main/main.c:34-39`; `SEG:testing/condiciones-instalar-seguridad.md:67` (O1); `SEG:testing/test-plan.yaml:86` |
| **H-19** (llave de producción, comprobarla en la CI, huella al arrancar) | **A medias.** Hecho: la CI no publica sin la firma de producción (`05e2da7`) y el grabado por cable la verifica (`41198d8`). Falta: la llave de producción (en `keys/` solo está la de banco) y la huella en el arranque | `SEG:scripts/ci/release_check.py:6-7`; `SEG:docs/Functionality/FSD-nodo-seguridad.md:1555`; `SEG:testing/condiciones-instalar-seguridad.md:117` (C18) |
| **Vuelta atrás en placa** | **No probada.** El procedimiento dice «NO ejecutado» y la prueba B03 espera el banco | `SEG:testing/runbook-ota-es32-v.md:5` (`eddda8d`); `SEG:docs/propuestas/h67-barreras-firma-ota.md:159` |
| Pruebas de OTA en placa | Las de `bench+` siguen sin implementación (`impl: null`), incluida la de firma ajena | `SEG:testing/test-plan.yaml:345-377` |
| Una app **firmada** arranca | **Sí**, 22-dic, con reservas anotadas | `SEG:testing/condiciones-instalar-seguridad.md:61` (F23) |

La segunda auditoría de su OTA (U-03) espera a H-18 y H-19, según la cola privada; no encontré informe suyo.

### Lo que sí está probado en una placa: el piloto de clima, sin firma
Clima usa la misma política y el mismo turno que heredó agua. En su banco pasaron: OTA buena (JRN-02.1, `ada173a`), vuelta atrás a los
300 s (JRN-02.2, `22fda6b`), imagen mala (TC-OTA-10, `ada173a`), red cortada (TC-OTA-11, `ada173a`), corte de luz al 60 % de la descarga (TC-OTA-15,
`62eba77`) y aborto con la tarea colgada (TC-OTA-17, `97b7c02`). Evidencia en `CLI:test-results/`. **No prueba** la firma ni la protección del agua.

### Qué se toma de cada uno
| Pieza | De dónde | Cambio para agua |
|---|---|---|
| Descarga y unión con `main` | `CLI:components/ota/ota_descarga.c`; `CLI:main/main.c:494-528, 689-712, 912-921` | Sumar dos arreglos de seguridad: rechazar redirecciones que la librería sigue sola (`3eb5082`) y decir `error:firma` |
| Confirmar y volver atrás | `SEG:components/ota_conf`, `ota_nodo` | Cambiar «partes sanas» por las de agua y exigir los bloqueos restaurados (FR-OTA-A2). Allí: 120 s seguidos bien y tope de 30 min (`ota_conf.h:19-20`) |
| Firma de banco y verificador | `SEG:scripts/bench/firmar-imagen-banco.sh`, `SEG:tests/bench/firma.py` (`3fe4935`) | Llave de banco propia de agua |
| Release firmado a mano por el propietario | `SEG:.github/workflows/build.yml:157`, `release_check.py` (`05e2da7`) | Nombre de la app y llaves |
| Servidor HTTPS de banco | Existe un script en el repo privado; su auditoría (U-02) está en espera | Solo si se elige ese origen (pregunta 2) |

**Dos cosas que hay que saber antes de tocar la firma:**
1. Con la verificación encendida, **una imagen sin firma no arranca**: se queda reiniciando (`SEG:docs/propuestas/firma-imagen-banco.md:18-26`).
   Por eso entra primero solo en la variante de OTA; si no, las imágenes de banco de hoy dejarían de arrancar.
2. El nodo confía en la llave con que está firmada **la app que ya corre** (auditoría S1–S7 de la OTA, 17-dic). La imagen A de partida se
   graba por cable, firmada con la llave de banco, y una placa de banco no se instala sin regrabarla.

## 3. Los PR, en serie

| PR | Qué lleva | Nivel |
|---|---|---|
| 1 | FSD y plan: enmienda de la firma (§22), confirmar y volver atrás, qué pasa con una fuga en la descarga, modos de falla y las pruebas de la sección 4 | «autorizo» (cambia comportamiento) |
| 2 | Candados de la CI (abajo), **antes** que el código | «autorizo» (flujos de CI) |
| 3 | Confirmar y volver atrás | **Crítico**: auditoría y «autorizo» |
| 4 | Descarga, `cmd/ota`, guarda y campo `ota` | **Crítico**: auditoría y «autorizo» |
| 5 | Firma: variantes, llave pública de banco, scripts y release | **Crítico** (llaves): auditoría y «autorizo» |
| 6 | Pruebas de banco y sus fichas | «autorizo» si algún script graba |
| 7 | Encender la OTA en producción: una línea, **solo** tras las pruebas, la auditoría y S3 | **Crítico**: decisión del propietario |

Los PR 3 a 5 quedan detrás de `NODO_OTA`: con `n` la imagen de producción no lleva descarga ni atiende `cmd/ota`.

**Cómo se prueba sin encender producción.** Dos variantes que se construyen a mano, nunca con un tag: `ota-banco` (banco + `NODO_OTA=y` + firma)
y `ota-mala` (igual, pero nunca confirma). El modelo es `SEG:sdkconfig.ota-mala.defaults`.

**Cómo lo comprueba la CI.** Hoy TC-OTA-A0 solo mira los archivos del repo (`tests/host/test_ota_apagada.py:9-19`) y `scripts/ci/build_checks.py`
no mira `NODO_OTA`. El PR 2 agrega, sobre la imagen ya construida:
- `NODO_OTA=y` solo se admite junto con la marca de banco y en esas dos variantes; un tag sigue siendo siempre producción;
- el programa de producción no contiene la descarga (se busca en el `.elf`), ni la llave ni el certificado de banco;
- ninguna llave privada en el repo; la llave de banco y la de producción son distintas;
- pruebas negativas: una imagen de producción con la OTA encendida a propósito tiene que poner la CI en rojo.

TC-OTA-A0 cambia en ese PR para admitir solo los dos archivos de variante. En el PR 7 se cambia a sabiendas.

**Pendientes de los candados (revisión del PM a #311, 27-dic):**
- **PR 5:** el candado de la llave de banco la busca como PEM o DER. Puede no ver una imagen de producción **firmada** con la
  llave de banco si el bloque de firma guarda la llave pública en otro formato (por comprobar en la documentación de ESP-IDF).
  El PR 5 comprueba con `espsecure` con qué llave está firmada cada imagen, con su negativa.
- **PR que agregue las llaves:** los candados dependen de que el nombre diga `banco`/`bench` o `produccion`/`production`; la
  CI falla si hay un `.pem`, `.der` o `.crt` cuyo nombre no lo diga.
- **Antes del PR 7:** la negativa en la CI real (producción con la OTA encendida a propósito).

**Antes de encender la OTA (PR 7) hace falta todo esto (revisión independiente de #317, 28-dic):**
- [ ] M1, M2 y B1 resueltos y unidos. Programados en la rama `agua/ota-revision`, encadenada a #317; falta su revisión.
- [ ] b2 unido: PR #323, rama `agua/b2-nvs-estado` (bloqueos guardados que no se pueden leer).
- [ ] Medido en placa: cuánta pila gastan «gestor» y `app_main` en la vuelta atrás.
- [ ] Probado en placa: la vuelta atrás real, por la imagen y por el bootloader, y cuánto tarda.
- [ ] Contestada la pregunta de B2 (sonda mojada durante la vuelta atrás): `propuesta-fsd-a50-a47.md`, B.2 ter.

## 4. Pruebas de banco

**Nivel de riesgo:** CRÍTICO · **Regla que lo permite:** 4.1. Placa: ES32-A (SLOT2), si se acepta la pregunta 1. Las instrucciones salen solo en
la ventana de la prueba: una acción, soltar y Enter. «Sin manos» = todo por programa. **Duraciones en agua: todas por medir.**

| # | Prueba | Debe pasar | Manos | Duración |
|---|---|---|---|---|
| B0 | OTA buena de A a B (JRN-03.1) | `en_curso`, `ok`, corre B y los bloqueos siguen igual | Sin manos | Por medir |
| B1 | Imagen sin firma | `error:firma`; sigue A, también tras un reinicio | Sin manos | Por medir |
| B2 | Imagen firmada con otra llave | Igual que B1 | Sin manos | Por medir |
| B3 | Descarga cortada: se apaga la red del banco a mitad | `error:red`; sigue A; la OTA siguiente entra | Sin manos | Por medir |
| B4 | Corte de luz a mitad | Arranca A, completa, con los bloqueos | Ver abajo | Por medir |
| B5 | Vuelta atrás: `ota-mala`, y otra que se cae al arrancar (JRN-03.2) | Vuelve sola a A y lo avisa | Sin manos | Por medir (en clima, 300 s con su tope de 300 s) |
| B6 | Fuga durante la descarga | La válvula recibe la orden de cerrar en ≤ 1,5 s (FR-FUG-02, FSD:1460) y termina el cierre | Ver abajo | Por medir |
| B7 | Orden de OTA con una sonda mojada (JRN-03.3) | `rechazado:ocupado`, sin descarga | Las de B6, mismo montaje | Por medir |

**B4, si se acepta la pregunta 3.** El programa frena la red para que la descarga dure lo necesario, sin apurar a nadie:
1. Desenchufar el USB-C de la ES32-A. Soltar y Enter. Debe ver: la placa sin luces.
2. Enchufar el mismo USB-C en la ES32-A. Soltar y Enter. Debe ver: la placa con luz.

El programa comprueba que el corte cayó dentro de la descarga; si no, la prueba no cuenta. Reinicio por software a mitad: sin manos, se hace igual.

**B6 y B7.** Es el cable de prueba de la ficha TC-PUB-A7, y se monta **antes** de la descarga:
1. Mirar la columna 24 de la protoboard (pin «D» de la placa roja MCP4728): sin cable. Enter.
2. Mirar la columna 34 (pin «A0» de la Azul-1): un cable puesto y un agujero libre. Enter.
3. Meter una punta del cable suelto en la columna 24. Soltar y Enter.
4. Meter la otra punta en el agujero libre de la columna 34. Soltar y Enter. Después, sin tocar nada, el programa moja la sonda.
5. Al final, sacar la punta de la columna 34. Soltar y Enter.
6. Sacar la punta de la columna 24. Soltar y Enter.

Por comprobar antes de pedir manos: que por ese cable la placa roja pueda dar «mojada» (la ficha lo usa para poner sondas en falla). B6 se mide
también al **empezar** la descarga, cuando se borra la partición: no he medido cuánto frena eso al nodo.

Todo tope de espera se fija después de medir, con el peor caso × 3 como mínimo.

## 5. Orden con lo demás y qué obliga a repetir

1. **A-49** (correcciones de #287) y luego **#289 (A-46, congelado)**: hub y Home Assistant. El diff de #289 no toca `main/`, `components/` ni
   `sdkconfig`. No chocan con el firmware, pero sí en el FSD y el plan de pruebas: el PR 1 de la OTA va **después** de los dos.
2. **A-48** (fila de 4 h en caja cerrada y aviso del pin 26): riesgo bajo, en cualquier momento. La medida en caja va con la imagen final.
3. Mientras tanto se adelantan los **PR 1 y 2** en borrador: no necesitan placa.
4. **A-47** (orden vieja) **antes del PR 4**: propone que `cmd/ota` lleve el mismo número que las demás (`plan-a47-ordenes-tarde.md`). Espera decisión.
5. **A-44** (cola de eventos) junto a A-47, para grabar una sola vez.
6. **PR 3, 4 y 5 → PR 6 → banco (B0 a B7) → auditoría → S3 → PR 7.**
7. Las **24 h** (F7 de `condiciones-instalar-agua.md`) ya había que repetirlas: van **una sola vez**, al final, con todo lo anterior dentro.

**Qué obliga a repetir pruebas con manos** (se repite solo si cambió el código que prueba o la pieza; lo decide `candados.py` por la ficha):

| Si el cambio toca… | Se repite |
|---|---|
| `main/main.c` (PR 3 y 4) | TC-PUB-A7 |
| `main/publicador_tarea.c` o `components/publicador` (A-47 y PR 4) | TC-PUB-A7, TC-MED-C15 (sin manos) y TC-DIAG-B1.NIV-04 |
| `main/proteccion_tarea.c` o `components/proteccion` | Las tres de TC-VAL-B2, TC-MED-C15 y TC-DIAG-B1.NIV-04 |
| `components/ota`, `components/conectividad`, `components/eventos` (A-44) | Ninguna ficha los nombra |

Para no repetir de más: código nuevo en `components/ota`, usar `prot_ota_ocupado` tal como está y **no tocar** `proteccion_tarea.c`. Si la
pregunta 4 obliga a tocarlo, se dice antes. Las fichas no miran `sdkconfig`: el cambio de firma se cubre con la regresión corta, sin manos.

**Consecuencia de P57:** si se instala con la OTA apagada, encenderla después pide **otra visita con cable**. Con S3 cerrada antes de
instalar, basta un solo grabado.

## Respuestas del propietario (27-dic-2026: «Sí, las cinco»)

1. La cadena de firma se prueba primero en la ES32-A. 2. La imagen baja de GitHub. 3. Se permite desenchufar el USB-C de la
ES32-A una vez, solo en B4. 4. Una fuga cancela la OTA y el nodo nunca se reinicia para estrenar imagen con la válvula en
movimiento o una sonda mojada. 6. Una sola llave de producción; cada nodo rechaza una imagen que no sea de su tipo.
La 5 (eFuses) no cambia: se instala con firma y sin quemarlos hasta cerrar el mes de ajuste.

Aprueba el diseño; no autoriza unir, grabar ni encender la OTA. P57 no cambia. La llave de producción la crea y la guarda solo
el propietario. Texto propuesto del FSD: `testing/propuesta-fsd-a50-a47.md`.

## Preguntas para el propietario (ya contestadas)

1. **¿En qué placa se prueba primero la cadena de firma?** (1, **recomendada**) En la ES32-A con el firmware de agua: ya tiene red y broker,
   y se regraba por cable, sin eFuses. (2) Esperar a la ES32-V: le falta el firmware de red (H-18), y eso frena el cierre de agua.
2. **¿De dónde baja la imagen el nodo de agua?** (1, **recomendada**) GitHub, como dicen hoy el FSD y la puerta 04, y como se probó en clima;
   necesita internet. (2) Un servidor propio en la Pi, como se decidió para seguridad: sirve sin internet, pero pide cambiar FSD, puerta y
   código, y montar un servidor que aún no está listo.
3. **¿Se permite desenchufar el USB-C de la ES32-A una vez, para B4?** La regla dice que no se pide, y el banco no puede cortar la corriente solo
   (`test-plan.yaml:140`). (1, **recomendada**) Sí, solo en esa prueba. (2) No: solo reinicio por software, y se anota que el corte real no se probó.
4. **Si aparece una fuga durante la descarga, ¿qué hace la OTA?** (1, **recomendada**) Se cancela, y el nodo nunca se reinicia para estrenar
   imagen con la válvula en movimiento o una sonda mojada. (2) Sigue y se reinicia al terminar.
5. **¿Cuándo se queman los eFuses?** El FSD (FR-SEC-A4) los pide al instalar; la regla del 26-dic dice que no antes de cerrar el mes de ajuste.
   (1, **recomendada**) Vale la regla: se instala con firma y sin eFuses, y el PR 1 corrige el FSD. (2) Se queman al instalar.
6. **Llave de producción:** todavía no existe y la crea y guarda el propietario. (1, **recomendada**) Una para todos los nodos, y cada nodo
   rechaza una imagen que no sea de su tipo (hay que programarlo). (2) Una por nodo: más llaves que cuidar.
