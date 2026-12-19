# Lista de comprobación de llegada de las piezas del banco

Qué medir en cada pieza **antes de conectarla** y qué pruebas del banco quedan listas
cuando su capacidad pasa a `yes` en `testing/test-plan.yaml`. Decisión del PM, 2026-12-02.

Las medidas se hacen con el multímetro y una fuente de 3,3 V / 5 V. Hasta que la pieza
pase su comprobación, no se conecta ni a la Pi ni al DUT. La parte del fork del banco (la API
de CR-TB-20 y las demás) es de HARNESS; este repo no toca el fork. Cada resultado se anota
en la capacidad, con su observación y la fecha.

Masa común con la Pi y el DUT. Todo es de baja tensión (≤ 24 V) y nada va a 120/240 V en el
banco (lista de compras, Notas).

## 1. DAC MCP4728 genérico (CR-TB-20: presión, Vbat y A3)

El comprado es **genérico**, no el Adafruit 4470: no se da por hecho el adaptador de nivel.

1. **Tramo de 5 V (decidido el 2026-12-02).** El MCP4728 va en el **bus 1** (I²C de hardware),
   detrás del convertidor de nivel HiLetgo (ya comprado), en el tramo de 5 V junto con los 2
   MCP23017 que manejan los 4066 (§3). La Pi y el MCP23017 que lee las salidas del DUT
   (CR-TB-22) se quedan en el lado de 3,3 V.
   - Medir las pull-up del módulo (SDA–VCC y SCL–VCC, sin alimentar) y anotarlas; en el tramo
     de 5 V pueden quedarse.
   - Antes de conectar la Pi: con el tramo de 5 V alimentado y la Pi suelta, SDA y SCL del lado
     LV del HiLetgo tienen que estar en ≈ 3,3 V, **nunca** en 5 V.
2. **Alimentación del chip a 5 V:** VDD = 5,0 V ± 0,25 V. Medir el 5 V real y anotarlo en
   `vdd_v` de `dac.json`: el canal de presión (0–5 V) usa VDD como referencia. Los canales que
   van a circuitos de 3,3 V usan la referencia interna de 4,096 V.
3. **Direcciones** (mapa del bus 1 aprobado por el propietario el 2026-12-02; `docs/fork-villa.md`
   del fork). En el tramo de 5 V: MCP4728 en 0x60 (la de fábrica); MCP23017 de los 4066 en 0x20
   (lazos 1–4, 12 interruptores), 0x21 (lazos 5–8, 12) y 0x23 (los otros 7: forzar y cortar de
   los finales, flotador, red y botón). En el lado de 3,3 V: el MCP23017 de CR-TB-22 en 0x22. Son
   31 interruptores y 4 MCP23017; el 5.º queda de repuesto. Al montar se puentean A0–A2 así, y
   se comprueba con `i2cdetect -y 1`.
4. **Salidas, sin carga.** Con la API de HARNESS: cada canal a 0,5 / 2,5 / 4,5 V, con un error de
   ± 50 mV o menos. Sin la API no se mide: no se improvisa código en la Pi.
5. **Regla de la ficha:** ninguna salida va directa a una entrada de 3,3 V. La de presión va al
   divisor del nodo. La de A3 pasa por el MCP6002 (§2). La de Vbat va directa a A2
   del 0x4A, sin pasar por el divisor ÷6 del nodo (Vbat/6, referencia interna, tope de 3,3 V).

**Libera** (con la API de HARNESS): `bench-tensiones` → JRN-01.7, JRN-01.8 (presión, Vbat).
Con §2 además: `bench-vref-lazos` → TC-SON-A4, TC-SON-A5.

**Lo que avisó HARNESS el 2026-12-02 (información, no acuerdo):**
- El código de CR-TB-20 está en el PR #1 del fork (rama `villa-3-cr-tb-20`), sin fusionar ni
  instalar; eso lo decide el propietario.
- La API: `GET /api/dac/status`, `POST /api/dac/set {"channel":0-3,"volts":x}` y
  `POST /api/dac/reset`. La capacidad se llama `bench-dac`.
- La conversión de psi y Vbat a voltios va en `tests/bench/estimulos.py`, no en el fork.
- Cada canal lleva un `max_v` en `/etc/rfc2217/dac.json`. En el ejemplo, los canales 1 y 2
  tienen 3,3 V de máximo, y el canal 2 es la referencia de los lazos, por el seguidor. Eso
  cubre el tope del §2.3.
- HARNESS avisó primero de un choque con el Si5351 en 0x60. **Decidido:** no hay Si5351 en el
  banco, así que el DAC va en el bus 1, detrás del HiLetgo; nada de bus 3 ni de overlay. Al
  instalar se pone `"si5351": {"enabled": false}` en `signalgen.json`. HARNESS ajusta su
  guarda y Rafael autorizó fusionar el PR #1 del fork; la instalación en la Pi espera al DAC, y
  `estimulos.py` se cambia cuando esté instalada.

## 2. Op-amp MCP6002 (seguidor del canal A3, alimentado a 3,3 V)

1. **Alimentación:** pin 8 = 3,3 V y pin 4 = GND. Medir 3,3 V ± 0,1 V en el pin 8.
2. **Montaje del seguidor:** pin 1 (OUT A) unido al pin 2 (IN A−); el pin 3 (IN A+) recibe el
   canal A3 del DAC.
3. **Ojo con la entrada:** a 3,3 V, el MCP6002 no admite más de VDD + 0,3 V (3,6 V) en la
   entrada, y el DAC puede dar 5 V. Van **las dos defensas** (decidido el 2026-12-02):
   - una resistencia de 10 kΩ en serie en el pin 3;
   - el tope del canal de A3 en la API de CR-TB-20 (`max_v` ≤ 3,3 V).
   Se comprueba pidiendo 5 V a ese canal por la API: tiene que rechazarlo.
4. **Sin carga:** entrada 2,5 V → salida 2,5 V ± 20 mV; entrada 3,3 V → salida ≥ 3,25 V.
5. **Con la carga de los 8 lazos** (≈ 1,3 kΩ equivalente, ≈ 2,6 mA): con 3,3 V en la entrada,
   la salida tiene que quedar en 3,0–3,6 V, la ventana válida de FR-SON-04. Con 2,5 V,
   en 2,5 V ± 50 mV. Si cae fuera, se anota y se lleva al PM antes de seguir.

**Diagrama** (MCP6002, DIP-8, vista de arriba; la muesca a la izquierda):

```
              +---U---+
   OUT A  1 --|       |-- 8  VDD = 3,3 V (lado de 3,3 V de la Pi)
   IN A-  2 --|MCP6002|-- 7  OUT B  (sin usar)
   IN A+  3 --|       |-- 6  IN B-  → unir al 7
   VSS    4 --|       |-- 5  IN B+  → a GND (la mitad B, en reposo)
              +-------+

   DAC canal 2 del dac.json ──[10 kΩ]── pin 3        pin 1 ── pin 2 (seguidor)
   pin 1 ──────────────────────────────────────────→ referencia de los lazos (A3 del 0x4A)
   pin 4 ── GND común (Pi, DAC y nodo)    100 nF entre pin 8 y pin 4, junto al chip
```

**Orden de montaje** (con todo apagado):
1. Chip en la protoboard, la muesca a la izquierda. 100 nF entre los pines 8 y 4.
2. Pin 8 a 3,3 V y pin 4 a GND (paso 1 de arriba).
3. Puente del pin 1 al pin 2. Mitad B en reposo: pin 5 a GND y pin 6 al pin 7 (sin esto, la
   mitad libre puede oscilar y calentar el chip).
4. Resistencia de 10 kΩ desde la salida del MCP4728 que el `dac.json` asigna al canal 2 (VOUT C
   si HARNESS sigue el orden 0 = A, 1 = B, 2 = C; confirmarlo en el `dac.json`) hasta el pin 3.
5. Pin 1 al punto de referencia de los lazos (el que antes iba a 3,3 V fijo).
6. Encender. Antes de nada, por la API: `GET /api/dac/status` debe mostrar el canal 2 con
   `max_v` ≤ 3,3 V.

**En el banco (hecho el 2026-12-04):** el fork tiene el canal 2 con `label` «vref lazos» y
`max_v` 3,3 V; `POST /api/dac/set` con 5 V en ese canal da 400 sin escribir (fork PR #7, revisión
S6 y arreglos en el PR #10). Instalado en la Pi con el build `3dded9e`, **desactivado**
(`/etc/rfc2217/dac.json` con `"enabled": false`). El Si5351 del generador queda apagado por
defecto, así que el DAC puede ir en el bus 1 en 0x60. Al montar: Rafael activa el JSON con el
bloque de activación y se corre la prueba de montaje en el momento.

**Prueba lista** (sin lecturas a ojo): `tests/bench/test_montaje.py::test_montaje_mcp6002_seguidor`.
Usa la ventana de FR-SON-04 del nodo (falla bajo 3,0 V) como comparador. PASS si se cumplen las
cuatro cosas:
- el tope es ≤ 3,3 V y el banco rechaza 5 V;
- con 3,3 V y los 8 lazos, ningún `falla_vref` en 60 s;
- bajando la entrada de 10 en 10 mV desde 3,10 V, la falla salta con la entrada en 3,0 V ± 50 mV
  (es el desvío del seguidor con carga);
- al volver a 3,3 V aparece «son: vref sin falla» y no hay reinicio.

Dura unos 6 min. Queda en xfail hasta que `bench-vref-lazos`, `bench-lazos-fuga` y
`nodo-io-montaje` pasen a `yes`. Los pasos 4 y 5 de arriba (± 20 mV sin carga) quedan cubiertos
por el barrido con carga, que es el caso más exigente.

**Libera:** `bench-vref-lazos` (TC-SON-A4, TC-SON-A5), junto con §1.

## 3. Interruptor analógico 4066 a 5 V (CR-TB-16/17/18: lazos, finales, flotador, red, botón)

El que llega es el **CD4066BE** (VANXY ×20).

1. **Alimentación:** VDD (pin 14) = 5,0 V y VSS (pin 7) = GND.
2. **Umbral de control a 5 V:** VIH ≈ 3,5 V; un alto de 3,3 V **no llega**. Por eso los 2
   MCP23017 que los manejan van a 5 V, en el tramo de 5 V del §1. Comprobar que sus salidas
   dan ≥ 4,5 V en alto antes de cablear los 4066.
3. **Ron:** control a 5 V, medir la resistencia entre los dos extremos de un canal:
   - CD4066B: ≈ 100–500 Ω a 5 V (típica 125–270 Ω). El lazo de 10 kΩ lo tolera, pero se anota,
     porque cambia un poco la fracción de `mojada` y `seca`.
   - **En «corto», medirla en cada canal de corto** (pedido del PM, 2026-12-02): una Ron de
     500 Ω da una fracción de 0,048, pegada al borde de 0,05 de P4; con la típica queda en
     0,013–0,026. Un canal que dé > 0,04 se cambia por otro 4066 antes de montarlo.
4. **«Mojada» (FR-SON-01, 3 kΩ):** HARNESS pone 4,3 kΩ ± 1 % en paralelo con la de fin de línea
   de 10 kΩ, y eso da 3,0 kΩ y una fracción de 0,23. Con una Ron de 500 Ω queda en ≈ 0,245;
   las dos dentro de (0,05–0,40].
5. **Pull-down de las líneas de control** (requisito de la placa del propietario, 2026-12-02;
   `docs/fork-villa.md`, PR #6 del fork): una resistencia de 10 kΩ a GND en cada entrada de
   control de los CD4066, junto al chip: **32 resistencias** (31 + el medidor de CR-TB-27, 0x23 pin 7), del kit de 600 que llega el
   **14-dic**. Así, hasta que arranca el portal, todos los interruptores quedan apagados (lazos
   en abierta, finales en cortado, entradas en abierto) en vez de flotando. Carga en cada pin
   del MCP23017: 0,5 mA a 5 V. Comprobar con la Pi apagada: cada línea de control a ≈ 0 V.

   **Montaje con SIP-9 de 10 kΩ** (red de 8 resistencias con un común). Hacen falta 4 SIP-9, que
   dan 32 posiciones, todas en uso (la que era de repuesto es la del medidor):
   - **Pin 1 del SIP-9** (marcado con un punto) es el común y va a **GND**. Los pines 2–9 van,
     cada uno, a una entrada de control. Si se monta al revés, el común queda en una línea y
     las otras 7 quedan sin pull-down: el comprobador lo detecta.
   - Entradas de control del CD4066B (DIP-14): interruptor 1 en el pin 13, 2 en el pin 5, 3 en
     el pin 6 y 4 en el pin 12.
   - **Un SIP-9 por cada dos 4066**, pegado a ellos. Orden propuesto, si el cableado sigue el
     orden de los pines de los MCP23017 del `stim.json` (si no, se anota el real en esta tabla):

     | SIP-9 | 4066 | Líneas (`stim.json` del fork) |
     |---|---|---|
     | 1 | 1 y 2 | 0x20 GPA0–GPA7: lazos 1–2 (serie, mojada, corto), lazo 3 serie y mojada |
     | 2 | 3 y 4 | 0x20 GPB0–GPB3 (lazo 3 corto, lazo 4) y 0x21 GPA0–GPA3 (lazo 5, lazo 6 serie) |
     | 3 | 5 y 6 | 0x21 GPA4–GPB3: lazo 6 mojada y corto, lazos 7–8 |
     | 4 | 7 y 8 | 0x23 GPA0–GPA7: finales (corte y forzado), flotador, red, botón y medidor (GPA7, CR-TB-27) |

   - Antes de alimentar: con un óhmetro, cada control a GND ≈ 10 kΩ. Es una ayuda del montaje,
     no el resultado.

   **Prueba lista (sin multímetro):** `scripts/bench/pulldown_4066.py /etc/rfc2217/stim.json`
   corre en la Pi con el portal parado y el DUT apagado o desconectado. La Pi es de HARNESS: lo
   corre HARNESS o el propietario.
   - Activa el pull-up interno del MCP23017 en cada una de las 32 líneas y la lee. Con la
     pull-down queda en ≈ 0,75 V y lee 0 (ok); sin ella, lee 1 (FALTA, con el nombre de la línea).
   - Con la pull-down presente no mueve ningún interruptor. En una línea sin ella, el pull-up
     de la medida la cierra unos ms (por eso el DUT apagado), y al terminar la deja como salida
     en 0, con el interruptor abierto, en vez de flotando. No toca nada si el portal sigue en
     marcha. Deja el pull-up como estaba. Un MCP23017 que no responde da «NO SE MIDE» (salida 2).
   - **PASS:** «32/32 pull-down presentes» y salida 0.
   - Si las 32 dan 1, no es concluyente: falta el común a GND, o el pull-up del chip está en su
     máximo (115 µA × 10 kΩ = 1,15 V, por encima de 1,0 V). Se revisa el común y se repite.
   - Prueba de host con bus simulado en la CI: `tests/host/test_pulldown_4066.py`.
6. **Abierto:** control a 0 V, > 10 MΩ entre los extremos.
7. **Señal:** ninguna señal conmutada puede pasar de VDD ni bajar de VSS.

**Libera:**
- `bench-lazos-fuga` → JRN-01.4, 01.5, 01.6, JRN-02.0, 02.1, 02.2, JRN-03.3, TC-PUB-A3,
  TC-PER-A5, TC-SEC-A2, TC-SON-A5;
- `bench-finales-valvula` → JRN-01.4–01.6, JRN-02.0–02.2, TC-ORD-A5, TC-ORD-A7, TC-PER-A5,
  TC-SON-A5, TC-MED-A5;
- `bench-entradas-digitales` → JRN-01.4–01.8, TC-SEC-A2, TC-SON-A5.

## 4. Zumbador

El FSD 0.8.17 lo fija **activo en alto**: GPIO15 = 1 suena, y arranca callado. El firmware ya
lo hace así (`components/es/es_hw.c`).

1. Alimentar el módulo a 3,3 V. Medir con la entrada a GND, a 3,3 V y al aire.
2. **Si suena con la entrada en alto:** sirve tal cual.
3. **Si es activo en bajo** (suena con la entrada a GND):
   se invierte con un **transistor NPN** (decidido el 2026-12-02): GPIO15 a la base por
   ≈ 4,7 kΩ, emisor a GND, colector a la entrada del módulo (con su pull-up). Comprobar: GPIO
   en 0 o al aire, callado; GPIO a 3,3 V, suena.
4. **Corriente de la entrada** con la entrada en alto: ≤ 10 mA, para no forzar el GPIO.

**Libera** (con `nodo-io-montaje` y CR-TB-22, que lee la salida): TC-LOC-A3 y los pitidos de
JRN-01.x.

## 5. Relé de 12 V con disparo a 3,3 V (permiso de la bomba, C-HW-23)

El FSD fija: **GPIO14 alto = relé energizado = permiso cortado**. El contacto NC alimenta el
contactor.

1. **Puente de disparo** en **H** (high level trigger). En L, el relé se energizaría con el GPIO
   en 0 y cortaría la bomba en cada arranque.
2. **Alimentación:** bobina a 12 V (DC+ / DC−). Si tiene JD-VCC, anotar el puente.
3. **Disparo:** con la entrada a 3,3 V, el relé conmuta (clic, y el LED del módulo prende).
   Con la entrada a 0 V o al aire, no conmuta.
4. **Corriente de la entrada** a 3,3 V: ≤ 10 mA.
5. **Contactos:** sin energizar, NC–COM < 1 Ω y NO–COM abierto; energizado, al revés.

**Libera** (con CR-TB-22): el relé en JRN-01.7 y TC-CIC-A2, además de TC-ORD-A5 y TC-PER-A5.

## 6. Shunt de 150 Ω (nivel 4–20 mA, C-HW-27)

Llegaron resistencias de 150 Ω al **1 %** (Innfeeltech ×100, más las del kit). C-HW-27 pasó a
**± 1 %** en el FSD 0.8.17 (robustez, no precisión).

1. Medir cada resistencia a 4 hilos, o con el multímetro en su mejor escala, restando la
   resistencia de las puntas en corto.
2. **Escoger, de las 100, la que mida más cerca de 150 Ω**; tiene que quedar en 148,5–151,5 Ω
   (± 1 %). Se anota su valor y se aparta otra cercana de repuesto.
3. Con 20 mA (CR-TB-19, GP8302), la caída tiene que ser 20 mA × R medida ± 10 mV; con 4 mA,
   4 mA × R medida.

**Libera** (con CR-TB-19): `bench-fuente-4-20ma` → JRN-01.7 y las lecturas de nivel de JRN-01.x.

## 7. Medidor AS200U-75P (testigo, FR-MED) y generador de pulsos (CR-TB-27)

El medidor da **1 pulso por galón** con un contacto seco (reed). En el banco no pasa agua: los
pulsos los da CR-TB-27, instalado en la Pi el 2026-12-04 (fork PR #8, build `3dded9e`) y
**desactivado** hasta el montaje. El medidor real se prueba en la
instalación, con la cubeta de C-INS-03.

1. **Cableado del medidor real** (en la casa; FSD 0.8.25, C-HW-32 y C-HW-35): los dos hilos del
   contacto van al optoacoplador a 12 V del nodo, uno al borne «12 V al cable» y otro al LED del
   opto (montaje de `testing/fichas-piezas-en-camino.md` §1b); la salida del opto va a GPIO18 con su
   pull-up de 10 kΩ. Sin polaridad: es un contacto seco. Comprobar con el portal: un giro lento del
   dial suma 1 pulso por galón.
2. **Lo que da CR-TB-27** (hecho en el fork; la API es la propuesta, sin cambios, y está en
   `tests/bench/estimulos.py::pulsos`):
   - un contacto a GND en GPIO18 del DUT, aislado de la Pi: un canal CD4066 en el expansor 0x23,
     pin 7 (entrada `medidor` del `stim.json`, confirmado por el propietario el 2026-12-04);
   - cierres de 3 a 1000 ms, con precisión de **± 2 ms**, para poder separar 40 ms de 60 ms
     alrededor del umbral de 50 ms;
   - rebotes programables de 2 a 5 ms en cada flanco, y trenes de hasta 1000 cierres.
   - el control del CD4066 a 5 V necesita ≥ 3,5 V: lo da el MCP23017 del lado de 5 V, no un GPIO
     de la Pi;
   - el banco mide el error de cada flanco y lo devuelve en `GET /api/stim/meter`
     (`max_error_ms`, `late` = flancos con más de 2 ms de retraso). Una prueba que cuente cerca
     del umbral de 50 ms tiene que exigir `late == 0`; si no, el fallo es del banco, no del nodo.
3. **Pruebas listas** (en xfail hasta que `bench-pulsos-medidor` pase a `yes`), con su PASS en
   el plan:
   - TC-MED-A4: 1000 cierres con rebotes y el Wi-Fi caído a la mitad → 1000 exactos; persistencia
     tras `reiniciar` y tras un corte.
   - TC-MED-A5: caudal 600 gal/h ± 5 % y 5 ± 1 publicaciones en 5 min; el medidor no mueve la válvula.
   - TC-MED-A6: el aviso de consumo con la casa cerrada sale de la cola cuando vuelve el broker.
   - TC-MED-A7: órdenes inválidas rechazadas.
   - TC-MED-A8: aviso de consumo diario.
   - **TC-MED-A12 (nueva):** umbral de 50 ms (60 ms cuenta, 40 ms no) y 5 rebotes de 3 ms,
     contados en el banco.

**Libera:** `bench-pulsos-medidor` → TC-MED-A4–A8 y A12.

## Orden recomendado

1. Relé (§5) y zumbador (§4): son sueltos y se ven a simple vista.
2. Shunt (§6).
3. DAC (§1) y op-amp (§2), juntos: CR-TB-20 con la API de HARNESS.
4. 4066 (§3) con los MCP23017: CR-TB-16/17/18, la que más pruebas libera.

Al montar cada pieza, su JSON se activa en la Pi con los bloques de `activacion-banco.md` y se
corre su prueba de montaje en el momento. Al cerrar cada pieza se cambia su capacidad a `yes` en el plan. Las pruebas en xfail pasan a
correr solas, y un XPASS avisa de lo que ya funciona.
