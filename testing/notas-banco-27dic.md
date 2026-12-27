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

## 3. Comprobación después del traslado (27-dic, 6:26–6:29 p. m.) — **ABIERTA**

Hoja: `aceptacion-banco-traslado.md`, sin grabar. **Nivel de riesgo:** IMPORTANTE · **Regla:** 4.1 y 4.11.

| Paso | Resultado |
|---|---|
| 2 · autodiagnóstico `--rapido` | **Pasa:** código 0, 10 de 10, igual que antes del viaje (`test-results/banco/20261227T222624Z-autodiagnostico.json`, sin subir) |
| 3 · guarda de la placa | **Pasa:** `ES32-A: COINCIDE` |
| 4 · `dejar_operativo.sh` | **No concluyente:** el nodo pasó la espera de OPERATIVO, pero la laptop no pudo conectar con el broker del banco (puerto 1883) |
| 5, 6 y 7 | Sin correr |
| Pin 26 de la Pi | Sin comprobar (estaba en «pd» desde el arranque; debe estar en «pn») |

- **Causa (leída en el código del fork del banco, `ap_egress.py`):** por la red de la casa, al 1883 de la Pi solo entra la dirección de la laptop que la Pi tiene anotada. En otra red la laptop cambia de dirección y el 1883 queda sin respuesta, aunque el resto del banco contesta. Cambiar ese permiso lo hace Rafael.
- El paso 4 dejó el estado «BANCO SIN RESTAURAR»; se quita con `scripts/bench/candados.py restaurar` antes de repetirlo. La repetición se anota como segunda corrida.
- `dejar_operativo.sh` no toca los pines de la Pi, así que no corrige el pin 26; `protoboard.sh` sí lo deja en «pn» al terminar las pruebas que usan pines.
