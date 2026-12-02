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

1. **Pull-up del I²C, sin la Pi.** Alimentar solo el módulo a 5 V (VCC–GND). Medir SDA y SCL a
   GND con el bus suelto.
   - ≈ 3,3 V: se puede conectar al I²C de la Pi.
   - ≈ 5 V: **no se conecta** a la Pi sin un adaptador de nivel o sin quitar esas resistencias.
     Anotar su valor (SDA–VCC y SCL–VCC, sin alimentar).
2. **Alimentación del chip a 5 V:** VDD = 5,0 V ± 0,25 V. Con VREF = VDD, cada canal da 0–5 V.
3. **Dirección.** La de fábrica es 0x60; la lee HARNESS al montar la CR-TB-20. Si choca con
   otra pieza del bus, se anota.
4. **Salidas, sin carga.** Con la API de HARNESS: cada canal a 0,5 / 2,5 / 4,5 V, con un error de
   ± 50 mV o menos. Sin la API no se mide: no se improvisa código en la Pi.
5. **Regla de la ficha:** ninguna salida va directa a una entrada de 3,3 V. La de presión va al
   divisor del nodo. La de A3 pasa por el MCP6002 (§2). La de Vbat va a la entrada
   equivalente por un divisor.

**Libera** (con la API de HARNESS): `bench-tensiones` → JRN-01.7, JRN-01.8 (presión, Vbat).
Con §2 además: `bench-vref-lazos` → TC-SON-A4, TC-SON-A5.

**Lo que avisó HARNESS el 2026-12-02 (información, no acuerdo):**
- El código de CR-TB-20 está en el PR #1 del fork (rama `villa-3-cr-tb-20`), sin fusionar ni
  instalar; eso lo decide el propietario.
- La API: `GET /api/dac/status`, `POST /api/dac/set {"channel":0-3,"volts":x}` y
  `POST /api/dac/reset`. La capacidad se llama `bench-dac`.
- La conversión de bar y Vbat a voltios va en `tests/bench/estimulos.py`, no en el fork.
- Cada canal lleva un `max_v` en `/etc/rfc2217/dac.json`. En el ejemplo, los canales 1 y 2
  tienen 3,3 V de máximo, y el canal 2 es la referencia de los lazos, por el seguidor. Eso
  cubre el tope del §2.3.
- El DAC no puede ir en el bus 1 en 0x60, porque choca con el Si5351. El ejemplo usa el bus 3
  (i2c-gpio). Elegir el bus es decisión del propietario, y las pull-up del paso 1 se miden
  contra ese bus.

## 2. Op-amp MCP6002 (seguidor del canal A3, alimentado a 3,3 V)

1. **Alimentación:** pin 8 = 3,3 V y pin 4 = GND. Medir 3,3 V ± 0,1 V en el pin 8.
2. **Montaje del seguidor:** pin 1 (OUT A) unido al pin 2 (IN A−); el pin 3 (IN A+) recibe el
   canal A3 del DAC.
3. **Ojo con la entrada:** a 3,3 V, el MCP6002 no admite más de VDD + 0,3 V (3,6 V) en la
   entrada, y el DAC puede dar 5 V. Hay dos defensas:
   - una resistencia de 10 kΩ en serie en el pin 3;
   - un tope en el canal A3 de la API de CR-TB-20, ≤ 3,3 V.
   La decisión es del PM (PREGUNTAS del informe del 2026-12-02).
4. **Sin carga:** entrada 2,5 V → salida 2,5 V ± 20 mV; entrada 3,3 V → salida ≥ 3,25 V.
5. **Con la carga de los 8 lazos** (≈ 1,3 kΩ equivalente, ≈ 2,6 mA): con 3,3 V en la entrada,
   la salida tiene que quedar en 3,0–3,6 V, la ventana válida de FR-SON-04. Con 2,5 V,
   en 2,5 V ± 50 mV. Si cae fuera, se anota y se lleva al PM antes de seguir.

**Libera:** `bench-vref-lazos` (TC-SON-A4, TC-SON-A5), junto con §1.

## 3. Interruptor analógico 4066 a 5 V (CR-TB-16/17/18: lazos, finales, flotador, red, botón)

Ojo con el modelo: el PM habla de **CD4066B** y la lista de compras de **CD74HC4066E**. Se
anota el que llegue: los dos sirven a 5 V, pero tienen umbrales y Ron distintos.

1. **Alimentación:** VDD (pin 14) = 5,0 V y VSS (pin 7) = GND.
2. **Umbral de control a 5 V:** VIH ≈ 3,5 V en los dos modelos.
   - Si el MCP23017 que los maneja va a 3,3 V, su nivel alto (3,3 V) **no llega**.
   - Hay que alimentar el MCP23017 a 5 V, con el mismo cuidado de las pull-up del I²C del §1,
     o poner un adaptador de nivel. Se mide antes de cablear.
3. **Ron:** control a 5 V, medir la resistencia entre los dos extremos de un canal:
   - HC4066 ≈ 50–100 Ω; CD4066B ≈ 100–500 Ω.
   - El lazo de 10 kΩ lo tolera, pero se anota, porque cambia un poco la fracción de
     `mojada` y `seca`.
4. **Abierto:** control a 0 V, > 10 MΩ entre los extremos.
5. **Señal:** ninguna señal conmutada puede pasar de VDD ni bajar de VSS.

**Libera:**
- `bench-lazos-fuga` → JRN-01.4, 01.5, 01.6, JRN-02.0, 02.1, 02.2, JRN-03.3, TC-PUB-A3,
  TC-PER-A5, TC-SEC-A2, TC-SON-A5;
- `bench-finales-valvula` → JRN-01.4–01.6, JRN-02.0–02.2, TC-ORD-A5, TC-ORD-A7, TC-PER-A5,
  TC-SON-A5, TC-MED-A5;
- `bench-entradas-digitales` → JRN-01.4–01.8, TC-SEC-A2, TC-SON-A5.

## 4. Zumbador

Ojo con la polaridad. El firmware lo maneja **activo en alto**: GPIO15 = 1 suena
(`components/es/es_hw.c`). El FSD no fija la polaridad.

1. Alimentar el módulo a 3,3 V. Medir con la entrada a GND, a 3,3 V y al aire.
2. **Si suena con la entrada en alto:** sirve tal cual.
3. **Si es activo en bajo** (suena con la entrada a GND):
   - con el firmware actual sonaría todo el tiempo, también en el arranque (GPIO en 0);
   - **no se monta así**: se lleva al PM (PREGUNTAS del informe del 2026-12-02).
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

Ojo con la tolerancia: C-HW-27 pide **150 Ω ± 0,1 %**, y el PM habla de una de 1 %. Una de 1 %
no cumple la restricción.

1. Medir cada resistencia a 4 hilos, o con el multímetro en su mejor escala, restando la
   resistencia de las puntas en corto.
2. **Se acepta** si mide 149,85–150,15 Ω (± 0,1 %). Una de 1 % que mida dentro de esa ventana
   se puede usar; se anota el valor medido.
3. Con 20 mA (CR-TB-19, GP8302), la caída tiene que ser 3,00 V ± 3 mV; con 4 mA, 0,600 V.

**Libera** (con CR-TB-19): `bench-fuente-4-20ma` → JRN-01.7 y las lecturas de nivel de JRN-01.x.

## Orden recomendado

1. Relé (§5) y zumbador (§4): son sueltos y se ven a simple vista.
2. Shunt (§6).
3. DAC (§1) y op-amp (§2), juntos: CR-TB-20 con la API de HARNESS.
4. 4066 (§3) con los MCP23017: CR-TB-16/17/18, la que más pruebas libera.

Al cerrar cada pieza se cambia su capacidad a `yes` en el plan. Las pruebas en xfail pasan a
correr solas, y un XPASS avisa de lo que ya funciona.
