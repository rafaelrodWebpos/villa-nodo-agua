# Nodo Sauna — Especificación Funcional (FSD) · BORRADOR

```yaml
document_status: borrador — no aprobado; sin código ni pruebas hasta su /define
fsd_version: 0.0.1
repository: provisional en villa-nodo-agua (docs/borradores/); se mueve al repo del nodo-sauna
  cuando el propietario lo cree
author: Rafael Rodriguez
approval_status: >-
  ninguna aceptada. D-nn = decisión del propietario tomada de sus fuentes; P-nn = valor
  propuesto; Q-nn = pregunta abierta (§4.4 y §26)
criticidad: seguridad de personas (calor y una carga de 240 V); revisión independiente reforzada
created: 2026-12-02
herencia: >-
  villa-nodo-agua, docs/Functionality/FSD-nodo-agua.md, versión 0.8.18 (y, a través de él,
  villa-nodo-clima-piloto FSD-clima 0.9.9); borrador del nodo-piscina 0.0.1 (enlace por cable)
fuentes: >-
  ficha de baja tensión del nodo-sauna, catálogo de nodos, diseño de control del sauna
  (2026-10-17) y automatización A-26 del propietario (repositorio privado)
```

## Convenciones de este documento

Las mismas del borrador del nodo-piscina (§«Convenciones»), más:

- **`agua:<ID>`** cita el FSD de nodo-agua 0.8.18 con su contrato de verificación;
  **`clima:<ID>`** cita el FSD del piloto 0.9.9; **`piscina:<ID>`** cita el borrador del
  nodo-piscina 0.0.1. No se reescriben aquí.
- **`E-nn`** son los equipos de campo de este nodo (§2.1), con códigos propios de este
  documento, no los del plano.
- **`Q-nn`** es una pregunta al propietario. Nada que dependa de una `Q-nn` es normativo hasta
  que se responda; en las tablas va como **reserva provisional**.
- Todo valor nuevo es un **`P-nn` propuesto**. `[user]` solo marca lo que dicen las fuentes del
  propietario; un valor que la fuente da «por ejemplo» queda como `P-nn`.
- Repositorio público: el documento describe el **dispositivo**, no la vivienda
  (clima:NFR-SEC-01). Sin nombres, ubicaciones, medidas del plano ni direcciones.

---

## 1. Visión general

### 1.1 Propósito

Un nodo ESP32-S3 en el **vestidor** de un sauna con estufa **eléctrica** de 240 V que:

- habilita la estufa desde un pulsador del vestidor o, con condiciones, a distancia (A-26);
- vigila a la persona dentro (tiempo de sesión, presencia inmóvil, pánico) y corta la estufa
  cuando hace falta;
- corta la estufa por sobretemperatura, humo o calor, tiempo máximo y «casa cerrada»;
- maneja las luces de 12 V, el extractor de secado y el indicador de estado;
- publica todo por MQTT a Home Assistant, como nodo-agua.

**Principio que manda en todo el documento [user]:** la seguridad **no depende del nodo**. La
estufa se apaga si se abre **cualquier** eslabón de una cadena física en serie (§2.2). El nodo
es un eslabón más de esa cadena y aporta comodidad, presencia, pánico y alertas; nunca puede
mantener la estufa encendida contra los otros eslabones.

### 1.2 Lo que se hereda (sin reescribir)

| Bloque | De dónde | Notas |
|---|---|---|
| Placa, flash, particiones, pines prohibidos | agua §2.2 (clima:C-HW-01/02/03/07/08, clima:C-BLD-01…04) | Misma placa y misma tabla de particiones |
| Gestor de conectividad por cable | piscina §10 (D-09, P-22, P-23) | Ethernet W5500 y portal por SoftAP solo en la puesta en marcha (P-06) |
| Política OTA | agua §11 y §3.4 | Apagada hasta la auditoría de la OTA; además FR-HER-03 |
| Persistencia de enclavamientos y arranque | agua §9 | Los enclavamientos de §6–§8 se guardan igual |
| Interfaz local (botón, zumbador, LED) | agua §8 | El botón es el pulsador del vestidor (E-17) |
| Publicador MQTT, discovery de HA, configuración por MQTT | agua §13–§16 | Tópicos propios en §11 |
| SNTP, NVS, I²C, ADC, watchdog del software, identidad, observabilidad | agua §17, §18, §20 | El watchdog del software no sustituye al de hardware (C-HW-S03) |
| Pinza de corriente | agua:C-HW-25, agua:FR-IO-04 | Con otro rango (P-05) |
| Seguridad | agua §21 | Mismo perfil, más el riesgo para personas de §4.1 |
| Instalación y vigilancia externa | agua §25 (agua:FR-VIG-01…05) | |
| Energía | agua §7 | Según Q-05 (PoE o batería propia) |

### 1.3 No-objetivos de esta versión

- Regular la temperatura del cuarto: la regula el termostato de la estufa (Q-04).
- Trabar puertas: **nunca** (D-05).
- Detección de incendio certificada: el detector del vestidor es el de A-22 (Q-06); el nodo solo
  lee su contacto.
- Decidir horarios o el modo «casa cerrada»: los manda Home Assistant.

---

## 2. Arquitectura

### 2.1 Equipos de campo

| ID | Equipo | Dónde | Lo lee o lo maneja |
|---|---|---|---|
| E-01 | Contactor 2P de la estufa (≥ 40 A AC-1), bobina de 24 V, con contacto auxiliar | Caja del contactor | Cadena (§2.2); auxiliar al nodo |
| E-02 | Parada de emergencia (hongo o cordón), con contacto auxiliar | Cuarto caliente | Cadena; auxiliar al nodo |
| E-03 | Limitador de temperatura de techo (bimetálico, ~110–120 °C, rearme manual) | Techo del cuarto caliente | Cadena |
| E-04 | Temporizador DIN de tiempo máximo | Caja del contactor | Cadena |
| E-05 | Relé del nodo con watchdog de hardware | Gabinete del nodo | Cadena; latido del nodo |
| E-06 | Estufa con su termostato y su limitador propios (Q-01) | Cuarto caliente | — |
| E-07 | Sonda de temperatura del cuarto caliente (P-02, Q-03) | Pared del cuarto caliente | Nodo |
| E-08 | Humedad y temperatura en la salida de aire (P-03) | Salida de aire alta | Nodo |
| E-09 | Humedad y temperatura del vestidor (P-03) | Vestidor | Nodo |
| E-10 | Radar de presencia mmWave, mirando al cuarto caliente (P-04) | Vestidor | Nodo |
| E-11 | Botón de pánico | Cuarto caliente, junto a E-02 | Nodo |
| E-12 | Contacto de la puerta interior (vestidor ↔ cuarto caliente) | Marco, lado del vestidor | Nodo |
| E-13 | Contacto de la puerta de entrada | Marco | Nodo |
| E-14, E-15 | Contactos de las dos ventanas | Marcos | Nodo |
| E-16 | Detector de humo o calor del vestidor (A-22, Q-06) | Techo del vestidor | Nodo (contacto) |
| E-17 | Pulsador de encendido con LED | Vestidor, junto a la puerta interior | Nodo |
| E-18 | Indicador «sauna caliente / en uso» (verde, ámbar, rojo) | Exterior, junto a la entrada | Nodo |
| E-19 | Sirena o zumbador local | Vestidor | Nodo |
| E-20 | Luces de 12 V aptas para alta temperatura (Q-07) | Cuarto caliente | Nodo (relé) |
| E-21 | Extractor de secado (Q-08) | Salida de aire | Nodo (relé) |
| E-22 | Pinza de corriente en una fase de la estufa (P-05) | Caja del contactor | Nodo |

### 2.2 Cadena de seguridad física — la capa que no depende del software

```
Tablero ── interruptor 2P ── contactor E-01 ── estufa E-06 (termostato y limitador propios)
                                 │ bobina 24 V
 24 V ─[E-02 parada NC]─[E-03 limitador de techo]─[E-04 temporizador DIN]─●─[E-05 relé del nodo]─ bobina
                                                                           └─ lectura de la cadena (P-21)
```

| ID | Restricción | Fuente |
|---|---|---|
| C-HW-S01 [Must] | La bobina de E-01 debe alimentarse **solo** a través de E-02, E-03, E-04 y E-05 en serie. Ningún otro camino (puente, selector «manual», salida del ES32) puede energizar la bobina. | [user] D-02 |
| C-HW-S02 [Must] | El corte por sobretemperatura debe ser **por hardware**: E-03 abre la cadena por sí solo, con rearme manual, y el limitador propio de E-06 queda conectado y activo. Ninguna salida, orden ni configuración del nodo puede puentearlos ni cambiar su umbral. | [user] D-03, D-04 |
| C-HW-S03 [Must] | E-05 debe abrirse si el firmware deja de latir, se reinicia, se cuelga o pierde la energía. Un nivel fijo en la salida del latido (alto o bajo) abre E-05 (P-07). | [user] D-02 · [derived] P-07 |
| C-HW-S04 [Must] | E-01 debe ser de 2 polos, ≥ 40 A AC-1 y dimensionado para la corriente real de E-06 (Q-01). | [user] D-02 |
| C-HW-S05 [Must] | El ES32 no conmuta 240 V: solo maneja la bobina de E-05 (como agua:C-HW-23). | [derived] |
| C-HW-S06 [Must] | Ningún componente electrónico va en el cuarto caliente: allí solo van E-02, E-03, E-07, E-08 (en la salida de aire), E-11 y E-20, con cable de silicona o fibra de vidrio. | [user] D-11 |
| C-HW-S07 [Must] | El nodo no tiene ninguna salida para cerraduras ni pestillos. | [user] D-05 |
| C-HW-S08 [Must] | La estufa va en un circuito exclusivo con protección diferencial; el nodo, las luces y el extractor van en un circuito aparte respaldado. | [user] D-13 |

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| C-HW-S01 | Revisión del esquema y del montaje | Un solo camino a la bobina, por los cuatro eslabones | Puente, selector o salida directa | other (revisión) + field |
| C-HW-S02 | Estufa encendida; abrir E-03 (o calentarlo) con el nodo pidiendo encender | E-01 abre; la estufa sin corriente (E-22) | Corriente en la estufa con E-03 abierto | field (puesta en marcha) |
| C-HW-S03 | Firmware de prueba que deja la salida del latido fija en alto, y luego fija en bajo | E-05 abre en ≤ P-07 en los dos casos | E-05 cerrado sin latido | bench + field |
| C-HW-S03 | Quitar la energía del nodo con la estufa encendida | E-01 abre | Estufa con corriente | field |
| C-HW-S02, S04 | Abrir uno a uno E-02, E-03, E-04 y E-05 con la estufa encendida | La estufa se apaga en cada caso | Algún eslabón que no la apague | field (electricista) |

### 2.3 Plataforma y presupuesto de E/S (regla del 80–90 %)

Placa y particiones: agua §2.2 sin cambios; 23 GPIO usables, como en piscina §2.2.

- **P-01** (propuesto): lo crítico va directo a un GPIO (latido de E-05, pánico, lectura de la
  cadena, pulsador, sonda de temperatura); lo demás pasa por un MCP23017, con **≤ 14 de 16**
  posiciones en uso (87 %).

| Recurso | Fijo | Reserva provisional (Q) | Total | Uso |
|---|---|---|---|---|
| GPIO (23) | 18 (I²C ×2, Ethernet ×5, CS de la sonda, pinza, red, pánico, cadena, radar ×3, pulsador, latido, zumbador) | 1 (habilitación de la estufa, Q-02) | 18–19 | 78–83 % |
| MCP23017 (16, máx. 14) | 14 (7 entradas y 7 salidas, abajo) | — | 14 | 87 % |
| ADS1115 | 0 | 1 canal (Vbat, solo si Q-05 = batería propia) | 0–1 | — |

**GPIO directos:**

| GPIO | Función | Igual que |
|---|---|---|
| 8 / 9 | I²C SDA / SCL (MCP23017, E-08, E-09; ADS1115 si Q-05) | agua |
| 1 / 2 / 18 / 21 / 47 | SPI compartido SCLK / MOSI / MISO, CS e INT del W5500 (P-06) | piscina |
| 16 | CS del MAX31865 de E-07 (mismo SPI, P-02) | — |
| 4 | Pinza de la estufa (ADC1_CH3, P-05) | agua |
| 5 | Red presente | agua |
| 6 | Botón de pánico E-11 (contacto NC a GND; abierto o cable cortado = pánico, P-20) | — |
| 7 | Lectura de la cadena antes de E-05 (P-21; alto = E-02, E-03 y E-04 cerrados) | — |
| 10 | Presencia del radar E-10 (salida digital) | — |
| 12 / 17 | UART del radar E-10: TX / RX (presencia en movimiento o inmóvil, P-04) | — |
| 11 | Pulsador del vestidor E-17 (a GND, pull-up) | botón de agua |
| 13 | Reserva provisional, Q-02: habilitación del controlador de la estufa por contacto seco | — |
| 14 | Latido del watchdog de hardware de E-05 (P-07) | pin del relé de agua |
| 15 | Zumbador (activo en alto) | agua |
| 39–42 | Libres (JTAG), para depurar por ESP-Prog | piscina |

**MCP23017 en 0x20:**

| Entradas (7) | Salidas a relés o LED (7) |
|---|---|
| Auxiliar de E-02 (parada pulsada), auxiliar de E-01 (contactor cerrado), puerta interior E-12, puerta de entrada E-13, ventanas E-14 y E-15, humo o calor E-16 | Indicador E-18 verde, ámbar y rojo; LED de E-17; sirena E-19; luces E-20; extractor E-21 |

### 2.4 Capas

Las tres capas de agua §2.4: L0, la fundación heredada; L1, los drivers (sonda, radar,
expansor, Ethernet, MQTT); L2, la lógica de §5–§9, que se prueba en host como en agua. La
cadena física de §2.2 está **fuera** de las tres capas: no es software.

---

## 3. Fases

| Fase | Qué entra | Depende de |
|---|---|---|
| 1 | Cadena física (§2.2) y cortes locales sin red: sobretemperatura, pánico, humo, tiempo máximo, casa cerrada, contactor pegado (§5–§7) | Q-01, Q-02, Q-03 |
| 2 | Telemetría, órdenes y configuración por MQTT; presencia y precalentamiento remoto (§6, §8) | Q-05 |
| 3 | Comodidad: «sauna lista», secado, luces, indicador (§9) | Q-07, Q-08 |
| 4 | OTA heredada | la auditoría de la OTA de nodo-agua y FR-HER-03 |

La Fase 1 no se da por cerrada sin las pruebas de campo de §2.2 hechas por el electricista.

---

## 4. Riesgos, supuestos y decisiones

### 4.1 Análisis de peligros (revisión reforzada)

| Peligro | Capa física que lo para | Capa del nodo | Si el nodo falla |
|---|---|---|---|
| Sobretemperatura (termostato pegado) | Limitador de E-06 y E-03 | FR-TMP-01 corta a > 100 °C | E-03 corta igual |
| Algo sobre la estufa (toalla) → incendio | Limitador de E-06 y E-03 | FR-TMP-02 (subida rápida), FR-FUE-01 | E-03 corta; el detector del vestidor avisa por su panel (Q-06) |
| Persona desmayada o dormida | E-04 (tiempo máximo) | FR-PRS-01…03 | E-04 corta a P-10; no hay alerta |
| Emergencia dentro | E-02 (parada) | FR-PAN-01 (pánico) | E-02 corta igual |
| Estufa encendida demasiado tiempo | E-04 | FR-EST-04 | E-04 corta a P-10 |
| Firmware colgado con la estufa encendida | E-05 (watchdog de hardware) | — | E-05 abre en ≤ P-07 |
| Contactor soldado | Limitador de E-06 y E-03; el breaker del tablero | FR-CAD-02 avisa con la sirena | La estufa queda con corriente hasta que alguien abra el breaker |
| Sonda E-07 desprendida o leyendo bajo | Limitador de E-06 y E-03 | FR-TMP-03 (lectura no válida) | E-03 corta igual |
| Radar que no ve a una persona | E-02, E-04 | El encendido remoto exige además la puerta interior cerrada (FR-EST-02) | Persona dentro durante un precalentamiento; E-02 y E-04 siguen |
| Niños o la mascota dentro | — | FR-PRS-04 | Sin corte por presencia; E-04 sigue |
| Electrocución con agua cerca | Diferencial del circuito exclusivo (C-HW-S08) | — | Igual |
| Casa vacía | — | FR-EST-05 (bloqueo) | Sin bloqueo; E-04 sigue |

**Lo que queda sin cubrir si el nodo falla:** las alertas a distancia, el corte por presencia
inmóvil y el bloqueo con la casa cerrada. Por eso esos tres fallan **hacia apagado** cuando el
nodo pierde el control: sin latido, E-05 abre (C-HW-S03).

### 4.2 Supuestos (de las fuentes)

- El nodo va en el vestidor, en un gabinete IP65, fuera del calor [user].
- Las sondas se validan en el banco a 120 °C antes de instalarlas [user] (D-12).
- La instalación de 240 V y del contactor la hace un electricista [user].

### 4.3 Fuera de alcance

Ver §1.3.

### 4.4 Decisiones y propuestas

| ID | Contenido | Estado | Afecta |
|---|---|---|---|
| D-01 | Estufa eléctrica; la automatización puede cortar el calor, no solo avisar | [user] A-26 | §1.1 |
| D-02 | Contactor 2P ≥ 40 A AC-1 con una cadena física en serie: parada, limitador de techo, temporizador DIN y relé del nodo con watchdog de hardware | [user] diseño de control | §2.2 |
| D-03 | Nunca reemplazar el limitador físico por software; la estufa conserva su limitador | [user] A-26 | C-HW-S02 |
| D-04 | > 100 °C corta el nodo; > 110 °C actúa también el limitador físico | [user] A-26 | FR-TMP-01, E-03 |
| D-05 | Nunca trabar las puertas: siempre abren empujando | [user] A-26 | C-HW-S07 |
| D-06 | La alarma local y los cortes no dependen de internet: corren en el nodo | [user] A-26 | FR-HER-02 |
| D-07 | Encendido remoto solo con la puerta interior cerrada, sin nadie dentro, la casa no en «casa cerrada» y con tiempo máximo de precalentamiento; si la puerta se abre sin persona detectada, corta y avisa | [user] A-26 | FR-EST-02/03 |
| D-08 | Con la casa en «casa cerrada», estufa bloqueada | [user] A-26 | FR-EST-05 |
| D-09 | Sesión: aviso a los 15 min (luz que parpadea) y alerta a los 25 min | [user] A-26 | FR-PRS-01/02 |
| D-10 | Pánico: corta la estufa, luz al máximo y alerta inmediata | [user] A-26 | FR-PAN-01 |
| D-11 | Electrónica en el vestidor; en el cuarto caliente solo sondas y cables aptos | [user] | C-HW-S06 |
| D-12 | Sondas validadas a 120 °C antes de instalarlas | [user] | §4.2 |
| D-13 | Circuito exclusivo con diferencial para la estufa; circuito aparte respaldado para el nodo, las luces y el extractor | [user] | C-HW-S08 |
| D-14 | Los avisos al teléfono los manda HA por Telegram (2026-12-02); el nodo solo publica eventos | [user] | §11 |
| P-01 | Reparto de pines (§2.3) | propuesto | §2.3 |
| P-02 | Sonda E-07: PT1000 con MAX31865 por SPI (precisión ± 1 °C hasta 120 °C) | propuesto (Q-03) | FR-TMP-* |
| P-03 | E-08 y E-09: SHT41 en I²C (0x44 y la variante de 0x45); si el cable de E-08 pasa de 1 m, con un extensor de I²C | propuesto | FR-SCD-01 |
| P-04 | E-10: radar mmWave de 24 GHz con salida digital y UART que distinga persona en movimiento e inmóvil | propuesto | FR-PRS-* |
| P-05 | E-22: pinza no invasiva de 50 A → 1 V (SCT-013-050) en el ADC1, como agua:C-HW-25 | propuesto | FR-CAD-02, §11 |
| P-06 | Enlace por cable con W5500 y portal por SoftAP solo en la puesta en marcha, como piscina:P-22 y piscina:P-23 | propuesto | §2.3, §10 |
| P-07 | Latido: onda cuadrada de 10 Hz ± 20 % en GPIO14, generada por la tarea de control **después** de revisar todas las condiciones de corte en ese ciclo (nunca por una interrupción de temporizador). El circuito de E-05 (acople por condensador y monoestable redisparable) solo mantiene el relé con el latido; sin él, abre en ≤ 0,5 s | propuesto | C-HW-S03 |
| P-08 | Tiempos de reacción, desde la confirmación (3 lecturas seguidas o el contacto estable 50 ms): pánico, humo, sobretemperatura y casa cerrada → latido parado en ≤ 1 s | propuesto | FR-TMP-01, FR-PAN-01, FR-FUE-01, FR-EST-05 |
| P-09 | Tiempo máximo de sesión por software: 60 min, ampliable de 15 en 15 min hasta 105 min, siempre menos que P-10 | propuesto | FR-EST-04 |
| P-10 | Temporizador DIN E-04: 2 h | propuesto | E-04 |
| P-11 | Precalentamiento remoto máximo: 60 min | propuesto | FR-EST-02 |
| P-12 | Presencia inmóvil: 3 min solo con blanco inmóvil (sin movimiento) durante una sesión → alerta y corte | propuesto | FR-PRS-03 |
| P-13 | Subida rápida: > 4 °C/min sostenida 2 min | propuesto | FR-TMP-02 |
| P-14 | Consigna de «sauna lista»: 80 °C de fábrica, configurable de 40 a 95 °C | propuesto | FR-COM-01 |
| P-15 | Rearme de un corte enclavado: temperatura < 90 °C, causa despejada y pulsación larga de E-17 | propuesto | FR-TMP-01, FR-PAN-01, FR-FUE-01 |
| P-16 | Secado: extractor 30 min al terminar la sesión, o hasta humedad < 60 % en E-08 | propuesto | FR-SCD-01 |
| P-17 | Contactor pegado: auxiliar de E-01 cerrado, o corriente > 2 A, con el latido parado durante 5 s | propuesto | FR-CAD-02 |
| P-18 | Sesión: empieza con una pulsación corta de E-17 (o con E-17 tras un precalentamiento remoto) y termina con otra pulsación, con un corte o al llegar a P-09 | propuesto | FR-PRS-*, FR-EST-* |
| P-19 | Periodo de publicación de temperatura, humedad y corriente: 30 s | propuesto | §11 |
| P-20 | El pánico es un contacto NC: abierto o con el cable cortado = pánico | propuesto | FR-PAN-01 |
| P-21 | La cadena se lee con un optoacoplador sobre la tensión de la bobina antes de E-05 | propuesto | FR-CAD-01 |

---

## 5. Estufa: encendido y cortes del nodo — Fase 1 y 2

El nodo «permite» la estufa manteniendo el latido de E-05. Todo corte del nodo es **parar el
latido**; los eslabones E-02…E-04 cortan sin el nodo.

- **FR-EST-01** [Must] [derived] D-02: el nodo solo late con: cadena cerrada (GPIO7), sin
  corte enclavado, `casa_cerrada`=false, lectura válida de E-07 y una sesión (P-18) o un
  precalentamiento remoto (FR-EST-02) en curso.
- **FR-EST-02** [Must] [user] D-07: la orden remota `estufa/set` con `precalentar` solo se acepta
  con la puerta interior cerrada, sin presencia (E-10), `casa_cerrada`=false y sin corte
  enclavado; si no, `rechazado:<motivo>`. El precalentamiento dura como mucho P-11.
- **FR-EST-03** [Must] [user] D-07: durante un precalentamiento, si la puerta interior se abre
  y no se inicia una sesión con E-17 en 30 s, el nodo corta y publica `precalentamiento_abierto`.
- **FR-EST-04** [Must] [user] A-26: al llegar a P-09 el nodo corta y publica `tiempo_maximo`.
  Una orden que pida pasar de P-09 se rechaza con `rechazado:limite` y publica
  `intento_saltar_limite` [user].
- **FR-EST-05** [Must] [user] D-08: con `casa_cerrada`=true el nodo no late, en ≤ P-08, y
  rechaza toda orden de encender con `rechazado:casa_cerrada`.
- **FR-EST-06** [Must] [derived]: sin red, el pulsador E-17 sigue encendiendo y apagando con los
  mismos límites (D-06); la orden remota no existe sin red.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-EST-01 | Cadena abierta (GPIO7 en bajo); pulsar E-17 | Sin latido | Latido | host + bench |
| FR-EST-02 | Presencia simulada; `precalentar` | `rechazado:presencia`; sin latido | Latido | host + bench |
| FR-EST-03 | Precalentando; abrir la puerta interior sin pulsar | Corte en 30 s ± 1 s; evento | Seguir calentando | host + bench |
| FR-EST-04 | Sesión; reloj simulado a P-09 | Corte; evento | Latido después de P-09 | host |
| FR-EST-05 | Sesión; `casa_cerrada`=true | Latido parado ≤ P-08 | Latido | host + bench |

## 6. Persona dentro — Fase 1 (pánico) y 2 (presencia)

- **FR-PAN-01** [Must] [user] D-10: con el pánico activo (P-20), el nodo para el latido en
  ≤ P-08, enciende las luces E-20, activa la sirena E-19 y el indicador rojo, y publica
  `panico`. El corte queda enclavado hasta P-15.
- **FR-PAN-02** [Must] [user]: con el auxiliar de E-02 activo, el nodo publica
  `parada_emergencia` y trata la parada como un corte enclavado (P-15).
- **FR-PRS-01** [Must] [user] D-09: a los 15 min de sesión, el LED de E-17 y el indicador
  parpadean.
- **FR-PRS-02** [Must] [user] D-09: a los 25 min de sesión con presencia, el nodo publica
  `sesion_larga` (HA lo pasa a la alerta de la casa y del teléfono) y activa el zumbador.
- **FR-PRS-03** [Must] [user] A-26: con solo blanco inmóvil durante P-12, el nodo publica
  `presencia_inmovil`, activa la sirena y corta.
- **FR-PRS-04** [Must] [user] A-26: con presencia y sin sesión (por ejemplo, alguien entra
  durante un precalentamiento sin pulsar E-17), el nodo publica `presencia_sin_sesion` y corta.
- **FR-PRS-05** [Must] [derived]: con el radar sin datos válidos (UART muda > 5 s), el nodo no
  acepta `precalentar` y publica la falla; una sesión local sigue, con FR-PRS-01/02 por tiempo.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-PAN-01 | Sesión; abrir el contacto de pánico (o cortar su cable) | Latido parado ≤ P-08; luces, sirena; evento | Seguir latiendo | host + bench |
| FR-PAN-01 | Tras el pánico, cerrar el contacto y reiniciar | Sigue cortado hasta P-15 | Rearme solo por reiniciar | bench |
| FR-PRS-03 | Radar simulado con blanco inmóvil P-12 | Corte; sirena; evento | Sin corte | host + bench |
| FR-PRS-04 | Precalentando; presencia sin pulsar E-17 | Corte; evento | Seguir calentando | host + bench |

## 7. Temperatura, fuego y cadena — Fase 1

- **FR-TMP-01** [Must] [user] D-04: con E-07 > 100 °C, el nodo corta en ≤ P-08, publica
  `sobretemperatura` y enclava hasta P-15. El corte físico de E-03 no depende de esto.
- **FR-TMP-02** [Must] [user] A-26: con una subida de P-13, el nodo corta y publica
  `subida_rapida`.
- **FR-TMP-03** [Must] [derived]: con E-07 sin lectura válida (falla del MAX31865, abierto o
  corto), el nodo corta y publica la falla; no se enciende hasta que vuelva una lectura válida.
- **FR-FUE-01** [Must] [user] A-26: con E-16 activo, el nodo corta en ≤ P-08, activa la sirena,
  publica `humo` y enclava hasta P-15.
- **FR-CAD-01** [Must] [derived] P-21: el nodo publica `cadena` = `cerrada`/`abierta`; con la
  cadena abierta no late (FR-EST-01).
- **FR-CAD-02** [Must] [derived]: con P-17, el nodo publica `contactor_pegado`, activa la sirena
  y el indicador rojo, y no deja de avisar hasta que la corriente vuelva a 0.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-TMP-01 | Sesión; E-07 simulado a 100,5 °C | Latido parado ≤ P-08; evento | Seguir latiendo | host + bench |
| FR-TMP-03 | E-07 desconectado | Corte; falla publicada | Latido con la sonda abierta | host + bench |
| FR-FUE-01 | E-16 activo | Corte; sirena; evento | Latido | host + bench |
| FR-CAD-02 | Latido parado; auxiliar de E-01 simulado cerrado 5 s | Evento; sirena | Silencio | host + bench |

## 8. Telemetría y estado — Fase 2

- **FR-TEL-01** [Must] [derived]: el nodo publica cada P-19 la temperatura de E-07, la humedad
  y la temperatura de E-08 y E-09, la corriente de E-22, y al cambiar: presencia, puertas,
  ventanas, cadena, parada, sesión y estado de la estufa.
- **FR-TEL-02** [Should] [user] A-23: la energía de la estufa (de la corriente y la tensión
  nominal) se publica para el balance de la casa.

## 9. Comodidad — Fase 3

- **FR-COM-01** [Should] [user] A-26: al llegar a la consigna P-14, el nodo publica `lista`.
- **FR-COM-02** [Should] [user] A-26: indicador E-18 verde (frío), ámbar (calentando o en uso),
  rojo (alarma).
- **FR-COM-03** [Should] [user] A-26: luces E-20 por orden `luces/set` y por el pulsador; se
  encienden solas con el pánico (FR-PAN-01).
- **FR-SCD-01** [Should] [user] A-26: al terminar la sesión, ciclo de secado P-16 con E-21 y el
  evento `dejar_puerta_abierta`.

## 10. Conectividad, OTA, persistencia y vigilancia — heredadas

- **FR-HER-01** [Must] [derived]: los requisitos `agua:` y `clima:` aplican cambiando el
  identificador por el de este nodo, y la protección local por la de §5–§7.
- **FR-HER-02** [Must] [user] D-06: en todos los estados de conectividad, §5–§7 funcionan sin red.
- **FR-HER-03** [Must] [derived]: con la estufa encendida o un corte enclavado, una orden OTA se
  rechaza con `rechazado:ocupado` (como agua:FR-OTA-A1). Un reinicio de la OTA para el latido:
  la estufa queda apagada.
- El enlace por cable y el portal: P-06 (como piscina §10). La OTA sigue apagada hasta la
  auditoría de la OTA de nodo-agua.

## 11. Tópicos MQTT

Base `sitio1/zona1/<nodo>/`, como agua §13.1.

- **Estados:** `estufa`, `sesion`, `temperatura`, `humedad`, `presencia`, `puertas`,
  `ventanas`, `cadena`, `parada_emergencia`, `corriente`, `luces`, `extractor`, `red`,
  `status` y `evento`.
- **Órdenes:** `estufa/set` (`precalentar`, `apagar`, `ampliar`), `luces/set`,
  `extractor/set`. **No hay orden remota de rearme** ni de encendido sin las condiciones de
  FR-EST-02; `apagar` siempre se acepta.

El esquema de cada carga útil se fija en el /define.

## 12. Banco

Las pruebas de banco necesitan simular la sonda PT1000 (resistencia), el radar (salida y UART),
los contactos y observar el latido de GPIO14. Son capacidades del banco que hay que pedir; los
números CR-TB los asigna el propietario. Las pruebas de la cadena física (§2.2) son de campo.

---

## 26. Preguntas para el propietario

Hasta que se respondan, lo que depende de ellas no es normativo.

| ID | Pregunta |
|---|---|
| Q-01 | Estufa: ¿modelo, potencia y tensión real (208 o 240 V)? ¿Trae termostato y limitador propios? |
| Q-02 | ¿Trae un controlador con entrada de habilitación (contacto seco)? Si la trae, ¿el nodo la usa además del contactor (GPIO13)? |
| Q-03 | Sonda del cuarto caliente: ¿PT1000 con MAX31865 (propuesta) o termopar K con MAX31856? |
| Q-04 | ¿La temperatura la regula solo el termostato de la estufa (propuesta) o también el nodo? |
| Q-05 | Enlace y energía: ¿Cat6 con PoE desde el rack (catálogo) o fibra con fuente y batería propias (ficha)? |
| Q-06 | Detectores de humo o calor del vestidor y del alero: ¿en el lazo del panel de incendio o locales, con contacto al nodo? |
| Q-07 | Luces del cuarto caliente: ¿regulables o solo encender y apagar? |
| Q-08 | Extractor: ¿a 12 V o a 120 V con relé? |
