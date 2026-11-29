# Puerta S1: auditoría de seguridad del nodo de agua (Fases 1 y 2)

- **Fecha:** 2026-11-28
- **Commit revisado:** `9ce7c5f` (rama `main`, solo lectura)
- **Auditor:** independiente (subagente sin memoria de la sesión). No escribió este código ni aprobó sus decisiones.
- **Alcance:** `main/`, `components/`, `sdkconfig*.defaults`, `Kconfig.projbuild`, `partitions.csv`, `idf_component.yml`, `dependencies.lock`, `.github/workflows/*`, `scripts/`, `.devcontainer/`. Se buscaron secretos, IP y MAC en todo el árbol versionado.
- **Método:** lectura manual con ojos de atacante, contrastada con el FSD (§5–§6, §13, §16, §19, §21, FR-LOC-06, §15). Se siguió cada mensaje MQTT, desde `publicador_mensaje` hasta `es_hw_salidas`. Las pruebas de host corrieron en Docker: 65/65 pasan. No se usó red ni banco.

## Veredicto

**`SHUT`**: la Fase 3 no arranca hasta corregir S1-01 (alta).

**Puerta trasera: NO encontrada.**
- El firmware solo se suscribe a los 4 tópicos de §13.1.
- El portal solo atiende `GET /`, `POST /` y la redirección.
- No hay comandos ocultos, credenciales fijas ni OTA.
- Los comandos serie de E13 existen solo en la imagen de banco, y la CI lo comprueba.

**Punto 6 (rutas MQTT reales).** El auditor no encontró ninguna ruta que abra la válvula con una sonda mojada, permita la bomba sin agua, ponga IN1 = IN2 = 1, saque la configuración de §19, toque el portal o saque de BLOQUEADA. La excepción es S1-01: una secuencia larga de mensajes válidos desgasta la NVS.

## Hallazgos

| ID | Sev. | Ámb. | Fichero:línea | Qué falla | Arreglo propuesto | Estado |
|---|---|---|---|---|---|---|
| S1-01 | **alta** | P | `main/publicador_tarea.c:157-166`; `main/proteccion_tarea.c:158-171`, `:330-339`; `main/main.c:936-942` | Cada `config/set` aceptado y cada cambio de permiso por `bomba/set` escriben la NVS sin límite de frecuencia. Alternando valores a 5–20 msg/s, la NVS de 24 KB se gasta en 1–4 semanas. Después, los bloqueos dejan de persistir (FR-PER-02), o `nvs_flash_init` falla y el nodo arranca en bucle con el relé en bajo y sin cierre por fuga | Limitar la frecuencia de las órdenes que escriben, y no abortar si falla la NVS (arrancar con permiso CORTADA) | **espera decisión del propietario** |
| S1-02 | media | P | `main/publicador_tarea.c:273-279`; `components/bomba/bomba.c` | `cortar` y `permitir` se aplican sin tiempo mínimo entre cambios; el relé y la bomba pueden conmutar varias veces por segundo | Tiempo mínimo antes de aceptar `permitir` tras un `cortar`, con rechazo `ocupado` | espera decisión |
| S1-03 | media | P | `components/eventos/cola_eventos.c:6-10` | Falta `consumo_casa_cerrada` en la lista de críticos (FR-PUB-04) | Añadirlo | **arreglado** (PR #29) |
| S1-04 | baja | P | `main/proteccion_tarea.c:315-328` | La lectura de la NVS no valida el rango de `cerrada_por`, `bomba` y `motivo` | Valores conservadores si no son válidos | **arreglado** (PR #29, `prot_persistente_sanear`) |
| S1-05 | baja | P | `main/main.c:937-942` | Con `NO_FREE_PAGES` o `NEW_VERSION_FOUND`, la NVS se borra en silencio y se pierden bloqueos e intentos | Tras el borrado, arrancar con permiso CORTADA y un evento | espera decisión |
| S1-06 | baja | P | `components/portal/portal_http.c:141-142`; `main/main.c:198-229` | Un POST en VALIDANDO sobrescribe los parámetros del nodo pendientes del propietario | Copiarlos solo cuando el envío inicia la prueba | **arreglado** (PR #29) |
| S1-07 | baja | P | `components/es/es_hw.c:110-112` | En una inversión (V18) hay IN1 = IN2 = 1 durante microsegundos | Bajar primero el pin que baja | **arreglado** (PR #29) |
| S1-08 | baja | P | `main/main.c:198-205`, `:655` | La sonda mojada solo se comprueba en el POST, no al guardar (hasta 20 s después) | Comprobar otra vez en T05 | **arreglado** (PR #29) |
| S1-09 | media | CI | `.github/workflows/build.yml:144`; `scripts/runner/register.sh`; `.devcontainer/devcontainer.json:4` | El runner self-hosted de un repo público corre con `--network=host`; un PR de un fork con un workflow propio podría usarlo | Exigir aprobación para todos los colaboradores externos; levantar el runner solo al publicar | espera al propietario (ajuste de GitHub) |
| S1-10 | info | CI | `.github/workflows/ci.yml` | Sin el secreto `NODO_DENYLIST`, el paso solo avisaba | Fallar en un push | **arreglado** (PR #29) |
| S1-11 | info | P | `partitions.csv`; `sdkconfig.defaults` | Para la puerta S3: la NVS no tiene cifrado propio, el USB-JTAG está activo, y el cliente DNS no figura en FR-SEC-A2 | Incluirlo en la enmienda de firma y cifrado antes de la Fase 3 | para la enmienda de la Fase 3 |

## Riesgos aceptados en §21.1 (no cuentan como alto)

- A-1: quien tenga las credenciales del broker (b′) puede cerrar la válvula o cortar la bomba, y leer los estados.
- A-2: `casa_cerrada=false` apaga FR-SON-05. Cada cambio emite el evento `casa_cerrada`.
- A-3: `medidor/set` puede alargar el periodo permitido. Cada alargue emite `consumo_permitido`.
- A-4: el AP queda abierto 10 min tras FR-LOC-06 y en cada reinicio sin aprovisionar.

## Revisado y correcto (resumen)

- **Parsers de órdenes:** acotados (≤ 256 B). Rechazan escapes, claves repetidas, campos extra y mensajes troceados.
- **Retain:** se ignora en los tópicos de entrada.
- **`config/set`:** lista blanca de §19, con rango e `isfinite`. Los nombres del portal están bloqueados.
- **Guardas:** `g_seco`, `g_ciego` y `g_bateria` se aplican en todas las aperturas. `permitir` y `rearmar` exigen agua y nivel. De BLOQUEADA no se sale por orden.
- **Protección:** corre en su propia tarea, con watchdog y sin depender de la red.
- **Concurrencia:** colas y mutex. No hay carreras que salten guardas.
- **Formato:** no hay cadenas de formato con datos externos.
- **FR-LOC-06:** borra solo `nodo/cfg`.
- **Portal:** `BODY_MAX` acotado y 408 por tiempo de espera. HTML escapado. Escucha solo en 192.168.4.1.
- **Sockets:** solo los del FSD. El log UDP existe solo en la imagen de banco.
- **C-SEC-A3:** la CI lo verifica.
- **Repositorio:** solo IP 192.168.4.x y ejemplos de documentación. Sin credenciales.
- **Cadena de suministro:** acciones fijadas por SHA, imagen por digest, pip con hashes, inputs validados.

## Seguimiento

- 2026-11-28, PR #29 (`1bec3ec`): S1-03, S1-04, S1-06, S1-07, S1-08 y S1-10. Pruebas de host 66/66; CI en verde.
- 2026-11-28, decisión del propietario: S1-01, S1-02 y S1-05 como se propuso; S1-09 lo ajusta el PM en GitHub. PR #30 (`88f84b3`): FSD 0.8.13 (FR-ORD-05/06, FR-PER-04, FR-VIG-05), limitador y arranque seguro; TC-ORD-A6 y TC-PER-A4 en verde en la CI (46202326530).
- Alcance desde ahora: `auditoria-seguridad.md` del propietario (H-81, lista mínima de 8 puntos). Re-revisión independiente sobre el diff `9ce7c5f..88f84b3`.

## Re-revisión independiente sobre el diff `9ce7c5f..4675057` (2026-11-28)

Alcance: lista mínima de 8 puntos de `auditoria-seguridad.md` (H-81), solo sobre el diff. Las pruebas de host pasan (68/68).

**Veredicto: `OPEN`.** No queda ningún hallazgo crítico ni alto. **Puerta trasera en el diff: no.**

| ID anterior | Estado |
|---|---|
| S1-01 | resuelto: límite de FR-ORD-05 (`ordenes.c:152-165`) aplicado antes de escribir; arranque sin bucle y con la bomba CORTADA si la NVS falla |
| S1-02 | resuelto: 60 s entre `cortar` y `permitir` (`ordenes.c:156`), con resta sin signo |
| S1-03, -04, -06, -07, -08, -10 | resueltos |
| S1-05 | parcial en la re-revisión (el evento no llegaba, R-01); **resuelto** en el PR #31 |
| S1-09 | anotado: lo ajusta el PM en GitHub |

| ID | Sev. | Fichero | Qué falla | Estado |
|---|---|---|---|---|
| R-01 | media | `components/eventos/cola_eventos.c` | `falla_nvs` no estaba en la cola de críticos (FR-PUB-04), así que se perdía antes de OPERATIVO. Con `init` o `borrada` tampoco quedan credenciales para avisar a HA | arreglada la cola en el PR #31 (`f34b7dd`); el aviso sin credenciales espera decisión del propietario |
| R-02 | baja | `main/publicador_tarea.c:282-286` | La orden cuenta para el límite antes de que la protección la acepte, y `cortar` repetido reinicia los 60 s: un cliente con credenciales puede bloquear las órdenes que relajan. El lado seguro siempre pasa | aceptada por el propietario (2026-11-29) en §21.1, FSD 0.8.14 (PR #33) |
| R-03 | baja | `main/proteccion_tarea.c:164` | Faltaba `falla_nvs` (`escritura`) cuando falla `nvs_open` en `config/set` | arreglada en el PR #31 |
| R-04 | info | `main/main.c` | El arranque sin NVS solo está probado en host | pendiente TC-PER-A5 en banco antes de S2 |

## Cierre (2026-11-29)

- **Registro:** H-98 (el siguiente número libre; el propietario delegó la asignación por la regla A). La fila del registro en el repo del propietario la añade él o el PM, porque ese repo es de solo lectura para esta sesión.
- **R-01b** (sin credenciales, el aviso de HA de `falla_nvs` no llega): resuelto con el aviso local FR-LOC-07 (LED rojo 1 Hz y 3 pitidos cada 10 min hasta el reinicio), FSD 0.8.14, PR #33; en host, TC-LOC-A1 y TC-PROT-A1 (`aviso_nvs`), CI 46251668683. Prueba de banco TC-LOC-A3 pendiente (necesita `bench-salidas-dut`).
- **R-02:** riesgo aceptado en §21.1.
- **R-04:** sigue pendiente TC-PER-A5 en banco antes de S2.
