# Condiciones para instalar el agua

Lista única, al 22-dic-2026 (main `f9d56c1`, FSD 0.8.41; la sección de evidencia del nivel, al main `8a6ada5`). Reúne lo que estaba repartido; **el detalle y el texto que manda siguen en el
documento de origen**. No cambia el FSD, el plan ni las puertas. **Nada de lo de abajo está instalado.** Puesto al día el 27-dic (main 82f60e5) solo en F3, F5, F11 y la sección de banco del 27-dic.

Quién: **R** = Rafael (decisión, hoja de datos o paso físico) · **A** = sesión AGUA · **H** = sesión HARNESS (tablero) · **Aud** = auditor
independiente. Dónde se cumple: **laptop**, **banco**, **Pi** (la de la casa) o **casa** (puesta en marcha).

## 1. Antes de grabar el nodo de agua

| # | Condición | Estado | Quién | Dónde | Origen |
|---|---|---|---|---|---|
| F1 | El motor de la válvula aguanta los reintentos: unos 55 intentos por hora (44 % del tiempo), y hasta 71 % con dos fallas a la vez y `t_carrera_max_s`=120 (38 % con 30). Si no, hace falta un tope de reintentos (otra ronda del FSD) | Falta la hoja de datos | R + A | laptop | `estado-sesion-agua.md` («ANTES DE INSTALAR el #232»); FSD §4.14 (AGU-MF-52) |
| F2 | Reinicio real en la placa con la tarea de medidas bloqueada (#236) | Solo probado en la laptop | A, carga R | banco | FSD NFR-WDT-A1; `fsd_pending` «FSD 0.8.40 (P54)» |
| F3 | Imagen de banco del código actual, migración real de la configuración guardada (NVS) en la ES32-A y vuelta atrás controlada | **Parcial (27-dic):** la imagen del código actual (`0.0.0-ddc93aa-bench`; `components` y `main` no han cambiado hasta 82f60e5) está grabada en la ES32-A y pasó la regresión corta. **Sin probar:** la migración de la configuración guardada (la regresión borra la NVS) y la vuelta atrás controlada | A, carga R | banco | `estado-sesion-agua.md` («P-07 unido»); Manual de usuario §10.1 |
| F4 | Pruebas de banco del medidor y de FR-SON-06 | Sin hacer | A, pasos R | banco | `estado-sesion-agua.md` («P-07 unido») |
| F5 | `visibilidad` y el retenido al día en el nodo real: TC-PUB-A7 y la prueba de banco de FR-IO-07 | **Parcial (27-dic):** TC-PUB-A7 PASA (`test-results/protoboard/20261227T160156Z-pub_a7-745b414.log`, unido en 82f60e5). La prueba de banco de FR-IO-07 (los 15 s de `vref` y `lector`) sigue sin correr | A | banco | `condiciones-instalacion-hub-frases.md` punto 0 |
| F6 | TC-PER-A5 (arranque sin configuración guardada) | Sin correr | A | banco | `auditoria-seguridad-fase-2.md` R-04 |
| F7 | 24 h (TC-WDT-01) sobre la primera versión completa antes de instalar: la que hay es anterior a P49–P54 y a `visibilidad` | Repetir | A | banco | reglas del propietario §4.2; plan, TC-WDT-01 |
| F8 | Auditoría de seguridad S2 (nodo y configuración de producción) y revisión reforzada S4 | Sin hacer. S1 dio OPEN sobre un código muy anterior | Aud | laptop | FSD §3.5; `auditoria-seguridad-fase-2.md` |
| F9 | La OTA queda apagada hasta su auditoría y la puerta S3; no se activa sin probar la cadena de firma en una placa de prueba; la primera instalación va por cable (P57). La sonda retenida como mojada ya la rechaza (FR-OTA-A1, 0.8.43) | Decidido 24-dic; OTA apagada | Aud + R | banco | FSD §3.3, §3.4; FR-OTA-A1 |
| F10 | La placa final sale con firma, Secure Boot v2 y cifrado de flash (FR-SEC-A4): una imagen sin firmar no arranca | Sin hacer; no se graba en placas del banco | A, R, Aud | casa | FSD FR-SEC-A4 y §3.4 |
| F11 | Las pruebas críticas de banco en verde (hoy 21 sin correr, entre ellas las de F5 y F6) y las puertas 03 y 04 abiertas: faltan las E/S, la válvula y los sensores reales (agenda 2 a 5) | Sin hacer. Al 82f60e5 hay 21 pruebas críticas de banco que no constan como pasadas (entre ellas F6 y TC-VAL-B2, que espera la palanca de verdad) | A, pasos R | banco | plan de pruebas (`banco_con_la_compra`, `gate_03`) |
| F12 | `ciego` que va y viene: 60 s sin `g_ciego` antes de volver a avisar (P56, FSD 0.8.44). Probado en la laptop; falta probarlo en el banco con la imagen nueva | Decidido 24-dic; banco NO PROBADO | A | banco | FR-SON-06; TC-PROT-A1-ciego_rearme |

## 2. Antes de instalar los avisos y el hub de frases

| # | Condición | Estado | Quién | Dónde | Origen |
|---|---|---|---|---|---|
| H0 | **El hub no se instala** hasta que `visibilidad` y el retenido al día pasen el banco (F5) | Bloqueado | A | banco | `condiciones-instalacion-hub-frases.md` punto 0 |
| H1 | Bandeja de salida de `script.villa_mensaje`: un Telegram que falla se guarda y se reintenta. Obligatoria para los avisos de fuga y las frases | Unida en `main` del tablero (#115 y #117); falta instalarla en la Pi y probarla (C1) | H, autoriza R | Pi | `condiciones-instalacion-hub-frases.md` punto 8; FSD FR-VIG-10 |
| H2 | El proceso del hub: existe y corre en la Pi; suscripción persistente (QoS 1, id fijo), reloj cada 5 s o menos, lee `visibilidad` y su `hub/frase` retenido antes de publicar, y publica toda salida (también si solo cambian `activas` o `tapadas`) | Escrito y probado en la laptop con un broker desechable (`diagnostico/hub_frases.py`, `diagnostico/servicio/`); falta instalarlo | A, autoriza R | Pi | mismas condiciones, puntos 1–4 |
| H3 | `nivel_invalido` retenido, o que el hub lo vuelva a pedir al arrancar (si no, se pierde al reiniciar) | Mitad del hub hecha en host (A-46); falta Home Assistant | A | Pi | mismas condiciones, sección U-18 (#237) |
| H4 | El broker guarda los retenidos en disco (`persistence true` y `autosave_interval 30`), y solo el hub puede publicar en `hub/frase` (ACL) | Sin hacer | H + A | Pi | mismas condiciones, puntos 6 y 10 |
| H5 | Correcciones de las auditorías del hub. Hechas en la laptop: U18-1 a U18-6, B13 a B15 (revisadas el 22-dic: `revision-u18-2026-12-22.md`; las dos pruebas que faltaban, N2 y N4, ya están) y los puntos 23, 24, 26, 30 y 31. **Abiertas: 25, 27, 28 y 29** (abrir con el hub apagado, broker sin retenidos, detalles del #221 y vuelta a un firmware sin `visibilidad`). B17 (plazo) se mide en la casa | Parcial | A | laptop | mismas condiciones |
| H6 | Con dos nodos de agua, un sensor y un ayudante por nodo | No aplica con un solo nodo | A | Pi | mismas condiciones, punto 5 |
| H7 | Instalar juntos los paquetes de `ha/README.md` (`agua`, `avisos_nodo`, `avisos_lectura`, `frases_visibilidad`, `mantenimiento_agua`, `estacion_tiempo` y el de la casa que genera `ha_agua.py`) y las vistas | Sin hacer | A, R | Pi | mismas condiciones, punto 7; `ha/README.md`, «Instalación» |
| H8 | Antes de instalar HA: avisar el cambio de litros a galones del medidor (historial) | Sin hacer | A | Pi | `fsd_pending` «P07-8» |
| H9 | Antes de conectar `nivel_deriva` o `nivel_baja_sin_causa` al hub real: medir el ruido de la sonda de nivel | Sin medir | A, R | casa | `fsd-pending-consolidado.md` D [5] |
| H10 | **Obligatoria antes de instalar:** el vigilante externo tiene la URL del nodo de agua en `vig_latido_urls` (en `secrets.yaml` de la Pi de la casa, nunca en un repo). Sin ella **no hay aviso de «nodo de agua caído»**: los avisos del nodo y el del modo de la casa callan a propósito cuando está sin conexión. **Comprobación:** con todo instalado, apagar el nodo de agua → el aviso llega al teléfono en ≤ 4 min; encenderlo otra vez | Sin hacer | A, R | casa | FSD P36 y FR-VIG-01; tablero FR-VIG-T13 |
| H11 | Las reglas 11 y 12 (`nivel_baja_sin_causa`, `consumo_nocturno`) no se encienden sin el paquete de Home Assistant del cierre por consumo (#285): se callan cuando el nodo publica `consumo_anormal`, y ese aviso lo dice ese paquete | Apagadas de fábrica | A, R | Pi | `diagnostico/servicio/README.md` |

## 3. En la puesta en marcha (casa)

| # | Condición | Quién | Origen |
|---|---|---|---|
| C1 | TC-VIG-A7: frases y avisos en el teléfono y en la tablet en ≤ 1 min, lista debajo de la frase de la fuga, aviso con el internet cortado 10 min y con HA reiniciado, con el hub apagado, y que los ayudantes de HA conservan su valor | R + A | plan, TC-VIG-A7; `condiciones-instalacion-hub-frases.md` puntos 8, 9, 12, 22 y 32 a 34 |
| C2 | Cada canal analógico uno por uno: 8 sondas, nivel, presión, Vbat y Vref. Si un valor cae en otro canal, no se instala | R | Manual de usuario §6.1; `fsd_pending` «H-100» |
| C3 | Pruebas `field` del plan (flotador, sondas, presión, nivel, válvula, medidor, bomba, opto, hora) y C-INS-01 a 03 | R + A | plan de pruebas; FSD §25 |
| C4 | Revisar el cableado de las sondas (un cable flojo puede repetir Telegram) | R | condiciones del hub, punto 11 |
| C5 | Autonomía de la batería: caída por hora sin luz (TC-ENE-A3) | R | plan, TC-ENE-A3 |
| C6 | El vigilante externo avisa en ≤ 4 min con el switch, la Pi, el internet o el nodo caídos (FR-VIG-01). El latido está en el repo del tablero; falta probarlo en la casa | H + R | FSD FR-VIG-01 |
| C7 | Medir los galones por cm de la cisterna (`cisterna_gal_por_cm`): llenar o sacar un volumen conocido y leer cuánto cambia el nivel. Mientras valga 0, el corte por consumo solo avisa. **No poner un valor real hasta que el PR #281 esté unido y el factor, medido:** con el firmware anterior a ese PR un relleno normal podía cortar el agua. Si el factor medido pasa de 20 gal por cm, revisar el margen antes de usarlo. Enviar `casa_cerrada` antes que el factor. No cambiar `consumo_corte_ventana_min` en las 24 h siguientes a un llenado. Después, con la casa cerrada, dejar correr en menos de 2 h más galones que el límite (`consumo_corte_gal` + 2 × `cisterna_gal_por_cm`) y ver la válvula cerrarse, la bomba cortada y el aviso (TC-MED-C16): obligatorio antes de confiar en el corte | R + A | FSD FR-MED-12, P58 f |
| C8 | Medidor con agua real (DAE-1): pasar un volumen conocido y ver que el nodo cuenta los mismos galones (1 pulso = 1 galón) y que el diagnóstico los reconoce. Cubre NIV-05 con el firmware nuevo, que no se repite en el banco | R + A | plan, TC-DIAG-B1; decisión del propietario, 26-dic |

## Evidencia en banco del diagnóstico del nivel (TC-DIAG-B1, 22-dic)

**No cierra ninguna fila de arriba** (F3 y F11 siguen igual): se corrió en la ES32-A con su imagen vieja (`0.0.0-c6aa677-bench`), con el lazo
simulado por el DAC, no con el sensor real. Archivos en `test-results/diagnostico/`.

| Caso | Estado | Archivo de evidencia |
|---|---|---|
| NIV-01, lazo abierto fijo | **En banco: PASA** (en la repetición; el primer intento, `20261222T224231Z-TB-DIAG-NIV-01-d277975.json`, FALLA porque contó un dato inválido retenido de antes) | `20261222T233337Z-TB-DIAG-NIV-01-d277975.json` |
| NIV-02, intermitente | **En banco: PASA** con tramos de 70 s. Con cortes de 15 s FALLA (`20261222T224623Z-TB-DIAG-NIV-02-d277975.json`) | `20261222T235638Z-TB-DIAG-NIV-02-7aff6b2.json` |
| NIV-04, SDA del 0x4A suelto | **En banco: PASA** | `20261222T232843Z-TB-DIAG-NIV-04-d277975.json` |
| NIV-06, deriva a escala | **En banco: PASA** | `20261222T225439Z-TB-DIAG-NIV-06-d277975.json` |
| NIV-05, nivel fijo con consumo (con aire) | **En banco: PASA** (20-dic, no se repitió el 22) | `20261220T102236Z-TB-DIAG-NIV-05-c940944.json` |

**NIV-04, «≤ 2 s» de `falla_adc 0x4a` (medido el 22-dic, 9:20–9:24 p. m., reloj de la laptop):**

> «≤2 s: tres rondas concluyentes (cotas 0.534, 0.476 y 0.306 s, peor 0.534 s); dos rondas (10.146 y 9.266 s) no concluyentes por tiempo del
> operador, que no contradicen el requisito pero tampoco lo miden; el script dio NO CONCLUYENTE; aceptada por Rafael el 22-dic (hora laptop)
> como pasada por decisión del propietario».

Confirmada por Rafael directo. Cada cota va del Enter del operador a la línea en el log UDP (incluye la mano y la red). En la ronda 1 salió además
`falla_adc 0x48`, que volvió a los 5 s (inferido, sin probar: perturbación del bus I²C al tirar del SDA). Datos: `test-results/tiempos/20261223T012354Z-falla_adc-0x4a.json`. Medidor: `scripts/bench/medir_falla_adc.sh`. Trazas reales
para pruebas de host: `test-results/trazas/README.md`.

**Sigue abierto:**

| Punto | Detalle |
|---|---|
| NIV-03 (21 mA) | Bloqueada: el nodo no publica la corriente del lazo (`fsd_pending`). Por eso TC-DIAG-B1 sigue en xfail |
| `falla_vref` al soltar el SDA | Unos 20 s de `falla_vref` y sondas 1–8 abiertas, que volvieron solas. Traza en `test-results/trazas/`; sin causa demostrada |
| Publicar `nivel` al cambiar de validez | Hoy sale cada 60 s: un corte más corto puede no llegar al diagnóstico. En `fsd_pending`, es firmware para la montaña |

## Banco después del viaje (23-dic)

**Ninguna fila de arriba cambia de estado.** Se corrió en la ES32-A con su imagen vieja (`0.0.0-c6aa677-bench`), sin grabar: prueba que el banco sobrevivió el viaje, **no** prueba el código actual. Las horas son de RD, del reloj de la laptop. El detalle está en `estado-sesion-agua.md`.

| Qué se midió | Resultado | Evidencia |
|---|---|---|
| Sondas s1–s4 al llegar (1:41 p. m.) | Alternaban seca/mojada; s5–s8 secas y quietas. Se reasentó la 10K del divisor; **causa no determinada** | Registro del nodo (sin versionar) |
| Ronda 1 de estabilidad (4:44:59–4:55:00) | **FALLA**: s1–s4 cambiaron a las 4:45:16; luego 9 min 44 s quietas | Registro del nodo (sin versionar) |
| Ronda 2, única (5:44:24–5:54:24) | **PASA**: 0 cambios, s1–s8 «seca» | Registro del nodo (sin versionar) |
| TC-DIAG-B1, NIV-01, intento 1 | **FALLA** (dio AGU-NIV-02; había un «inválido» retenido al empezar) | `test-results/diagnostico/20261223T212931Z-TB-DIAG-NIV-01-694bdf1.json` |
| TC-DIAG-B1, NIV-01, repetición | **PASA** | `test-results/diagnostico/20261223T213616Z-TB-DIAG-NIV-01-694bdf1.json` |
| `protoboard.sh salidas` | **PASA** | `test-results/protoboard/20261223T214340Z-salidas-694bdf1.log` |

**NO PROBADO el 23-dic:** NIV-02, NIV-04, NIV-06, NIV-05, TC-VAL-B2, IN1/IN2 en alto, el cable del flotador (las salidas no lo distinguen) y el código actual.

## Banco del 27-dic (firmware actual `0.0.0-ddc93aa-bench`)

Evidencia unida en 82f60e5; los registros están en `test-results/protoboard/` y la ficha de cada prueba en `test-results/fisicas/`.
Sensores y válvula simulados: nada de esto sustituye la puesta en marcha en la casa.

| Qué se probó | Resultado | Registro | Qué NO prueba |
|---|---|---|---|
| Regresión corta | **9 PASA**; TC-HA-A1 sin correr | `test-results/20261227T132546Z-3676694/` | El paquete de HA |
| TC-VAL-B2, batería | **PASA** (causa a 50,6 s de un tope de 60) | `20261227T143745Z-final_perdido-ef99351.log` | La válvula de verdad |
| TC-VAL-B2, sondas | **PASA** | `20261227T150013Z-final_perdido-444e480.log` | La válvula de verdad |
| TC-VAL-B2, palanca (lógica) | **PASA** | `20261227T151431Z-palanca-444e480.log` | La palanca de verdad |
| TC-DIAG-B1, NIV-04 | **PASA** | `test-results/diagnostico/20261227T153559Z-TB-DIAG-NIV-04-444e480.json` | NIV-01, 02, 06 con este firmware; NIV-03 y NIV-05 |
| TC-MED-C15, corte por consumo y reinicio | **PASA** en la repetición (la primera falló por la herramienta) | `20261227T154419Z-consumo_nivel-745b414.log`, `20261227T155158Z-consumo_despues-745b414.log` | El factor real de la cisterna (C7) ni los pulsos del medidor (C8) |
| TC-PUB-A7, retenidos con la red frenada | **PASA** | `20261227T160156Z-pub_a7-745b414.log` | FR-IO-07 completo |

## Lo que ya está resuelto (para no volver a preguntarlo)

- La frase de la fuga está confirmada («No tengo visibilidad de si la fuga ya se arregló; …», FSD 0.8.35, 19-dic) y su versión con el agua abierta
  (P50, 21-dic). Falta verla en el teléfono (C1).
