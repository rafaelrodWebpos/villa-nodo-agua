# Estado de la sesión AGUA (para retomar)

## 27-dic-2026, 6:40 p. m. (RD) — después del traslado: comprobación del banco abierta

- **Banco:** autodiagnóstico y guarda de la placa pasan; el paso 4 de la aceptación quedó **no concluyente** (1883 de la Pi). Detalle y causa: `notas-banco-27dic.md`, punto 3. AP y broker apagados, candado libre.
- **Espera:** que Rafael cambie el permiso del 1883 y avise el PM. Entonces: `candados.py restaurar`, repetir el 4, seguir 5, 6 y 7, y comprobar el pin 26 al final.
- **PR:** A-48 unido (#304). A-49 (#305) en revisión independiente, no tocar. #289 congelado hasta que #305 se una; al juntarlo, cambiar el número de su fila H10.
- **Sin banco, en curso:** A-44 (código de FR-PUB-05, PR en borrador) y A-51 (que el banco diga la causa del pin 26 y del broker que no responde).

## 27-dic-2026, 12:20 p. m. (RD) — jornada de banco terminada; el banco se traslada

- **Pasan** (firmware 0.0.0-ddc93aa-bench): regresión corta (TC-HA-A1 sin correr), las tres partes de TC-VAL-B2 (batería, sondas y lógica de la palanca; el test sigue `not_run` por la palanca de verdad), TC-DIAG-B1.NIV-04, TC-MED-C15 y TC-PUB-A7. Evidencia en #299.
- **Banco:** restaurado, AP y broker apagados, cinta quitada.
- **Sigue al volver:** autodiagnóstico `--rapido` y `testing/aceptacion-banco-traslado.md`, sin grabar (lo pide el PM). Después: A-49, descongelar #289 (renumerar su fila H10), A-48, FR-ENE-08 [propuesto] (fsd_pending), TC-HA-A1.
- **Notas:** masa de la placa roja (columna 20) floja a ratos; causa «batería» a 50,6 s de un tope de 60; si la ficha de C15 se corta entre sus dos programas, BCM 26 queda puesto (`protoboard.sh salidas` lo suelta); el resumen «Pasos con tus manos» no dice dónde.
- **Commits solo locales, sin PR; decidir después del viaje (no borrar):** borrador A-37 (`agua/a37-analisis`), restauración guiada `restaurar_banco` (fb92e3d), propuesta P14 de eFuses (3c83b26), WIP de pasos de batería (4767a4f).

## 24-dic-2026, 6:45 a. m. (RD) — repaso de la mañana (A-32)

- **Unidos:** A-29 (#265, `diagnostico.sh` espera nivel válido), A-30 (#266, `sondas_quietas.sh`) y la nota #267. Los «pendientes de herramientas» de abajo ya están hechos.
- **Sigue:** A-31, correr las dos en el banco. La parte de `diagnostico.sh` necesita la llave ssh del banco cargada.
- **`fsd_pending`:** nada nuevo. **Banco:** AP y broker encendidos (no se apagan).

## 23-dic-2026, 8:00 p. m. (RD) — banco queda encendido; AGUA en pausa

Decisión de Rafael (transmitida por el PM): **el banco NO se apaga.** AP y broker quedan encendidos sin fecha; solo se apagan si Rafael lo pide. Esto **anula** las líneas de abajo que dicen apagarlos el 24-dic. AGUA en pausa hasta el sáb 26.

## 23-dic-2026, 7:13 p. m. (RD) — cierre del día

**Sin PR abiertos** de AGUA antes de esta nota (#260 a #263 unidos; #261 y #262 con squash; escáner del repo privado, PR 16, unido).

- **Banco:** AP y broker encendidos; candado libre. El 24-dic, al terminar: avisar al PM y luego `dejar_operativo.sh --apagar`.
- **Pendientes de herramientas, sin empezar (código, riesgo BAJO; el PM decide cuándo):** (1) `diagnostico.sh` espera a que el nivel lleve válido antes de grabar; (2) script para la ventana de 10 min de sondas quietas.

## 23-dic-2026, 6:32 p. m. (RD) — repaso de la noche (A-28)

**Nivel de riesgo:** CONFORT (documentos) · **Regla:** 4.1.

- **Unidos hoy:** #258, #259 (este repo) y el escáner de fugas (repo privado, PR 14).
- **Abiertos sin unir:** A-25 (#260, condiciones), A-27 (#261, parpadeo de sondas), A-26 (#262, aceptación tras traslado) y este repaso.
- **Banco:** AP y broker encendidos; apagarlos al terminar el 24-dic si no hay trabajo de banco (`dejar_operativo.sh --apagar`).
- **Pendiente de herramientas, sin hacer:** (1) `diagnostico.sh` debería esperar a que el nivel lleve válido antes de grabar (NIV-01 falló así el 22 y el 23-dic); (2) un script para la ventana de 10 min de sondas quietas, que hoy se hace a mano.
- **`fsd_pending`:** nada nuevo de hoy.

## 23-dic-2026, 5:55 p. m. (hora de RD, reloj de la laptop) — banco después del viaje: **banco OK** (alcance reducido)

**Nivel de riesgo:** IMPORTANTE · **Regla que lo permite:** 4.1 y 4.11. Imagen vieja de la ES32-A (`0.0.0-c6aa677-bench`), sin grabar y sin regresión corta: prueba que el banco sobrevivió el viaje, **no** prueba el código actual.

| Comprobación | Resultado |
|---|---|
| `dejar_operativo.sh` (1:35 p. m.) | 1 passed en 69.55 s (`test-results/20261223T173545Z-694bdf1/`) |
| Arranque (1:41 p. m.) | `ack=0x48,0x49,0x4a`, autoprueba `res=ok` |
| Sondas al llegar | s5–s8 secas y quietas; s1–s4 alternaban seca/mojada y daban «fuga» |
| Paso físico | 10K del divisor reasentada por el propietario; causa no determinada. Intento de 4.11 gastado |
| Ventana 1 (4:44:59–4:55:00) | **FALLÓ**: s1–s4 seca→mojada→seca a las 4:45:16; luego 9 min 44 s quietas |
| TC-DIAG-B1, NIV-01 intento 1 | **FALLA** (dio AGU-NIV-02; había un «inválido» retenido al empezar, como el 22-dic): `20261223T212931Z-…` |
| TC-DIAG-B1, NIV-01 repetición | **PASA** (AGU-NIV-01 falta/fija, `borne_flojo`): `20261223T213616Z-…` |
| `protoboard.sh salidas` (5:43 p. m.) | **PASA**: relé alto en 39/39 y 78/78, IN1 e IN2 en 0 |
| Ventana 2, única (5:44:24–5:54:24) | **LIMPIA**: 0 líneas `son:`, s1–s8 «seca» |

**Veredicto:** s5–s8 OK. s1–s4 OK en la ventana 2, con la ventana 1 fallida anotada.

**NO PROBADO** (decisión del propietario y del PM, precaución): NIV-02 (12 min), NIV-04 (2 min + manos), NIV-06 (31 min) y TC-VAL-B2 (6 min). NIV-05 no se intentó. Las salidas no ejercitan IN1/IN2 en alto ni distinguen el cable del flotador.

**Desviación del runbook:** la comprobación de la placa del SLOT2 se hizo después de `dejar_operativo.sh`, no antes (coincidió).

**Banco:** AP y broker encendidos; candado libre; el canal A del MCP4728 quedó en 0 V (`salidas`).

**Decisiones de Rafael (23-dic, recibidas por el PM):**
- El AP y el broker del banco siguen encendidos esta noche. AGUA los apaga (`dejar_operativo.sh --apagar`) al terminar el 24-dic si no hay trabajo de banco; antes no, sin avisar al PM.
- Se mantiene la regla: 192.168.4.x (AP interna) se permite en los repos públicos. El escáner añade las demás IP privadas y las MAC (PR 14 del repo privado, sin unir hasta su «autorizo»).

**Historial público, riesgo aceptado** (Rafael, 7 y 12-dic; según el PM): en el historial de `main` de este repo quedan MAC en 28 commits (la de la ES32-A, 14-nov a 12-dic), 13 commits (otra del mismo fabricante, en registros de arranque, 14-nov a 7-dic) y 5 commits (una tercera, en FSD y pruebas, 14-nov a 7-dic; no se sabe si es real). No se reescribe la historia. La punta de `main` no trae ninguna MAC ni IP real (revisada línea por línea el 23-dic).

**Dirección en la evidencia:** `TC-BANCO-OP1.md` del 23-dic traía la dirección 192.168.4.x del banco (no la de la red local). Se omitió en `25b6f6f`; la historia no se reescribe.

## Cierre de la mañana del 19-dic-2026 (hora de RD) — cadena de PR en espera

**Nivel de riesgo:** CONFORT (solo documento) · **Regla:** 4.1. No hay trabajo hasta que Rafael vuelva, **después de las 4:00 p. m. RD**, para lanzar las auditorías. Sin banco, sin firmware.

**Cadena (no rebasar, no unir fuera de orden; nada se une ni se instala sin el «autorizo» de Rafael):**
`main` ← #178 (P-07 galones, ALTO) ← #182 (fase 2, consumos, ALTO) ← #184 (FSD 0.8.33, A-17 y A-19, BAJO) ← #185 (evento `ciego`, FSD 0.8.34, ALTO) ← #187 (plan: pruebas de FR-VIG-09 y FR-ENE-06/07, BAJO) ← #188 (docs y plan: unidades a galones, BAJO). Todos con la CI verde.
- **Auditoría reforzada única** sobre #178 + #182 + #185 (pedido en `testing/pedido-auditoria-p07.md`, sin lanzar). Rafael la lanza.
- #186 (`protoboard.sh dac_cero`, MCP4728 a 0 V) ya está unido; **no se ha corrido**.

**Decisiones de Rafael (19-dic):** frase de recuperación de FR-VIG-09: no por ahora. Evento `ciego` propio: sí (#185). Tope de re-armado del `ciego`: no ahora, se decide con datos del banco. Cableado del `ciego` en HA y hub: dentro del PR de HA y hub de FR-VIG-09, después de la auditoría. Herencia de clima a 0.9.14: ronda propia después de unir #178 y #182. Pasar todo a galones: hecho en documentos y plan (#188; quedan solo valores viejos citados).

**Pendiente, en orden (todo en `fsd_pending` de `testing/test-plan.yaml`):**
1. Auditoría y «autorizo»; unir la cadena en orden.
2. ~~PR de código y pruebas con las unidades que quedan~~ **Hecho:** #196 unido a main (19-dic); la entrada de `fsd_pending` se quitó con el PR de cierre.
3. PR de HA y hub de FR-VIG-09 (frases con el patrón, texto de `bloqueo_fuga`, cableado de `ciego`).
4. Subir la herencia de clima a 0.9.14 (ronda propia).
5. Tras unir: reconstruir las copias de trabajo (`agua-banco`, `agua-tareas`, `seg-fsd-ota`, `seg-ota-pr1`, `villa-nodo-seguridad`) y avisar a paneles de HA o tablero que lean `sensor.agua_medidor_total` en la unidad anterior.
6. Pruebas de banco con agua real (DAE-1) y el MCP4728: `dac_cero` antes de soltar el banco.

**Banco:** libre (broker apagado, candado libre). Presupuesto semanal: 77 % al 19-dic; se reinicia a las 4:00 p. m.

## Al 19-dic-2026 (hora de RD) — estado guardado antes del /compact: P-07 (galones)

**Nivel de riesgo:** CRÍTICO (firmware del nodo de agua, sin banco) · **Regla:** 4.1.

**PR y rama:** #175 y #176 y #177 unidos; #180 unido (la CI compila el firmware en cada PR que toca código del nodo); **#178 abierto, SIN UNIR** (rama `contrato/p07-galones`: P-07 galones, CI verde, compilado en local con ESP-IDF v6.0.3 sin warnings); **#179 abierto** (procedimiento DAE: rearmar la columna 8; solo documento).

**Actualización 19-dic (después del /compact):** fase 2 hecha en el **PR #182** (rama `contrato/p07-fase2-consumos`, apilada sobre #178, riesgo ALTO, **sin unir**, CI verde incluido `build`): `consumo_alerta_gal` 5 gal (1–250), `consumo_diario_gal` 13 gal (3–500), aviso con `gal`, NVS de configuración versión 3 con migración desde la unidad anterior, FSD 0.8.32. #178 y #182 esperan el «autorizo» de Rafael y **una sola auditoría reforzada** sobre los dos (pedido: `testing/pedido-auditoria-p07.md`, sin lanzar). #179 (col 8 DAE) rebasado, CI verde, sin unir. Se trajo `main` a #178 y #182 para que la CI compile el firmware. No probado: imagen de banco, flasheo, migración real de la NVS, pruebas de banco A5–A8 y `test_conserva_config` (solo compilan/CI de host).

**Decisiones:**
- Calibración del medidor DAE = supuesto de fábrica (1 pulso = 1 galón); DAE-1 pendiente de la instalación (Rafael, 18-dic).
- Una sola unidad de volumen: galones (P-07). Contrato `medidor`: `total_gal`, `caudal_gph`; NVS v2 en galones, la v1 (unidad anterior) se convierte al leer; el motor del hub sigue leyendo `total_l` viejo.
- Umbral de `nivel_atascado`: 50 gal (antes 52,8 gal), 4 gal en el banco (antes 4 gal).
- #178 NO se une hasta el «autorizo» de Rafael. **Una sola auditoría reforzada**, al terminar la fase 2, sobre #178 y la fase 2 juntas, antes de instalar. Pedido ya escrito, sin lanzar: `testing/pedido-auditoria-p07.md`.
- La línea DAE del protoboard está desmontada desde el 19-dic (no es falla).

**Pendiente (próximo paso):**
1. Fase 2 (PR aparte, DESPUÉS del /compact y cuando Rafael lo diga): `consumo_alerta_l` 5,3 gal → `consumo_alerta_gal` 5 gal (rango 1–250), `consumo_diario_l` 13,2 gal → `consumo_diario_gal` 13 gal (rango 3–500), campo `l` → `gal` en `consumo_casa_cerrada`, migración de la configuración guardada. Valores en `testing/p07-fase2-consumos.md` (rama de #178). Firmware crítico: autorización de Rafael para ese PR.
2. PR de adaptación a aire y señal de vida: ya unido (#176). PR de ServerAlive: unido (#177).
3. Banco: libre (broker apagado, candado libre); el MCP4728 quedó con A=1,8 V y B=2,133 V (para ponerlos en 0 V antes de soltar el banco existe `scripts/bench/protoboard.sh dac_cero`: escribe los 4 canales y los lee de vuelta; escrito el 19-dic, **todavía no corrido**).

**Lo que NO está probado:** imagen de banco (solo producción compilada), flasheo, migración real de la NVS en un nodo, pruebas de banco de `test_med_pulsos`/`test_senales_reales`/`test_medidor_reposo` (solo compilan), calibración con agua (DAE-1).

**TB-DIAG-NIV-05 (18-dic, con aire):** PASA, 10 galones contados, 8 en la ventana; el historial está en `test-results/diagnostico/20261219T031628Z-TB-DIAG-NIV-05-1f9b1cc.json`.

**Aviso (19-dic-2026, ~7:10 a. m. RD):** la línea del medidor DAE está **desmontada** del protoboard (reed, 1 kΩ, 100 nF, 10 kΩ y el dupont de GPIO 18 retirados; columna 8 vacía; el morado sigue en la col 50; el divisor R1/R2 y los ADS siguen), para evitar ruido en las etapas críticas de HARNESS. No es una falla. Para repetir TB-DIAG-NIV-05 o DAE hay que rearmarla: `testing/procedimiento-tc-diag-b1-dae.md` §0.1.

## Al 18-dic-2026, 11:35 p. m. (hora de RD) — TC-DIAG-B1 / TB-DIAG-NIV-05: **PASA** (ruta del pulso con aire); lo vigente

**Nivel de riesgo:** IMPORTANTE (TC-DIAG-B1) · **Regla:** 4.1. Historial: `test-results/diagnostico/20261219T031628Z-TB-DIAG-NIV-05-1f9b1cc.json` (UTC; la corrida fue a las 11:19 p. m. RD).

- **Veredicto del motor:** `PASA TB-DIAG-NIV-05: AGU-NIV-05 atascada/fija, primera causa venteo_tapado` (`scripts/diagnostico/verificar_banco.py`).
- **Medido con aire, sin cubeta ni manguera (Rafael sopló el medidor DAE):** 10 galones contados (10 pulsos); **8 galones dentro de la ventana** del motor (de 2 a 10 pulsos; cuenta deducida del código del motor). Nivel válido y fijo en 250,6 cm todo el tiempo; el lazo A siguió en 12 mA (registro del script: 12,00 mA al inicio y al final).
- **Calibración: supuesto de fábrica** (1 pulso = 1 galón; decisión de Rafael, 18-dic). No se midió. **DAE-1 (comprobación con agua real) queda pendiente de la instalación** y no bloquea.
- **Lo que prueba:** la ruta del pulso completa (reed, 1 kΩ, línea DAE, GPIO 18, contador del nodo, publicación y motor). **No prueba** la calibración ni el ±10 % del procedimiento (§4.2).
- **Sopladas (el nodo publica cada 60 s, así que son rangos, en segundos desde el inicio de la grabación):** primera tanda de unos 5 galones **antes de terminar el minuto de espera** (no cuenta como la tanda de la prueba); segunda de 5 galones entre el segundo 127 y el 187. Pulsos por muestra: 0 (7 s), 2 (67 s), 5 (127 s), 10 (187 s), 10 hasta el final.

**Historia de la noche (lo que falló antes, sin contar):**
1. 1.ª corrida: Rafael la canceló (Ctrl+C) porque se le soltó una resistencia durante la grabación. No cuenta.
2. 2.ª corrida: NO SE PUDO MEDIR. «El broker cerró la conexión»: `operador()` espera el Enter con `input()` sin enviar señal de vida MQTT y mosquitto corta a los 90 s (keepalive de 60 s). Causa deducida (sin log de mosquitto). Arreglo en el PR de señal de vida (aparte).
3. 3.ª corrida: PASA (arriba). El `ssh -t` de la pantalla de Rafael se congeló, el proceso de la Pi terminó y el historial sí llegó a la laptop.
4. Mejora pendiente: el mismo `ServerAliveInterval` del PR de `protoboard.sh`.

**Avisos del script que todavía dicen cubeta, llave y la unidad anterior** (`caso_05` y `DESHACER` de `tests/bench/diagnostico_banco.py`): «pasa la cubeta de 5 gal», «el total del medidor sube unos 5 gal» y «Cierra la llave del medidor DAE». Se cambian a aire, 5 galones y galones en el PR de señal de vida + aire.

**NO SE PUDO MEDIR / pendiente:** calibración con agua real (DAE-1, en la instalación); causa del pulso suelto de las 10:54 p. m. (1 pulso tras un reinicio, no volvió a salir); hora exacta de cada soplido.

## Al 18-dic-2026, 10:00 p. m. (hora de RD) — TC-VAL-B2: **PASA** (corrida 4, herramienta 4f05b4e); lo vigente

**Nivel de riesgo:** CRÍTICO (TC-VAL-B2) · **Regla:** 4.1. Log: `test-results/protoboard/20261219T014255Z-final_perdido-4f05b4e.log` (el nombre va en UTC; la corrida fue a las 9:43 p. m. RD). Veredicto de la herramienta: `final_perdido: PASA`.

| Medido (corrida 4, desde la pérdida del final) | Resultado |
|---|---|
| `valvula/state` «desconocida» | a **−5 ms** (V15 ok con la ventana nueva) |
| Causa `falla_adc 0x49` | a **3,2 s** |
| IN1 e IN2 antes del cierre | ambas en 0 hasta el cierre |
| Primer `cerrando` (IN1=1) | a **90,18 s** (90 s ± 1 s) |
| `cerrada_por` | **sondas** (no batería) |
| `falla_valvula` | 2: a **120,2 s** y **150,5 s** (un solo reintento a 120,5 s) |
| Estado final | `falla` estable, motor parado |

**Historial de corridas del 18-dic (solo la 4 cuenta como medida):**
- Corrida 1 (8:37 p. m.): FALLA por V15 (fallo de la herramienta, por deducción); lo demás se midió bien (cierre a 90,02 s).
- Corrida 2 (9:07 p. m.): NO SE PUDO MEDIR. Rafael sacó el VDD antes de quitar el puente; `falla_adc 0x49` no llegó en 60 s. No es del firmware.
- Corrida 3 (≈9:19–9:30 p. m.): sin veredicto. **Causa confirmada** (Rafael y `uptime -s` de la Pi, arranque 21:18:34): el cable de VDD de la columna 40 se soltó al sacarlo y cayó energizado sobre el board; el corto reinició la Pi (AP, broker, UDP y canales del MCP4728 en cero). Antes, mi deducción era «pérdida de alimentación»; la causa del reinicio no la sabía.
- **Método nuevo de corte de VDD (aprobado por el PM):** se desconecta el extremo del cable del lado de la fuente de 3,3 V, no el de la columna 40.
- Corrida 4 (9:43 p. m.): **PASA**. La pantalla de Rafael quedó congelada por el `ssh -t` de la laptop; el resultado estaba completo en la Pi desde las 21:48:26. No fue falla de la prueba ni de la Pi (uptime sin reinicio).

**Mejora pendiente (PR aparte, riesgo bajo, sin unir):** `ServerAliveInterval` en el ssh de `protoboard.sh`, salida con error si se pierde la Pi, y un log que se escriba durante la prueba (no solo al final), para que un terminal congelado no esconda el resultado.

## Al 18-dic-2026, 8:50 p. m. (hora de RD) — TC-VAL-B2 corridas 1 a 3 (historial; ver arriba el PASA de la corrida 4)

**Nivel de riesgo:** CRÍTICO (TC-VAL-B2) · **Regla:** 4.1. Log: `test-results/protoboard/20261219T003734Z-final_perdido-972b699.log` (hora UTC en el nombre; la corrida fue a las 8:37 p. m. RD).

**Lo medido (datos; reloj del nodo, UDP):**
- Pérdida del final: `ABIERTA -> DESCONOCIDA (finales)` y `movimiento_manual` en el mismo milisegundo (nodo 359,313 s). Los 21,7 s entre pedir quitar el puente (214,8 s) y el evento (236,5 s) fueron el tiempo de Rafael para quitarlo.
- `falla_adc 0x49` a 24,5 s de la pérdida (la herramienta dijo 24,6 s).
- Cierre `DESCONOCIDA -> CERRANDO (ciego)` a **90,02 s** de la pérdida; antes, ningún movimiento. Causa: ciego (no batería).
- **2 `falla_valvula`:** a 120,03 s y 150,28 s; un solo reintento (a 120,27 s). Estado final FALLA estable.

**Fallo del veredicto:** solo V15 («valvula/state no dijo desconocida en los 5 s siguientes a la pérdida»).
- **Deducción, no probada:** es de cómo mide la herramienta, no del firmware (el nodo pasó a DESCONOCIDA en el mismo instante). La ventana exigía `llegada del estado >= t_perdida`; si el estado llegó unos milisegundos antes que el evento, quedaba fuera.
- **No se pudo decidir** por qué: la herramienta no guardaba las horas de llegada, `edad_s` ni las muestras (2198).
- **El veredicto formal quedó FALLA hasta la corrida 4, que PASA (ver arriba).**

**Corrida del 18-dic, 9:07 p. m. (herramienta 4b5234b): NO SE PUDO MEDIR (código 2). No cuenta como corrida 2.** Rafael sacó el VDD de la columna 40 de la Azul-2 antes de quitar el puente G→IO6 (error de orden de los pasos), así que `falla_adc 0x49` no llegó en los 60 s posteriores a la pérdida. No es fallo del firmware. Log: `test-results/protoboard/20261219T010709Z-final_perdido-4b5234b.log`. El veredicto formal de TC-VAL-B2 era el de la corrida 1 (FALLA por V15) hasta la corrida 4 (PASA). Después: reinicio completo (`--apagar`, `vbat_fija B` y `nivel_fijo`, `dejar_operativo`, captura): `cerrada_por=ninguno`, `bloqueo_fuga=0`, 8 sondas secas, 0x49 responde, A 1,080 V y B 2,133 V.

**Corrida 3 del 18-dic (≈9:19–9:30 p. m., herramienta 4b5234b): el script no terminó; Rafael lo cortó con Ctrl+C (≈9:30 p. m.). SIN VEREDICTO; la evidencia de la corrida no se puede confirmar.** Lo que dijo el terminal (movimiento_manual a 76,9 s, `falla_adc 0x49` a 1,1 s de la pérdida) no está en ningún registro que yo pueda leer: no hay log de prueba (se escribe al final) y lo que sigue lo contradice o no lo respalda.
- **Datos leídos a las 9:31–9:33 p. m. (solo lectura):**
  - Buffer UDP del portal: **0 líneas** (el 8:47 p. m. tenía 326). AP del banco apagado, broker apagado (`mqtt running:false`).
  - Registro de actividad del portal: solo 5 entradas, todas de las 9:15:26–9:15:30 p. m. («recorder started»): el portal arrancó de nuevo a las 9:15 p. m.
  - `leer_dac` (9:32 p. m.): A, B, C y D en **0,000 V, todos con ganancia ×2** (antes: A y C ×1, B y D ×2). Eso coincide con los valores de fábrica del MCP4728 tras perder la alimentación, no con la prueba apagando los canales (esa deja A y C en ×1; no probado).
  - Buffer serial del nodo (SLOT2, 80 líneas, 9:15:28–9:31:23 p. m.): hubo 2 arranques (uno ≈9:15:00 y otro ≈9:18:22 p. m.). El nodo estuvo todo el tiempo con `wifi_down` (intentos 6 a 18), `vbat=0.05` y `niv=falla`. **No hay `ABIERTA`, `movimiento_manual` ni `falla_adc`**. Hay un cierre `(ciego)` a los 61 s de uptime (9:19:24 p. m.; `cerrada_por=sondas` guardado), y `s5..s8 seca` solo a las 9:31:14 p. m. (cuando Rafael volvió a poner el VDD).
  - Ningún proceso del banco en la laptop; candado libre. **No pude ver los procesos de la Pi** (no tengo acceso directo).
- **Deducción (no probada):** la Pi del banco perdió la alimentación o se reinició a las ≈9:15 p. m.; por eso AP, broker, UDP y los canales del MCP4728 quedaron en cero. La sesión ssh de la laptop se quedó colgada sin error (sin `ServerAliveInterval`, la Pi respondía al ping), lo que explica «no imprimió nada ni dio error». Contradice el relato del terminal: sin AP ni broker el script no recibe eventos del nodo. **Hace falta que el PM o Rafael peguen lo que imprimió el terminal.**
- **Código (lectura):** el bucle de observación termina por reloj (260 s) y cada lectura de pines tiene tope de 5 s (`pinctrl timeout=5`); `_leer` usa `settimeout`. Sin tope por diseño: `_confirmar` y, con `--confirmar`, `_esperar` (plazo infinito) esperan a Rafael. Por eso no veo un punto de la herramienta que se cuelgue 7 min en la observación; **la corrida 1 terminó (497 s)** con el mismo código. La causa más probable es la sesión ssh muerta (deducción).
- **No comprobado:** qué reinició la Pi; el relato del terminal; los segundos del primer `CERRANDO`, los `falla_valvula` y `cerrada_por` de esta corrida.

**Cambio en curso (PR aparte, riesgo bajo, el PM revisa y une):** la ventana de V15 acepta un «desconocida» que llegue hasta 1 s antes del evento; el log de `final_perdido` guarda las llegadas de `valvula/state` y de los eventos con su `edad_s` y los cambios de IN1/IN2. Después de unir: **una** repetición con los mismos pasos físicos.

**Estado del banco al escribir esto:** AP y broker encendidos (se apagan con `dejar_operativo.sh --apagar` si pasan 30 min o el PM dice pausa); válvula en FALLA con `cerrada_por=sondas` guardado; canales A y B del MCP4728 apagados por la prueba (hay que reponer A con `nivel_fijo` antes de repetir). Rafael volvió a poner el VDD de la columna 40.

## Al 18-dic-2026, 5:20 a. m. (hora de RD) — pausa (historial; el resultado de la noche está arriba)

**Nivel de riesgo:** CRÍTICO (TC-VAL-B2, válvula y agua) · **Regla:** 4.1.

### Estado del banco al cerrar (no se tocó nada después de la captura de las 5:10 a. m.)
- **MCP4728 (placa roja):** canal A 1,080 V (nivel, ≈100 cm), B 2,133 V (batería, el nodo lee 12,85 V), C 3,200 V, D 0 V. Quedan puestos (verificado con `leer_dac` a las 4:53 a. m.; la EEPROM de los 4 es 0 V, así que arrancan en 0 V si se quita la corriente).
- **Cableado:** dupont del pin B de la placa roja (columna 22) a A2 de la Azul-3 (columna 60), puesto. VDD de la Azul-2 en la columna 40, puesto.
- **ES32-A (SLOT2):** firmware `c6aa677` (grabado a las 4:55 a. m., JRN-01.0 PASS; es el de `main`; la imagen de la raíz de `.fw-run` es la vieja `e814789`, usar `FW=.fw-run/m-c6aa677`). Válvula en **FALLA** con `bloqueo_fuga=1` y `cerrada_por` entre `fuga` y `sondas`. Llave ssh cargada hasta ≈11:55 a. m. Candado del banco libre.
- **Herramientas nuevas:** `scripts/bench/leer_udplog.sh` (solo lectura del UDP log, token del `.env` sin mostrarlo, guarda en `test-results/udplog/`) y `scripts/bench/capturar_arranque.sh` (#170, un reset de la ES32-A y captura serial ≥ 60 s en `test-results/serial/`). Las pruebas `nivel_fijo`, `leer_dac`, `vref_fija` y `vbat_fija` de `protoboard.sh` ya están en `main`; orden para dejar A, B y C puestos: `vbat_fija`, `vref_fija`, `nivel_fijo` (último).

### Lo que se encontró hoy
- Con el nivel en 0 V (reposo del banco) salía `niv=falla`; con `nivel_fijo` salió `niv=100`. La batería está ok con B en 2,133 V.
- **El ciego sigue con A, B y C puestos y la imagen correcta.** Captura serial de las 5:10 a. m. (`test-results/serial/20261218T051043-RD-arranque-slot2.txt`): los tres ADS responden, no hay `falla_adc`; sale `son: vref nominal` a los 0,8 s y nunca `vref medida`; las **8 sondas salen «mojada» desde el arranque**; `eve: fuga s1..s8` a 1,6 s → `CERRANDO (fuga)`; `CERRANDO → FALLA (tick)` a 31,6 s (sin finales de carrera); `FALLA → CERRANDO (ciego)` a 31,8 s; `FALLA` otra vez a 61,9 s. El estado `cerrada_por=sondas bloqueo_fuga=1` ya venía del NVS.
- **Qué dispara cada cierre (código):** la fuga sale de una sonda mojada confirmada (`proteccion.c:199`). El ciego **no es un reintento de la fuga**: `VEV_CIEGO` solo se aplica con `prot_g_ciego()` (`proteccion.c:260`), que pide casa cerrada y (referencia en falla o ≥ 2 sondas activas en falla). Las sondas están «mojada», no en falla, así que **solo puede ser la referencia A3** (`vref_falla`). Desde FALLA, V22/V24 reintentan una vez por causa (`valvula.c:216`), por eso el ciego sale 0,24 s después de la falla por tick.
- **Clases de sonda** (V/vref, `fugas.c:11`): ≤ 0,05 corto; ≤ 0,40 mojada; ≤ 0,60 seca; ≤ 0,90 indeterminada; > 0,90 abierta. Con la referencia nominal de 3,3 V, «mojada» es de 0,17 a 1,32 V. Con el lazo del FSD (C-HW-26: 10 kΩ de fin de línea y 10 kΩ de polarización a la referencia) la sonda seca da ≈ 0,5.
- **Las 8 «mojada» ya estaban anoche** (UDP: `eve: fuga s8` el 17-dic a las 10:30 p. m.; s5–s8 pasaron de «falla» a «mojada»). No es un pin de la Pi ni `dejar_reposo`: las sondas son entradas analógicas de los ADS y el banco no tiene lazos armados (la placa CD4066 de lazos está pausada, regla 4.10). Que no haya lazos armados es **deducción**, no está escrito en ningún documento.
- **A3 hoy:** el diseño (`llegada-piezas.md` §2) es canal C → 10 kΩ → MCP6002 (seguidor a 3,3 V) → A3 del 0x4A. No hay documento que diga que el MCP6002 esté montado. Con C en 3,200 V (verificado) A3 siguió fuera de 3,0–3,6 V: **el camino C → A3 no funciona hoy** (falta el seguidor, falta un cable o está en otro lado). El firmware no imprime el voltaje de A3; solo `son: vref nominal|medida`, `eve: falla_vref` y `son: vref sin falla`.
- **Desactivar sondas por configuración:** `sonda_activa` solo se cambia por el portal del nodo (FR-CFG-A3); `config/set` por MQTT se rechaza, y el portal rechaza desactivar una sonda que esté «mojada». Hoy las 8 lo están. No se verificó cómo se entra al portal en este nodo.

### Duda sin explicar
**Falta `eve: falla_vref` en la captura de las 5:10 a. m.** El código la emite a los 5 s con A3 nominal (`proteccion.c:168`) y se imprime con el mismo nivel que `son: vref nominal` (que sí salió). El ciego de los 31,8 s obliga a que `vref_falla` fuera verdadero. Descartado: cola de eventos llena (9 de 24 en ese paso) y el filtro del script (solo quita líneas idénticas). Sin explicar. Si A3 queda bien, deja de afectar la prueba.

### Plan acordado (decisión del PM por recomendación; Rafael puede cambiarla al volver)
Camino 1: **un solo divisor de 10 kΩ + 10 kΩ compartido por las 8 sondas**, y **A3 con 3,3 V desde VDD de la Azul-3** (el MCP6002 queda para después). No es el lazo individual del FSD; el lazo real se prueba en la villa (A-34). Sin fotos de las placas; todo se valida por software.

Mapa (columnas del protoboard, de izquierda a derecha; orden de pines de cada azul: VDD, GND, SCL, SDA, ADDR, ALRT, A0, A1, A2, A3; leído de fotos del 17-dic, sin revalidar):

| Placa | Columnas | Dirección | Entradas |
|---|---|---|---|
| Azul-1 | 28–37 | 0x48 | s1 = A0 (34), s2 = A1 (35), s3 = A2 (36), s4 = A3 (37) |
| Azul-2 | 40–49 | 0x49 | s5 = A0 (46), s6 = A1 (47), s7 = A2 (48), s8 = A3 (49) |
| Azul-3 | 52–61 | 0x4A | A0 nivel (58), A1 presión (59), A2 batería (60), **A3 referencia (61)** |

Mapa confirmado en el código (`proteccion_tarea.c:380`): la sonda n usa el ADS (n−1)/4 y el canal (n−1)%4.

0. **Solo mirar, sin tocar.** ¿Hay un cable en la columna 61 (A3 de la Azul-3, último pin de la derecha de esa placa) y un chip de 8 patas (MCP6002)? Si hay cable en la 61, no se toca: se averigua de dónde viene antes de seguir. *Firma:* ninguna.
1. **A3 con 3,3 V.** Dupont de VDD de la Azul-3 (columna 52, primer pin de la izquierda) a A3 (columna 61, último pin de la derecha), en el hueco libre bajo cada pin. *Firma (UDP en vivo o captura):* `son: vref medida` y `son: vref sin falla`; ningún `falla_vref`.
2. **Divisor.** Punto X en la columna 50 (entre Azul-2 y Azul-3; no comprobado que esté libre). R1 de 10 kΩ (marrón-negro-naranja): una pata en la columna 61 (A3) y la otra en la 50. R2 de 10 kΩ: una pata en la 50 y la otra en GND de la Azul-3 (columna 53, segundo pin desde la izquierda). *Firma:* ninguna todavía (opcional: multímetro en la 50 contra GND ≈ 1,65 V).
3. **Jumpers de X a las 8 entradas, uno por uno** (hueco libre bajo cada pin): columnas 46, 47, 48, 49 (s5 a s8), luego 34, 35, 36, 37 (s1 a s4). *Firma por jumper:* `son: sN seca`. «abierta» = no hace contacto; «mojada» o «corto» = columna equivocada.
4. **Validar.** `scripts/bench/capturar_arranque.sh`: las 8 «seca», sin `eve: fuga`, sin `falla_vref`, sin ciego. Antes de TC-VAL-B2 hay que rearmar el `bloqueo_fuga=1` que quedó en el NVS (hay prueba `rearme` en `protoboard.sh`; no se verificó cómo se limpia hoy).

### Lo que NO se pudo comprobar
- Voltajes de A3 y de las 8 sondas (el firmware solo imprime la clase).
- Si el MCP6002 está montado, y si las columnas 50 y 61 están libres o con cable.
- Cómo están las entradas de las sondas (flotan o tienen un valor fijo), y que no haya lazos armados (es deducción).
- Por qué falta `falla_vref`.
- Cómo se entra al portal del nodo y cómo se limpia el `bloqueo_fuga` hoy.
- Los pasos 1 a 4 no se han probado en el banco.

### Pendiente (anotado para el FSD, A-19; no es de este PR)
Eventos de los primeros segundos del arranque guardados y publicados al conectarse: ya en `fsd_pending` (#171).

---

## Al 17-dic-2026, cierre, 11:00 p. m. (hora de RD) — historial (antes: «lo vigente»)

**Nivel de riesgo:** CRÍTICO (TC-VAL-B2, válvula y agua) · **Regla:** 4.1.

- **TC-VAL-B2 (variante B, final perdido con las sondas ciegas): SIN VEREDICTO.** Se repite mañana en la mañana.
  - 1.ª corrida: «NO SE PUDO MEDIR» (venció el tope de 300 s del paso del puente G→GPIO 6 mientras Rafael leía).
  - 2.ª corrida con `--confirmar` (#163: espera el Enter de cada paso físico, sin tope): el puente se quitó, el final
    perdido llegó a t=185,8 s y la causa (`falla_adc 0x49`) a 11,1 s de la pérdida. A los 197,1 s el script murió con
    `BlockingIOError` y su `finally` puso el canal B del MCP4728 en 0 V: la batería pasó a crítica y la válvula cerró
    a los 90,2 s de la pérdida **por batería** (`cerrada_por=bateria`), no por sondas. La causa (a) quedó mezclada con
    otra: **no vale como veredicto**.
  - Causa del `BlockingIOError`: `bombear(0)` pone el socket en no bloqueante y `_leer` solo atrapaba `socket.timeout`.
    Arreglada en #164 (con prueba de host con socket real, que falla sin el arreglo). No era la entrada estándar.
- **Estado del nodo:** tras `dejar_operativo.sh --grabar` (NVS en blanco) con el canal B en 0 V, la ES32-A (SLOT2)
  arrancó con batería crítica y sin red: la válvula cerró por batería y por `ciego` y quedó en **FALLA**, con
  `bloqueo_fuga=1` escrito otra vez. No se pudo probar de dónde sale el ciego (referencia o sondas). **No se comprobó**
  el escaneo I²C del 0x49 (está en el bus de la ES32-A; en el log de UDP no hubo `falla_adc 0x49` tras el reinicio).
- **Cableado actual:** dupont del pin B del MCP4728 (columna 22) a A2 de la Azul-3 (columna 60) puesto; cable de VDD
  de la Azul-2 en la columna 40; puente G→GPIO 6 de la ES32-A quitado.
- **Banco al cierre:** `dejar_operativo.sh --apagar` hecho a las 11:01 p. m.; AP y broker apagados, candado libre, sin
  procesos ni contenedores.
- **PR abierto, sin unir:** #165 (`vbat_fija`: pone el canal B en 2,133 V y lo deja puesto; CI verde).

**Plan de mañana (de uno en uno, sin tope en los pasos físicos):**
1. Unir #165 y poner el canal B en 2,133 V con `scripts/bench/protoboard.sh vbat_fija --vbat-dac B`.
2. Comprobar el 0x49 y que no haya ciego (log del nodo; por serial si hace falta).
3. `dejar_operativo.sh --apagar` y luego `--grabar`, para que el nodo arranque con la batería ok, el NVS en blanco y las
   sondas leyendo.
4. Repetir TC-VAL-B2 con `--confirmar`, los pasos físicos de uno en uno y esperando el «hecho» de Rafael.
   Aparte: PR con la anotación «PRUEBA INVALIDADA» cuando el script muere después de la pérdida.

## Al 13-dic-2026, cierre (hora de RD)

- **Base de síntomas A-34 (PR sintomas-a34, riesgo bajo):** `diagnostico/sintomas.yaml`, AGU-SIN-01…07 con el
  formato firma → causa probable en la villa → primer paso físico («qué debes ver») → prueba: nivel en 0 mA,
  presión fuera de rango, sonda abierta, final que no llega, flotador y medidor con el opto sin señal, I²C con
  ACK en muchas direcciones. La valida `scripts/ci/sintomas_check.py` en la CI (las pruebas citadas existen).
  Campos igualados a los de HARNESS (villa-nodo-clima-piloto `testing/sintomas.md`, Rafael opción 1): `codigo`,
  `firma`, `causa_probable`, `primer_paso_fisico` (solo foto o mirar, regla P-009) y `prueba`; el multímetro
  pasó a `siguiente_paso`. El checker lo exige.
- **Banco, 13-dic, 6:24–6:27 p. m. (hora de RD), con el candado:** `scripts/bench/protoboard.sh salidas` PASA
  (`test-results/protoboard/20261213T222419Z-salidas-a2f5099.log`) y dejó IO26 de la Pi en «ip pn» (leído con
  `GET /api/gpio/read?pins=23-26`: `26: ip pn | hi`): **pendiente 1 cerrado**. Reinicio de la ES32-A (SLOT2) por
  `/api/serial/reset`: `i2c: scan … ack=0x48,0x49,0x4a` y `autoprueba: v=1 motivo=arranque res=ok ads48=ok
  ads49=ok ads4a=ok flotador=ok:sin_agua fin=ok:ninguna`. Candado suelto. La ES32-A sigue con su imagen y en PORTAL.
- Cuota semanal al 94 % (Rafael): la sesión se detiene aquí. Las 2 preguntas de seguridad de la 0.8.25
  (fsd_pending: párrafo «Finales» de §5.3 frente al firmware; final perdido = palanca, V22/V24) quedan para el
  **sábado** (Rafael).

## Al 13-dic-2026, noche (hora de RD)

- **FSD 0.8.25 (rama fsd-0.8.25, PR de riesgo bajo: solo FSD, plan, fichas y textos de una prueba de banco):**
  P42 + C-HW-35 nuevo: todo contacto que sale del gabinete más de 3 m va por optoacoplador a 12 V (montaje de
  C-HW-34, uno por contacto). Pasan a opto los finales de la válvula (GPIO 6 y 7; C-HW-21 pide finales libres
  de potencial en cable propio) y el medidor DAE (GPIO 18, C-HW-32; plan B 2,2 kΩ si el reed no aguanta 15 mA).
  **El firmware no cambia** (misma polaridad; opto < 5 ms frente al antirrebote de 50 ms; FR-VAL-05 ≤ 65 ms).
  §4.8 modos de falla. Plan: TC-OPT-F1 (field) nuevo; TC-VAL-B1 y TC-MED-B2 con el opto. Ficha: 4 juegos de
  piezas del opto (compra 2027). Revisión: SHUT (a46e7f0) → OPEN (cc33dbe),
  `testing/revision-load-defined-2026-12-13c.md`.
- **Nuevo en fsd_pending, decide Rafael (seguridad):** (1) el párrafo «Finales» de §5.3 dice «en el acto» y el
  firmware solo reacciona a flancos (el firmware es el lado seguro); (2) un final perdido cuenta como palanca y
  V22/V24 dejan de cerrar. Además: presupuesto de batería (C-HW-20) y el comentario de es.h para el próximo PR
  de firmware.
- Banco: no se usó (lo tiene HARNESS con la ES32-V).

## Al 13-dic-2026, tarde, cierre (hora de RD)

- **Decisiones de Rafael (13-dic):**
  - FR-MAN-04 queda solo en la herramienta de casa.yaml (`casa_agua.py` deriva `ejercicio_dias`), sin requisito
    nuevo; se quitó de fsd_pending.
  - OTA con vuelta atrás (propuesta de HARNESS, villa-nodo-seguridad #45): aprobó la parte reversible (puntos 2
    a 5). En agua se activa solo después de la auditoría S1–S7 (regla 6.1). El firmware de agua no cambia todavía:
    cuando toque, va por PR de alto riesgo con su autorización.
- **Prueba con cable real, sin banco (PR flotador-opto-cable):**
  - TC-FLO-B2 en `tests/bench/test_piezas_reales.py`: flotador por opto a 12 V con cable ≥ 10 m; arriba, abajo,
    hilo suelto y cable a tierra. Queda en xfail por la capacidad `flotador-opto` (piezas en 2027).
  - TC-FLO-F1 (field, C-HW-34): en la obra.
  - Ficha §1b con el montaje: las líneas del protoboard se fijan con una foto el día del montaje; se agregó el
    cable de 2 hilos de ≥ 10 m a la compra.
- **Las demás señales con pieza y cable reales (PR senales-reales):** `tests/bench/test_senales_reales.py`, todas en
  xfail por su capacidad, con el montaje en la ficha §5: TC-SON-B1 (sonda, 20 m de 22 AWG), TC-PRE-B1 (presión,
  8 m apantallado), TC-NIV-B2 (nivel 4–20 mA, 10 m), TC-VAL-B1 (válvula, 10 m de 16 AWG), TC-MED-B2 (medidor DAE)
  y TC-BOM-B4 (relé). La pinza ya la cubre TC-IO-A7 (manual-pinza). El relé JESSINIE está EN CASA: falta una foto
  del módulo para dar el paso físico.
- **Decidido por Rafael (13-dic):** el medidor DAE y los finales de carrera de la válvula van por optoacoplador a 12 V.
  Regla general: todo contacto que salga del gabinete más de 3 m usa ese tipo de entrada. Quedó en fsd_pending; se hace
  en la próxima ronda del FSD, no antes.
- Sigue lo de abajo (2:00 p. m.): #114 validado en el banco y ES32-A en PORTAL.

## Al 13-dic-2026, 2:00 p. m. (hora de RD)

- **#114 UNIDO (7de661e, firmware autorizado por Rafael el 13-dic)**, con su condición cumplida en el banco
  (1:13–1:47 p. m.) con la imagen de banco 0.0.0-7de661e-bench (run 49138763955):
  - regresión corta 9/9: 8 en test-results/20261213T171355Z-78fd6d0, más TC-HA-A1 en
    20261213T174205Z-b007834 (en la 1.ª corrida se saltó porque no había HA de prueba);
  - TC-CFG-B1 PASA (20261213T173743Z-b007834): una imagen vieja configurada y la nueva grabada encima conserva
    `ejercicio_dias` y los demás valores, toma `nivel_flotador_pct` = 20 y el valor puesto sobrevive al
    reinicio. La 1.ª corrida falló solo por buscar T11 en la consola; arreglado en #118 (status MQTT).
  - Script de un solo comando: `FW=.fw-run/m-<commit> FW_VIEJO=.fw-run scripts/bench/regresion_corta.sh` (#116).
    Para TC-HA-A1: `python3 scripts/ha/ha_prueba.py up` antes y `down` después.
  - La ES32-A (SLOT2) quedó con 7de661e, la NVS en blanco y en PORTAL. Banco libre; HARNESS avisado.
- **#117 UNIDO (parte de HA, riesgo bajo, Rafael opción a):** `nodo_agua.mantenimiento` en casa.ejemplo.yaml
  (validado; `ha_agua.py` genera `binary_sensor.agua_ventana_mantenimiento`), `ha/paquetes/mantenimiento_agua.yaml`
  (FR-MAN-01 `script.agua_ota` solo en la ventana o de emergencia; FR-MAN-02 botón de ejercicio y aviso con
  tiempos, rechazo o «sin respuesta» a los 12 min; FR-MAN-03 recordatorio), `flotador_pegado` en
  avisos_nodo.yaml (FR-VIG-06). TC-VIG-A3 (tests/ha/test_mantenimiento.py). Ficha: piezas del opto se compran
  cerca de instalar la cisterna (2027).
- **OTA (HARNESS, seguridad #45):** propuesta de OTA con vuelta atrás para agua y seguridad. Le mandé 4
  observaciones (confirmar sin depender de la Pi o HA, comparar la autoprueba con la de antes, tope × 3, evento
  de rollback y ventana FR-MAN-01) y las incorporó, con un tope de 30 min. Es solo una propuesta: decide Rafael.
  La OTA del nodo de agua sigue apagada hasta la auditoría S1–S7.
- **Pendiente:** FR-MAN-04 (fsd_pending); TC-BOM-B3 espera el DAC 4–20 mA.

## Al 13-dic-2026, cierre del día (hora de RD)

- **FSD 0.8.24 unido (#113):** P38 flotador por optoacoplador a 12 V (C-HW-34); P39 FR-BOM-11 `flotador_pegado`
  + FR-VIG-06 + `nivel_flotador_pct`; P40 validez del nivel tras 3 lecturas; P41 ventana de mantenimiento
  (FR-MAN-01…03, `ejercicio_dias` = 35); §4.7 modos de falla. Revisión independiente: SHUT (bc79d27) → OPEN
  (ac7b6f6), `testing/revision-load-defined-2026-12-13b.md`.
- **Firmware en PR #114 (rama fw-flotador-pegado), ESPERA AUTORIZACIÓN de Rafael:** FR-BOM-11, filtro de 3
  lecturas, `nivel_flotador_pct`, `ejercicio_dias` 35, `cfg_cargar` (conserva la config de 19 valores).
  CI en verde; ctest 115/115 e idf.py build locales. TC-NIV-A3 y TC-BOM-A3 en `implemented` (pasan a
  successful con el run de main tras unir); TC-BOM-B3 de banco en xfail hasta el DAC.
- **Pendiente (fsd_pending):** parte de HA (ventana en el ejemplo de casa.yaml, automatizaciones FR-MAN-01…03 y
  FR-VIG-06, pruebas en tests/ha); decidir FR-MAN-04 (HA fija `ejercicio_dias` con otra ventana).
- Montaje físico del opto (C-HW-34): TVS SMBJ15CA, 1 kΩ ½ W, diodo antiparalelo, 10 kΩ + 100 nF; revisar
  inventario antes de pedir piezas.

## Al 13-dic-2026, noche (hora de RD)

- **FSD 0.8.23 unido (#111, 107c769):** P36 vigilante a 3 min / ≤ 4 min (FR-VIG-01, modos 1 y 3, §21.1,
  nota del tablero); P37 línea A12 `niv:` (FR-OBS-A1 = A1–A12, fila de banco de FR-NIV-02); §4.6 modos de
  falla. Revisión independiente: puerta 01 OPEN (`testing/revision-load-defined-2026-12-13.md`), hallazgos
  resueltos; el 8 (filtro de 3 medidas para `nivel_valido`, firmware) quedó en fsd_pending.
- **Esperan a Rafael:** `testing/propuestas-ronda-0.8.24.md`. Flotador a 6–10 m: recomiendo optoacoplador a
  12 V en el GPIO 10 + FR-BOM-11 (aviso de flotador pegado con umbral propio `nivel_flotador_pct`). Ventana de
  mantenimiento: OTA, ejercicio por HA con `ejercicio_dias` = 35 de fábrica y recordatorio de pruebas.
  Cuando decida: ronda 0.8.24 (y el firmware de FR-BOM-11 en un PR aparte, con autorización).
- La ES32-A sigue sin la imagen con la A12; se graba con TC-NIV-B1 (banco ocupado por la ES32-1).

## Al 13-dic-2026, tarde (hora de RD)

- **#107 UNIDO (4676a71, autorizado por Rafael el 13-dic):** línea de consola
  `niv: <antes> -> <ahora> i=<mA>|ads` al cambiar la validez del nivel (FR-NIV-02, Rafael opción a).
  Núcleo `components/diagnostico/diag_nivel.c`, host TC-NIV-A2, TC-NIV-B1 mide con ella el ≤ 2 s.
  CI en verde (rebasado sobre 324c81f) e imagen de banco de la rama compila (run 49117101641, antes del rebase;
  el rebase solo tocó el plan). TC-NIV-A2 successful (run 49133091759, 113/113). La ES32-A NO tiene esta imagen: se graba con TC-NIV-B1 cuando llegue el DAC (Rafael: banco ocupado, él diagnostica la ES32-1).
- **Unidos:** #106 y #108 (fsd_pending). Para la próxima ronda del FSD, confirmado por Rafael:
  vigilante FR-VIG-01 a 3 min sin latido y ≤ 4 min (más modos de falla 1 y 3); línea `niv:` en la tabla de
  consola; ventana de mantenimiento el 1.er sábado del mes, 8:00–10:00 a. m. (qué la usa: por decidir en la ronda).
- **SCT-013-030:** la compra la anota el PM (Rafael, opción a); ya está en sus pendientes.

## Al 13-dic-2026, mediodía (hora de RD)

- **#104 unido (8d359a9):** TC-FLO-B1 y TC-NIV-B1 escritas en `tests/bench/test_piezas_reales.py`, en xfail
  hasta que llegue la pieza (capacidades `flotador-real` y `bench-fuente-4-20ma` en `no`). El día que llegue:
  paso físico de la ficha, capacidad a `yes`; para el nivel, además, la API de CR-TB-19 en
  `estimulos.corriente_nivel` y `corriente_nivel_medida` (INA226) y sus direcciones en `/api/i2c/health`.
- **SCT-013 (Rafael, 13-dic, opción a):** la de 100 A va al nodo de energía; para el nodo-agua se compra la
  SCT-013-030 (C-HW-25 sin cambio). Falta anotar la compra en el registro de compras (repo privado, lo hace el PM).
- **fsd_pending nuevo:** el «≤ 2 s» de FR-NIV-02 no se ve por fuera (nivel y A4 cada 60 s).
- Lo de abajo (8:45 a. m.) sigue vigente salvo el punto 5 de pendientes (pinza: ya decidido).

## Al 13-dic-2026, 8:45 a. m. (hora de RD)

- **main:** el #101 unido (e814789) y este commit de estado. Unidos el 13-dic: #96 (autoprueba), #97 (TC-DIAG-A2
  + IO26 `ip pn`), #98 (etiqueta ES32-A), #99 (TC-MED-B1), #100 (TC-DIAG-A2 cuenta solo el último arranque) y
  #101 (H-101, firmware autorizado por Rafael).
- **ES32-A (SLOT2):** fw 0.0.0-e814789-bench, NVS en blanco, en PORTAL/ESPERA (Rafael: así hasta la próxima
  prueba que la configure). Regresión corta TC-MED-B1 + JRN-01.0 + TC-DIAG-A2 PASA (8:35 a. m.).
- **H-101 (válvula):** con batería crítica y sondas ciegas a la vez, V22 y V24 desde FALLA se alternaban sin fin.
  Arreglado en el #101: un reintento por causa, dos en total (Rafael: opción a, no cambia el FSD). Verificado en el
  banco: IO23 = lo a los 91 s (evidencia `test-results/20261213T123535Z-e814789/H-101.md`). Bitácora de fallas:
  F-006 (villa-automatizacion 0b885fa).
- **Banco:** fork ff3fb9f de HARNESS (#12 + #13) instalado. Rutas nuevas de solo lectura: `GET /api/i2c/health`
  (la Pi solo debe ver 0x60) y `GET /api/gpio/read?pins=23-26` (no cambia la pull). Candado libre; le avisé a
  HARNESS con «libre». La ES32-1 (SLOT1) está parada: NACK del SHT41, lo revisa Rafael con HARNESS.

### Pendientes
1. **IO26 a `ip pn`, sin aplicar en la Pi:** el #97 lo hace al final de `protoboard_agua.py`, pero esa herramienta
   no ha corrido desde entonces. A las 8:23 a. m. la Pi lo tenía en `ip pd` (hi). Se aplica solo en la próxima
   corrida de `scripts/bench/protoboard.sh`; no se toca a mano.
2. **GPIO 18 = 1:** Rafael lo mide con multímetro en la columna de la pull-up contra la línea − (≈ 3,3 V) ahora
   que el banco está libre. Cuando dé el dato, anotarlo en la tabla de cableado y en `observed` de TC-MED-B1.
   El cable del pin 18 es **morado** (ya en la tabla).
3. **Columnas de las azules:** la foto `2026-12-13_protoboard-azules-columnas.jpg` deja la columna c del VDD de
   Azul-1 en 28 o 29. Pedir solo un acercamiento del VDD de Azul-1 junto al número 30, sin tocar cables.
   Qué cable entra en cada pin tampoco se ve; Rafael pidió no mover cables.
4. **Dependabot, cerrado (13-dic, 9:10 a. m., Rafael opción a):** #91 (pytest 9.0.3 en tests/bench) y
   #93 (requests 2.33.0) unidos. #92 cerrado y sustituido por el #102 (unido): hashes de pytest 9.0.3 en tests/ha y
   `pygments==2.21.0` con hash en los dos archivos, porque pytest 9 lo pide y con `--require-hashes` hace falta fijarlo.
   El #91 solo había roto la imagen del devcontainer en main (run 49111030142); con el #102 y el #93 vuelve a
   construir. **Lección:** la CI del PR no construye el devcontainer; un bump en tests/bench/requirements.txt se
   prueba antes con `pip install --require-hashes` en un venv limpio. Sin PR de Dependabot abiertos.
5. **Piezas en camino (13-dic, #103 unido):** fichas en `testing/fichas-piezas-en-camino.md`, con
   TC-FLO-B1 y TC-NIV-B1 en el plan (not_run, sin código todavía). Preguntas a Rafael: el SCT-013 comprado es
   de 100 A y no la 030 que pide C-HW-25; el largo del flotador (GPIO directo ~3 m contra los 6–10 m hasta la
   cisterna) está en fsd_pending; la dirección I²C del GP8302 y del INA226 y la tensión del lazo se leen de la
   hoja al abrir la caja. **Corrección:** el analizador lógico está «En camino», no en casa (antes dije que sí).
5. **TC-WDT-01 (24 h):** no hace falta por el #101 (no es un cambio grande, §4.2).

## Historial

Al 12-dic-2026, 9:00 p. m. (hora de RD):

- main = 8244fe2. Unidos hoy: #86 (H-100, ADS1115 por bit OS + canal pedido), #87 (puesta en marcha
  canal por canal, manual §6.1), #88 (§1.6: horas de RD en la evidencia del banco y en el HA de prueba).
- ES32-A (SLOT2): fw 0.0.0-h100b-bench (= firmware de main), NVS sin borrar. Rearme del protoboard PASA.
- Pendiente:
  1. Hecha (12-dic, 8:11–8:28 p. m.): regresión corta PASA 9/9 con main 2daa51a, evidencia en
     test-results/20261213T001158Z-2daa51a con horas -04:00. Falta (por PR): la etiqueta «hora del banco, UTC»
     de tests/bench/test_por.py:174 (los valores ya son de RD) y anotar las 9 filas en test-plan.yaml.
     Va mañana 13-dic junto con la tabla de cableado; bajo riesgo (§3.1): lo uno yo con la CI en verde
     tras revisar que no haya MAC, IP, ID de nodo ni nombre de la villa.
  2. Tabla de cableado del banco (repo privado 09-programacion/banco-cableado-nodo-agua.md).
- Lección: protoboard.sh usa ssh ControlMaster; matar el ssh local no para la prueba en la Pi. La verdad está
  en /tmp/protoboard_agua.log de la Pi.

## Turno de noche 12-dic-2026 (H-54)

- #89 UNIDO (90038bc): 9 filas de la regresión corta → 2daa51a, run 49043952933, evidencia
  20261213T001158Z-2daa51a; etiqueta de TC-POR-07 en hora de RD (la evidencia cruda no se tocó).
- #90 UNIDO (4ba1f8c): scripts/ci/ids_nodo.py (ID nuevo en un PR = rojo; los del árbol avisan) y
  .github/dependabot.yml solo de seguridad (limit 0). Activadas en el repo las alertas y los PR de
  seguridad de Dependabot; allow_auto_merge = false.
- separar_huecos revisado con la Pi en hora de RD: todas sus entradas son epoch de la laptop; el
  registro del banco usa UTC con desfase en ambos lados. Rehecho sobre la 24 h guardada
  (20261206T012039Z-c7c38c2) con TZ=UTC y con RD: mismo resultado que el informe. Sin cambio de código.
- IDs de nodo (Rafael, opción 1): árbol limpio (agua-xxxxxx en 357 archivos); benchlib.redactar_macs,
  protoboard.sh y diagnostico.sh los quitan al guardar la evidencia; ids_nodo.py en el árbol ya bloquea.
  El historial queda igual.

## 13-dic-2026 (mañana)

- PR #96 ABIERTO, SIN UNIR (firmware, lo autoriza Rafael): línea «autoprueba» v=1 (formato común con el
  piloto, acordado con HARNESS). Host en verde (49103340205); imagen de banco de la rama compila (49103503360).
  Tras unir: escribir y correr TC-DIAG-A2 en el banco (ES32-A, SLOT2).
- Tabla de cableado al día (villa-automatizacion d52f099): las azules están en el I²C de la ES32-A (SLOT2)
  (la Pi solo ve 0x60); niveles en reposo de IO23–IO26; /api/gpio/status no lista 23–26; IO26 en `ip pd`
  queda indefinido (pull-down de la Pi contra la pull-up del GPIO 10). Falta foto del cableado SDA/SCL/3V3/GND
  de las azules hacia la ES32.

## 13-dic, mediodía
- Unidos #96 (autoprueba), #97 (TC-DIAG-A2 + IO26 `ip pn`) y #98 (etiqueta ES32-A). Imagen de banco b2ea2e5 en `.fw-run`.
- Pendiente: correr `scripts/bench/tc_diag_a2.sh` cuando HARNESS escriba «libre» (acordado: no tomar el candado antes de ese mensaje).
- Rafael: después de TC-DIAG-A2 la ES32-A se queda en modo PORTAL (NVS borrada) hasta la próxima prueba que la configure.
- Rafael: mandará una foto de las azules desde arriba (sin bloquear nada); hasta entonces no hay pasos de cable sobre las azules.
- 8:14 a. m.: TC-MED-B1 y TC-DIAG-A2 PASAN (evidencia 20261213T121159Z-99ccd82). La primera corrida falló por la prueba (contaba dos arranques); se arregló en el #100. La ES32-A queda en PORTAL con la imagen e5e9372. Banco entregado a HARNESS para instalar el fork #12.
- Pendiente de Rafael: medir que el GPIO 18 está en 1 (multímetro), el color del cable del pin 18 y la foto de las azules (columna 28 o 29 y qué cable entra en cada pin).
- 8:26 a. m.: con la API nueva del fork (`/api/gpio/read`, de HARNESS), IO23 (IN1) está siempre en hi. Causa: los reintentos V22 y V24 desde FALLA se alternan sin fin cuando hay batería crítica y sondas ciegas a la vez. Arreglo en el PR #101 (firmware, SIN UNIR, espera a Rafael), con CI en verde y la prueba negativa en test_tablas. Número de hallazgo: H-?? (pendiente).

## 16-dic-2026 (sin banco; Rafael vuelve el 17)

- Unidos: #126 (A-34 F3, columna «Procedimiento A-34» en §4.5–§4.8), #127 (§5.3 «Finales» dice lo del firmware, 1-1),
  #129 (TC-DIAG-A3 en la CI y TC-DIAG-B1 en xfail), #128 (firmware, autorizado por Rafael: un final perdido no es
  palanca; V22/V24 cierran a 3 × P3 en DESCONOCIDA; prueba de host `final_perdido`, TC-VAL-B2 en xfail).
- Mañana con Rafael en casa: TC-VAL-B2 (quitar el 12 V de los optos) y `scripts/bench/diagnostico.sh todo` (TC-DIAG-B1),
  y la regresión del #114. Falta cargar la llave ssh (`~/.ssh/agent.sock`, `ssh-add -t 8h`).
- Worktrees quitados: villa-nodo-agua-integ y villa-nodo-agua-idf603 (ramas unidas). Quedan agua-banco y agua-tareas (unidas, sin borrar).
- En la laptop: pytest y cmake solo en un venv del scratchpad (no instalados en el sistema).

## Al 16-dic-2026, noche (hora de RD)

- **Cola AGUA hecha:** A-05 (#144, FSD 0.8.27), A-06 (#145), A-07 (#146, 0.8.28), A-08 (#147, 0.8.29), A-09 (#148, 0.8.30),
  A-10 (#149: la guía de avisos sale de `ha/avisos_texto.yaml` con `scripts/guias/generar_guia_avisos.py`, comprobada en CI),
  runbook del banco (#150). Revisiones independientes en `testing/revision-load-defined-2026-12-16.md`.
- **A-11:** `validar-catalogo-avisos.py --raiz ~/villa` → 73 avisos, 0 errores; `consolidar-historico.py --raiz ~/villa`
  → 52 fallas de 6 hojas, 0 errores (nodo-agua: 12 fallas). No hubo nada que arreglar en las hojas ni en los avisos del agua.
- **Banco:** NO se toca hasta que Rafael diga «banco libre» (HARNESS primero). Orden en `testing/runbook-banco-2026-12-17.md`:
  regresión corta → `dejar_operativo.sh` → TC-DIAG-B1 (xfail, falta el medidor DAE) → TC-VAL-B2 variante B (yo pido el cable
  puente G→GPIO 6 de la ES32-A cuando toque) → `dejar_operativo.sh --apagar`.
- **Pendientes en `fsd_pending`:** ruido de la sonda y `subida_max_cm`; semana entera con la casa abierta (deriva); ayudantes de HA
  únicos para todos los nodos `agua-*`; que el FSD diga que el `ts` de un retroceso pasa a ser el punto de partida.

## 19-dic-2026 noche — P-07 unido a main (lo hizo el PM con el «autorizo» de Rafael)

- **Unido:** #178, #182, #184, #185 (vía #192), #187, #188, #190, #191. Verificado: `ec1bfd1` y `334d4d2` están en main. No queda ningún PR de P-07 abierto.
- **Auditoría reforzada de P-07:** sin críticos ni altos. Condiciones ya aplicadas en #185: `PROT_MAX_EVENTOS` 32 con contador `n_ev_perdidos` y prueba `peor_ciclo` (P07-2); FR-SON-06 en los comentarios (P07-9); rollback documentado en el Manual §10.1 (P07-1, P07-5).
- **No instalar en la villa** hasta tener: la imagen de banco, la migración real de la NVS en la ES32-A, el rollback controlado y las pruebas de banco del medidor y de FR-SON-06.
- **Pendientes de P-07:**
  - PR de código con los unidades restantes (`consumo_max_l` de AGU-NIV-06, `diagnostico/motor.py`, nombres de pruebas): riesgo MEDIO.
  - Herencia de clima a 0.9.14 (ronda propia).
  - Cableado de `ciego` en HA/hub y frase de FR-VIG-09 (P07-4).
- **`fsd_pending`:** P07-3 (tope de re-armado de `ciego`, espera datos del banco), P07-4, P07-8 (unidad L a gal en HA), y la línea `eve: descartados=…`: **Rafael dijo que sí**; escribirla en la tabla de líneas del FSD en la próxima ronda y quitar esa entrada de `fsd_pending`.
- **Banco:** sigue libre (candado de HARNESS). `dac_cero` escrito, sin correr.
- **Otros repos (19-dic):** tablero #108 (decisiones del #107), sauna #12 y piscina #9 (capas de sensores, riesgo ALTO, sin unir); HARNESS aplicó la cadencia de P02 y la banda `indeterminada` en piscina #10, sauna #13 y tablero #109.

## 19-dic-2026, ≈20:00 — tarea 2 de P-07 (unidades que quedan) hecha, sin unir

- **FSD 0.8.36 unido (#194):** línea A13 `eve: descartados=…` en la tabla; entrada quitada de `fsd_pending`. Herencia de clima: el pin sigue en 0.9.9, comparado todo el diff hasta 0.9.14 (sin diferencia de comportamiento). Único punto con efecto en código: FR-POR-10 (DNS del portal con `IP_PKTINFO`), a decidir al escribir el portal de agua.
- **PR #196 (MEDIO, host, sin unir):** `consumo_max_l` → `consumo_max_gal: 0.13` en AGU-NIV-06 y en `motor.py` (antes valía 0,5 gal por error); evidencia `consumo_gal`; comentarios de `medidor.h` y `test_med_pulsos.py`; prueba nueva del umbral (falla con el valor viejo). Quedan a propósito: lectura de `total_l` de historiales viejos, migración de NVS y sus pruebas, `MED_L_POR_GAL`, FSD y documentos de P-07. Los avisos de `diagnostico_banco.py` ya estaban en aire y galones.
- **Incidente de árbol compartido:** el PM empezó esta misma tarea en este árbol (rama `p07/unidades-restantes-pm`, PR #195, ya cerrado y rama borrada). Lección: antes de editar, `git branch --show-current` y `git status`; si cambia la rama sin que yo la cambie, parar y avisar.
- **Cola (villa-automatizacion):** no hay otra fila AGUA en «Listo» sin banco: A-10 y A-11 ya están hechas, A-17 quedó hecha con la 0.8.36. A-14 y A-20 esperan banco; A-16, A-18 y A-19 esperan.
- **Sigue en espera (no empezar sin orden):** tarea 3, cableado de `ciego` en HA y hub (P07-4, espera la auditoría); PR de firmware de lo demás de P-07 no hay.

- **20:10, 19-dic:** el #196 (P-07, unidades restantes a galones) quedó **unido a main** con el «autorizo» de Rafael. Ya no queda ningún PR mío abierto. Sigo en espera: la tarea 3 (cableado de `ciego` en HA y hub) no empieza hasta que haya auditoría. Desde ahora el PM no edita este árbol; escribe por mensaje o con bloque.

## 20-dic-2026, 6:34 a. m. — A-20 (tarea de AGUA): TB-DIAG-NIV-05 con aire PASA otra vez

- **Resultado:** `PASA TB-DIAG-NIV-05: AGU-NIV-05, primera causa venteo_tapado` (corrida 6:22–6:33 a. m., herramienta c940944). Historial: `test-results/diagnostico/20261220T102236Z-TB-DIAG-NIV-05-c940944.json`. Frescura comprobada: modificado a las 6:33:14 (después del Enter de las 6:23); notas de aire/galones (sin «cubeta» ni «19»); medidor 0 → 5 pulsos (18,93 (unidad anterior) = 5,0 gal, el nodo de banco todavía manda `total_l`); nivel 250,63 → 250,65 cm (0,02 cm); `uptime_s` continuo (1680 → 2340), sin reinicio ni `task_wdt`. Escáneres de IDs, IPs y MAC: sin hallazgos.
- **Firmware grabado en SLOT2 (pendiente de TC-VAL-B2):** `0.0.0-c6aa677-bench`. Es una imagen VIEJA (unidad anterior, `total_l`); la de main con galones no está en el banco. Regrabarla es otra tarea (con Rafael y HARNESS), no se hizo.
- **Banco:** el MCP4728 falló a ratos antes de que Rafael reasentara los cables (6:10 a. m.); después 5 lecturas y 6 escrituras seguidas sin fallo. `dac_cero` PASA y `dejar_operativo.sh --apagar` hechos a las 6:34; candado libre.
- **Corrida de las 6:15 descartada:** el JSON `20261220T101516Z-…` era el archivo viejo del 18-dic que `diagnostico.sh` trajo de la Pi cuando la corrida nueva murió; el verificador dio un PASA falso. No es evidencia y no se sube. Arreglo propuesto en A-21 (borrar el archivo viejo antes de correr, id de corrida dentro del JSON, no verificar si no es de esa corrida; reloj «t = mm:ss desde tu Enter», lista numerada 0:00–10:00, Enter sin tope).
- **Queda de A-20:** el DAE con agua real (DAE-1) en la instalación; calibración de fábrica (1 pulso = 1 galón).

## 20-dic-2026, tarde (hora de RD, medida con `date`) — A-21 hecha; viaje del banco; lista de P-07 en espera

**Números de PR medidos con `gh` a las 8:47 a. m. del 20-dic.** Todos de villa-nodo-agua, riesgo BAJO salvo donde se dice:

| PR | Qué es | Estado | Merge |
|---|---|---|---|
| #201 | A-21 PR 1: autodiagnóstico del banco (solo lectura) y resultado de ESTA corrida | unido | `9b75153` |
| #202 | A-21 PR 2: avisos «PASO n de N» con reloj y regla 4.11 | unido | `3a4696f` |
| #203 | A-21 PR 3: convertidor de nivel opcional (`--convertidor`) y sin acciones de apagado | unido | `7c3a610` |
| #204 | TC-VAL-B2: hash del firmware de la ES32-A (`0.0.0-c6aa677-bench`, imagen vieja) | unido | `b4c42d2` |
| #205 | A-21: comentarios de códigos de salida de `diagnostico.sh` y de `regla_411` | unido | `3cac825` |
| #206 | P-07: unidad de volumen única (galones) en documentos, comentarios y textos (solo texto) | unido | `1e01d7d` |
| #207 | TC-DIAG-B1: nota por caso en el plan, sin cambiar el status | unido | `7a13db4` |
| #208 | Runbook técnico del viaje del banco (23–28 dic) y estado real del banco | unido | `5245f4d` |
| #209 | `scripts/bench/preparar_viaje.sh` (solo lectura en la Pi) + prueba de host | unido | `e3d4ab0` |
| #210 | Runbook del viaje: el PASO A4 usa `preparar_viaje.sh` | unido | `32d9314` |

- **A-21 hecha y validada en el camino sano:** corrida real de Rafael a las 8:10 a. m.: «Banco sano: bus y DAC estables (10 de 10)», código 0, `test-results/banco/20261220T121019Z-autodiagnostico.json` (`id_corrida` de esa corrida, con el commit del #203). Las ramas de falla (3, 4 y 2) están probadas solo en host; no se provocan fallas a propósito.
- **Hallazgo que corrigió el #203:** el banco NO tiene convertidor de nivel (Rafael lo confirmó); el MCP4728 se alimenta del VDD de 3,3 V de la Pi y no existe una acción de «apagar y encender» definida. Ninguna frase de pantalla nombra una pieza que el banco no tenga. Instrucciones para conectar el HiLetgo: no existen; no se escriben hasta que Rafael las pida.
- **TC-DIAG-B1 sigue `not_run`/xfail.** Solo TB-DIAG-NIV-05 está respaldado (18-dic `1f9b1cc` y 20-dic `c940944`, ambos con aire). NIV-01, 02 y 06: sin respaldo (JSON del 17-dic sin `id_corrida` y con horas incompatibles; el «NIV-03» de esa tanda es copia de NIV-02). NIV-03: BLOQUEADO, depende de `fsd_pending` (el nodo no publica la corriente del lazo). NIV-04: nunca corrió.
- **Viaje del banco (23–28 dic):** runbook técnico en `testing/runbook-viaje-banco-2026-12-23.md` (la logística y la red del destino son del PM, P-17). `preparar_viaje.sh` códigos: 0 listo para apagar, 3 no apagar todavía, 2 NO SE PUDO MEDIR. No probado contra la Pi real (solo ssh y scp falsos); la primera corrida real es de Rafael. Fuentes y cables: viajan todos (Rafael, 21-dic).
- **Formato para Rafael (pedido del 20-dic):** un paso a la vez, un comando por bloque, sin texto mezclado, con «Debes ver».
- **Clima 0.9.14:** en espera; se hace dentro de la próxima ronda de FSD de agua que ya necesite revisor (un solo revisor). La puerta 02 sigue con «0.9.9»; su enmienda se pide aparte, con fecha y motivo, a Rafael. FR-POR-10 sigue en `fsd_pending`, sin decidir.
- **Comprobador de `fsd_pending` (punto 3 del 20-dic):** hecho, #213 unido (`9e77d24`).

### Lista P-07 (valores en la unidad anterior que quedan en el código): **cerrada: compatibilidad permanente** (decisión del PM, 20-dic-2026; Rafael no pidió cambiar el código)
Los puntos (a)–(f) son compatibilidad con datos guardados antes de P-07 (historiales, configuración y NVS del medidor) o guardas de prueba: quitarlos haría perder lo configurado o los historiales. No hay cambio de código pendiente; cualquier retoque futuro es código de un nodo crítico y pasa por auditoría y por el «autorizo» de Rafael.
Rafael ordenó una sola unidad de volumen (galones) en todo documento; el #206 cambió todo el texto. Lo siguiente es código o prueba de comportamiento y **requiere auditoría** antes de tocarse:
- (a) `diagnostico/motor.py` líneas 385–387: lee `total_l` de historiales viejos y lo pasa a galones (compatibilidad; si se quita, se pierden historiales). Riesgo medio.
- (b) Nombres viejos de las claves guardadas `consumo_alerta_l` y `consumo_diario_l`: los usan `tests/bench/test_conserva_config.py` y `tests/host/test_configuracion.c` (línea 108) como nombre que ya no debe existir; cambiarlos rompe la prueba de migración. Riesgo alto (firmware de un nodo crítico).
- (c) `components/configuracion/configuracion.c`, constantes `V2_*` y `convertir_l`: migración de la versión 2 a la 3 (÷ 3,78541); si falla, el nodo pierde lo configurado. Riesgo alto.
- (d) `components/medidor` y `main/proteccion_tarea.c`: la NVS del medidor versión 1 (unidad anterior) se pasa a galones al leer (`med_total_cargar`). Riesgo alto.
- (e) `tests/host/test_medidor.c` y `tests/host/test_diagnostico.py`: usan el valor 37,8541 de la unidad anterior como dato de la prueba de compatibilidad; riesgo bajo, pero ligado a (d).
- (f) `tests/ha/test_vistas.py` línea 135: comprueba que `total_l` y `caudal_lh` NO aparezcan; es una guarda y debe quedarse.

### Pendiente (nada solo en el chat)
- (Al 20-dic noche: el #210 está unido y P07-4 quedó unido en el #215; ver «Noche del 20-dic» al final.)
- Regrabar la ES32-A (SLOT2) con la imagen de main (galones): lo deciden Rafael y HARNESS; hoy tiene `0.0.0-c6aa677-bench`.
- DAE con agua real (DAE-1) y calibración de fábrica (1 pulso = 1 galón): en la instalación.
- Escritura de prueba y reflejo en el nodo de A-21: fuera hasta confirmar con el banco que el canal D del MCP4728 no mueve nada.

## Noche del 20-dic-2026 (hora de RD): lo unido hoy y lo que sigue abierto

**Unido a main hoy** (el PM une, con el «autorizo» de Rafael por PR; regla §3.8): #201–#203 (A-21), #204, #205, #206 (P-07, texto), #207, #208, #209, #210, #211, #212, #213 (comprobador de `fsd_pending`), #214 (lista P-07 (a)–(f) cerrada como compatibilidad permanente) y **#215 (P07-4: hub y HA de la frase de visibilidad, FR-VIG-09; `4c9b569`)**. El #216 (brief del auditor de U-09) se cerró sin unir: la auditoría ya se hizo.

**P07-4 (#215):** `diagnostico/frases_visibilidad.py` (el hub elige la frase), `ha/paquetes/frases_visibilidad.yaml` (HA solo reenvía a Telegram y a la tablet) y TC-VIG-A8 en host (ya no xfail). Auditado tres veces: U-09 (3 altos), U-17 (2 altos) y U-18 (0 críticos, 0 altos, 5 medios y 4 bajos). Los medios y bajos NO se corrigieron en código: son condiciones de instalación.

**BLOQUEO: el hub NO se instala** (ni en el banco ni en la villa) **hasta que**:
1. el nodo publique el fin de `falla_vref` (PR de firmware aparte, riesgo alto, con el «autorizo» de Rafael para ese PR; hoy solo log), y
2. se cumplan las condiciones de `testing/condiciones-instalacion-hub-frases.md`: M1, M2, M4, N2, **U18-1…U18-6**, **B13, B14, B15 y B17**. Son correcciones del código del hub: se hacen con la pieza del hub, que pasa su propia puerta antes de instalar.
Además, el proceso del hub en la Pi todavía no existe (hoy es una biblioteca de host). `fsd_pending` tiene 29 entradas (sin repetidas ni sin origen, las revisa la CI).

**Sigue abierto / en espera:** ronda de FSD de agua (A-17 y A-19 juntas, tabla de frases: filas 5 y 6, dos o más sondas con la casa abierta, tópico `hub/frase` en §13.1, línea 315 del historial) con revisor que abre Rafael; clima 0.9.14 y la enmienda de la puerta 02 (línea 50, «0.9.9»); fin de `falla_vref` y de `ciego` publicado por el nodo (firmware); TC-VIG-A7 (puesta en marcha); TC-DIAG-B1 NIV-01…06 con `id_corrida`; regrabar la ES32-A con la imagen de main; DAE-1 con agua real; viaje del banco (23–28 dic, `preparar_viaje.sh` sin probar contra la Pi real); instrucciones del HiLetgo solo si Rafael las pide.

**Aprendido hoy (para quien siga):** (1) el nodo publica `falla_vref` y `ciego` una sola vez, sin retenido y sin fin: nada que se infiera de `fuga/<n>` es fiable con la referencia caída; (2) cada auditoría encontró fallas nuevas en lo que la anterior pidió arreglar: pedir cada corrección con una prueba que falle con el código anterior y probar mutaciones; (3) regla §3.8: ninguna sesión une ningún PR sin el «autorizo» de Rafael para ese PR; (4) `gh pr edit` falla por Projects classic: se edita la descripción por REST (`gh api -X PATCH`).

## Cierre del 20-dic-2026 (noche) — qué hacer al volver

**Calendario:** Rafael no trabaja en el proyecto el lunes 21 ni el martes 22; el traslado es el miércoles 23. Los viajes del banco (23–28 dic) los coordina el PM según lo que decida Rafael. Hoy no queda ningún PR mío abierto: todo lo de hoy está unido (#201–#215 y #217; el #216 se cerró sin unir). No se inició nada de firmware, hub ni banco al cierre. `main` en `44b5a40` al escribir esto.

**Primer paso exacto de la próxima sesión:**
1. `cd` al repo, `git checkout main && git pull --ff-only`, y `gh pr list --state open` (esperado: ninguno mío).
2. Leer esta sección y «Noche del 20-dic» (arriba) y `testing/condiciones-instalacion-hub-frases.md`.
3. **No empezar nada por iniciativa propia:** esperar la orden del PM (la sesión del PM). Responder «RECIBIDO + tarea» por `SendMessage` a esa sesión y pedir cuál de la lista de espera sigue. Candidatos, por orden de lo que desbloquea más: (a) el PR de firmware con el fin de `falla_vref` y de `ciego` (riesgo alto: toca un tópico de §13.1, así que va con una ronda de FSD con revisor que abre Rafael, y con el «autorizo» de Rafael para ese PR); (b) la pieza del hub con U18-1…U18-6, B13–B15 y B17 y su proceso en la Pi; (c) la ronda de FSD de agua (A-17 y A-19 juntas).
4. Si el PM pide preparar el viaje del banco: el runbook es `testing/runbook-viaje-banco-2026-12-23.md`; el paso A4 lo corre Rafael con `scripts/bench/preparar_viaje.sh` (no probado contra la Pi real; códigos 0 listo para apagar, 3 no apagar todavía, 2 no se pudo medir). Antes de cualquier prueba en banco, avisar a HARNESS por el PM (candado).

**Reglas que valen al volver:** §3.8 (ninguna sesión une ningún PR sin el «autorizo» de Rafael para ese PR; el PM une); riesgo alto = firmware de nodo, seguridad, hub; repo público: sin datos de la casa; galones y psi; un paso a la vez para Rafael, con «Debes ver».

## Al 21-dic-2026, 5:40 p. m. (hora de RD) — A-22: plan y hub en host; lo vigente

**Cambio de plan (orden del PM):** Rafael trabaja el 21 y el 22; lo que use el banco se cierra antes del martes por la noche. El reflasheo de la ES32-A queda para la montaña.

- **PR #220** (`agua/a22-plan-y-banco`, riesgo bajo, sin unir): plan de A-22 (`testing/plan-a22-hub-y-fin-de-falla-vref.md`), estado del banco (`testing/estado-banco-2026-12-21.md`), paso A1 del runbook corregido y esta nota.
- **PR #221** (`agua/a22-hub-u18`, riesgo **ALTO**, sin unir): U18-1…U18-6, B13, B14 y B15 en host. Falta la revisión independiente y el «autorizo».
- **No empezado:** firmware del fin de `falla_vref`. Va después de la ronda del FSD (tres decisiones en §5 del plan), con «autorizo» y banco.
- El hub sigue sin poder instalarse (condición 0).

**PARA LAS 9 PM (Rafael):**
1. Llave del banco: el comando del PASO A1 del runbook del viaje (el agente de llaves no está corriendo).
2. Autodiagnóstico, cuando HARNESS suelte el banco: `bash scripts/bench/autodiagnostico_banco.sh --rapido; echo "código: $?"`. Debe ver «Banco sano» y «código: 0». Se repite el martes tras la última prueba.
3. «autorizo #220 <SHA>» en el chat del PM.
4. Decidir quién revisa el #221 (revisor independiente); el «autorizo» va después de esa revisión.
5. Dar la lista de fuentes y cables que viajan.
6. Las tres decisiones de §5 del plan (no frenan nada esta noche).

**Al retomar:** `gh pr list --state open`; mirar si la revisión del #221 trajo hallazgos; esperar orden del PM.

## Al 21-dic-2026, noche (hora de RD) — A-22: firmware en host; reemplaza la lista anterior

- **#220 unido** (`de2336a`), con el «autorizo» de Rafael. Lo unió la sesión AGUA; desde ahora **une solo el PM** (regla 3.8).
- **#221** (`agua/a22-hub-u18`, ALTO, sin unir): hub en host. Falta la revisión independiente.
- **#222** (`agua/a22-nodo-visibilidad`, ALTO, sin unir, `45778a0`): el nodo publica `visibilidad` (fin de `falla_vref`). 122 pruebas de host y 27 mutaciones. Falta la ronda del FSD, la revisión, el «autorizo» y el banco en la montaña.
- **Después:** que el hub lea `visibilidad` (pieza 4 del plan) y el proceso del hub en la Pi.

**PARA LAS 9 PM (Rafael):**
1. Llave del banco: PASO A1 de `testing/runbook-viaje-banco-2026-12-23.md`.
2. Autodiagnóstico, cuando HARNESS suelte el banco: `bash scripts/bench/autodiagnostico_banco.sh --rapido; echo "código: $?"`. Debe ver «Banco sano» y «código: 0». Se repite el martes tras la última prueba.
3. Confirmar para el FSD: el tópico retenido `visibilidad` y los 15 s de lecturas buenas antes de decir «ok».
4. Decidir si las filas 5 y 6 (lector) ganan a la 3 y la 4 (§5 del plan; no frena nada hoy).
5. Abrir las revisiones independientes del #221 y del #222; el «autorizo» va después, en el chat del PM.
6. Lista de fuentes y cables que viajan.

## Bajos de la revisión del #226 y del #228 (21-dic-2026), para la ronda siguiente

El revisor independiente dio OPEN a los dos (`bbca240` y `6edd744`) y dejó esto:
- **R1 · Fuga justo cuando el 0x48 o el 0x49 se cae.** Mientras el nodo comprueba si volvió, descarta 2 lecturas buenas aunque digan «mojada». Con un corte de 0,75 a 2 s, el cierre llega entre 4,1 y 5,1 s después (con la 0.8.36, 5,6 s). Mejora posible: que una lectura mojada durante la comprobación cuente para la fuga. P2 y FR-FUG-01 tienen que decir qué pasa con 3 o más lecturas perdidas.
- **R2 · P49 (4):** el corte del 0x4A que ya da `falla_vref` es «entre 2,5 y 4 s», no «unos 3,5 s»: depende de la variación del ciclo.
- **R3 · §4.11 fila 12:** falta «≤ 1 s con el bus trabado».
- **R4 · TC-IO-A8:** agregar FR-NIV-02 y FR-FUG-01 a `verifies`.
- **N7 · `main/proteccion_tarea.c`:** ninguna prueba de host detecta que se deje de pasar `repetida` al núcleo.

## Pendientes de la revisión del #222, #225 y #227 (21-dic-2026): bloquean instalar, no unir

**Nodo, PR de firmware aparte (riesgo alto):**
- **M1 del #222 · Retenido viejo.** Con la red frenada unos segundos, el cliente MQTT reenvía un mensaje viejo después del nuevo y el broker se queda con el estado viejo hasta el próximo cambio o reconexión. Alcanza a todos los retenidos con QoS 1, también `valvula/state`. Arreglo propuesto: si al publicar quedaban mensajes sin confirmar, repetir una vez el estado vigente cuando la cola quede vacía. Hay que ajustar el contrato del FSD («repetirse sin cambio»).
- **M2 del #222 · Se ignora el resultado de publicar.** Si falla por memoria, el cambio se pierde. No darlo por publicado y reintentar.

**Hub, junto con la ronda siguiente del FSD (`diagnostico/frases_visibilidad.py`, líneas del `2c24c34`):**
- **N1 del #227 · Una sonda floja tapa una fuga confirmada.** Con la 7 vigente y otra sonda 5 s mal y 5 s bien, la 7 no vuelve; si la 2 ya estaba, la 7 nunca sale. Al poner la fuga primero (ya decidido por Rafael) hay que cambiar `causa` y `_GRAVEDAD`: que las dos salgan de una sola lista.
- **N2 · Frase vieja por el tope de 45 s.** Puede salir la 1, «mantengo el agua cerrada», con la casa y el agua ya abiertas, y corregirse a los 92 s. Contar solo las causas vistas en los últimos 12 a 15 s.
- **N3 · Pruebas que faltan:** no reiniciar `peor` al abrir otra ventana, no borrar `t0` cuando el tope calla, el orden 7 a 10 de `_GRAVEDAD`, `falla` que no borra `memo_fin` y `sin_dato` que bloquea la inferencia de la válvula.
- **N4 · `falla_vref` entre `ciego`=true y `config/state`:** sale la 4, «solo aviso», con el agua cerrada, y se queda. Con `vis_ciego`=true, tomar `vref_cerrada`=true.

## FSD 0.8.38: SHUT y corrección (21-dic-2026, noche)

El revisor independiente dio **SHUT** al #230 (`7d04e0c`): 6 medios, ningún alto. Rafael contestó por medio del PM «1 a, 2 a, 3 a»: las lecturas buenas de un convertidor caído cuentan para la fuga (P52), plazos ≤ 8 s y ≤ 6 s, y la frase de batería termina también si la válvula ya no está cerrada y volvió la luz. Los seis medios y los bajos están corregidos en el texto; la segunda revisión (`fa326b0`) dio otro SHUT por un solo medio: el evento de fuga perdido con HA encendido no daba aviso. Corregido en FR-VIG-10; la tercera (`d3d8f82`) dio **OPEN** con cinco bajos de texto, ya cerrados.

- **Unidos por el PM el 21-dic, 9:20 p. m., con «autorizo» de Rafael:** #230 (`effeac4`), #231 (`6372098`) y #232 (`18be362`). **Nada instalado**; el reflash sigue para la montaña.
- **P52 (#232), medido en host:** 5,7 s desde el agua y 3,75 s desde que vuelve; a ratos, 11 s (2 s sí y 2 s no), 22 s (la mitad al azar) y 42 s (1 de cada 5).
- **ANTES DE INSTALAR el #232:** confirmar en la hoja de datos del motor de la válvula que aguanta unos **55 intentos por hora** (hasta 30 s de motor de cada 66 s, 44 % del tiempo) durante horas. Pasa con la válvula trabada y un convertidor que calla más de 60 s entre rachas de lecturas. Si no lo aguanta, hace falta un tope de reintentos en FALLA, que es otra ronda del FSD. Con el #236 y dos fallas a la vez (tarea de las sondas colgada en cada arranque y válvula trabada) el motor puede llegar al 71 % con `t_carrera_max_s`=120 (38 % con 30): confirmarlo en la misma hoja de datos.
- **#234**, rama `agua/a22-avisos-pendientes` (FR-VIG-10): los avisos que esperan se guardan en el disco de HA. La primera revisión (`5a577d7`) dio SHUT por dos medios, ya corregidos: sin `script.villa_mensaje` el aviso sigue guardado, y con la lista llena (300) se conservan los viejos. La segunda (`6cc66d6`) y la confirmación (`145753e`) dieron OPEN. Listo; espera el «autorizo» de Rafael.
- **Hub y HA (P50, FR-VIG-10, N1 a N4):** #233 unido (`5d04b28`), sin instalar. Los avisos no se instalan sin la bandeja de salida del tablero (H1).
- **Avisos pendientes en disco (condición para instalar) y prueba C-1:** rama `agua/a22-avisos-pendientes`.
- **Respuestas de Rafael, por medio del PM (21-dic-2026), «1 a, 2 a, 3 a, 4 a»; un PR por punto, en este orden, después de los avisos pendientes:** (2) firmware: el nodo se niega a `abrir` con el lector de una sonda dañado y su última lectura mojada, hasta que lea seco; (3) firmware: la tarea de medidas vigilada, falla y lado seguro tras más de 5 s sin medidas, y watchdog (M6), antes de cualquier instalación; (4) la tablet muestra en una lista pequeña las causas que tapa la frase 7, y Telegram sigue con una sola frase.

## Firmware tras el #233 (21-dic-2026, noche)

- **#235** (P53, FSD 0.8.39) unido el 22-dic (`aedfbf1`), sin instalar. Rafael, «1 a» por medio del PM: tras un reinicio con el convertidor aún dañado no se exige leer la sonda seca.
- **#236**, rama `agua/a22-medidas-vigiladas` (FSD 0.8.40, P54, FR-IO-08): 5 s sin medidas nuevas cuentan como los tres convertidores caídos. La primera revisión (`2720aba`) dio SHUT: el reinicio a los 30 s podía cortar el cierre a mitad, y con la válvula trabada el motor trabajaba el 81 % del tiempo sin avisar. Corregido: el nodo se reinicia 30 s después de parar el motor, y tras 3 seguidos, cada 10 min (2 min con la casa abierta: Rafael, 22-dic, «1», por medio del PM). Las tres revisiones siguientes dieron OPEN (la última, `3b49cd3`). Unido el 22-dic (`605e289`), sin instalar.
- **Lista de la tablet (P55, FSD 0.8.41, «4 a»):** #237 unido el 22-dic (`f9d56c1`), sin instalar; cambian el hub y HA, no el firmware. Todo lo que hace falta para instalar está en `testing/condiciones-instalar-agua.md`.
- Pendiente que salió de ahí: la tarea de la pinza tampoco está vigilada (en `fsd_pending`).
- Nada compilado para flashear ni instalado.

## Bloque TB-DIAG-NIV del 22-dic-2026 (6:40–7:40 p. m. RD)

**Nivel de riesgo:** IMPORTANTE · **Regla:** 4.1 y 4.11. ES32-A sin regrabar (imagen `0.0.0-c6aa677-bench`), herramienta `d277975`, con `testing/pasos-banco-niv-22dic.md`. Guarda de MAC A.2: «ES32-A: COINCIDE».

| Caso | Resultado | Evidencia (`test-results/diagnostico/`) |
|---|---|---|
| NIV-01 | **PASA** en la repetición. El primer intento FALLA (dio AGU-NIV-02): el primer `nivel` grabado era un inválido retenido de antes de la corrida y contó como segundo corte | `20261222T233337Z-…` (PASA) y `20261222T224231Z-…` (FALLA) |
| NIV-02 | **FALLA** («el motor dio nada») | `20261222T224623Z-…` |
| NIV-06 | **PASA** | `20261222T225439Z-…` |
| NIV-04 | **PASA**; cable SDA repuesto y nivel válido a las 7:32:48 p. m. | `20261222T232843Z-…` |

- **NIV-02:** la consola de la ES32-A registró los 5 `niv: valido -> falla` (6:47–6:52 p. m.), pero `nivel` sale por MQTT cada 60 s y los cortes duran 15 s: solo 1 quedó grabado. Propuesta sin probar: cortes y tramos válidos de unos 70 s en el caso; publicar `nivel` al cambiar de validez queda como idea de firmware para la montaña.
- **NIV-04:** `eve: falla_adc 0x4a` a las 7:30:27 p. m. El «≤ 2 s» no se midió (no hay hora del momento en que se soltó el cable). Al soltarlo hubo además unos 20 s de `falla_vref` y sondas 1–8 abiertas, que volvieron solas.
- El registro UDP quedó solo en la laptop (no se versiona).
- **Sigue igual:** TC-DIAG-B1 en xfail (NIV-03 bloqueado). El comentario de `test-plan.yaml` que dice NIV-01, 02 y 06 sin respaldo está por actualizar.
- **Banco:** soltado a HARNESS para H-25 con `dac_cero` PASA; el AP y el broker quedan **encendidos** por orden de Rafael (se apagan después, o con A5–A7 de `runbook-viaje-banco-2026-12-23.md`).

**Cierre de la NIV-02 (22-dic, 7:56–8:08 p. m. RD):** con #250 unido (tramos de 70 s) TB-DIAG-NIV-02 **PASA** (`test-results/diagnostico/20261222T235638Z-TB-DIAG-NIV-02-7aff6b2.json`). Con esto NIV-01, 02, 04, 05 y 06 tienen historial que las respalda; solo falta NIV-03 (bloqueada), así que TC-DIAG-B1 sigue en xfail. Banco soltado; AP y broker encendidos.

**A-24 (22-dic, noche):** la evidencia NIV quedó en `condiciones-instalar-agua.md`. La sesión AGUA queda en pausa (orden del PM): sin banco ni hub no hay más trabajo útil. El AP y el broker del banco siguen encendidos; se apagan cuando Rafael lo diga o con A5–A7 de `runbook-viaje-banco-2026-12-23.md`.

**Tiempo de `falla_adc` (22-dic, 9:20–9:24 p. m.):** 5 rondas; cotas 0.534, 0.476, 0.306, 10.146 y 9.266 s; el script dio NO CONCLUYENTE y Rafael (directo) la aceptó como pasada. Banco soltado a HARNESS (TC-ETH-20), `dac_cero` PASA, AP y broker encendidos. Evidencia y trazas en `main`. Aparte: `leer_udplog.sh` pide `limit=2000` y el API devuelve las líneas MÁS VIEJAS del búfer, así que con más de 2000 líneas no muestra lo último (sin arreglar).

## Cierre del día 22-dic-2026 (noche, hora de RD): lo vigente, reemplaza las notas de arriba de hoy

**Banco (ES32-A sin regrabar, imagen `0.0.0-c6aa677-bench`, lazo simulado):**

| Prueba | Resultado |
|---|---|
| NIV-01 | PASA (en la repetición; el primer intento FALLA por un inválido retenido de antes) |
| NIV-02 | PASA con tramos de 70 s (con cortes de 15 s FALLA: `nivel` sale cada 60 s) |
| NIV-04 | PASA. «≤ 2 s» de `falla_adc`: 3 rondas concluyentes de 5 (0.534, 0.476 y 0.306 s); 10.146 y 9.266 s no concluyentes por tiempo del operador; el script dio NO CONCLUYENTE; **aceptada por Rafael** (directo) como pasada |
| NIV-06 | PASA |
| NIV-03 | Bloqueada (el nodo no publica la corriente del lazo). TC-DIAG-B1 sigue en xfail |

- En la ronda 1 salió además `falla_adc 0x48`, 1 ms antes que la del 0x4A, y volvió a los 5 s. **Inferido, sin probar:** perturbación del bus I²C al tirar del SDA.

**PR de hoy:** #249 (pasos NIV), #250 (NIV-02 a 70 s), #251 (estado y plan), #252 (A-24, condiciones), #253 (tiempo de `falla_adc` y medidor) y #254 (`leer_udplog.sh` muestra las líneas más nuevas; ya arreglado), **unidos**. **#255** (criterio de 3 rondas concluyentes, `8f530c07`) **sin unir**: lo decide Rafael. Con ese criterio el medidor nunca da FALLA.

**Queda en `fsd_pending` (firmware, para la montaña):** publicar `nivel` al cambiar de validez, además de cada 60 s.

**Cola:**
- **A-22 sigue pendiente.** Según `condiciones-instalar-agua.md`: sin banco, los puntos 25, 27, 28 y 29 del hub (H5, en la laptop); con banco, F5 (`visibilidad` en el nodo real), de la que depende H0 (instalar el hub).
- **Con banco** (según el PM, marzo): F2 a F7 y F11/F12 del nodo, y NIV-03 después de su firmware. **En la casa:** C1 a C6 y H9.

**Banco al cerrar:** no lo tiene AGUA; MCP4728 en 0 V; AP y broker **encendidos** por orden de Rafael (se apagan cuando él lo diga o con A5–A7 de `runbook-viaje-banco-2026-12-23.md`).
