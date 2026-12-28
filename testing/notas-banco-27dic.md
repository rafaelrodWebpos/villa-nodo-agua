# Notas del banco del 27-dic

Los puntos 1 y 2 son propuestas, sin hacer. El 3 es el traslado, **todavía abierto**.

## 1. El margen de la causa «batería» es corto

- **Qué pasa:** en TC-VAL-B2 (batería) la causa (`bateria`=`critica` con la red `ausente`) se vio a los **50,6 s** de la pérdida del final. El tope de la herramienta (`CAUSA_MAX_S`) es **60 s**. La causa se pone a los 10 s, así que tardó unos 40 s en verse, y **no está explicado por qué**.
- **No se puede subir a tres veces:** el cierre se exige a los 90 s de la pérdida; una causa vista cerca de los 90 s ya no demuestra nada.
- **Propuesta:** antes de tocar el tope, que la herramienta anote cuándo puso la tensión y cuándo llegó `bateria` y `red`, para saber dónde se van los 40 s. Mientras tanto el tope se queda en 60; si se pasa, la prueba dice «NO SE PUDO MEDIR» (no da un PASA falso).

## 2. Una ficha cortada a medias puede dejar puesto el flotador simulado (BCM 26 de la Pi)

- **Qué pasa:** TC-MED-C15 son dos programas. El primero deja BCM 26 en bajo («flotador con agua») para el segundo. Si la ficha se corta entre los dos, la restauración (`dac_cero`) no toca ese pin y queda puesto.
- **Riesgo:** solo en el banco. La prueba siguiente podría arrancar con el flotador «con agua».
- **Ahora, a mano:** `scripts/bench/protoboard.sh salidas` lo suelta.
- **Propuesta:** un modo `reposo` en `protoboard.sh` que solo suelte los pines, y ponerlo en la restauración de TC-MED-C15.

## 3. Comprobación después del traslado (27-dic, 6:26–6:52 p. m.) — **NO CONCLUYENTE**

Hoja: `aceptacion-banco-traslado.md`, sin grabar. **Nivel de riesgo:** IMPORTANTE · **Regla:** 4.1 y 4.11. Árbol en `66d143a`; firmware leído del nodo: `0.0.0-ddc93aa-bench`. La evidencia quedó en la laptop, sin subir.

| Paso | Resultado | Evidencia |
|---|---|---|
| 2 · autodiagnóstico `--rapido` (6:26) | **Pasa:** código 0, 10 de 10, igual que antes del viaje | `test-results/banco/20261227T222624Z-autodiagnostico.json` |
| 3 · guarda de la placa (6:27) | **Pasa:** `ES32-A: COINCIDE` | — |
| 4 · `dejar_operativo.sh`, 1.ª corrida (6:27) | **No concluyente:** la laptop no pudo conectar con el 1883 | `test-results/20261227T222714Z-66d143a/` |
| 4 · 2.ª corrida (6:37), tras cambiar Rafael el permiso | **Pasa:** `1 passed`, ES32-A en OPERATIVO | `test-results/20261227T223739Z-66d143a/` |
| 5 · nivel (6:38) | **No concluyente:** no corrió. La herramienta no lanza `nivel_fijo` ni `TB-DIAG-NIV-01` fuera de una ficha, y no hay ficha | — |
| 6 · salidas (6:41) | **Pasa:** `salidas: PASA` (sin el paso 5 antes) | `test-results/protoboard/20261227T224104Z-salidas-66d143a.log` |
| 7 · sondas quietas (6:41–6:51) | **No concluyente:** cero líneas `son:`, pero el registro no trae el estado de s1–s8. No se repitió | `test-results/udplog/20261227T185144-RD-udplog-slot2.txt` |
| Cierre (6:52) | Autodiagnóstico `--rapido` sano; banco en reposo; candado libre | `test-results/banco/20261227T225147Z-autodiagnostico.json` |

- **1.ª corrida del 4 (causa, del código del fork del banco, `ap_egress.py`):** por la red de la casa, al 1883 de la Pi solo entra la dirección de la laptop que la Pi tiene anotada. Al cambiar de red, la laptop cambió de dirección. El permiso lo cambió Rafael.
- **Restaurar:** la primera vez no pudo leer el banco (la consola de la sesión tenía una dirección vieja en una variable); sin la variable, `BANCO RESTAURADO`.
- **Paso 5:** la hoja pide comandos que la guarda A-41 ya no deja correr sueltos. Hay que hacer la ficha o corregir la hoja.
- **Paso 7:** el nodo solo escribe `son:` cuando una sonda cambia. Tras el reinicio del paso 4 ninguna cambió, así que `sondas_quietas.py` no puede dar PASA; otra ronda daría lo mismo. Hay que corregir la herramienta o la hoja.
- **Pin 26 de la Pi:** no se leyó directamente. Por código, `salidas` lo deja en «ip pn» al terminar (`reposo()`).
- **Sin probar:** NIV-01/02/04/05/06, TC-VAL-B2, IN1/IN2 en alto, el cable del flotador y el código actual.

## 4. Segunda ronda del traslado (27-dic, 7:08–7:52 p. m.) — **PASA**

Sin grabar. **Nivel de riesgo:** IMPORTANTE · **Regla:** 4.1 y 4.11. Firmware leído del nodo: `0.0.0-ddc93aa-bench`. Árbol en
`ab1bc51` (paso 7 repetido en `beb9a2c`). Las MAC de los registros UDP van tapadas en las copias.

| Paso | Resultado | Evidencia |
|---|---|---|
| 1 · a mano, del propietario | Hecho antes de la ronda | — |
| 2 · autodiagnóstico `--rapido` (7:08) | **Pasa:** código 0, 10 de 10, sin aviso del pin 26 | `test-results/banco/20261227T230823Z-autodiagnostico.json` |
| 3 · guarda de la placa (7:08) | **Pasa:** `ES32-A: COINCIDE` | — |
| 5 · nivel, ficha TC-DIAG-B1.NIV-01 (7:34–7:40) | **Pasa:** `AGU-NIV-01 falta/fija`, primera causa `borne_flojo` | `test-results/fisicas/20261227T193403-2857403_TC-DIAG-B1.NIV-01.log` y `.json` |
| 4 · `dejar_operativo.sh` (7:19) | **Pasa:** `1 passed` | `test-results/20261227T231928Z-ab1bc51/` |
| 6 · salidas (7:20) | **Pasa** | `test-results/protoboard/20261227T232035Z-salidas-ab1bc51.log` |
| 7 · sondas quietas (7:21–7:31) | **No concluyente** por un defecto de la herramienta (el saludo de la imagen de Docker estropeaba la lectura; #310) | `test-results/udplog/20261227T193121-RD-udplog-slot2.txt` |
| 7 · repetición (7:41–7:51) | **Pasa:** cero líneas `son:` y s1–s8 en `seca` | `test-results/udplog/20261227T195147-RD-udplog-slot2.txt` |
| Cierre (7:52) | AP y broker apagados, banco en reposo, candado libre, autodiagnóstico sano | `test-results/banco/20261227T235209Z-autodiagnostico.json` |

Intentos del paso 5 que no corrieron la prueba: la ventana de las 7:08 esperó el Enter y la cerré sin tocar nada; la de las 7:31 se
detuvo porque yo había dejado un contenedor corriendo (`20261227T193131-2852155_…`). El banco quedó restaurado las dos veces.

**Sin probar:** NIV-02/04/05/06, TC-VAL-B2, IN1/IN2 en alto, el cable del flotador y el código actual (el nodo lleva `ddc93aa`).
