# Plan de pruebas — medidor testigo DAE AS200U-75P (llega ~15-dic-2026)

FSD: §6.7 (FR-MED-01…10), C-HW-32 (entrada GPIO18), C-HW-33 (el medidor), H-96.
Nivel de riesgo: **IMPORTANTE** (energía y medición) → CI + prueba corta de banco; sin 24 h.

## Qué ya está hecho (no espera la pieza)

- El firmware cuenta, guarda y publica (`medidor`, `medidor/set`, avisos de casa cerrada): pruebas
  de host en verde (FR-MED-01…10) y TC-MED-A1…A12 en el plan; las de banco con el generador de
  pulsos (CR-TB-27) siguen en xfail hasta montar el CD4066 en 0x23 pin 7.
- `tests/bench/protoboard_agua.py dae` (12-dic): la Pi lee la misma línea que GPIO18 del nodo,
  guarda cada flanco, cuenta con una copia exacta de `med_muestra()` (FR-MED-01), compara con
  `pulsos` del tópico `medidor` y mide el cierre y la apertura más cortos. Probado en la CI con
  trazas simuladas (`tests/host/test_protoboard_agua.py`).

## Lo que solo el medidor real responde

| # | Pregunta | Por qué importa | Prueba |
|---|---|---|---|
| 1 | ¿Cuántos galones por pulso da? | `galones_por_pulso` de fábrica es 1,0; si es otro, los galones salen mal | DAE-1 (etiqueta) y DAE-3 (cubeta) |
| 2 | ¿Cuánto dura el cierre del reed al caudal máximo? | FR-MED-01 (P29) descarta cierres < 50 ms: si el reed cierra menos, el nodo pierde pulsos | DAE-3 |
| 3 | ¿Rebota el reed? ¿Cuánto? | Rebotes > 50 ms contarían de más | DAE-3 y DAE-4 |
| 4 | ¿Cuenta bien a caudal bajo (0,25 GPM)? | La fuga lenta de §6.7 se ve a caudal bajo | DAE-4 |

## Pruebas

### DAE-1 · Etiqueta y hoja del medidor (sin agua, sin banco)
1. En la mesa: leer en la etiqueta o la hoja del DAE los **galones por pulso** y si la salida es
   un reed de 2 hilos. Qué debes ver: un número (p. ej. «1 gal/pulse») y el color de cada hilo.
   Además, la tensión y la corriente máximas del reed: para el optoacoplador a 12 V de la villa
   (FSD 0.8.25, C-HW-32) tiene que aguantar ≥ 15 V y ≥ 15 mA.
2. Mandarme una foto de la etiqueta. El valor de la casa va en `casa.yaml` (decisión de Rafael);
   el repo público solo trae el ejemplo genérico.

### DAE-2 · Cableado al banco (físico, una vez)
Nota (FSD 0.8.25, P42): en la villa el medidor llega al GPIO18 por un optoacoplador a 12 V
(C-HW-32, C-HW-35). Esta caracterización del reed (DAE-2…4) usa el montaje directo con cable corto,
que mide el mismo cierre del reed: el opto solo agrega < 5 ms. La prueba con el opto y el cable real
es TC-MED-B2.
Acondicionamiento de C-HW-32 en el protoboard, junto al **ES32-A (SLOT2, nodo-agua)**:
1. Hilo 1 del reed → **GND** del protoboard.
2. Hilo 2 del reed → resistencia de **1 kΩ** → columna libre del protoboard («línea DAE»).
3. Línea DAE → **10 kΩ** a **3V3**; **100 nF** de la línea DAE a GND.
4. Línea DAE → **GPIO18** de la ES32-A (SLOT2).
5. Línea DAE → **BCM 6** de la placa de bornes de la Pi (solo lee; no lleva pull).
6. Si el CD4066 del generador de pulsos (CR-TB-27) ya está en GPIO18, dejarlo: abierto no carga la línea.

Qué debes ver: con el reed en reposo, la línea DAE en ≈ 3,3 V con el multímetro.

### DAE-3 · Caudal alto con volumen conocido (banco + agua)
Montaje: medidor **horizontal, esfera hacia arriba** (C-HW-33), entre una llave y una manguera que
cae en una cubeta con la marca de **5 galones**.
1. Laptop: `scripts/bench/protoboard.sh dae --segundos 180 --galones 5 --caudal "llave abierta"`
2. Cuando el registro diga «abre la llave AHORA»: abrir la llave a tope.
3. Al llegar el agua a la marca de 5 gal: cerrar la llave (antes de que acabe la captura).

Pasa si: (a) `pulsos` del nodo = pulsos de la regla de FR-MED-01 sobre la traza, exactos;
(b) cierre y apertura más cortos ≥ 50 ms (aviso si < 100 ms);
(c) galones_por_pulso medido = el de la etiqueta ± 5 % (medidor ±1,5 % + error de la marca).
Si (b) falla: **parar**; es un cambio de P29/FR-MED-01 y lo decide Rafael.

### DAE-4 · Caudal bajo (banco + agua)
Igual que DAE-3 con la llave casi cerrada (chorro fino, ≈ 0,3 GPM: 1 galón en ~3 min).
1. Laptop: `scripts/bench/protoboard.sh dae --segundos 600 --galones 2 --caudal "chorro fino"`
2. Abrir la llave al aviso; cerrarla al llegar a la marca de 2 gal.

Pasa si (a) y (b) como en DAE-3 y ningún pulso de más por rebotes lentos.

### DAE-5 · Regresión con el simulador (sin agua)
TC-MED-A4…A7 siguen con el generador de pulsos (CR-TB-27): el medidor real no los reemplaza.

## Evidencia
`test-results/protoboard/<hora>-dae-<commit>.log` y `…-flancos.txt` (cada flanco con su ms); van
directo a main (regla 3.1). Propuesta de IDs para el plan: DAE-3 = TC-MED-A13, DAE-4 = TC-MED-A14
(en `fsd_pending` hasta la próxima ronda del FSD).
