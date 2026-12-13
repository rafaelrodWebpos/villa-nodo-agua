# Fichas de las piezas en camino (nodo-agua)

Preparadas el 13-dic-2026 para hacer el paso físico el mismo día en que llegue cada pieza. **Son solo documentación:**
ningún paso de cable se da sin que la sesión lo confirme ese día contra la tabla de cableado del banco (repo privado,
`09-programacion/banco-cableado-nodo-agua.md`) y una foto si hace falta (regla §4.9).

Fuentes:
- Pines: `components/es/include/es.h` (C-HW-30, placa v1).
- Requisitos: FSD §2.2 (C-HW-25, C-HW-27, C-HW-31) y §3.1 (CR-TB-18, CR-TB-19 y CR-TB-21).
- Largos: catálogo de nodos, «Largo máximo de cable por tipo de señal» (Rafael, 13-dic).
- Qué piezas son: «En camino» del inventario y el registro de compras.

La posición de los pines en la ES32 se cuenta desde el pin **G** del borde que termina junto al USB-C. Ese borde tiene
serigrafía, de G hacia el otro extremo: G · 5V · 14 · 13 · 12 · 11 · 10 · 9 · 46 · 3 · 8 · 18 · 17 · 16 · 15 · 7 · 6 ·
5 · 4 · RST · 3V3 · 3V3.

---

## 1. Flotador ES7510 (nivel mínimo de la cisterna)

| Dato | Valor |
|---|---|
| Pin | **GPIO 10** de la ES32-A, **7.º desde G**. Hoy llega ahí el cable **verde**, que viene de IO26 de la Pi (simulación CR-TB-18) |
| Cómo se lee | Contacto a GND con la pull-up interna: **cerrado = hay agua**; abierto o cable cortado = sin agua, el lado seguro (FSD §2.2, GPIO 10) |
| Cable y largo | Señal de GPIO directo de 3,3 V: **~3 m como máximo, dentro del mismo cuarto** (catálogo). En la villa, la cisterna queda a 6–10 m del nodo (catálogo, fila 4–20 mA): **ahí no alcanza con un GPIO directo**. Ver la nota de abajo |
| En el banco | Cable de fábrica del flotador. Un hilo a GPIO 10 y el otro a la línea − del protoboard (GND común con la ES32-A por el negro) |

**Antes de conectarlo** (con el tester, sin la ES32):
- Mide continuidad entre los dos hilos con el flotador **arriba** (flotando) y **abajo** (colgando).
- Tiene que dar **cerrado arriba** y **abierto abajo**.
- Si da al revés y el flotador se puede invertir (muchos cambian de NA a NC al voltear el contrapeso o el cuerpo), se invierte. Si no se puede, **no se conecta**: el firmware leería «agua» con la cisterna vacía.

**Qué debe ver Rafael al conectarlo:**
- Flotador arriba: el estado del flotador en MQTT y HA es «agua», y en la consola `flotador=ok:agua` en la autoprueba siguiente.
- Flotador abajo o un hilo suelto: «sin agua», y en ≤ 1 s el permiso de la bomba se corta (B02, FR-BOM-04): el relé pasa a 1 (IO25 = hi).

**Prueba de banco que lo valida:**
- **TC-FLO-B1** (banco con el sensor real, §4.10; código en `tests/bench/test_piezas_reales.py`, en xfail hasta poner `flotador-real` en `yes`): las tres posiciones (arriba, abajo y un hilo suelto) dan agua, sin agua y sin agua. La lectura sale de MQTT y de la consola; el operador mueve el flotador cuando el panel se lo pide.
- Después, las filas que hoy simulan el flotador con IO26 (JRN-01.4 a JRN-01.8, TC-SON-A5 y TC-SEC-A2) siguen con IO26. El flotador real no las sustituye.

**Para la villa: optoacoplador a 12 V (decidido en el FSD 0.8.24, P38 y C-HW-34).** Con 6–10 m hasta la cisterna
no alcanza un GPIO directo: el flotador cierra los 12 V del nodo hacia el LED de un optoacoplador, y la salida del opto
va al GPIO 10. **Las piezas no se compran ahora: se compran cerca de instalar la cisterna (2027)** (Rafael, 13-dic-2026).
El banco sigue con el flotador directo al GPIO 10 (TC-FLO-B1) hasta entonces.

| Pieza (C-HW-34 y C-HW-35; un juego por contacto: flotador, los 2 finales de la válvula y el medidor) | Cant. | En casa (`compartido/inventario-en-casa.md`, 13-dic) | Compra |
|---|---|---|---|
| Cable de 2 hilos, ≥ 10 m (para TC-FLO-B2 en el banco) | 1 | No | Cerca de instalar la cisterna (2027) |
| Optoacoplador PC817 o equivalente | 4 (+1 de repuesto) | No | Cerca de instalar la cisterna (2027) |
| TVS bidireccional SMBJ15CA (≥ 15 V de trabajo; la LiFePO4 carga hasta 14,6 V) | 4 (+1) | No | Cerca de instalar la cisterna (2027) |
| Resistencia 1 kΩ **½ W** (del lado de 12 V, antes del cable) | 4 (+1) | No: el kit de 1 kΩ es de ¼ W, no sirve aquí | Cerca de instalar la cisterna (2027) |
| Diodo en antiparalelo con el LED del opto (tipo 1N4148) | 4 (+1) | No | Cerca de instalar la cisterna (2027) |
| Pull-up 10 kΩ a 3,3 V | 4 | Sí (kit de resistencias ¼ W; la del GPIO 18 ya está puesta en el banco) | — |
| Condensador 100 nF a GND junto al nodo | 4 | Sí (5 «104»; reservar 4) | — |

**FSD 0.8.25 (P42, C-HW-35):** todo contacto que sale del gabinete más de 3 m usa este mismo montaje, uno por contacto.
Además del flotador, los **finales de la válvula** (GPIO 6 y 7) y el **medidor DAE** (GPIO 18): por eso las cantidades
de arriba son 4. El firmware no cambia (misma polaridad). Antes de montar el medidor: confirmar en su hoja o etiqueta
que el reed aguanta ≥ 15 V y ≥ 15 mA (C-HW-32; si no, la 1 kΩ de ese opto pasa a 2,2 kΩ). Válvula: sus finales
tienen que ser libres de potencial (ningún hilo compartido con el motor) y van en un cable propio (C-HW-21); si los
dos finales traen un común, los 12 V entran por el común con una sola 1 kΩ ½ W y cada final va a su opto. Pruebas: TC-VAL-B1 y TC-MED-B2 en el banco (§5.4 y §5.5) y
**TC-OPT-F1** en la obra.

Con las piezas hay dos pruebas: **TC-FLO-B2** en el banco (abajo, §1b) y **C-HW-34** en la obra (field), con el cable
de la obra: flotador cerrado = `agua`, abierto y con un hilo suelto = `sin_agua`. El aviso de flotador pegado
(FR-BOM-11) ya está en el firmware y en HA.

### 1b. Montaje del optoacoplador en el banco (TC-FLO-B2; piezas de 2027)

Va en el protoboard, junto a la ES32-A (SLOT2). **Las líneas exactas del protoboard se fijan con una foto el día del
montaje** (regla 4.9): hoy no se sabe cuáles quedarán libres. Esquema (C-HW-34):

| Tramo | De | A | Nota |
|---|---|---|---|
| 12 V | **+** del eliminador Steren ELI-1260 (adaptador jack a bornes, borne rojo) | Resistencia 1 kΩ ½ W | Del lado del nodo, antes del cable |
| TVS | Entre la salida de la 1 kΩ (borne «12 V al cable») y el **−** del eliminador | — | SMBJ15CA, bidireccional: sin polaridad |
| Cable real, hilo 1 | Borne «12 V al cable» | Un hilo del flotador | ≥ 10 m de 2 hilos (comprarlo con las piezas) |
| Cable real, hilo 2 | El otro hilo del flotador | **Pin 1 del PC817** (ánodo, el del punto) | |
| LED del opto | Pin 2 del PC817 (cátodo) | **−** del eliminador | |
| Diodo | Ánodo al pin 2 y cátodo (raya) al pin 1 del PC817 | — | En antiparalelo con el LED |
| Salida | Pin 4 del PC817 (colector) | GPIO 10 de la ES32-A (7.º pin desde G, borde del USB-C) | Quitar antes el cable verde de IO26 |
| Salida | Pin 3 del PC817 (emisor) | GND de la ES32-A (línea − del protoboard) | |
| Pull-up | 10 kΩ del GPIO 10 a 3,3 V de la ES32-A | — | |
| Filtro | 100 nF del GPIO 10 a GND, junto a la ES32-A | — | |
| Tierras | **−** del eliminador | Línea − del protoboard (GND de la ES32-A) | Una sola tierra |

**Antes de conectar la ES32-A** (con el tester): con el flotador arriba, entre los pines 1 y 2 del PC817 hay ~1,1 V
(LED encendido); abajo, 0 V. Corriente del lazo con el flotador arriba: 10–12 mA con el eliminador de 12 V.

**Qué debe ver Rafael:** arriba = `agua` en HA; abajo = `sin_agua` y el permiso de la bomba cortado; un hilo suelto
o el hilo de 12 V tocando GND = `sin_agua`, sin que la ES32-A se reinicie.

---

## 2. SCT-013 (pinza de corriente de la bomba)

| Dato | Valor |
|---|---|
| Pin | **GPIO 4** de la ES32-A (ADC1_CH3), **19.º desde G** (4.º desde el 3V3 del extremo) |
| Qué espera el firmware | **C-HW-25 [Must]:** pinza de **salida en tensión**, tipo **SCT-013-030 (30 A → 1 V RMS)**. El firmware resta la media, así que la señal entra polarizada a media escala |
| Cable y largo | Cable de fábrica de la pinza (~1 m), dentro del tablero. La pinza va en la fase de la bomba |

> **Decidido (Rafael, 13-dic-2026, opción a):** la SCT-013 de **100 A** que viene en camino (SCT-013-000, salida en
> corriente, 100 A → 50 mA) **queda para el nodo de energía** (va con el shunt de 100 A y los INA226). Para el
> nodo-agua **se compra la SCT-013-030** que pide C-HW-25; el FSD no cambia. **La de 100 A no se conecta a ninguna
> ES32 del nodo-agua:** sin su resistencia de carga, un transformador de corriente con el secundario abierto puede dar
> tensiones altas y dañar la entrada. El día que llegue una pinza, leer la etiqueta: solo la que dice **030** sigue
> esta ficha.

**Qué debe ver Rafael (con la SCT-013-030):**
- Sin carga: `corriente_bomba` cerca de 0 A (el ruido aceptable lo fija TC-IO-A7, no esta ficha).
- Con la carga conocida pasada N vueltas por la pinza: N·I medida con el multímetro, ± 1,5 A.

**Prueba que la valida:**
- **TC-IO-A7** (manual, ya escrita: `tests/bench/test_pinza.py`): transformador de 9 V CA, carga conocida y multímetro. CR-TB-21 está retirada: no hay simulador de pinza.
- Después, **JRN-01.7** (corte por seco con 0,8 A de la carga conocida) y TC-CIC-A2.

---

## 3. DAC 4–20 mA Gravity (GP8302) + INA226 (nivel de la cisterna en el banco)

| Dato | Valor |
|---|---|
| Para qué | **CR-TB-19** `bench-fuente-4-20ma`: inyectar 0–25 mA en la entrada de nivel. No es un simulador nuevo: la capacidad está en el FSD §3.1 desde la ronda 0.8. El INA226 mide esa corriente por su cuenta, para no fiarse solo del DAC |
| Dónde entra en el nodo | Entrada de nivel: corriente sobre la **resistencia de 150 Ω ± 1 % (C-HW-27)** y su tensión al **A0 de la azul 0x4A**. Hoy ese A0 lo da el canal A de la roja (MCP4728) como tensión. Con el Gravity, la corriente pasa por el shunt de 150 Ω y el canal A de la roja se desconecta de A0 (dos fuentes en el mismo nodo no) |
| Bus | Gravity e INA226 van en el **I²C de la Pi** (como la roja). El GP8302 y el INA226 tienen su dirección en su hoja; se anota al abrir la caja. **Ojo:** `/api/i2c/health` del fork hoy espera solo 0x60; hay que agregar las dos direcciones a su configuración antes de conectarlas, o saldrá falla |
| Cable y largo | En el banco, todo en el protoboard (< 30 cm, I²C nunca sale de la caja). En la villa, el lazo real de 4–20 mA aguanta cientos de metros a 24 V (C-HW-31) |
| Alimentación del lazo | **Por confirmar con la hoja del GP8302** al abrir la caja: qué tensión necesita el lazo para dar 20 mA sobre 150 Ω (+ el shunt del INA226). No se da el paso sin ese dato |

**Qué debe ver Rafael al conectarlo:**
- El DAC en 4, 12 y 20 mA da `nivel` 0 %, 62,5 % y 100 % (rango de ejemplo 500 cm y altura útil 400 cm, como TC-NIV-A1).
- El INA226 lee lo mismo ± 0,2 mA.
- Con menos de 3,8 mA o más de 20,5 mA (P18, FR-NIV-02), `nivel` pasa a falla. Se prueba con 3,5 y 21 mA.

**Prueba que lo valida:**
- **TC-NIV-B1** (banco; código en `tests/bench/test_piezas_reales.py`, en xfail hasta poner `bench-fuente-4-20ma` en `yes` y rellenar `corriente_nivel` y `corriente_nivel_medida` en `estimulos.py`): rampa de 4 a 20 mA en 5 pasos más 3,5 y 21 mA (los dos fuera de 3,8–20,5 mA). Compara el `nivel` publicado (y la línea A4) con la corriente que mide el INA226; el A0 del 0x4A no se lee por fuera.
- Después, la parte de nivel de **JRN-01.7** y **TB-DIAG-NIV-03** (A-34), que sigue BLOQUEADA hasta que `nivel` publique `ma` (fsd_pending).

---

## 4. MCP23017 ×5 (expansor de E/S por I²C)

| Dato | Valor |
|---|---|
| Uso en el nodo-agua | **Ninguno hoy.** El firmware del nodo-agua no tiene driver para el MCP23017 y no le toca ningún pin. En el catálogo es para la seguridad perimetral (30+ entradas). En el banco se pensó para mover la placa de lazos (CR-TB-16, con los CD4066), que está **pausada** por la política de pruebas §4.10 |
| Cable y largo | I²C: < 1 m, nunca sale de la caja (catálogo) |

**Qué hacer cuando llegue:** guardarlo con su etiqueta. Si algún día se arma la placa de lazos, la prueba de presencia
es un escaneo del I²C (direcciones 0x20–0x27 según A0–A2), con su dirección agregada antes a `/api/i2c/health`.
Hasta entonces no hay ningún paso físico.

**Prueba que lo valida:** ninguna en el nodo-agua. Sin fila en el plan.

---

## 5. Las demás señales con la pieza y el cable reales (tests/bench/test_senales_reales.py)

Regla 4.10: la interfaz eléctrica se prueba **una vez por tipo de señal con la pieza real**, con el largo de cable del
catálogo de largos (Rafael, 13-dic-2026). Cada prueba está escrita y queda en xfail por su capacidad hasta que la
pieza y el cable estén en el banco. **Las líneas del protoboard y los bornes exactos se fijan con una foto el día del
montaje (regla 4.9)**; aquí va qué se conecta y adónde en la ES32-A (SLOT2) o en las azules.

| § | Prueba | Pieza (en casa?) | Cable real | Adónde |
|---|---|---|---|---|
| 5.1 | TC-SON-B1 | Sonda de fuga real + 10 kΩ de fin de línea en la sonda (no está; el kit de 10 kΩ sí) | 20 m de 22 AWG (en camino) | Entrada de la sonda 1: A0 de la azul **0x48**, con su 10 kΩ de polarización a la referencia (A3 del 0x4A) |
| 5.2 | TC-PRE-B1 | Transductor 0,5–4,5 V, 0–1 MPa (no está) + manómetro | 8 m apantallado, malla a GND solo en el nodo (no está) | 5 V, GND y señal por el divisor 2:3 al **A1 de la azul 0x4A** |
| 5.3 | TC-NIV-B2 | Transductor sumergible 4–20 mA (no está); elevador MT3608 a 24 V (en casa) | 10 m (no está) | Lazo de 24 V → transductor → 150 Ω a GND; la tensión de la 150 Ω al **A0 de la azul 0x4A** (sacar antes el lazo del DAC si está) |
| 5.4 | TC-VAL-B1 | Válvula motorizada con finales (no está); puente H DRV8871 (en casa) | Motor: 10 m de 16 AWG (no está); finales: el cable del montaje | Motor a la salida del puente H (IN1 = GPIO 12, IN2 = GPIO 13); cada final por su optoacoplador a 12 V (montaje de §1b, uno por final): salida del opto de «abierta» al **GPIO 6** y la de «cerrada» al **GPIO 7** (C-HW-35) |
| 5.5 | TC-MED-B2 | Medidor DAE AS200U-75P (en camino) + manguera y cubeta de 5 galones | Su cable de pulsos (hasta 10 m, C-HW-32) | Por su optoacoplador a 12 V (montaje de §1b; la 1 kΩ ½ W va del lado de 12 V) al **GPIO 18**, con la 10 kΩ a 3,3 V (ya puesta, 13-dic) de pull-up y 100 nF a GND (C-HW-32, C-HW-35) |
| 5.6 | TC-BOM-B4 | Relé JESSINIE SRD-12VDC (**EN CASA**) + tester | Corto, dentro de la caja | Entrada del módulo al **GPIO 14**; bobina a los 12 V del eliminador; tester entre COM y NC |

**El relé (§5.6) ya está en casa:** antes de montarlo hace falta una **foto del módulo** para ver si se dispara con
nivel alto o bajo (el GPIO 14 en alto = relé energizado = permiso cortado; si el módulo se dispara en bajo, se
invertiría) y si su entrada acepta 3,3 V. Con la foto, el paso físico va ese mismo día.

**Qué debe ver Rafael en cada una:** lo pide el panel del banco paso a paso; lo que solo él puede ver (el manómetro, la
cinta, el clic del relé, la válvula cerrada) se lo pregunta el panel: «Hecho» = sí, «Cancelar» = no.

## Resumen para el día que llegue

| Pieza | Paso físico ese día | Bloqueo antes del paso |
|---|---|---|
| Flotador ES7510 | Sí: tester y luego GPIO 10 (7.º desde G) | Ninguno en el banco; en la villa va por optoacoplador (C-HW-34) |
| Piezas del optoacoplador (PC817, SMBJ15CA, 1 kΩ ½ W, diodo) y cable de ≥ 10 m | No se compran ahora; ese día, §1b y TC-FLO-B2 | Se compran cerca de instalar la cisterna (2027) |
| SCT-013 | Solo la **030** (por comprar); la de 100 A va al nodo de energía | La 030 todavía no está comprada |
| Gravity + INA226 | Sí, tras leer la hoja del GP8302 | Tensión del lazo y direcciones en `/api/i2c/health` |
| MCP23017 | No (se guarda) | Placa de lazos pausada (§4.10) |
| Relé JESSINIE (en casa) | Sí, tras la foto del módulo (§5.6) | Ninguno |
| Medidor DAE | Sí: §5.5 y TC-MED-B2 | Manguera y cubeta de 5 galones |
| Sonda real + 22 AWG | Sí: §5.1 y TC-SON-B1 | El cable de 22 AWG (en camino) |
| Transductores de presión y nivel, válvula | Sí: §5.2–5.4 | Por comprar, con sus cables |
