# Nodo Piscina — Especificación Funcional (FSD) · BORRADOR

```yaml
document_status: borrador — no aprobado; sin código ni pruebas hasta su /define
fsd_version: 0.0.1
repository: provisional en villa-nodo-agua (docs/borradores/); se mueve al repo del nodo-piscina
  cuando el propietario lo cree
author: Rafael Rodriguez
approval_status: D-06…D-10 respondidas por el propietario el 2026-12-02 (Q-09, Q-10, Q-11, Q-13,
  Q-14), y P-22 y P-23 aceptados el mismo día; el resto sin aceptar. D-nn = decisión del propietario tomada de sus fuentes; P-nn =
  valor propuesto; Q-nn = pregunta abierta (§4.4 y §26)
created: 2026-12-02
herencia: villa-nodo-agua, docs/Functionality/FSD-nodo-agua.md, versión 0.8.17 (y, a través de
  él, villa-nodo-clima-piloto FSD-clima 0.9.9)
fuentes: ficha de baja tensión del nodo-piscina, catálogo de nodos y automatizaciones A-04, A-05,
  A-06, A-20 y A-28 del propietario (repositorio privado)
```

## Convenciones de este documento

Las mismas del FSD de nodo-agua (§«Convenciones»), más:

- **`agua:<ID>`** cita un requisito o una restricción del FSD de nodo-agua 0.8.17, que aplica a
  este nodo **con su contrato de verificación**, con lo que cambie §10 de este documento. No se
  reescribe aquí. **`clima:<ID>`** cita el FSD del piloto 0.9.9, la versión a la que está atado nodo-agua (el piloto ya va más adelante; una enmienda decide si se sube).
- **`E-nn`** son los equipos de campo de este nodo (§2.1). Son códigos propios de este
  documento, no los del plano.
- **`Q-nn`** es una pregunta al propietario: depende de un equipo que aún no está elegido o de
  una decisión suya. Ningún requisito, canal ni relé que dependa de una `Q-nn` es normativo
  hasta que se responda; en las tablas va como **reserva provisional**.
- Todo valor nuevo (tiempo, umbral, histéresis) es un **`P-nn` propuesto**. `[user]` solo marca
  lo que dicen las fuentes del propietario.
- Este repositorio es público: el documento describe el **dispositivo**, no la vivienda
  (clima:NFR-SEC-01, heredado por nodo-agua). Sin nombres, ubicaciones, direcciones ni planos.

---

## 1. Visión general

### 1.1 Propósito

Un nodo ESP32-S3 en el **cuarto de máquinas soterrado** de la piscina y el jacuzzi que:

- protege el cuarto contra la **inundación** (A-28): mide el agua en el piso, corta las bombas
  y el calentador antes de que el agua llegue al panel, y vigila la bomba de achique;
- vigila la **recirculación** de la piscina (A-05): bomba sin flujo, filtro sucio y bomba fuera
  de horario;
- permite calentar el **jacuzzi** con sus seguridades (A-04): límite de temperatura, flujo
  confirmado antes de encender y tiempo máximo;
- maneja el **cobertor** (A-06) sin cerrar nunca con personas en el agua;
- mide la **química** (pH, ORP y temperatura, A-20), solo con alertas en esta versión;
- ventila el cuarto contra la condensación (A-28);
- publica todo por MQTT a Home Assistant, como nodo-agua.

### 1.2 Lo que se hereda (sin reescribir)

| Bloque | De dónde | Notas |
|---|---|---|
| Placa, flash, particiones, pines prohibidos | agua §2.2 (clima:C-HW-01/02/03/07/08, clima:C-BLD-01…04) | Misma placa y misma tabla de particiones |
| Gestor de conectividad | agua §10 (clima §6) | Con las adaptaciones de §10 de este documento |
| Política OTA | agua §11 y §3.4 | Apagada hasta la auditoría de seguridad de la OTA |
| Persistencia de bloqueos y arranque | agua §9 | Los enclavamientos de este nodo se guardan igual |
| Interfaz local (botón, zumbador, LED) | agua §8 | Patrones de agua P17, con los eventos de este nodo |
| Energía y batería | agua §7 y agua:C-HW-20 | 12 V con batería LiFePO4 propia (D-06) |
| Publicador MQTT, discovery de HA, portal, configuración por MQTT | agua §13–§16 | Tópicos propios en §11 |
| SNTP, NVS, I²C, ADC, watchdog, identidad, observabilidad | agua §17, §18, §20 | **Sin Wi-Fi**: el enlace es por cable (D-09, §10) |
| Seguridad | agua §21 | Mismo perfil; el cobertor añade un riesgo para personas (§4.1) |
| Instalación y vigilancia externa | agua §25 (agua:C-INS-01/02, agua:FR-VIG-01…05) | |
| Lazo supervisado de las sondas de fuga | agua:C-HW-26, agua P4, agua:FR-SON-01…05 | Para las dos sondas del piso del cuarto |
| Transductor de presión 0,5–4,5 V | agua:C-HW-28, agua:FR-PRE-01 | Para la presión del filtro |
| Pinza de corriente | agua:C-HW-25, agua:FR-IO-04 | Para la bomba de achique |

### 1.3 No-objetivos de esta versión

- Dosificación automática de químicos y clorador (A-20 la deja para después; Q-12).
- Control de la bomba de achique: tiene su propio flotador y **no depende del nodo** (A-28);
  el nodo solo la vigila.
- Decidir horarios, la hora de llegada o el «modo casa cerrada»: los manda Home Assistant.

---

## 2. Arquitectura

### 2.1 Equipos de campo

| Código | Equipo | Señal | Estado |
|---|---|---|---|
| E-01…E-04 | Temperatura del agua: retorno de la piscina, retorno del jacuzzi, entrada y salida del intercambiador | DS18B20 (1-Wire) en termopozos de inox 316 | definido |
| E-05 | Interruptor de flujo en la tubería del filtro | contacto seco | definido |
| E-06 | Presión del filtro | 0,5–4,5 V | definido (como agua:C-HW-28) |
| E-07, E-08 | pH y ORP | sondas BNC + módulo de interfaz | **Q-06** |
| E-09 | Bomba de velocidad variable | RS485 (Modbus) o entradas de velocidad | **Q-01** |
| E-10 | Calentador del jacuzzi | bobina de contactor | **Q-02** |
| E-11 | Agua en el piso del cuarto: aviso y alarma | 2 lazos supervisados (agua:C-HW-26) | definido |
| E-12 | Flotador de la fosa de achique | contacto seco | definido |
| E-13 | Corriente de la bomba de achique | pinza | definido |
| E-14 | Humedad y temperatura del cuarto | sensor I²C | propuesto (P-03) |
| E-15 | Extractor del cuarto | relé | definido |
| E-16 | Corte de bombas por inundación (contactor general de las bombas) | relé, contacto NC (D-08) | definido |
| E-17 | Puerta o tapa del cuarto | contacto seco | definido |
| (E-18, E-19) | sin usar: los equipos de fuera del cuarto empiezan en E-20 | — | — |
| E-20 | Cobertor: motor y finales abierto/cerrado | según el fabricante | **Q-03** |
| E-21 | Nivel del agua de la piscina | según el sensor | **Q-07** |
| E-22 | Válvula de llenado automático | 12 o 24 V | **Q-08** |
| E-23 | Luces de la piscina y del jacuzzi | según el equipo (fuerza aparte) | **Q-04** |
| E-24 | Calentador solar: PT1000 a la salida del colector | PT1000 | definido |
| E-25 | Calentador solar: 2 DS18B20 en el tanque (arriba y abajo) | 1-Wire | definido |
| E-26 | Bomba de recirculación solar | relé | **Q-05** |
| E-27 | Parada de emergencia de las bombas y el calentador junto a la piscina | contacto; corta la fuerza por hardware (D-07) | definido |

### 2.2 Plataforma y presupuesto de E/S (regla del 80–90 %)

Placa y particiones: agua §2.2 sin cambios. La placa deja **23 GPIO usables**: se quitan los
prohibidos de clima:C-HW-07, la flash (GPIO26–32) y la PSRAM octal (GPIO33–37). Las 23 incluyen GPIO39–42 (JTAG), que se
dejan para el final para no chocar con una depuración por ESP-Prog.

- **P-01** (propuesto): lo crítico va directo a un GPIO (corte de bombas, calentador y flujo;
  la parada de emergencia corta por hardware, D-07, y el nodo solo la lee en el expansor). Lo demás pasa por un expansor MCP23017 en I²C, con **≤ 14 de 16
  posiciones** en uso (87 %, regla del 80–90 %).

**El presupuesto queda abierto.** Con los equipos sin elegir, las cuentas son:

| Recurso | Fijo | Reserva provisional (Q) | Total | Uso |
|---|---|---|---|---|
| GPIO (23) | 15 (I²C ×2, pinza, red, flujo, 1-Wire ×2, botón, corte de bombas, zumbador, Ethernet ×5) | 1 (calentador, Q-02) + 2–3 (bomba, Q-01: RS485 TX/RX/DE o 2 entradas de velocidad) | 18–19 | 78–83 % |
| Canales ADS1115 (3 × 4 = 12) | 6 (presión, 2 lazos, referencia, PT1000, Vbat) | 3 (pH y ORP, Q-06; nivel de la piscina, Q-07) | 9 | 75 % |
| MCP23017 (16, máx. 14) | 6 (fosa, puerta, parada de emergencia, extractor, LED verde, LED rojo) | 8 (finales ×2 y relés abrir/cerrar, Q-03; luces ×2, Q-04; llenado, Q-08; bomba solar, Q-05) | 14 | 87 % |

Con D-09 (cable de red) los GPIO quedan en 78–83 % y el MCP23017 en 87 %: para no pasar del
90 %, la parada de emergencia (que ya corta por hardware, D-07) y los dos LED pasan al expansor.
Los ADS1115 quedan en 75 %.

**GPIO directos:**

| GPIO | Función | Igual que agua |
|---|---|---|
| 8 / 9 | I²C SDA / SCL (ADS1115 ×3, MCP23017, sensor del cuarto) | sí |
| 4 | Pinza de la bomba de achique (ADC1_CH3) | sí |
| 5 | Red presente | sí |
| 6 | Interruptor de flujo (contacto a GND, pull-up; cerrado = hay flujo) | — |
| 7 / 16 / 17 | Reserva provisional, Q-01: RS485 TX / RX / DE de la bomba, o 2 de ellos como entradas de velocidad si no va por Modbus | — |
| 10 | 1-Wire del cuarto (E-01…E-04) | — |
| 12 | 1-Wire del calentador solar (E-25) | — |
| 11 | Botón local | sí |
| 13 | Relé del calentador del jacuzzi (alto = calentador permitido; reserva, Q-02) | — |
| 14 | Relé del corte de bombas por inundación (alto = relé energizado = **bombas cortadas**; contacto NC: con el nodo apagado las bombas siguen con tensión, D-08) | mismo pin y polaridad que el permiso de la bomba de agua (agua:C-HW-23) |
| 15 | Zumbador (activo en alto) | sí |
| 1 / 2 / 18 / 21 / 47 | Ethernet W5500 por SPI: SCLK / MOSI / MISO / CS / INT (D-09, P-22) | — |
| 39–42 | Libres (JTAG), para depurar por ESP-Prog | — |

**ADS1115:**

| Dirección | A0 | A1 | A2 | A3 |
|---|---|---|---|---|
| 0x48 | Presión del filtro | pH (reserva, Q-06) | ORP (reserva, Q-06) | Nivel de la piscina (reserva, Q-07) |
| 0x49 | Piso: lazo de aviso | Piso: lazo de alarma | libre | libre |
| 0x4A | libre | PT1000 del colector (P-04) | Vbat (divisor 1:6, D-06; como agua 0x4A A2) | Referencia de los lazos (como agua 0x4A A3) |

**MCP23017 en 0x20:**

| Entradas | Salidas (a relés) |
|---|---|
| Fosa de achique, puerta o tapa, parada de emergencia (D-07); finales del cobertor abierto y cerrado (reserva, Q-03) | LED verde, LED rojo; extractor; bomba solar (reserva, Q-05); cobertor abrir y cerrar (reserva, Q-03); luz de la piscina y luz del jacuzzi (reserva, Q-04); válvula de llenado (reserva, Q-08) |

- **P-03** (propuesto): el sensor de humedad y temperatura del cuarto es un SHT41 en I²C (0x44),
  el mismo del piloto de clima.
- **P-04** (propuesto): el PT1000 del colector se lee con un divisor de referencia en el
  ADS1115, con un error de ± 2 °C o menos, que basta para decidir la bomba solar. Si hace falta
  más precisión, se usa un MAX31865 (SPI, 4 GPIO más).

### 2.3 Capas

Las tres capas de agua §2.4, con el mismo reparto: L0, la fundación heredada (agua §17);
L1, las interfaces (drivers de E/S, publicador MQTT, discovery, portal y configuración); L2,
la lógica de aplicación (§5–§9 de este documento, el gestor de conectividad y la OTA). La lógica
de §5–§9 se prueba en host, como en agua.

---

## 3. Fases

| Fase | Qué entra | Depende de |
|---|---|---|
| 1 | Protección local sin red: inundación del cuarto (§5) y seguridades del calentador (§7.2) | Q-02 |
| 2 | Telemetría, órdenes y configuración por MQTT; recirculación (§6), química (§8), solar (§9) y cuarto (§7.4) | Q-01, Q-05, Q-06 |
| 3 | Cobertor (§7.3) | Q-03; antes, una revisión de seguridad propia (riesgo para personas) |
| 4 | OTA heredada | la auditoría de seguridad de la OTA de nodo-agua |

---

## 4. Riesgos, supuestos y decisiones

### 4.1 Riesgos

- **Personas en el agua con el cobertor cerrándose** (A-06). Es el riesgo mayor del nodo; por
  eso el cierre nunca es solo remoto (§7.3).
- **Calentador sin flujo** (A-04): el nodo exige flujo confirmado, y se pregunta si el
  calentador trae su propio límite (Q-02).
- **Inundación del cuarto** con el panel eléctrico dentro (A-28).
- **Química fuera de rango sin aviso**: solo alertas en esta versión.

### 4.2 Supuestos (de la ficha y de A-28)

- El gabinete del nodo va elevado sobre el nivel de alarma de agua del cuarto.
- La bomba de achique tiene su propio flotador y su propia toma con diferencial.
- Los cables de baja tensión nunca van en el tubo de fuerza de las bombas.

### 4.3 Fuera de alcance

Ver §1.3.

### 4.4 Decisiones y propuestas

| ID | Contenido | Estado | Afecta |
|---|---|---|---|
| D-01 | Jacuzzi ≤ 40 °C; bomba de circulación confirmada antes de encender el calentador; apagado por tiempo máximo | [user] A-04 | FR-CAL-* |
| D-02 | Cobertor: nunca cerrar con personas en el agua; se cierra solo con confirmación local, con fin de carrera y con detección de obstáculo | [user] A-06 | FR-COB-* |
| D-03 | Nivel crítico en el piso: cortar las bombas y el calentador antes de que el agua llegue al panel | [user] A-28 | FR-INU-02 |
| D-04 | Química: solo sondas y alertas por ahora | [user] A-20 | FR-QUI-* |
| D-05 | Condensación: ventilación forzada por ciclos según temperatura y humedad | [user] A-28 | FR-CUA-02 |
| D-06 | Alimentación de 12 V con batería LiFePO4 propia, como nodo-agua | [user] 2026-12-02 (Q-09) | §1.2, §2.2 |
| D-07 | Lleva parada de emergencia; corta la fuerza de las bombas y del calentador **por hardware**, sin pasar por el ES32 | [user] 2026-12-02 (Q-10) | FR-REC-05 |
| D-08 | Con el nodo apagado, las bombas siguen con tensión (contacto NC, como agua:C-HW-23); el corte manual es por su breaker | [user] 2026-12-02 (Q-11) | GPIO14 |
| D-09 | Enlace por **cable de red** (hay 2 tubos de 1" hasta el cuarto; el salitre y el concreto restan al Wi-Fi); pines repartidos para no pasar del 90 % | [user] 2026-12-02 (Q-13) | §2.2, §10 |
| D-10 | Lazo del piso en falla: como nodo-agua, solo corta con la casa cerrada; con gente en la casa, avisa | [user] 2026-12-02 (Q-14) | FR-INU-04 |
| P-01, P-03, P-04, P-13 | §2.2 | propuesto | §2.2 |
| P-02 | Las salidas «abrir» y «cerrar» del cobertor nunca en alto a la vez (como agua:C-HW-22) | propuesto | FR-COB-05 |
| P-05 | Tiempos de reacción, medidos desde la confirmación de la banda (agua P2: 4 muestras seguidas) o del contacto: aviso del piso ≤ 2 s; corte por alarma, por flujo perdido o por parada de emergencia ≤ 1 s | propuesto | FR-INU-01/02, FR-CAL-02, FR-REC-05 |
| P-06 | Tiempo máximo del calentador: 4 h por encendido | propuesto | FR-CAL-03 |
| P-07 | Histéresis del jacuzzi: apaga a la consigna y enciende 1 °C por debajo | propuesto | FR-CAL-01 |
| P-08 | Filtro sucio: 0,7 bar sobre la presión con el filtro limpio, guardada al calibrar | propuesto | FR-REC-03 |
| P-09 | Extractor: con humedad > 80 % durante 30 min, ciclos de 15 min encendido | propuesto | FR-CUA-02 |
| P-10 | Achique frecuente: ≥ 6 arranques en 60 min, con «arranque» definido como en agua P7 | propuesto | FR-INU-05 |
| P-11 | Química: pH fuera de 7,2–7,8 u ORP < 650 mV durante 30 min | propuesto | FR-QUI-02 |
| P-12 | Bomba solar: enciende con el colector ≥ tanque abajo + 6 °C y apaga con < + 3 °C | propuesto | FR-SOL-01 |
| P-14 | Bomba sin flujo: 30 s con la bomba pedida en marcha y el flujo abierto | propuesto | FR-REC-02 |
| P-15 | Flujo confirmado 10 s antes de permitir el calentador | propuesto | FR-CAL-02 |
| P-16 | Confirmación local del cierre del cobertor: dentro de 30 s de la orden | propuesto | FR-COB-01 |
| P-17 | Falla de la bomba de achique: fosa alta > 10 min con la bomba sin corriente | propuesto | FR-INU-06 |
| P-18 | Periodo de publicación de temperaturas, cuarto y química: 60 s | propuesto | FR-TMP-01, FR-CUA-01, FR-QUI-01 |
| P-19 | Tiempo máximo de carrera del cobertor: el del fabricante + 20 % (como agua P3 con la válvula) | propuesto | FR-COB-03 |
| P-20 | El límite de 40 °C se mide en el retorno del jacuzzi (E-02) | propuesto | FR-CAL-03, FR-CAL-04 |
| P-22 | El módulo de red es un W5500 por SPI (ESP-IDF lo soporta); 5 GPIO | aceptado [user] 2026-12-02 | §2.2, §10 |
| P-23 | El portal de puesta en marcha sigue por SoftAP del ES32, solo en la configuración inicial | aceptado [user] 2026-12-02 | §10 |

---

## 5. Inundación del cuarto (A-28) — Fase 1

Las dos sondas del piso usan el lazo supervisado de nodo-agua (agua:C-HW-26, agua P4,
agua:FR-SON-01…05, con sus contratos): un lazo abierto o en corto es una falla, no un piso seco.

- **FR-INU-01** [Must] [user] A-28: con el lazo de **aviso** en `mojada`, el nodo debe publicar
  el evento `inundacion_aviso` en ≤ P-05; [derived] además suena la alarma de agua de agua §8.2.
- **FR-INU-02** [Must] [user] D-03: con el lazo de **alarma** en `mojada`, el nodo debe activar
  la salida del corte de bombas y quitar la del permiso del calentador en ≤ P-05, y publicar
  `inundacion_alarma`.
- **FR-INU-03** [Must] [derived] D-03: el corte de FR-INU-02 queda **enclavado** en NVS (como el
  bloqueo de fuga de agua §9) y solo se quita con la **pulsación larga** del botón local, con los
  dos lazos en `seca` (como agua G-04: de BLOQUEADA solo se sale con la pulsación larga). Ninguna
  orden remota lo quita.
- **FR-INU-04** [Must] [user] D-10: un lazo del piso en `abierta`, `corto` o `indeterminada`
  publica la falla de la sonda, como agua:FR-SON-02. Con el lazo de alarma en falla y
  `casa_cerrada`=true, el nodo corta las bombas y el calentador sin enclavar (como agua V24 y
  agua:FR-SON-05); con `casa_cerrada`=false, solo avisa.
- **FR-INU-05** [Should] [user] A-28: el nodo debe publicar la corriente de la bomba de achique
  y el evento `achique_frecuente` al llegar a P-10.
- **FR-INU-06** [Should] [derived]: el flotador de la fosa se publica (`fosa` = `alta`/`normal`).
  Con la fosa alta más de P-17 y la bomba de achique sin corriente, se publica `achique_falla`.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-INU-01 | Lazo de aviso a `mojada` (como agua CR-TB-16) | Evento ≤ P-05; zumbador | Corte de bombas | bench |
| FR-INU-02 | Lazo de alarma a `mojada` | Las dos salidas cambian en ≤ P-05; evento | Calentador con permiso | bench |
| FR-INU-03 | Tras FR-INU-02, secar el lazo y reiniciar | Sigue cortado hasta el rearme | Rearme solo por secar | bench |
| FR-INU-04 | Lazo de alarma abierto | Falla publicada; corte sin enclavar solo con `casa_cerrada`=true | Cortar con `casa_cerrada`=false; tratarlo como seco | host + bench |

## 6. Recirculación de la piscina (A-05) — Fase 2

- **FR-REC-01** [Must] [derived] A-05 y §1.3: la bomba sigue el horario y la velocidad que manda Home
  Assistant. **Cómo** se manda depende de Q-01.
- **FR-REC-02** [Must] [user] A-05: con la bomba pedida en marcha y sin flujo durante P-14, el
  nodo debe publicar `bomba_sin_flujo`.
- **FR-REC-03** [Should] [user] A-05: con la presión del filtro sobre P-08, el nodo debe
  publicar `filtro_sucio` (necesita retrolavado).
- **FR-REC-04** [Should] [user] A-05: con la bomba en marcha fuera del horario recibido, el
  nodo debe publicar `bomba_fuera_de_horario`.
- **FR-REC-05** [Must] [user] D-07: la parada de emergencia corta la fuerza de las bombas y del
  calentador por hardware, sin pasar por el nodo. El nodo lee su contacto (en el MCP23017) y debe
  publicar `parada_emergencia` en ≤ P-05; [derived] mientras siga activa, quita el permiso del
  calentador, para que al soltarla no arranque solo.

## 7. Temperaturas, calentador, cobertor y cuarto

### 7.1 Temperaturas

- **FR-TMP-01** [Must] [derived]: el nodo debe publicar E-01…E-04, E-24 y E-25 cada P-18. Un DS18B20
  que no responde o lee 85 °C o −127 °C publica `valido: false` y no se usa para decidir.

### 7.2 Calentador del jacuzzi — Fase 1 (seguridades) y 2 (orden)

Depende de Q-02: el relé del calentador es reserva provisional hasta que se responda. Las
seguridades valen para cualquier tipo de calentador.

- **FR-CAL-01** [Must] [user] A-04: el calentador solo se permite (salida del permiso en alto) con una
  orden de HA (`jacuzzi/set` con consigna ≤ 40 °C), con la histéresis de P-07.
- **FR-CAL-02** [Must] [user] D-01: el permiso exige flujo confirmado (interruptor de flujo cerrado) durante
  P-15 antes de darse; si el flujo se pierde, se quita en ≤ P-05.
- **FR-CAL-03** [Must] [user] D-01: el permiso se quita al pasar P-06, o con la temperatura del
  jacuzzi (sensor de P-20) > 40 °C, y se publica el motivo.
- **FR-CAL-04** [Must] [derived] D-01: con el sensor de P-20 sin lectura válida, el calentador no se permite.
- **FR-CAL-05** [Must] [derived]: una consigna > 40 °C se rechaza con `rechazado:consigna`;
  nunca se recorta en silencio.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-CAL-02 | Orden de calentar; flujo abierto | La salida del permiso sigue en 0 | Permiso sin flujo | host + bench |
| FR-CAL-03 | Calentando; sensor de P-20 simulado a 40,5 °C | La salida del permiso a 0 en ≤ P-05; motivo publicado | Seguir calentando | host + bench |
| FR-CAL-05 | `jacuzzi/set` con 42 °C | `rechazado:consigna` | Consigna aceptada o recortada | host |

### 7.3 Cobertor — Fase 3

Depende de Q-03 (controlador del fabricante, detección de obstáculo, límite de viento y botón
de confirmación).

- **FR-COB-01** [Must] [user] D-02: el nodo **nunca** debe empezar a cerrar el cobertor solo por
  una orden remota. El cierre necesita la confirmación local (Q-03) dentro de P-16.
- **FR-COB-02** [Must] [user] A-06: la apertura sí puede ser remota (al llegar).
- **FR-COB-03** [Must] [user] D-02 (fin de carrera y obstáculo): el motor se para con el fin de carrera, con la detección de
  obstáculo del fabricante, y además [derived] por el tiempo máximo de carrera de P-19.
- **FR-COB-04** [Must] [derived]: los dos finales activos a la vez son falla; el cobertor no se
  mueve y se publica `cobertor_falla`.
- **FR-COB-05** [Must] [derived] P-02: las salidas «abrir» y «cerrar» nunca están en alto a la
  vez.

### 7.4 Cuarto: humedad, ventilación y puerta — Fase 2

- **FR-CUA-01** [Must] [derived] A-28: el nodo debe publicar la temperatura y la humedad del
  cuarto cada P-18.
- **FR-CUA-02** [Should] [user] D-05: el extractor se enciende por ciclos según P-09.
- **FR-CUA-03** [Should] [user] A-28: el nodo debe publicar el estado de la puerta o tapa del
  cuarto, para que la seguridad de la casa (A-19) lo use.

## 8. Química (A-20) — Fase 2

Depende de Q-06.

- **FR-QUI-01** [Must] [user] D-04: el nodo debe publicar pH y ORP cada P-18, con
  `valido: false` si la lectura del módulo está fuera de su rango eléctrico.
- **FR-QUI-02** [Should] [user] A-20: con valores fuera de P-11, el nodo debe publicar
  `quimica_fuera_de_rango`.
- **FR-QUI-03** [Should] [derived]: las lecturas de pH y ORP solo cuentan con la bomba en
  marcha y flujo, porque el agua quieta en la celda no representa la piscina.

## 9. Calentador solar — Fase 2

- **FR-SOL-01** [Must] [derived]: si Q-05 es «con bomba», la bomba solar se enciende y se apaga
  con la diferencia de P-12 entre el colector (PT1000) y el tanque abajo.
- **FR-SOL-02** [Must] [derived]: con el colector sin lectura válida, la bomba solar no arranca.

## 10. Conectividad, OTA, persistencia y vigilancia — heredadas

- **FR-HER-01** [Must] [derived]: los requisitos `agua:` y `clima:` aplican cambiando el
  identificador por el de este nodo, y «la protección (§5–§9) sigue» (el texto de agua:FR-HER-01) por «la
  protección de §5 y las seguridades de §7.2 siguen».
- **FR-HER-02** [Must] [derived]: como agua:FR-HER-02, en todos los estados de conectividad la
  protección local de §5 y §7.2 funciona sin red.
- **Enlace por cable (D-09, P-22).** El gestor de conectividad heredado (agua §10, clima §6) es de
  Wi-Fi. En el /define se adapta a Ethernet (enlace, DHCP, reconexión y backoff), conservando
  sus estados y la regla de que la protección local no depende de la red. **P-23** (aceptado [user], 2026-12-02):
  el portal de puesta en marcha (agua §15) sigue por SoftAP del propio ES32, solo durante la
  configuración inicial.
- La OTA sigue apagada hasta la auditoría de seguridad de la OTA de nodo-agua; después aplica
  agua §11 con el repo de este nodo.
- La vigilancia externa (agua:FR-VIG-01…05) aplica tal cual, con el latido de este nodo.

## 11. Tópicos MQTT

Base `sitio1/zona1/<nodo>/`, como agua §13.1.

- **Estados:** `inundacion`, `fosa`, `achique`, `bomba`, `flujo`, `presion_filtro`,
  `temperaturas`, `jacuzzi`, `cobertor`, `quimica`, `solar`, `cuarto`, `puerta`, `luces`,
  `llenado`, `red`, `bateria`, `parada_emergencia`, `status` y `evento`.
- **Órdenes:** `bomba/set`, `jacuzzi/set`, `cobertor/set`, `luces/set`, `llenado/set`,
  y `extractor/set`. No hay orden remota de rearme (FR-INU-03).

El esquema de cada carga útil se fija en el /define.

---

## 26. Preguntas para el propietario

Hasta que se respondan, lo que depende de ellas no es normativo.

| ID | Pregunta |
|---|---|
| Q-01 | Bomba de velocidad variable: ¿qué modelo, y se maneja por RS485 (Modbus) o por entradas de velocidad? |
| Q-02 | Calentador del jacuzzi: ¿de qué tipo (eléctrico, bomba de calor o gas), de qué potencia, y trae su propio límite de temperatura? |
| Q-03 | Cobertor: ¿qué modelo? ¿Su controlador acepta abrir y cerrar por contacto? ¿Cómo detecta obstáculos y cuál es su límite de viento? ¿Dónde va el botón de confirmación con vista a la piscina? |
| Q-04 | Luces de la piscina y del jacuzzi: ¿de qué tipo (blancas o RGB), y basta un relé por circuito? |
| Q-05 | Calentador solar: ¿termosifón o con bomba? |
| Q-06 | pH y ORP: ¿qué modelo de sondas y de módulo de interfaz aislado (salida analógica)? |
| Q-07 | Nivel de la piscina: ¿qué tipo de sensor (flotador, presión o ultrasonido)? |
| Q-08 | Válvula de llenado: ¿a 12 o a 24 V, y el llenado lo decide el nodo o HA? |
| Q-09 | Respondida (D-06). |
| Q-10 | Respondida (D-07). |
| Q-11 | Respondida (D-08). |
| Q-12 | Clorador: ¿de qué tipo (salino, dosificador o ninguno por ahora), y lo maneja este nodo más adelante? |
| Q-13 | Respondida (D-09). |
| Q-14 | Respondida (D-10). |
