# Nodo Sauna — Especificación Funcional (FSD) · BORRADOR

```yaml
document_status: borrador — no aprobado; sin código ni pruebas hasta su /define
fsd_version: 0.0.4
repository: provisional en villa-nodo-agua (docs/borradores/); se mueve al repo del nodo-sauna
  cuando el propietario lo cree
author: Rafael Rodriguez
approval_status: >-
  D-15…D-34 decididas por el PM y por el propietario el 2026-12-02 (Q-01…Q-15); el resto sin aceptar. D-nn = decisión del propietario tomada de sus fuentes; P-nn = valor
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
  P-22 y P-23 no se usan aquí, para no confundirlos con los de la piscina.
- **Cortar** = el nodo deja de latir (E-05 abre). **Todo corte termina la sesión**; volver a
  encender exige una pulsación nueva de E-17 (FR-EST-07).
- Repositorio público: el documento describe el **dispositivo**, no la vivienda
  (clima:NFR-SEC-01). Sin nombres, ubicaciones, medidas del plano ni direcciones.

---

## 1. Visión general

### 1.1 Propósito

Un nodo ESP32-S3 en el **vestidor** de un sauna con estufa **eléctrica** de 240 V que:

- habilita la estufa desde un pulsador del vestidor, a través del contactor y de la entrada de
  habilitación de su control Harvia Xenio (el precalentamiento a distancia de A-26 queda apagado
  en esta versión, D-24);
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
| Gestor de conectividad por cable | piscina §10 (piscina:D-09, piscina:P-22, piscina:P-23) | Ethernet W5500 y portal por SoftAP solo en la puesta en marcha (P-06) |
| Política OTA | agua §11 y §3.4 | Apagada hasta la auditoría de la OTA; además FR-HER-03 |
| Persistencia de enclavamientos y arranque | agua §9 | Los enclavamientos de §5–§7 se guardan igual; arranque: FR-ARR-01 |
| Interfaz local (zumbador, LED) | agua §8 | Los gestos del pulsador E-17 **no** se heredan: los fija P-28 |
| Publicador MQTT, discovery de HA, configuración por MQTT | agua §13–§16 | Tópicos propios en §11; los límites de seguridad no se configuran (FR-CFG-01) |
| SNTP, NVS, I²C, ADC, watchdog del software, identidad, observabilidad | agua §17, §18, §20 | El watchdog del software no sustituye al de hardware (C-HW-S03) |
| Pinza de corriente | agua:C-HW-25, agua:FR-IO-04 | Con otro rango (P-05) |
| Seguridad | agua §21 | Mismo perfil, más el riesgo para personas de §4.1 |
| Instalación y vigilancia externa | agua §25 (agua:FR-VIG-01…05) | |
| Energía | — (no se hereda agua §7) | PoE desde el rack (D-17) |

### 1.3 No-objetivos de esta versión

- Regular la temperatura del cuarto: la regula solo el termostato de la estufa (D-16).
- Usar el Wi-Fi del Xenio, sus salidas de luz y ventilador ni su intervalo de secado (D-22,
  D-27, D-28).
- Encender la estufa a distancia (D-24).
- Trabar puertas: **nunca** (D-05).
- Detección de incendio certificada: E-16 es un detector de calor local (D-26); el nodo solo
  lee su contacto.
- Decidir horarios o el modo «casa cerrada»: los manda Home Assistant.

---

## 2. Arquitectura

### 2.1 Equipos de campo

| ID | Equipo | Dónde | Lo lee o lo maneja |
|---|---|---|---|
| E-01 | Contactor 2P de la estufa (≥ 40 A AC-1), bobina de 24 V, con contacto auxiliar | Caja del contactor | Cadena (§2.2); auxiliar al nodo |
| E-02 | Parada de emergencia de **cordón** tirante a lo largo de los bancos (C-HW-S14, D-25), con contacto NC en la cadena, rearme manual y contacto auxiliar | Cuarto caliente | Cadena; auxiliar al nodo |
| E-03 | Limitador de temperatura de techo bimetálico, disparo fijo de 110 °C, rearme manual (P-35) | Techo del cuarto caliente, sobre la estufa | Cadena |
| E-04 | Temporizador mecánico de cuerda de tiempo máximo, 1 h como mucho, sin alimentación propia (P-10, P-24, D-29, D-34) | Vestidor, junto a E-17 | Cadena |
| E-05 | Relé del nodo con watchdog de hardware de ventana (P-07) | Gabinete del nodo | Cadena; latido del nodo |
| E-06 | Estufa de pared Harvia KIP o Virta, 240 V monofásica, 8 o 9 kW (D-22) | Cuarto caliente | — |
| E-07 | Sonda de temperatura del cuarto caliente (P-02, D-15), junto a la caja de la sonda del Xenio (D-30) | Cuarto caliente | Nodo |
| E-08 | Humedad y temperatura en la salida de aire (P-03) | Salida de aire alta | Nodo |
| E-09 | Humedad y temperatura del vestidor (P-03) | Vestidor | Nodo |
| E-10 | Radar de presencia mmWave, mirando al cuarto caliente (P-04) | Vestidor | Nodo |
| E-11 | Botón de pánico | Cuarto caliente, junto al extremo del cordón E-02 cerca de la puerta | Nodo |
| E-12 | Contacto de la puerta interior (vestidor ↔ cuarto caliente) | Marco, lado del vestidor | Nodo |
| E-13 | Contacto de la puerta de entrada | Marco | Nodo |
| E-14, E-15 | Contactos de las dos ventanas | Marcos | Nodo |
| E-16 | Detector de calor de temperatura fija del vestidor, contacto NC (D-26) | Techo del vestidor | Nodo (lazo P-20) |
| E-17 | Pulsador de encendido con LED y **dos** contactos NA: uno al nodo (GPIO11) y otro directo al disparo de E-28 | Vestidor, junto a la puerta interior y a E-04 | Nodo; E-28 |
| E-18 | Indicador «sauna caliente / en uso» (verde, ámbar, rojo) | Exterior, junto a la entrada | Nodo |
| E-19 | Sirena o zumbador local | Vestidor | Nodo |
| E-20 | Luces de 12 V aptas para alta temperatura, solo encender y apagar (D-27) | Cuarto caliente | Nodo (relé) |
| E-21 | Extractor de secado de 120 V (D-28) | Salida de aire | Nodo (relé) |
| E-22 | Pinza de corriente en una fase de la estufa (P-05) | Caja del contactor | Nodo |
| E-23 | Segundo contactor 2P en serie, con contactos espejo; bobina solo por E-02, E-03 y E-28 (D-18, D-20, D-32); su contacto espejo va al nodo | Caja del contactor | Cadena física; espejo al nodo (GPIO5) |
| E-24 | Interruptor de seguridad Harvia SFE sobre la estufa (objeto encima = no calienta), a los bornes de seguridad del Xenio (D-23) | Sobre E-06 | Xenio |
| E-25 | Control Harvia Xenio: panel, unidad de potencia y caja de la sonda (NTC y protector de sobretemperatura de rearme manual, manual Xenio §1.1 y §3.4); sin Wi-Fi (C-HW-S12, C-HW-S13) | Panel en el vestidor; unidad de potencia fuera del cuarto caliente; caja de la sonda en el cuarto caliente | Termostato de E-06 |
| E-26 | Relé de habilitación del Xenio: contacto seco NA, libre de potencial, entre los bornes X14 y X16 (circuito de 10 V; manual Xenio §2.2.4, §2.3, fig. 6b para el CX170-U1-15) | Gabinete del nodo | Nodo (GPIO13) |
| E-27 | Botón «Estoy bien», apto para la temperatura del cuarto caliente, distinto de E-02 y E-11 en forma y lugar, con dos contactos NA: uno directo al disparo de E-28 y otro al nodo (GPIO6) (D-31) | Cuarto caliente, al alcance desde los bancos | E-28; nodo |
| E-28 | Temporizador redisparable de confirmación (tipo watchdog) en la cadena de las bobinas: abre a P-34 sin un disparo nuevo; se dispara solo por el flanco de cierre de E-27 o E-17 (C-HW-S15) | Caja del contactor | Cadena física |
| E-29 | Avisador de confirmación dentro del cuarto caliente: pitido audible con la puerta cerrada (C-HW-S16) | Cuarto caliente o pared del vestidor | Nodo (relé) |

### 2.2 Cadena de seguridad física — la capa que no depende del software

```
Tablero ── interruptor 2P ── E-23 ── contactor E-01 ── unidad de potencia del Xenio E-25 ── estufa E-06
          (termostato y protector de sobretemperatura en la caja de la sonda; SFE E-24)

 24 V ─[E-02 cordón NC]─[E-03 limitador de techo]─[E-28 confirmación]─┬─────────────── bobina de E-23
                                                                      └─[E-04 cuerda]─●─[E-05 relé del nodo]─●─ bobina de E-01
                                                                    lectura A (GPIO7) ┘                      └ lectura B (GPIO10)
```

**Límite de esta cadena:** E-04 y E-05 actúan solo sobre la bobina de E-01. Con E-01 soldado
no cortan; por eso E-23 (D-18) corta con E-02, E-03 y E-28 aunque E-01 esté soldado, y existe
FR-CAD-02. E-28 va antes de la división (D-32): **en reposo E-28 está abierto** (nadie lo
disparó en los últimos P-34), así que E-23 y E-01 quedan abiertos y el Xenio sin energía aunque
E-01 esté soldado; E-23 se abre al final de cada uso y su espejo se comprueba cada vez
(FR-CAD-02).

**El Xenio va aguas abajo de E-01 y E-23:** cuando la cadena abre, el Xenio entero queda sin
energía. El relé E-26 (X14–X16) solo le dice al Xenio que caliente mientras el nodo late
(FR-XEN-01); **no es un eslabón de seguridad** y la cadena no depende de él. El Xenio recuerda
un apagón y vuelve a calentar si X14 sigue cerrado (manual Xenio §2.3): eso solo puede pasar
con el nodo latiendo dentro de una sesión, con todos sus límites (§4.1).

| ID | Restricción | Fuente |
|---|---|---|
| C-HW-S01 [Must] | La bobina de E-01 debe alimentarse **solo** a través de E-02, E-03, E-28, E-04 y E-05 en serie, y la de E-23 **solo** a través de E-02, E-03 y E-28. Ningún otro camino (puente, selector «manual», salida del ESP32) puede energizar la bobina. | [user] D-02 |
| C-HW-S02 [Must] | El corte por sobretemperatura debe ser **por hardware**: E-03 abre la cadena por sí solo, con rearme manual, y el protector de sobretemperatura de la caja de la sonda del Xenio (circuito A1/A2 hacia la estufa, manual Xenio §3.4) queda conectado y activo. Ninguna salida, orden ni configuración del nodo puede puentearlos ni cambiar su umbral. | [user] D-03, D-04 |
| C-HW-S03 [Must] | E-05 debe cerrar **solo** con un latido dentro de la ventana de P-07, y abrir en ≤ 0,5 s con el latido fuera de ella: nivel fijo alto o bajo, frecuencia baja o alta, pin flotante, reinicio, bucle de reinicios o sin energía. GPIO14 lleva una resistencia externa que lo fija al nivel que abre E-05. | [user] D-02 · [derived] P-07 |
| C-HW-S04 [Must] | E-01 y E-23 deben ser de 2 polos, ≥ 50 A AC-1 (125 % de la carga continua) y dimensionados para la corriente real de E-06 (9 kW a 240 V = 37,5 A, D-22). | [user] D-02 |
| C-HW-S05 [Must] | El ESP32 no conmuta 240 V: solo da el latido de E-05 (como agua:C-HW-23). | [derived] |
| C-HW-S06 [Must] | Ninguna placa del nodo va en el cuarto caliente: allí solo van el cordón E-02 (con su cuerpo según C-HW-S14), E-03, E-07, E-08 (en la salida de aire), E-11, E-20, E-24, E-27, E-29 (si va dentro) y la caja de la sonda del Xenio, todos aptos para alta temperatura y con cable de silicona o fibra de vidrio. | [user] D-11 |
| C-HW-S07 [Must] | El nodo no tiene ninguna salida para cerraduras ni pestillos. | [user] D-05 |
| C-HW-S08 [Must] | La estufa va en un circuito exclusivo con protección diferencial; el nodo, las luces y el extractor van en un circuito aparte respaldado. | [user] D-13 |
| C-HW-S09 [Must] | Ningún corte, latido, reinicio, apagón ni tiempo sin latir del ESP32 puede rearmar E-04 ni detener su cuenta: solo la acción humana de P-24. | [derived] D-02, D-29 |
| C-HW-S11 [Must] | Los cables de E-02, E-03, E-11, E-27 y E-29 van en tubo o canal metálico, lejos de la estufa ([user] ficha §3), sin empalmes dentro del cuarto caliente. | [derived] |
| C-HW-S12 [Must] | La unidad de potencia del Xenio debe admitir la potencia de E-06 con un solo circuito de alimentación: el CX170-U1 admite como mucho 7 kW con una estufa de pared, así que 8 o 9 kW exigen el CX170-U1-15 (10,5 kW), sin Wi-Fi (manual Xenio §1.2 y fig. 6a/6b). Va en una pared fuera del cuarto caliente, en un lugar seco a más de −10 °C y sin empotrar (§3.2). E-01 y E-23 van antes de ella; el cableado del fabricante entre ella y la estufa no cambia. | [derived] manual Xenio · D-22 |
| C-HW-S17 [Must] | E-04 es un temporizador mecánico de cuerda de 60 min como máximo **sin posición de retención** («HOLD», «ON», «∞» o similar) ni puente que lo deje cerrado sin cuenta; se exige en la lista de materiales y se comprueba en la placa y en el montaje. | [user] PM 2026-12-02 · D-29 |
| C-HW-S15 [Must] | E-28 abre su contacto a P-34 (15 min como mínimo, hasta + 5 %) desde el último disparo y lo deja abierto hasta un disparo nuevo. Solo lo dispara el **flanco de cierre** de E-27 o del segundo contacto de E-17: un contacto que sigue cerrado (pegado o trabado) no lo vuelve a disparar. Sin energía queda abierto y, al volver la energía, sigue abierto hasta un disparo nuevo. No tiene entrada del ESP32 ni ajuste por software; su tiempo es un ajuste físico (D-33). | [user] D-31 · [derived] |
| C-HW-S16 [Must] | E-27 es sellado (IP67) y su cable va según C-HW-S11, para que la humedad no lo dispare a ratos. E-27 y E-29 son aptos para la temperatura del sitio donde se montan. E-29 se oye dentro del cuarto caliente con la puerta cerrada y la estufa encendida. | [user] D-31 |
| C-HW-S13 [Must] | Ajustes del Xenio en la puesta en marcha: control remoto (rc) ON; interruptor de seguridad (SAFE) ON con E-24 conectado; pausa (rESt) OFF (D-23); Wi-Fi sin configurar; intervalo de secado OFF; bloqueo del panel sin usar; salidas de luz y ventilador sin conectar. Consigna de temperatura ≤ 90 °C (el máximo del Xenio). | [derived] manual Xenio §2.1–§2.4 · D-23 |
| C-HW-S14 [Must] | E-02 es un cordón tirante a lo largo de los bancos, alcanzable sentado o acostado desde cualquier posición de los bancos y desde el piso, con su extremo junto a la puerta (donde va E-11). Abre su contacto NC al tirar de cualquier punto **y** si el cordón se rompe o se afloja; queda abierto hasta el rearme manual en su cuerpo. El cordón es de un material que no se ablanda a la temperatura del cuarto, y el cuerpo es apto para la temperatura del sitio donde se monta o va fuera del cuarto caliente, con el cordón pasando por la pared. | [user] D-25 |
| C-HW-S10 [Must] | Las lecturas A y B (P-21) leen **abierta** si el optoacoplador o su cable falta (pull-down: sin señal = abierta). | [derived] P-21 |

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| C-HW-S01 | Revisión del esquema y del montaje | Un solo camino a cada bobina: E-01 por E-02, E-03, E-28, E-04 y E-05; E-23 por E-02, E-03 y E-28 | Puente, selector o salida directa | other (revisión) + field |
| C-HW-S02 | Estufa encendida; abrir E-03 (o calentarlo) con el nodo latiendo | E-01 abre; la estufa sin corriente (E-22) | Corriente en la estufa con E-03 abierto | field (puesta en marcha) |
| C-HW-S03 | Firmware de prueba: latido fijo en alto; fijo en bajo; a 4 Hz; a 30 Hz; GPIO14 como entrada sin pull; bucle de reinicios cada 0,3 s | E-05 abre (lectura B) en ≤ 0,5 s en cada caso | E-05 cerrado en algún caso | bench + field |
| C-HW-S03 | Quitar la energía del nodo con la estufa encendida | E-01 abre | Estufa con corriente | field |
| C-HW-S02, S04 | Abrir uno a uno E-02, E-03, E-04 y E-05 con la estufa encendida | La estufa se apaga en cada caso | Algún eslabón que no la apague | field (electricista) |
| C-HW-S15 | Sesión con un firmware de prueba que late sin vigilar la confirmación (nodo que no corta); no pulsar E-27 ni E-17 | E-28 abre entre 15:00 y 15:45; E-01 y E-23 abren; la estufa sin corriente (E-22) | Corriente después de P-34 + 5 % | field (electricista) + bench |
| C-HW-S15 | Igual, pero pulsando E-27 a los 13 min; luego dejar E-27 trabado cerrado | Sigue encendida tras la pulsación; con E-27 trabado, E-28 abre a P-34 del último flanco | Un contacto trabado que mantenga E-28 cerrado | field |
| C-HW-S15 | Con E-28 en cuenta, quitar la energía de 24 V 5 s y volverla | E-28 sigue abierto hasta un disparo nuevo | E-28 cerrado sin disparo | field |
| C-HW-S16 | Estufa encendida, puerta cerrada; hacer sonar E-29 | Se oye en los bancos | No se oye | field |
| C-HW-S01, S04 | Forzar E-01 cerrado (simula soldado, solo el electricista); abrir E-02; luego E-03; luego dejar vencer E-28 | La estufa queda sin corriente cada vez, por E-23 | Corriente con E-01 forzado | field (electricista) |
| C-HW-S17 | Revisión de la lista de materiales y del dial de E-04; girar el dial a cada tope | Sin posición de retención; máximo 60 min; abre a su hora | Una posición que lo deje cerrado sin cuenta | other (revisión) + field |
| C-HW-S09 | Dar cuerda a E-04; sesión; cortar la energía 5 s y 30 min durante la cuenta, y otra vez después de que E-04 abra | E-04 sigue contando sin energía, abre a P-10 y sigue abierto hasta darle cuerda otra vez | Estufa encendida tras P-10 sin darle cuerda | field |
| C-HW-S04, S05, S07, S08, S11 | Revisión del esquema, de la lista de materiales y del montaje | E-01 y E-23 de 2 polos y ≥ 50 A AC-1; el ESP32 sin contactos de 240 V; sin salidas de cerradura; circuitos y diferencial como S08; recorrido de S11 | Algún punto distinto | other (revisión) + field |
| C-HW-S06 | Inspección del cuarto caliente | Solo los equipos de S06 | Otra electrónica dentro | field |
| C-HW-S12, S13 | Revisión de la placa de la unidad de potencia y del menú del Xenio | CX170-U1-15 (o uno de potencia suficiente); rc ON, SAFE ON, rESt OFF, sin Wi-Fi | Potencia o ajuste distintos | field |
| C-HW-S13 | Estufa encendida por el nodo; poner una toalla sobre E-24 | El Xenio muestra «SAFE» y no calienta | Calor con E-24 abierto | field |
| C-HW-S14 | Cuarto a la temperatura de uso; estufa encendida; tirar del cordón en cada extremo y en el centro, sentado, acostado y desde el piso; luego soltar el tensor | E-01 y E-23 abren cada vez y quedan abiertos hasta el rearme manual | Algún punto que no corte, o rearme solo | field (electricista) |
| C-HW-S10 | Desconectar cada optoacoplador | Lectura `abierta`; sin latido | Lectura `cerrada` | bench |

### 2.3 Plataforma y presupuesto de E/S (regla del 80–90 %)

Placa y particiones: agua §2.2 sin cambios; 23 GPIO usables, como en piscina §2.2.

- **P-01** (propuesto): lo crítico va directo a un GPIO (latido de E-05, lecturas A y B,
  pulsador) o a un lazo supervisado del ADS1115 (pánico, detectores); lo demás pasa por un MCP23017, con **≤ 14 de 16**
  posiciones en uso (87 %), leído cada 50 ms (FR-EXP-01).

| Recurso | Fijo | Reserva provisional (Q) | Total | Uso |
|---|---|---|---|---|
| GPIO (23) | 20 (I²C ×2, Ethernet ×5, CS de la sonda, pinza, lecturas A, B y C, radar ×2, pulsador, latido, zumbador, relé E-26, espejo de E-23, botón E-27) | — | 20 | 87 % |
| MCP23017 (16, máx. 14) | 14 (6 entradas y 8 salidas, abajo) | — | 14 | 87 % |
| ADS1115 en 0x48 (4) | 3 (A0 pánico, A1 detectores E-16, A3 referencia de los lazos) | — (con PoE, D-17, no hay Vbat) | 3 | 75 % |

**GPIO directos:**

| GPIO | Función | Igual que |
|---|---|---|
| 8 / 9 | I²C SDA / SCL (MCP23017, ADS1115, E-08, E-09) | agua |
| 1 / 2 / 18 / 21 / 47 | SPI compartido SCLK / MOSI / MISO, CS e INT del W5500 (P-06) | piscina |
| 16 | CS del MAX31865 de E-07 (mismo SPI, P-02) | — |
| 4 | Pinza de la estufa (ADC1_CH3, P-05) | agua |
| 5 | Contacto espejo de E-23 (NC del contactor: alto = E-23 abierto; sin señal = cerrado, que cuenta como pegado; FR-CAD-02) | — (agua §7 no se hereda) |
| 7 | Lectura A: cadena antes de E-05 (P-21; alto = E-02, E-03, E-28 y E-04 cerrados; sin señal = abierta) | — |
| 10 | Lectura B: bobina después de E-05 (P-21; alto = E-05 cerrado; sin señal = abierta) | — |
| 12 / 17 | UART del radar E-10: TX / RX (presencia en movimiento o inmóvil, P-04) | — |
| 11 | Pulsador del vestidor E-17 (a GND, pull-up; P-28) | botón de agua |
| 13 | Relé E-26: habilitación del Xenio, X14–X16 (FR-XEN-01; resistencia externa al nivel que lo deja abierto) | — |
| 14 | Latido del watchdog de hardware de E-05 (P-07; resistencia externa al nivel que abre) | — (mismo número que el relé de agua, otra función; agua:C-HW-23 no aplica) |
| 15 | Zumbador (activo en alto) | agua |
| 6 | Botón «Estoy bien» E-27, segundo contacto (a GND, pull-up; FR-CNF-01) | — |
| 39 | Lectura C: cadena común después de E-28, antes de la división (P-21; alto = E-02, E-03 y E-28 cerrados; sin señal = abierta) | — |
| 40–42 | Libres. Con GPIO39 en uso no hay JTAG externo (ESP-Prog); se depura por el USB-JTAG interno del S3 | — |

**MCP23017 en 0x20** (GPA7 y GPB7 solo como salidas, por las revisiones actuales del chip):

| Entradas (6) | Salidas a relés o LED (8) |
|---|---|
| Auxiliar de E-02 (parada pulsada), auxiliar de E-01 (contactor cerrado), puerta interior E-12, puerta de entrada E-13, ventanas E-14 y E-15 | Indicador E-18 verde, ámbar y rojo; LED de E-17; sirena E-19; luces E-20; extractor E-21; avisador E-29 |

### 2.4 Capas

Las tres capas de agua §2.4: L0, la fundación heredada; L1, los drivers (sonda, radar,
expansor, Ethernet, MQTT); L2, la lógica de §5–§9, que se prueba en host como en agua. La
cadena física de §2.2 está **fuera** de las tres capas: no es software.

---

## 3. Fases

| Fase | Qué entra | Depende de |
|---|---|---|
| 1 | Cadena física (§2.2) con E-28; confirmación «Estoy bien» (FR-CNF-*); Xenio y E-26 (FR-XEN-01); cortes locales (§5–§7); persona dentro (§6); recepción de `casa_cerrada` por MQTT (FR-EST-05) | — |
| 2 | Telemetría y configuración (§8); `precalentar` sigue rechazado (D-24) | — |
| 3 | Comodidad: «sauna lista», secado, luces, indicador (§9) | — |
| 4 | OTA heredada | la auditoría de la OTA de nodo-agua y FR-HER-03 |

Nadie usa el sauna con el nodo hasta cerrar la Fase 1 completa, con las pruebas de campo de
§2.2 hechas por el electricista.

---

## 4. Riesgos, supuestos y decisiones

### 4.1 Análisis de peligros (revisión reforzada)

Todas las filas suponen E-01 sano salvo las dos últimas. Q-15: el propietario acepta el riesgo que queda
con las mitigaciones de D-31…D-34 (2026-12-02).

| Peligro | Capa física que lo para | Capa del nodo | Si el nodo falla |
|---|---|---|---|
| Sobretemperatura (termostato pegado) | Protector de la caja de la sonda del Xenio y E-03 | FR-TMP-01 corta a > 100 °C | E-03 corta igual |
| Algo sobre la estufa (toalla) → incendio | SFE E-24 (el Xenio no calienta), protector del Xenio y E-03 | FR-TMP-02 (subida rápida), FR-FUE-01, enclavados | E-24 y E-03 cortan igual; E-16 solo avisa si el nodo vive |
| Persona desmayada o dormida | **E-28:** sin «Estoy bien» corta a P-34 (15 min como mínimo) | FR-CNF-01/02 avisan a los 13 min y cortan a los 14 con alarma local y alerta; FR-CNF-04 da la alarma si la cadena abre primero; FR-PRS-03 (inmovilidad) | E-28 corta igual a P-34; sin nodo no hay alarma ni alerta |
| Emergencia dentro | Cordón E-02 (desde bancos y piso) | FR-PAN-01 (pánico) | E-02 corta igual |
| Estufa encendida demasiado tiempo | E-04 (1 h desde la cuerda) | FR-EST-04, tope acumulado de P-30 | E-04 corta a P-10 |
| Firmware colgado o en bucle de reinicios | E-05 (watchdog de ventana) | — | E-05 abre en ≤ 0,5 s (C-HW-S03) |
| Firmware que late pero no vigila (falla lógica) | E-28, E-04, E-02, E-03 | — | E-28 corta a P-34 sin confirmación |
| E-05 pegado o su driver en corto | E-28, E-04, E-02, E-03 | Autoprueba de E-05 al empezar cada sesión (FR-EST-08) y lectura B | E-28 y E-04 siguen |
| Expansor MCP23017 colgado | — | FR-EXP-01 corta | — |
| Sonda E-07 desprendida o leyendo bajo | Protector del Xenio y E-03 | FR-TMP-03 (lectura no válida); no ve una sonda que lee bajo | E-03 corta igual |
| Radar que no ve a una persona | E-28, E-02, E-04, E-03 | FR-CNF-*; con radar no válido, FR-PRS-05 | E-28 corta a P-34 |
| Niños o la mascota dentro | E-28 | FR-CNF-* y FR-PRS-06 (aviso con calor que queda) | Un niño que pulsa E-17 abre una sesión que E-28 corta a P-34 si nadie confirma |
| Electrocución con agua cerca | Diferencial del circuito exclusivo (C-HW-S08) | — | Igual |
| Casa vacía | — | FR-EST-05 (con el valor guardado en NVS) | Sin bloqueo; E-04 y E-28 siguen |
| E-27 o su cable que dispara E-28 a ratos (humedad) | E-27 sellado (C-HW-S16) | El nodo corta a los 14 min aunque E-28 siga redisparado | Falla oculta de E-28 hasta la prueba P-31 (riesgo que queda) |
| Pulsador E-17 o E-27 pegado o mojado | E-28 solo se dispara por flanco (C-HW-S15) | P-28 y FR-CNF-03 lo tratan como falla; P-33 corta una sesión sin nadie | Una pulsación falsa da como mucho P-34 de calor |
| Eslabón de la cadena soldado o puenteado (E-02, E-03, E-04, E-28) | Los otros eslabones | Prueba periódica P-31; recorrido de los cables C-HW-S11 | Falla oculta hasta la prueba |
| Lazo de pánico o de detectores en corto | — | P-20 lo ve como falla y corta | — |
| Falla del SPI compartido (W5500 y sonda) | Protector del Xenio y E-03 | FR-TMP-03: sin lectura válida corta (falla hacia apagado; causa común aceptada) | E-03 corta igual |
| Apagón solo del circuito de la estufa durante una sesión | E-28 y E-04 siguen contando | La sesión sigue con todos sus límites | El Xenio vuelve a calentar al volver la energía si X14 sigue cerrado (manual §2.3), solo dentro de la sesión; con el nodo caído, E-05 y E-26 abren |
| Apagón del nodo o de los 24 V | Sin 24 V caen las dos bobinas; E-28 vuelve abierto; E-04 sigue contando | FR-ARR-01 | Nada calienta hasta una pulsación nueva |
| Xenio que no arranca (panel bloqueado, «SAFE», «rESt», falla) | — | Ninguna: la sesión corre sin calor | Falla hacia apagado |
| E-26 pegado cerrado | E-01 y E-23 (el Xenio queda sin energía sin latido) | — | Sin efecto en la seguridad: E-26 no es eslabón |
| **Contactor E-01 soldado** | E-23 con E-02, E-03 y E-28 (en reposo E-28 está abierto, así que el Xenio queda sin energía y su panel no puede encender la estufa); el protector del Xenio y E-24; el interruptor 2P. E-04 y E-05 **no** cortan | FR-CAD-02 (alarma enclavada; pide abrir el interruptor 2P) | E-02, E-03 y E-28 siguen cortando por E-23 |
| **Contactor E-23 soldado** | E-01 con toda la cadena | FR-CAD-02 por su espejo (GPIO5), comprobado cada vez que E-28 vence | Falla oculta hasta que el nodo vuelva |

**Riesgo que queda, aceptado por el propietario (Q-15, 2026-12-02):**

- Una persona desmayada recibe calor hasta 14 min desde la última confirmación (hasta 15:45 si
  el nodo falla y corta E-28) antes del corte, y el cuarto sigue caliente después del corte; el rescate
  depende de la alarma local y de la alerta (FR-CNF-02). Con el nodo caído, el corte llega igual
  pero sin alarma ni alerta.
- Otra persona, o un reflejo, puede pulsar E-27 por quien está desmayado; E-17 desde el vestidor
  también renueva E-28 (D-31), aunque el nodo solo acepta E-27 con alguien dentro.
- E-01 y E-23 soldados a la vez dejan solo el protector del Xenio, E-24 y el interruptor 2P.
- Un eslabón soldado (E-02, E-03, E-04, E-28), o un E-28 que se redispara a ratos, queda oculto
  hasta la prueba P-31.
- Calentando con el cuarto vacío, si alguien entra sin que el radar lo vea ni se abra la puerta
  interior (ya estaba dentro), la confirmación la renueva quien está en el vestidor; quedan
  E-28, E-04 y el corte a P-36.

**Lo que queda si el nodo falla:** E-05 abre si el nodo se cuelga o se reinicia (C-HW-S03), y
E-28 corta a P-34 si el nodo sigue latiendo sin vigilar. Sin red se pierden las alertas
remotas; con el radar caído se pierde el corte por inmovilidad (por eso FR-PRS-05).

### 4.2 Supuestos (de las fuentes)

- El nodo va en el vestidor, en un gabinete IP65, fuera del calor [user].
- Las sondas se validan en el banco a 120 °C antes de instalarlas [user] (D-12).
- El tiempo de encendido del Xenio de EE. UU. llega como mucho a 1:00 (manual Xenio §2.1). Si
  al acabarlo el Xenio deja de calentar con X14 cerrado, una ampliación (D-21) no da más calor;
  eso falla hacia apagado y se comprueba en la puesta en marcha (FR-XEN-01).
- El bloqueo del panel del Xenio impide el arranque remoto (manual §2.4): no se usa (C-HW-S13).
- La instalación de 240 V y del contactor la hace un electricista [user].

### 4.3 Fuera de alcance

Ver §1.3.

### 4.4 Decisiones y propuestas

| ID | Contenido | Estado | Afecta |
|---|---|---|---|
| D-01 | Estufa eléctrica; la automatización puede cortar el calor, no solo avisar | [user] A-26 | §1.1 |
| D-02 | Contactor 2P ≥ 40 A AC-1 con una cadena física en serie: parada, limitador de techo, temporizador (mecánico, D-29) y relé del nodo con watchdog de hardware | [user] diseño de control | §2.2 |
| D-03 | Nunca reemplazar el limitador físico por software; la estufa conserva su limitador | [user] A-26 | C-HW-S02 |
| D-04 | > 100 °C corta el nodo; a 110 °C actúa también el limitador físico E-03 (P-35) (E-07 junto a la sonda del Xenio, D-30) | [user] A-26 | FR-TMP-01, E-03 |
| D-05 | Nunca trabar las puertas: siempre abren empujando | [user] A-26 | C-HW-S07 |
| D-06 | La alarma local y los cortes no dependen de internet: corren en el nodo | [user] A-26 | FR-HER-02 |
| D-07 | Encendido remoto solo con la puerta interior cerrada, sin nadie dentro, la casa no en «casa cerrada» y con tiempo máximo de precalentamiento; si la puerta se abre sin persona detectada, corta y avisa | [user] A-26 | FR-EST-02/03 |
| D-08 | Con la casa en «casa cerrada», estufa bloqueada | [user] A-26 | FR-EST-05 |
| D-09 | Sesión: aviso a los 15 min (luz que parpadea) y alerta a los 25 min | [user] A-26 | FR-PRS-01/02 |
| D-10 | Pánico: corta la estufa, luz al máximo y alerta inmediata | [user] A-26 | FR-PAN-01 |
| D-11 | Electrónica en el vestidor; en el cuarto caliente solo sondas y cables aptos | [user] | C-HW-S06 |
| D-12 | Sondas validadas a 120 °C antes de instalarlas | [user] | §4.2 |
| D-13 | Circuito exclusivo con diferencial para la estufa; circuito aparte respaldado para el nodo, las luces y el extractor | [user] | C-HW-S08 |
| D-15 | Sonda E-07: PT1000 con MAX31865 (P-02) | [user] PM 2026-12-02 (Q-03) | FR-TMP-* |
| D-16 | La temperatura la regula solo el termostato de la estufa; el nodo habilita, corta y avisa | [user] PM 2026-12-02 (Q-04) | §1.3 |
| D-17 | Enlace por Cat6 con PoE desde el rack; los tubos hasta el vestidor ya están | [user] PM 2026-12-02 (Q-05) | §2.3, §10 |
| D-18 | Segundo contactor E-23 en serie, con su bobina solo a través de E-02 y E-03 (y E-28, D-32) | [user] PM 2026-12-02 (Q-09) | §2.2 |
| D-19 | E-05: relé de contactos guiados con watchdog de ventana discreto (sin microcontrolador) | [user] PM 2026-12-02 (Q-12) | C-HW-S03, P-07 |
| D-20 | E-01 (y E-23) con contactos espejo (IEC 60947-4-1, anexo F) | [user] PM 2026-12-02 (Q-13) | P-17, FR-CAD-02 |
| D-21 | Ampliar la sesión solo desde el pulsador del vestidor E-17, nunca a distancia | [user] PM 2026-12-02 (Q-14) | FR-EST-04, P-28 |
| D-22 | Estufa de pared Harvia KIP o Virta, 240 V monofásica, 8 o 9 kW según las medidas reales del cuarto (se prefiere 9 kW), con control Harvia Xenio; el Wi-Fi del Xenio no se configura. 208 V queda pendiente de la acometida (el Xenio de 208 V es trifásico y no aplica) | [user] PM 2026-12-02 (Q-01) | E-06, E-25, C-HW-S12 |
| D-23 | El nodo usa la entrada «remote switch» X14–X16 del Xenio con el relé seco E-26, **además** del contactor E-01, que sigue siendo el corte de potencia. Exige el SFE E-24 (IEC/EN 60335-2-53, manual §2.3). Pausa rESt OFF: todo arranque sale de una pulsación humana de E-17 en el vestidor, no de un programa (el manual la exige con arranques por programa); el límite entre sesiones lo pone P-30 | [user] PM 2026-12-02 (Q-02) · [derived] | E-24, E-26, C-HW-S13, FR-XEN-01 |
| D-24 | Sin precalentamiento remoto en esta versión: «el sauna nunca se enciende desde el celular». `precalentar` se rechaza siempre. Habilitarlo exige una versión nueva del FSD, con rESt ON (manual §2.3) y E-04 con cuerda dada | [user] PM 2026-12-02 (Q-01); confirmado por el PM: el sauna nunca se enciende desde el celular | FR-EST-02, §11 |
| D-25 | E-02 es un **cordón** de emergencia a lo largo de los bancos, no un hongo (C-HW-S14) | [user] propietario 2026-12-02 | E-02, C-HW-S06, C-HW-S14 |
| D-26 | E-16: un detector de calor de temperatura fija (no de humo: el vapor del vestidor da falsas alarmas) en el techo del vestidor, contacto NC en el lazo de P-20. El del alero (A-22) no va a este nodo | [user] PM 2026-12-02 (Q-06) | E-16, FR-FUE-01 |
| D-27 | Luces E-20 solo encender y apagar, por relé del nodo; la salida de luz del Xenio no se usa (solo se maneja desde su panel y queda sin energía cuando E-01 abre, y el pánico necesita luz) | [user] PM 2026-12-02 (Q-07) | E-20, FR-COM-03 |
| D-28 | Extractor E-21 de 120 V por relé del nodo; la salida de ventilador del Xenio y su intervalo de secado no se usan (el secado P-16 corre después del corte, con el Xenio sin energía) | [user] PM 2026-12-02 (Q-08) | E-21, FR-SCD-01 |
| D-29 | E-04 es un temporizador mecánico de cuerda (1 h, D-34): cuenta sin alimentación, un apagón no lo rearma ni lo para, y solo se rearma dándole cuerda | [user] PM 2026-12-02 (Q-10); aceptado por el PM, máximo 60 min, la cuerda se da en persona en cada sesión | E-04, P-10, P-24, C-HW-S09 |
| D-30 | E-07 junto a la caja de la sonda del Xenio: en la pared sobre la estufa, en su eje vertical, a 100 mm del techo y a ≥ 1000 mm de cualquier respiradero (manual Xenio §3.3, fig. 8 y 9); si el manual de la estufa pide otra cosa, manda ese. El umbral de D-04 se queda en 100 °C: 10 °C sobre la consigna máxima del Xenio (90 °C, medida en ese punto) y por debajo de los 110 °C del rango de su caja de sonda | [user] PM 2026-12-02 (Q-11) · [derived] | E-07, FR-TMP-01 |
| D-31 | Q-15 aceptada con mitigaciones: confirmación periódica «Estoy bien» con el botón E-27 dentro del cuarto caliente. Cada P-34: a los 13 min luz y pitido dentro; pulsar renueva P-34; sin pulsar, corte con alerta (D-35: el nodo corta a P-34 − 1 min, antes que E-28) (Telegram vía HA) y alarma local. El corte es **por hardware** (E-28), independiente del ESP32. E-17 también dispara E-28 (en persona, en el vestidor), para el calentamiento con el cuarto vacío; el nodo, con alguien dentro, solo acepta E-27 | [user] propietario 2026-12-02 (Q-15) · [derived] | E-27, E-28, E-29, C-HW-S15/S16, FR-CNF-* |
| D-32 | E-28 va en la cadena común, antes de la división hacia las bobinas de E-23 y E-01, para que también corte con E-01 soldado y deje el Xenio sin energía en reposo | [derived] D-18, D-31 | §2.2, C-HW-S01 |
| D-33 | Aprendizaje (A-31): el intervalo P-34 solo cambia por una **sugerencia** aprobada por el propietario, entre 10 y 20 min; el cambio es un ajuste físico de E-28 y una constante nueva del firmware, nunca automático. E-03, E-04, E-28 y los 100 °C nunca se aprenden ni se cambian por software | [user] propietario 2026-12-02 (Q-15) | FR-APR-01, FR-CFG-01 |
| D-34 | E-04 baja a 1 h (práctica residencial de UL 875); se renueva solo en persona en el vestidor, dándole cuerda junto al gesto de ampliar de E-17 (D-21) | [user] propietario 2026-12-02 (Q-15) | P-10, P-24, P-09 |
| D-35 | Fase «calentando» con el cuarto vacío: tope propio de 60 min (P-36), E-28 renovado en persona desde el vestidor; P-33 solo después de que alguien entró; con presencia o la puerta interior abierta, reglas de sesión con persona. E-04 sin posición de retención (C-HW-S17). El nodo corta a los 14 min, antes que E-28 (≥ 15 min), y toda apertura de la cadena da alarma (FR-CNF-04) | [user] PM 2026-12-02 (ronda 3) | P-18, P-33, P-34, FR-CAL-01, FR-CNF-04, C-HW-S17 |
| D-36 | Lectura C del estado de E-28 en GPIO39 (20 de 23, 87 %) | [user] PM 2026-12-02 (ronda 3) | P-21, P-17, FR-CNF-04 |
| D-14 | Los avisos al teléfono los manda HA por Telegram (2026-12-02); el nodo solo publica eventos | [user] | §11 |
| P-01 | Reparto de pines (§2.3) | propuesto | §2.3 |
| P-02 | Sonda E-07: PT1000 con MAX31865 por SPI (precisión ± 1 °C hasta 120 °C) | aceptado (D-15) | FR-TMP-* |
| P-03 | E-08 y E-09: SHT41 en I²C (0x44 y la variante de 0x45); si el cable de E-08 pasa de 1 m, con un extensor de I²C | propuesto | FR-SCD-01 |
| P-04 | E-10: radar mmWave de 24 GHz por UART que distinga persona en movimiento e inmóvil; sin datos válidos > 5 s = radar no válido | propuesto | FR-PRS-* |
| P-05 | E-22: pinza no invasiva de 50 A → 1 V (SCT-013-050) en el ADC1, como agua:C-HW-25 | propuesto | FR-CAD-02, §11 |
| P-06 | Enlace por cable (D-17) con W5500 y portal por SoftAP solo en la puesta en marcha, como piscina:P-22 y piscina:P-23 | propuesto | §2.3, §10 |
| P-07 | Comportamiento exigido a E-05 (circuito discreto de contactos guiados, D-19): latido en onda cuadrada de 10 Hz, que la tarea de control conmuta por software **después** de revisar todas las condiciones de corte en ese ciclo (nunca un periférico LEDC/RMT ni una interrupción de temporizador). E-05 es un watchdog de **ventana**: cierra solo tras 5 periodos seguidos entre 80 y 125 ms, y abre en ≤ 0,5 s con un periodo fuera de esa ventana | propuesto | C-HW-S03 |
| P-08 | Tiempos de reacción: ciclo de control y muestreo de las entradas cada 50 ms (el latido cambia una vez por ciclo: periodo de 100 ms, dentro de P-07); confirmación con 3 muestras seguidas; latido parado en **≤ 1 s desde el estímulo** | propuesto | FR-EST-*, FR-PAN-*, FR-PRS-*, FR-TMP-*, FR-FUE-01, FR-EXP-01 |
| P-09 | Tiempo máximo por software: 60 min desde el **primer latido** (el calentamiento cuenta), ampliable solo en persona en el vestidor: gesto de ampliar de E-17 (P-28) con menos de 15 min restantes suma 15 min, hasta 105 min en total; además hay que darle cuerda a E-04, o E-04 corta a su hora | propuesto | FR-EST-04 |
| P-10 | Temporizador E-04: como mucho 1 h desde que se le da cuerda (D-29, D-34) | [user] D-34 | E-04 |
| P-11 | Precalentamiento remoto máximo: 60 min, dentro de P-09 | propuesto | FR-EST-02 |
| P-12 | Presencia inmóvil: 3 min solo con blanco inmóvil durante una sesión con persona | propuesto | FR-PRS-03 |
| P-13 | Subida rápida: > 4 °C/min sostenida 2 min; se ajusta con la curva medida en la puesta en marcha (FR-TMP-02, campo) antes del primer uso, sin bajar de la subida normal medida + 50 % | propuesto | FR-TMP-02 |
| P-14 | Consigna de «sauna lista»: 80 °C de fábrica, configurable de 40 a 90 °C (el rango del Xenio) | propuesto | FR-COM-01 |
| P-15 | Rearme de un corte enclavado: causa despejada, temperatura < 90 °C y pulsación larga de E-17 (pulsar después de soltar, P-28) | propuesto | §5–§7 |
| P-16 | Secado: extractor 30 min al terminar la sesión, o hasta humedad < 60 % en E-08 | propuesto | FR-SCD-01 |
| P-17 | Contactor pegado: (a) E-01: auxiliar de E-01 cerrado, o corriente > 2 A, con la lectura B abierta durante 5 s; (b) E-23: espejo de E-23 (GPIO5) sin indicar abierto 2 s después de que la lectura C abre | propuesto | FR-CAD-02 |
| P-18 | Uso de la estufa en dos estados: **calentando** (desde la pulsación corta de E-17 en reposo, con el cuarto vacío) y **sesión con persona** (desde que el radar ve presencia dentro o se abre la puerta interior durante el calentamiento). Termina con una pulsación corta de E-17, con cualquier corte o al llegar a P-09. Los 15 y 25 min de D-09 cuentan desde que empieza la sesión con persona | propuesto | FR-PRS-*, FR-EST-*, FR-CAL-01 |
| P-19 | Periodo de publicación de temperatura, humedad y corriente: 30 s | propuesto | FR-TEL-01 |
| P-20 | Pánico (E-11) y detector (E-16) son contactos NC con resistencia de fin de línea, leídos por el ADS1115 como el lazo de agua:C-HW-26: abierto, corto o fuera de banda = alarma y corte | propuesto | FR-PAN-01, FR-FUE-01 |
| P-21 | Lecturas A, B y C con optoacopladores sobre la tensión de la bobina: C después de E-02, E-03 y E-28 (antes de la división); A después de E-04; B después de E-05 | propuesto | FR-CAD-01, FR-EST-08 |
| P-24 | E-04 se rearma **solo con una acción humana**: darle cuerda en el vestidor; no pasa por el ESP32 ni por ninguna tensión (D-29). Antes de cada sesión se le da cuerda y después se pulsa E-17; para ampliar, otra vez cuerda y el gesto de ampliar (D-34) | propuesto | C-HW-S09 |
| P-25 | `precalentar` exige el radar válido y sin presencia durante los últimos 5 min | propuesto | FR-EST-02 |
| P-26 | Durante un precalentamiento, con presencia detectada, hay 30 s para iniciar la sesión con E-17 | propuesto | FR-EST-03, FR-PRS-04 |
| P-27 | Con el radar no válido, la sesión corta a los 25 min (la hora de la alerta de D-09) | propuesto | FR-PRS-05 |
| P-28 | Pulsador E-17 (todos sus gestos; los de agua §8 no se heredan): una pulsación cuenta al soltar; toda pulsación dispara además E-28 por hardware. **Con zumbador o sirena de alarma sonando** (el aviso de confirmación de E-29 no cuenta), la primera pulsación corta solo los calla y nunca enciende. **Reposo:** corta (< 1 s) = encender (empieza calentando, P-18). **Calentando o en sesión con persona:** corta = apagar, en el acto. De 1 a 3 s = renovar y ampliar: renueva la confirmación solo calentando (FR-CNF-01) y amplía según P-09; el zumbador confirma con un pitido (renovado) o dos (renovado y ampliado). Larga (≥ 3 s) = rearme o reconocimiento (P-15, FR-CAD-02, P-29). Ningún gesto borra la red ni abre el portal. Pulsado más de 30 s, o más de 5 cambios en 1 s, = falla del pulsador, que se ignora hasta 10 s en reposo | propuesto | FR-EST-07, P-15 |
| P-29 | Confirmación de la sesión larga: 5 min tras la alerta de 25 min | propuesto | FR-PRS-02 |
| P-30 | Pausa y tope acumulado: como mucho 105 min de latido en cualquier ventana de 3 h; al llegar (o tras un `tiempo_maximo`), 60 min sin latir antes de otra sesión (si se pulsa antes, `intento_saltar_limite`). El tiempo acumulado y el inicio de la pausa se guardan en NVS; tras un reinicio sin hora válida, el nodo no da por pasado ningún tiempo: conserva lo acumulado y, si la pausa estaba en curso, la cuenta entera desde el arranque | propuesto | FR-EST-04, FR-EST-07 |
| P-31 | Prueba periódica guiada de la cadena, cada mes: el nodo publica `prueba_cadena_pendiente`; con la estufa encendida la persona tira del cordón E-02 y el nodo comprueba el auxiliar de E-02, la lectura A, E-01 abierto y el espejo de E-23 abierto; luego, en otra sesión, deja vencer E-28 sin confirmar y el nodo comprueba lo mismo; E-03 lo prueba el electricista cada año | propuesto | FR-CAD-03 |
| P-32 | Calor que queda: 50 °C | propuesto | FR-PRS-06 |
| P-33 | Sesión sin nadie: en una sesión con persona, con el radar válido y sin presencia durante 10 min seguidos, el nodo corta y publica `sesion_sin_presencia`; no aplica mientras está calentando | propuesto | FR-PRS-07 |
| P-34 | Intervalo de confirmación: E-28 ajustado a **15 min como mínimo** (15 a 15:45 con su tolerancia); el nodo avisa a los 13 min y corta él mismo a los 14 min, siempre antes que E-28. Las dos cuentas empiezan en el **flanco de cierre** de E-27 o E-17. Cambia solo según D-33, entre 10 y 20 min (el nodo, siempre 1 min antes que el mínimo de E-28) | [user] D-31, D-33 | FR-CNF-*, C-HW-S15 |
| P-35 | E-03: disparo fijo de 110 °C, en el techo sobre la estufa; en la puesta en marcha se comprueba que no dispara con la consigna del Xenio en 90 °C | propuesto | E-03, C-HW-S02 |
| P-36 | Tope del calentamiento con el cuarto vacío: 60 min desde el primer latido; al llegar sin que nadie entre, corte y `calentamiento_sin_uso` | [user] PM 2026-12-02 | FR-CAL-01 |

---

## 5. Estufa: encendido, arranque y cortes del nodo — Fase 1 y 2

El nodo «permite» la estufa manteniendo el latido de E-05. Los eslabones E-02…E-04 cortan sin
el nodo.

- **FR-EST-01** [Must] [derived] D-02: el nodo solo late con: lectura A cerrada, sin corte
  enclavado, `casa_cerrada`=false, lectura válida de E-07, expansor sano (FR-EXP-01), cada entrada de seguridad
  leída hace ≤ 300 ms (una más vieja cuenta como no válida y corta), la confirmación vigente
  (FR-CNF-01) y una sesión (P-18) en curso (o un precalentamiento, solo si se habilita, D-24).
- **FR-EST-02** [Must] [user] D-24: en esta versión, la orden remota `estufa/set` con
  `precalentar` se rechaza **siempre** con `rechazado:no_habilitado` y el nodo no late por ella.
  Lo que sigue (D-07) queda escrito para una versión futura y **no es normativo** ahora: se
  aceptaría solo con la puerta interior cerrada, P-25, P-30, `casa_cerrada`=false y sin corte
  enclavado; si no, `rechazado:<motivo>`; duraría como mucho P-11. FR-EST-03, FR-PRS-04 y la
  parte de precalentamiento de FR-PRS-05 solo aplican si se habilita.
- **FR-EST-03** [Must] [user] D-07: durante un precalentamiento, si la puerta interior se abre
  sin presencia detectada, el nodo corta en ≤ P-08 y publica `precalentamiento_abierto`. Con
  presencia detectada, aplica FR-PRS-04.
- **FR-EST-04** [Must] [user] D-21: al llegar a P-09 el nodo corta y publica `tiempo_maximo`.
  Una orden remota que pida ampliar se rechaza con `rechazado:limite` y publica
  `intento_saltar_limite` ([user] A-26).
- **FR-EST-05** [Must] [user] D-08: con `casa_cerrada`=true el nodo corta en ≤ P-08 y rechaza
  toda orden de encender con `rechazado:casa_cerrada`. El último valor recibido se guarda en
  NVS y sigue valiendo sin red; sin valor guardado, vale `true`.
- **FR-EST-06** [Must] [derived] D-06: sin red, el pulsador E-17 sigue encendiendo y apagando
  con los mismos límites; la orden remota no existe sin red.
- **FR-EST-07** [Must] [derived]: todo corte termina la sesión. Volver a encender exige una
  pulsación nueva de E-17 (P-28), y siempre P-30 (o un `precalentar`, solo si se habilita, D-24);
  si el corte está enclavado, antes el rearme de P-15.
- **FR-EST-08** [Must] [derived] P-21: al empezar cada sesión, con E-26 abierto, el nodo da
  latido, comprueba la lectura B cerrada en ≤ 1 s y la corriente de E-22 en 0 (E-26 abierto), para el latido y comprueba que la lectura B
  abre en ≤ 0,5 s; solo entonces sigue. Si la corriente no es 0, no sigue, publica `xenio_sin_habilitar_calienta`, activa la
  sirena y enclava hasta P-15. Si E-05 no abre, publica `rele_pegado`, activa la
  sirena y no vuelve a latir hasta un rearme P-15. Si la lectura B no cierra, no sigue y
  publica `rele_no_cierra`.
- **FR-EST-09** [Must] [derived]: en todo momento, con el latido parado más de 1 s y la lectura
  B cerrada, el nodo publica `rele_pegado` en ≤ 2 s desde que paró el latido, activa la sirena y enclava hasta P-15 (con la
  lectura B abierta y E-01 o la corriente activos, aplica FR-CAD-02).
- **FR-XEN-01** [Must] [derived] D-23: el nodo cierra E-26 (X14–X16) solo mientras late, 2 s
  después de pasar FR-EST-08 y de ver el auxiliar de E-01 cerrado, y lo abre en el mismo ciclo en que deja de latir (≤ P-08). E-26 es NA y queda abierto sin energía,
  con GPIO13 flotante y durante todo arranque (resistencia externa). Ninguna orden remota mueve
  E-26. E-26 no es eslabón de seguridad: con E-26 pegado, la cadena (§2.2) corta igual.
- **FR-ARR-01** [Must] [derived]: tras cualquier arranque (reinicio, watchdog, apagón,
  brown-out, OTA), el nodo no late hasta una pulsación nueva de E-17 y P-30; ninguna sesión
  sigue sola.
- **FR-CFG-01** [Must] [derived]: todo valor de §5–§7 (100 °C de D-04, los 15 y 25 min de D-09,
  P-04, P-07…P-13, P-15, P-17, P-18, P-20, P-25…P-34) es constante del firmware; la configuración por
  MQTT no los cambia; tampoco la habilitación de `precalentar` (D-24). Solo P-14, P-16 y P-19
  se configuran.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-EST-01 | Lectura A abierta; pulsar E-17 | Sin latido | Latido | host + bench |
| FR-EST-02 | Reposo con todas las condiciones de D-07 cumplidas; `precalentar` | `rechazado:no_habilitado`; sin latido; E-26 abierto | Latido o E-26 cerrado | host + bench |
| FR-EST-03 | Precalentando; abrir la puerta interior sin presencia | Latido parado ≤ P-08; evento | Seguir calentando | host + bench |
| FR-EST-04 | Sesión; reloj simulado a P-09; orden remota de ampliar | Corte; `rechazado:limite`; evento | Latido después de P-09 | host |
| FR-EST-05 | Sesión; `casa_cerrada`=true; luego reiniciar sin red | Latido parado ≤ P-08; tras el reinicio sigue bloqueado | Latido | host + bench |
| FR-EST-06 | Sin red; pulsar E-17 | Sesión con los mismos límites | Sesión sin límites | bench |
| FR-EST-07 | Corte por `tiempo_maximo`; esperar sin pulsar | Sin latido | Volver a latir solo | host |
| FR-EST-08 | Lectura B simulada siempre cerrada; pulsar E-17 | `rele_pegado`; sirena; sin sesión | Sesión con E-05 sin comprobar | host + bench |
| FR-EST-09 | Sin sesión; lectura B simulada cerrada | `rele_pegado` ≤ 2 s; sirena | Silencio | host + bench |
| FR-XEN-01 | Pulsar E-17; luego cada corte de §5–§7; luego reiniciar y quitar la energía del nodo | E-26 cerrado solo con latido; abierto ≤ P-08 tras cada corte, en el arranque y sin energía | E-26 cerrado sin latido | host + bench |
| FR-XEN-01 | Puesta en marcha: sesión; ampliar con E-17 pasada 1 h | Se anota si el Xenio sigue calentando tras su 1:00 (§4.2) | — | field |
| FR-XEN-01 | Puesta en marcha: pulsar E-17 con el Xenio sin energía | El Xenio arranca y calienta al recibir energía con X14 ya cerrado | Sin calor (se anota y se ajusta FR-XEN-01) | field |
| FR-EST-08 | Lectura B simulada que no cierra; pulsar E-17 | `rele_no_cierra`; sin sesión; E-26 abierto | Sesión | host + bench |
| FR-ARR-01 | Sesión; reiniciar el nodo | Sin latido tras el arranque hasta pulsar | Latido sin pulsación | bench |
| FR-CFG-01 | Configuración por MQTT con 120 °C o P-09 = 300 min | Rechazo; los límites no cambian | Límite cambiado | host |

## 6. Persona dentro — Fase 1

- **FR-PAN-01** [Must] [user] D-10: con el pánico activo o su lazo en falla (P-20), el nodo corta en ≤ P-08,
  enciende las luces E-20, activa la sirena E-19 y el indicador rojo, y publica `panico`. El
  corte queda enclavado hasta P-15.
- **FR-PAN-02** [Must] [user]: con el auxiliar de E-02 activo, el nodo publica
  `parada_emergencia`, corta en ≤ P-08 y enclava hasta P-15.
- **FR-PRS-01** [Must] [user] D-09: a los 15 min de sesión, el LED de E-17 y el indicador
  parpadean.
- **FR-PRS-02** [Must] [user] D-09: a los 25 min de sesión, el nodo publica `sesion_larga` (HA
  lo pasa a la alerta de la casa y del teléfono) y activa el zumbador; [derived] si nadie
  confirma con E-27 dentro de P-29, corta.
- **FR-CNF-01** [Must] [user] D-31: mientras late, el nodo cuenta P-34 desde el flanco de cierre
  de la pulsación de E-17 que empezó el uso y desde cada flanco de cierre válido. Calentando,
  valen E-27 y el gesto de renovar de E-17 (P-28); en una sesión con persona, solo E-27. A
  P-34 − 2 min (13) hace parpadear E-20 y suena E-29; una pulsación válida renueva P-34 y calla el aviso.
- **FR-CNF-02** [Must] [user] D-31: a P-34 − 1 min (14) sin pulsación válida, el nodo corta en
  ≤ P-08, publica `sin_confirmacion` (HA lo pasa a Telegram), activa la sirena E-19 y el
  indicador rojo, enciende E-20 y enclava hasta P-15. El corte físico de E-28 no depende de esto.
- **FR-CNF-03** [Must] [derived]: E-27 pulsado más de 30 s, o con más de 5 cambios en 1 s, es
  falla del botón: no renueva, el nodo publica `boton_confirmacion_falla` y aplica FR-CNF-02 (corte a
  P-34 − 1 min).
- **FR-CNF-04** [Must] [derived]: si la cadena se abre (lectura C o A) mientras el nodo late,
  o en los P-08 después de dejar de latir por una causa que no es suya, el nodo activa la sirena E-19 y el indicador rojo, enciende E-20, publica
  `cadena_abierta` con la causa (auxiliar de E-02 = cordón; C abierta sin E-02 = E-03 o E-28;
  C cerrada y A abierta = E-04) y enclava hasta P-15. Si pasaron 13 min o más desde la última
  pulsación válida, publica además `sin_confirmacion` (FR-CNF-02).
- **FR-CAL-01** [Must] [user] PM 2026-12-02: calentando con el cuarto vacío, P-33 no aplica, el
  nodo corta a P-36 y la confirmación se renueva en persona desde el vestidor (FR-CNF-01). Si el
  radar ve presencia dentro o se abre la puerta interior, pasa en ≤ P-08 a sesión con persona,
  con todas sus reglas.
- **FR-APR-01** [Must] [user] D-33: el nodo no cambia P-34 por sí mismo ni por configuración
  MQTT; la sugerencia de A-31 se publica en HA para que el propietario la apruebe, y aplicarla exige
  firmware nuevo y el ajuste físico de E-28, entre 10 y 20 min. E-03, E-04, E-28 y los 100 °C no
  tienen camino de cambio por software.
- **FR-PRS-03** [Must] [user] A-26: con solo blanco inmóvil durante P-12, el nodo publica
  `presencia_inmovil`, activa la sirena y corta en ≤ P-08 desde que se cumple P-12; enclava
  hasta P-15.
- **FR-PRS-04** [Must] [user] A-26: con presencia y sin sesión (alguien entra durante un
  precalentamiento), el nodo publica `presencia_sin_sesion` y corta en ≤ P-08 si no se inicia la
  sesión dentro de P-26.
- **FR-PRS-05** [Must] [derived]: con el radar no válido (P-04), el nodo publica la falla y
  corta a P-27, calentando o en sesión con persona; calentando, la puerta interior sigue
  pasando a sesión con persona (FR-CAL-01).
- **FR-PRS-07** [Must] [derived]: al cumplirse P-33, el nodo corta en ≤ P-08 y publica
  `sesion_sin_presencia`.
- **FR-PRS-06** [Must] [user] A-26: con presencia, sin sesión ni precalentamiento y E-07 > P-32
  (calor que queda), el nodo publica `presencia_cuarto_caliente` y activa el zumbador en ≤ P-08 + 1 s.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-PAN-01 | Sesión; abrir el lazo de pánico; luego ponerlo en corto | Latido parado ≤ P-08; luces, sirena; evento | Seguir latiendo | host + bench |
| FR-PAN-01 | Tras el pánico, cerrar el contacto y reiniciar | Sigue cortado hasta P-15 | Rearme solo por reiniciar | bench |
| FR-PAN-02 | Sesión; auxiliar de E-02 activo | Corte; evento; enclavado | Seguir latiendo | host + bench |
| FR-PRS-01 | Sesión con persona, pulsando E-27 cada 10 min; reloj a 15 min | LED e indicador parpadean | Sin aviso | host |
| FR-PRS-02 | Sesión con persona, radar que la pierde a los 20 min, pulsando E-27 cada 10 min; reloj a 25 min | Evento y zumbador | Sin alerta por no ver presencia | host |
| FR-PRS-03 | Radar simulado con blanco inmóvil P-12 | Corte ≤ P-08 tras P-12; sirena; evento | Sin corte | host + bench |
| FR-PRS-04 | Precalentando; presencia sin pulsar E-17 | Corte a P-26 + P-08; evento | Seguir calentando | host + bench |
| FR-PRS-05 | UART del radar muda; sesión con persona; reloj a P-27; luego lo mismo calentando | Falla; corte a P-27 en los dos casos | Sesión hasta P-09 | host + bench |
| FR-PRS-02 | Sesión con persona y presencia, pulsando E-27 a los 10 y 20 min; reloj a 25 min; no confirmar la alerta | Corte a 25 min + P-29 (antes, si vence FR-CNF-02) | Seguir calentando | host |
| FR-PRS-07 | Sesión con persona, pulsando E-27 cada 10 min; radar válido sin presencia 10 min | Corte ≤ P-08; evento | Seguir calentando | host |
| FR-PRS-03, FR-PRS-07, FR-CNF-01 | Puesta en marcha: una persona inmóvil sentada y acostada en cada banco y en el piso, puerta cerrada | El radar la ve en cada posición | Una posición sin detección (se mueve E-10 o se anota en §4.1) | field |
| FR-CNF-01 | Sesión con presencia; reloj a 13 min; pulsar E-27 | Aviso (E-20 y E-29) a los 13 min; renovado; sin corte a los 15 | Corte con la pulsación hecha | host + bench |
| FR-CNF-01 | Sesión con presencia; reloj a 13 min; gesto de renovar en E-17 | Sigue el aviso; corte a los 14 min (FR-CNF-02) | Renovar desde fuera con alguien dentro | host |
| FR-CNF-02 | Sesión; no pulsar nada | Corte a P-34 + P-08; `sin_confirmacion`; sirena; enclavado | Seguir latiendo | host + bench |
| FR-CNF-03 | E-27 simulado cerrado fijo | Falla publicada; corte a P-34 | Renovar con el botón trabado | host + bench |
| FR-CNF-02 | Prueba de robustez, fuera de C-HW-S15: E-28 simulado a 14:15; sin pulsar | El nodo corta a los 14 min con alarma completa antes de que abra E-28 | Corte sin alarma | host + bench |
| FR-CNF-04 | Sesión; abrir la lectura C sin el auxiliar de E-02, a los 13:30 de la última pulsación; rearmar (P-15) y empezar otra sesión; abrir solo la A; luego apagar con E-17 y esperar a que E-28 venza | `cadena_abierta` (E-03 o E-28) y `sin_confirmacion`; sirena; luego `cadena_abierta` (E-04); tras apagar, sin alarma cuando vence E-28 | Sesión que termina en silencio, o alarma tras un apagado normal | host + bench |
| FR-CAL-01 | Calentando con el cuarto vacío; 20 min sin presencia; renovar con E-17 a los 12 min; luego presencia en el radar | Sin corte por P-33; renovado; pasa a sesión con persona | Corte por P-33 calentando, o seguir sin reglas de sesión | host |
| FR-CAL-01 | Calentando; nadie entra; renovar con E-17 cada 12 min y dar cuerda otra vez a E-04 | Corte a P-36; `calentamiento_sin_uso` | Seguir calentando | host |
| FR-APR-01 | Configuración por MQTT con P-34 = 30 min | Rechazo; P-34 sin cambio | P-34 cambiado | host |
| FR-PRS-06 | Sin sesión; E-07 a 70 °C; presencia | Evento; zumbador | Silencio | host |

## 7. Temperatura, fuego, cadena y expansor — Fase 1

- **FR-TMP-01** [Must] [user] D-04: con E-07 > 100 °C, el nodo corta en ≤ P-08, publica
  `sobretemperatura` y enclava hasta P-15. El corte físico de E-03 no depende de esto.
- **FR-TMP-02** [Must] [user] A-26: al cumplirse P-13, el nodo corta en ≤ P-08, publica
  `subida_rapida` y enclava hasta P-15.
- **FR-TMP-03** [Must] [derived]: con E-07 sin lectura válida (falla del MAX31865, abierto o
  corto), el nodo corta en ≤ P-08 y publica la falla; no se enciende hasta que vuelva una
  lectura válida.
- **FR-FUE-01** [Must] [user] A-26: con E-16 activo o su lazo en falla (P-20), el nodo
  corta en ≤ P-08, activa la sirena, publica `calor_vestidor` y enclava hasta P-15.
- **FR-CAD-01** [Must] [derived] P-21: el nodo publica en ≤ 1 s `cadena` = `cerrada`/`abierta`
  (lecturas C y A) y `rele` (lectura B); con la lectura A abierta no late (FR-EST-01).
- **FR-CAD-02** [Must] [derived]: con P-17, el nodo publica `contactor_pegado`, activa la sirena
  y el indicador rojo, y **enclava** la alarma hasta que el auxiliar de E-01 esté abierto, la
  corriente en 0 y alguien la reconozca con la pulsación larga de E-17. Los ciclos del
  termostato de la estufa no la apagan. Aplica a E-01 y a E-23 (P-17 a y b); el evento dice cuál
  y pide abrir el interruptor 2P de la estufa.
- **FR-CAD-03** [Should] [derived] P-31: el nodo publica `prueba_cadena_pendiente` al vencer
  P-31 y el resultado de la prueba (`prueba_cadena` = `ok`/`falla`).
- **FR-EXP-01** [Must] [derived]: si el MCP23017 no responde o da un error en 3 lecturas
  seguidas (P-08), el nodo corta, publica `expansor_falla` y no vuelve a latir hasta 10 lecturas
  buenas seguidas y una pulsación nueva de E-17.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-TMP-01 | Sesión; E-07 simulado a 100,5 °C | Latido parado ≤ P-08; evento; enclavado | Seguir latiendo | host + bench |
| FR-TMP-02 | Sesión; E-07 simulado subiendo 5 °C/min | Corte a los 2 min + P-08; evento | Seguir latiendo | host + bench |
| FR-TMP-03 | E-07 desconectado | Corte; falla publicada | Latido con la sonda abierta | host + bench |
| FR-FUE-01 | Abrir el lazo de E-16; luego ponerlo en corto | Corte; sirena; evento | Latido | host + bench |
| FR-CAD-01 | Lectura A abierta; luego cerrada | `cadena` cambia; sin latido con A abierta | Latido con A abierta | host + bench |
| FR-CAD-02 | Lectura B abierta; auxiliar de E-01 cerrado 5 s; luego corriente a 0 | Evento; sirena que sigue con la corriente en 0 | Alarma apagada sola | host + bench |
| FR-CAD-02 | Lectura C abierta (E-28 vencido); espejo de E-23 simulado sin abrir 2 s; luego solo la A abierta (E-04) con el espejo cerrado | `contactor_pegado` (E-23) solo en el primer caso; sirena; enclavado | Falsa alarma con E-04 | host + bench |
| FR-TMP-02 | Puesta en marcha: calentar desde frío con la consigna en 90 °C y registrar E-07 | Curva máxima registrada; P-13 ajustado según su fila | Corte por subida rápida en un calentamiento normal | field |
| FR-CAD-03 | Reloj a P-31; hacer la prueba con el cordón; luego sin tirar | `prueba_cadena_pendiente`; `prueba_cadena` = `ok`; sin tirar, sigue pendiente | Resultado `ok` sin la prueba | host + field |
| FR-EXP-01 | Sesión; desconectar el MCP23017 | Corte ≤ P-08; evento | Seguir latiendo | bench |

## 8. Telemetría y estado — Fase 2

- **FR-TEL-01** [Must] [derived]: el nodo publica cada P-19 la temperatura de E-07, la humedad
  y la temperatura de E-08 y E-09, la corriente de E-22, y al cambiar: presencia, puertas,
  ventanas, cadena, relé, parada, sesión y estado de la estufa.
- **FR-TEL-02** [Should] [user] A-23: la energía de la estufa (de la corriente y la tensión
  nominal) se publica para el balance de la casa.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-TEL-01 | Operativo; cambiar la puerta interior | Publicación ≤ 1 s; periódicas cada P-19 | Sin publicación | bench |
| FR-TEL-02 | Sesión con corriente simulada de 37,5 A durante 1 h | Energía publicada de 9 kWh ± 5 % | Sin energía publicada | host |

## 9. Comodidad — Fase 3

- **FR-COM-01** [Should] [user] A-26: al llegar a la consigna P-14, el nodo publica `lista`.
- **FR-COM-02** [Should] [user] A-26: indicador E-18 verde (frío), ámbar (calentando o en uso),
  rojo (alarma).
- **FR-COM-03** [Should] [user] A-26: luces E-20 por orden `luces/set` y por el pulsador; se
  encienden solas con el pánico (FR-PAN-01).
- **FR-SCD-01** [Should] [user] A-26: al terminar la sesión, ciclo de secado P-16 con E-21 y el
  evento `dejar_puerta_abierta`.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-COM-01 | Sesión; E-07 simulado sube a P-14 | `lista` una vez | Sin evento o repetido | host |
| FR-COM-02 | Reposo frío; sesión; alarma | Verde; ámbar; rojo | Color equivocado | host + bench |
| FR-COM-03 | `luces/set` encender y apagar; pánico | E-20 sigue la orden; se enciende con el pánico | Luz apagada en un pánico | host + bench |
| FR-SCD-01 | Fin de sesión con E-08 a 80 %; luego a 55 % | E-21 encendido y evento; se apaga a < 60 % o a 30 min | Sin secado | host |

## 10. Conectividad, OTA, persistencia y vigilancia — heredadas

- **FR-HER-01** [Must] [derived]: se heredan **solo** los bloques de la tabla de §1.2, cambiando
  el identificador por el de este nodo y la protección local por la de §5–§7. **No** se heredan:
  agua:C-HW-23 (selector «Auto / Puenteado» y relé NC), los gestos del botón de agua §8
  (agua:FR-LOC-01…06; los manda P-28), agua §5 y §6 (válvula, permiso de la
  bomba, FR-BOM-* y sus rearmes automáticos, D10), ni ninguna orden remota sobre GPIO14.
- **FR-HER-02** [Must] [user] D-06: en todos los estados de conectividad, §5–§7 funcionan sin red.
- **FR-HER-03** [Must] [derived]: con la estufa encendida o un corte enclavado, una orden OTA se
  rechaza con `rechazado:ocupado` (como agua:FR-OTA-A1). Tras la OTA aplica FR-ARR-01.
- El enlace por cable y el portal: P-06 (como piscina §10). La OTA sigue apagada hasta la
  auditoría de la OTA de nodo-agua.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-HER-01 | Revisión de la lista de requisitos heredados | Cada uno con el identificador de este nodo | Requisito heredado sin adaptar | other (revisión) |
| FR-HER-02 | Sin red (enlace caído); sesión; E-07 simulado a 100,5 °C | Corte ≤ P-08 | Corte que espere la red | bench |
| FR-HER-03 | Sesión; orden OTA | `rechazado:ocupado`; sin descarga | Descarga con la estufa encendida | bench |

## 11. Tópicos MQTT

Base `sitio1/zona1/<nodo>/`, como agua §13.1.

- **Estados:** `estufa`, `sesion`, `temperatura`, `humedad`, `presencia`, `puertas`,
  `ventanas`, `cadena`, `rele`, `parada_emergencia`, `corriente`, `luces`, `extractor`, `red`,
  `status` y `evento`.
- **Entradas de HA:** `casa_cerrada` (retenido, `true`/`false`; FR-EST-05); el esquema se fija
  en el /define.
- **Eventos nuevos de seguridad:** `sin_confirmacion`, `boton_confirmacion_falla`,
  `rele_no_cierra`, `calor_vestidor`, `contactor_pegado` (con cuál).
- **Órdenes:** `estufa/set` (`precalentar`, que se rechaza en esta versión, D-24; `apagar`),
  `luces/set`, `extractor/set`. **No hay
  orden remota de rearme ni de ampliar**; `apagar` siempre se acepta.

El esquema de cada carga útil se fija en el /define.

## 12. Banco

Las pruebas de banco necesitan simular la sonda PT1000 (resistencia), el radar (UART), los
contactos y las lecturas A y B, desconectar el MCP23017 y observar el latido de GPIO14 y el
relé E-05, el relé E-26 (GPIO13), el botón E-27 (GPIO6) y el espejo de E-23 (GPIO5). Son capacidades del banco que hay que pedir; los números CR-TB los asigna el
propietario. Las pruebas de la cadena física (§2.2) son de campo.

---

## 26. Preguntas para el propietario

Hasta que se respondan, lo que depende de ellas no es normativo.

| ID | Pregunta |
|---|---|
| Q-01 | Respondida (D-22, D-24). |
| Q-02 | Respondida (D-23). |
| Q-03 | Respondida (D-15). |
| Q-04 | Respondida (D-16). |
| Q-05 | Respondida (D-17). |
| Q-06 | Respondida (D-26). |
| Q-07 | Respondida (D-27). |
| Q-08 | Respondida (D-28). |
| Q-09 | Respondida (D-18). |
| Q-10 | Respondida (D-29). |
| Q-11 | Respondida (D-30). |
| Q-12 | Respondida (D-19). |
| Q-13 | Respondida (D-20). |
| Q-14 | Respondida (D-21). |
| Q-15 | Respondida (D-31…D-34): aceptada con mitigaciones. Pregunta original: ¿se aceptan los riesgos residuales de §4.1: persona desmayada sin nodo (nada corta antes de P-10), radar que no ve a una persona inmóvil (sesión hasta P-09) y una pulsación falsa o de un niño que abre una sesión? |
