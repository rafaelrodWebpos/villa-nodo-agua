# Nodo de agua — manual de instalación

Fuentes: FSD (`docs/Functionality/FSD-nodo-agua.md`, §2.2, §8.2, C-HW-xx) y la regla de largos de cable del propietario. Si algo no coincide, gana el FSD. El cable y el tubo de cada señal están en el [manual de usuario](UserDocumentation/Manual-de-usuario.md), §2. Este manual no se ha probado en obra.

## 1. Pines y borneras de la ES32

«Estado»: «en el código» = el pin o canal está en `components/es`; «por fijar» = ni el código ni el FSD lo deciden. Los nombres de bornera y los colores son **sugeridos** (no están en el código ni en el FSD): rotule los dos extremos de cada cable. «TVS» en un cable que sale de la caja es regla del propietario; donde dice «por elegir» o «por fijar», el FSD no fija la pieza.

| Pin | Señal | Bornera | Color sugerido | Protección | Largo máximo | Estado |
|---|---|---|---|---|---|---|
| GPIO8 / 9 | I²C SDA / SCL, 3 ADS1115 (0x48, 0x49, 0x4A) | dentro de la caja | azul / amarillo | nunca sale de la caja | < 30 cm | en el código |
| 0x48 A0–A3 | Sondas de fuga 1–4 | S1–S4 | blanco y negro | 10 kΩ 1 % de fin de línea en la sonda y 10 kΩ 1 % de polarización; TVS por elegir | ≥ 50 m | en el código; TVS por fijar |
| 0x49 A0–A3 | Sondas de fuga 5–8 | S5–S8 | blanco y negro | igual | ≥ 50 m | en el código; TVS por fijar |
| 0x4A A0 | Nivel 4–20 mA (lazo a 24 V, 150 Ω 1 %) | NIV+ / NIV− | el del transductor | TVS por elegir | cientos de metros | en el código; TVS por fijar |
| 0x4A A1 | Presión 0,5–4,5 V (divisor 2:3) | PRE 5V, SEÑAL, GND | rojo, verde, negro | apantallado; TVS por elegir | ~15 m | en el código; TVS por fijar |
| 0x4A A2 | Batería (divisor 1:6) | dentro de la caja | naranja | divisor | en la caja | en el código |
| 0x4A A3 | Referencia de los lazos (3,3 V) | dentro de la caja | violeta | — | en la caja | en el código |
| GPIO4 | Pinza de corriente (SCT-013-030) | PIN+ / PIN− | rojo y negro | apantallado; TVS por elegir | no está en la tabla | en el código; TVS por fijar; largo por fijar |
| GPIO5 | Red presente («AC OK»; alto = hay red) | RED | gris | sin señal = sin red | ~3 m | en el código |
| GPIO6 | Final «abierta» | V-AB | verde | optoacoplador 12 V + TVS | opto obligatorio si > 3 m | en el código |
| GPIO7 | Final «cerrada» | V-CE | rojo | igual | igual | en el código |
| GPIO10 | Flotador de nivel mínimo | FLOT | marrón | igual, con 1 kΩ ½ W del lado de 12 V | probado en diseño para 6–10 m | en el código |
| GPIO11 | Botón local (a GND) | en la caja | blanco | — | ~3 m | en el código |
| GPIO12 / 13 | Puente H: cerrar / abrir → motor 12 V | MOT A / MOT B | rojo y negro, 16 AWG | puente H ≥ 2 A | ≤ 10 m | en el código |
| GPIO14 | Relé del permiso de la bomba (bobina 12 V, contacto NC) | BOM+ / BOM− | azul | relé; el ESP32 no toca 120/240 V | caída ≤ 5 % | en el código |
| GPIO15 | Zumbador (alto = suena) | en la caja | — | — | ~3 m | en el código; color por fijar |
| GPIO16 / 17 | LED verde / rojo | en la caja o la tapa | — | resistencia del LED | ~3 m | en el código; color por fijar |
| GPIO18 | Pulsos del medidor (reed) | MED | amarillo | optoacoplador 12 V + TVS | hasta 10 m | en el código |

Los tres contactos por optoacoplador (GPIO6, 7, 10) y el medidor (18) llevan en el nodo pull-up de 10 kΩ a 3,3 V y 100 nF a GND; el TVS es bidireccional de ≥ 15 V de trabajo (p. ej. SMBJ15CA) (C-HW-34, C-HW-35).

## 2. Montaje en la caja

- Caja IP65. El I²C queda dentro, con menos de 30 cm.
- Malla de cada cable apantallado: a tierra **solo en el extremo de la caja del nodo**; en el otro se corta y se aísla.
- Punta de cada hilo con **puntera**; sensores a borneras, nunca a RJ45.
- Contra el salitre: punteras y **grasa dieléctrica** en las borneras; revisarlas en el mantenimiento.
- Los 120/240 V van en tubo aparte de la baja tensión.
- Fuente de 12 V con batería LiFePO4 propia, en un circuito respaldado por el inversor.

## 3. Diagnóstico sin tableta ni celular

Mire en este orden. No abra la caja con 120/240 V ni puentee nada.

**1. Fuente.** ¿Tiene luz la fuente de 12 V? Si no: revise el breaker. Si el breaker está bien, llame; la batería aguanta un tiempo limitado.

**2. LED del nodo.**

| Lo que ve | Qué significa | Qué hace |
|---|---|---|
| Verde fijo | Todo normal | Nada |
| Verde parpadea cada segundo | Sin red o sin broker; la protección sigue | Revise el router |
| Rojo fijo, con pitido intermitente | **Fuga** | Busque el agua. No abra la válvula |
| Rojo parpadea cada segundo, 3 pitidos cada 10 min | Falla: válvula, bomba bloqueada, sonda, batería o memoria | Siga los puntos 3 y 4 y llame |
| Rojo parpadea lento (cada 4 s) | Válvula cerrada o bomba cortada | Vea por qué antes de abrir |
| Apagado | Sin energía o nodo parado | Punto 1; si hay energía, llame |

**3. Válvula.** Mire su indicador o palanca: abierta o cerrada. Con fuga, déjela cerrada; si quedó abierta, ciérrela con la palanca manual.

**4. Candado de la caja.** Si está abierto o forzado, avise. Dentro, sin tocar 120/240 V, busque agua, óxido o un hilo suelto.

**Botón:** un toque calla el zumbador. Mantenerlo 3 s abre el agua o rearma la bomba, **solo si ya está seco**; si no se puede, el LED rojo parpadea rápido. No lo mantenga 10 s: vuelve al modo de configuración.
