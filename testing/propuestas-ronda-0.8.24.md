# Propuestas para la ronda 0.8.24 del FSD (13-dic-2026)

> **Decidido (Rafael, 13-dic-2026):** opción (a) en los dos puntos. Entran al FSD 0.8.24 como P38–P41 (C-HW-34, FR-BOM-11, FR-MAN-01…03); el firmware de FR-BOM-11 y del filtro del nivel (P40) va en un PR aparte que espera autorización.

Dos puntos que Rafael pidió proponer en la ronda 0.8.23. No entran al FSD hasta que él decida
(la puerta 01 no admite nada «propuesto» sin decidir). Cuando decida, van juntos en la 0.8.24.

---

## 1. Flotador de la cisterna a 6–10 m del nodo

**Problema.** El flotador (FR-BOM-04) entra hoy por el **GPIO 10 directo**, con pull-up y
«cerrado = hay agua». El catálogo de nodos («Largo máximo de cable por tipo de señal», Rafael
13-dic) da al GPIO directo de 3,3 V **~3 m, dentro del mismo cuarto**. La cisterna queda a
**6–10 m**: hace falta otro tipo de señal. El catálogo da dos: **lazo supervisado con fin de
línea (ADS1115), ≥ 50 m**, u **optoacoplador a 12 V**.

| | (a) Optoacoplador a 12 V | (b) Lazo supervisado (ADS1115) |
|---|---|---|
| Cómo | El flotador cierra 12 V de la fuente del nodo (D2) a través del LED de un optoacoplador (tipo PC817, con su resistencia, un TVS en la entrada y un fusible reajustable o resistencia en el lado de 12 V por si el cable toca tierra); la salida del opto va al **mismo GPIO 10** con la pull-up | El flotador va como una sonda: resistencia de fin de línea y de polarización de 10 kΩ, leído por un canal de ADS1115 (C-HW-26) |
| Largo | Decenas de metros: 12 V y ~10 mA por el cable | ≥ 50 m (catálogo) |
| Cable cortado | Se lee «sin agua» = el lado seguro, como hoy | Se distingue: `abierta` |
| Cable en corto | Se lee «**agua**» para siempre: el lado **no** seguro | Se distingue: `corto` → falla |
| Salitre en las borneras | Los ~10 mA a 12 V limpian el contacto (corriente de mojado) | 0,3 mA a 3,3 V: más sensible al salitre (por eso el catálogo pone revisión preventiva) |
| Firmware | **Ninguno**: mismo pin y misma lógica (cerrado → opto conduce → GPIO en bajo = agua) | Nuevo: el flotador pasa de digital a analógico con clases (`agua`, `sin_agua`, `abierta`, `corto`) y su falla en FR-BOM-04/10 |
| Hardware | Opto + 2 resistencias + TVS: centavos | **No queda canal libre**: los 12 canales de los tres ADS1115 están usados (8 sondas, nivel, presión, Vbat, referencia; P1). Hace falta un **cuarto ADS1115 (0x4B)**, que cambia C-HW-24, o quitar una sonda de fuga |
| Banco | Se prueba con el flotador real y la fuente de 12 V del banco | Necesita el canal nuevo en el banco (o la placa de lazos, pausada por la regla 4.10 del propietario) |

**Recomiendo la (a), optoacoplador a 12 V**, con una regla de plausibilidad nueva para tapar su
único hueco (el corto):

- **Por qué la (a).** No toca el firmware ni la lógica de seguridad ya probada. La corriente de
  12 V aguanta mejor el salitre, que es lo que de verdad da intermitencias en la villa (catálogo).
  El cable cortado sigue yendo al lado seguro. Y no obliga a un cuarto ADS1115.
- **El hueco de la (a).** Un corto en el cable (o un flotador pegado arriba) da «agua» con la
  cisterna vacía. Hoy eso ya lo cubren el transductor de nivel (corte por nivel, B03) y la
  detección de seco (B01): la bomba no queda sin protección. Pero no hay **aviso** del flotador
  pegado.
- **Plausibilidad propuesta (FR-BOM-11, nueva).** Es el espejo de FR-BOM-10: con el transductor
  válido indicando un nivel por debajo de un umbral propio, `nivel_flotador_pct` menos un margen
  (parámetro nuevo en `casa.yaml`, el nivel al que el flotador de esa cisterna conmuta), y el
  flotador «con agua» durante 10 min seguidos, publicar una vez `flotador_falla` con `"motivo":"pegado"`. Solo avisa: no
  cambia el permiso, que ya corta el nivel. Lleva firmware (PR aparte, con tu autorización) y su
  prueba de host con negativos (9 min no avisa; nivel en falla no avisa; nivel entre el umbral y el punto de conmutación, con la cisterna rellenándose despacio, no avisa). No se usa `nivel_critico_pct`: el flotador suele conmutar por debajo de él, y entre los dos puntos «agua» es correcto.
- **Si prefieres la (b).** Se elige entre un cuarto ADS1115 (0x4B, unos USD 3 más, cambia
  C-HW-24 y P1) o dedicar al flotador una sonda que la casa no use (`sonda_activa` = false), lo
  que depende de `casa.yaml` (D25) y no sirve como diseño general.

**Lo que cambiaría en el FSD con la (a):** fila del GPIO 10 en §2.2 («flotador por
optoacoplador a 12 V; salida del opto a GND = agua»); C-HW nuevo para el opto y el TVS; P38 en
§4.4; FR-BOM-11 y su contrato; §4.6 de esa ronda con el modo 12 (flotador pegado o en corto).
**El banco no cambia:** IO26 de la Pi sigue simulando la salida del opto en el GPIO 10.

---

## 2. Ventana de mantenimiento: primer sábado del mes, 8:00–10:00 a. m. (hora de RD)

**Regla de partida:** nada de la ventana bloquea ni retrasa la protección. Fugas, válvula y bomba
funcionan igual dentro y fuera. La ventana se configura en `casa.yaml` (D25: día, hora de inicio
y duración), no en el firmware; quien la usa es HA.

| Uso | Propuesta | Firmware |
|---|---|---|
| **OTA** | **Sí, recomendado.** HA solo manda `cmd/ota` al nodo-agua dentro de la ventana, cuando hay alguien en la casa (o se sabe que la habrá) por si la imagen nueva falla. Es el único uso que reduce un riesgo real: con el vigilante a 3 min (P36), un OTA ya avisa si el nodo tarda; dentro de la ventana ese aviso se espera. Fuera de la ventana, solo una OTA de emergencia que Rafael lanza a mano | Ninguno. La OTA del nodo-agua sigue sin activarse hasta la auditoría S1–S7 |
| **Ejercicio de la válvula** | **Sí, recomendado.** HA manda `valvula/set` `ejercicio` (FR-EJE-04, ya existe) al empezar la ventana: la válvula se mueve cuando hay alguien que puede ver si no vuelve a abrir. El ejercicio propio del nodo (FR-EJE-01) se queda como respaldo con `ejercicio_dias` = 35 de fábrica (hoy 30). La cuenta va por el reloj monótono desde el último movimiento completo (P35): si HA ejercita el sábado a las 8:00 a. m., 35 días después a las 3:00 a. m. (`ejercicio_hora`) solo han pasado 34 d 19 h, así que el respaldo no se adelanta a la ventana del sábado siguiente (28 o 35 días después); si HA no lo mandó, cae el domingo a las 3:00 a. m. Con 30 (el valor de hoy) se adelantaría cuando entre dos ventanas hay 35 días | Ninguno: solo cambia el valor de fábrica de `ejercicio_dias` en §19 (decisión de Rafael) |
| **Pruebas en la villa** | **Sí.** HA manda un recordatorio al empezar la ventana con la lista corta mensual: una sonda mojada con un trapo (cierre y aviso), el vigilante (desconectar el switch de la Pi 5 min y ver el aviso), el flotador y la presión contra lo que se ve, y las borneras con salitre. La lista sale de las filas `field` del FSD y del Manual §6 | Ninguno |
| **Lo que NO usa la ventana** | El cierre por fuga, el cierre preventivo, el corte de la bomba y los avisos críticos. Tampoco las rotaciones de claves (van en S1–S7) | — |

**Lo que cambiaría en el FSD:** P39 en §4.4 con la ventana y sus usos; FR-OTA-A3 [Should]
(HA solo ordena OTA dentro de la ventana, salvo emergencia manual) y FR-VIG-06 (recordatorio
mensual de HA), los dos en §25 por ser de HA y no del nodo; el valor de fábrica de
`ejercicio_dias`; y la sección de modos de falla de esa ronda.

---

## Preguntas para Rafael

1. Flotador a 6–10 m: (a) **(recomendada)** optoacoplador a 12 V + FR-BOM-11 (aviso de
   flotador pegado, firmware en PR aparte); (b) lazo supervisado con un cuarto ADS1115 (0x4B);
   (c) lazo supervisado en una sonda que la casa no use.
2. Ventana de mantenimiento: (a) **(recomendada)** los tres usos (OTA, ejercicio por HA con
   `ejercicio_dias` = 35 de fábrica, y recordatorio de pruebas); (b) solo OTA; (c) otra
   combinación.
