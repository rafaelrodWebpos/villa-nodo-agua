# Pasada única de banco con el firmware candidato

**Nivel de riesgo:** CRÍTICO · **Regla que lo permite:** 4.1.

## Antes de empezar (sin manos)
1. Firmware candidato unido (A-38) y su imagen de banco construida en la CI. Grabarlo pide autorización.
2. A-43 unido: la prueba de `falla_adc` y el diagnóstico de nivel (M1 y M2 de la auditoría de #279).
3. #280 unido (el aviso simulado de «abierta» pasa por 1 kΩ).

## En el banco, antes de la fila 0
1. Cargar la llave del banco: ventana de Ubuntu, frase una sola vez (8 h). Sin ella no corre nada que entre a la Pi.
2. Autodiagnóstico (`scripts/bench/autodiagnostico_banco.sh --rapido`): solo lee. Si sale mal, no se graba.
3. Grabar, con su autorización.

## Orden
Cada ficha se abre con `scripts/bench/candados.py abrir <ID>`. Los minutos son estimados.

| # | Qué | Pasos con manos (de ellos, solo mirar) | Al final, para deshacer | Minutos |
|---|---|---|---|---|
| 0 | Grabar y regresión corta (`regresion_corta.sh`) | 0 | 0 | 25–40 |
| 1 | `TC-VAL-B2.bateria` | 6 (1) | 3 | 12 |
| 2 | `TC-VAL-B2.sondas` | 10 (3) | 5 | 15 |
| 3 | `TC-VAL-B2.palanca` | 11 (3) | 6 | 18 |
| 4 | `TC-PUB-A7` | 4 (2) | 2 | 20 |
| 5 | `TC-DIAG-B1.NIV-04` | 2 (1) | 1 | 10 |
| 6 | `TC-MED-C15` (corte por consumo) | 0 | 0 | 15 |

**Cinta en los 5 V (una vez al empezar, se quita al terminar).** Algunos cables del banco quedan con una punta suelta; solo
harían daño si tocaran 5 V. Los pasos salen en la ventana de la prueba, con Enter y sin límite de tiempo:

- antes de la fila 1: `scripts/bench/cinta_5v.sh poner` (2 pasos: el pin «5V» de la ES32-A y los dos bornes «5V» de la Pi);
- después de la fila 6: `scripts/bench/cinta_5v.sh quitar` (2 pasos).

En el cableado del banco ninguno de esos tres puntos lleva cable. Si al poner la cinta hay uno, se escribe `cable` en la ventana:
el programa se detiene y la pasada no empieza hasta saber qué es.

**Total** (con la cinta): 35 pasos (10 de solo mirar) y 19 para deshacer; unas 2 h a 2 h 15 min, casi todo de espera.

- Las filas 1 a 3 usan la misma resistencia y el mismo cable de la columna 8 y van seguidas. Cada ficha los pone y los quita: los
  candados exigen que cada prueba deje el banco como estaba, así que no se pueden dejar puestos de una a otra.
- `TC-MED-C15` va la última: sin finales de carrera la válvula puede quedar en falla.

- **A-39 (hora anterior al build):** no necesita banco. El banco no puede dar una hora vieja (no tiene servidor de hora propio), la
  regla está probada en host (`TC-TIME-A5`) y es de confort (regla 4.1). En la regresión corta solo se mira en el registro que el
  nodo sigue sincronizando la hora.
- **Queda para la puesta en marcha, obligatoria antes de confiar en el corte:** la cadena completa con agua real (medidor, más de
  50 gal + 2 cm × factor en 2 h, válvula cerrada): `TC-MED-C16`.

## Qué ve cada caso que solo el banco puede ver
- **`TC-MED-C15`:** el nivel pasando por el convertidor y el filtro de verdad, y las marcas del corte guardadas en la memoria real a
  través de un reinicio.
- **Caso por pulsos de FR-MED-11/15: se quitó.** El banco no tiene generador de pulsos; la lógica está en las pruebas de host y la
  ruta del pulso ya pasó con el medidor real (19-dic).
