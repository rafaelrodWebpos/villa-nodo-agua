# Texto propuesto del FSD: OTA (A-50, PR 1) y órdenes viejas (A-47)

Solo propuesta. El FSD no cambió. Para pasarlo al FSD hace falta «autorizo» (cambia comportamiento) y va después de #289,
que toca el mismo archivo y el plan de pruebas. Escrito el 27-dic-2026.

## A. A-47 · Una orden vieja no abre, no permite ni rearma

### Para §13.1 (dos filas nuevas y un cambio)

| Tópico | Sentido | Contenido | QoS | Retenido |
|---|---|---|---|---|
| `orden/llave` | → | `{"llave":"9f3a1c07","ts":…}` | 1 | sí |

`llave` = 8 dígitos hexadecimales en minúscula, de 32 bits al azar (`esp_random`). Es texto, no número.

Las órdenes que la exigen llevan el mismo campo: `{"accion":"abrir","motivo":"manual","llave":"9f3a1c07"}`.

### Requisitos

- **FR-ORD-A1** [Must] [derived] (A-47, decisión del propietario 27-dic): el nodo deberá publicar `orden/llave` al conectar y
  cambiarla cada **10 s** de su reloj monótono, haya broker o no. Valen la actual y la anterior (edad máxima: 20 s). En cada
  arranque nace una nueva.
- **FR-ORD-A2** [Must] [user] (decisión del propietario, 27-dic 7:02 p. m.: abrir, permitir la bomba y rearmar):
  `valvula/set` `abrir` y `bomba/set` `permitir` y `rearmar` deberán ejecutarse solo con una `llave` vigente. `cmd/ota` también
  la exigirá (OTA PR 4). Sin `llave`, con una vencida o mal formada: sin efecto y evento `orden_rechazada` con
  `"motivo":"vieja"`; `vieja` se suma a la lista de motivos de FR-ORD-01.
- **FR-ORD-A3** [Must] [derived]: toda orden que llegue con una `llave` vigente la gasta, se ejecute o la rechace después
  otra regla (`ocupado`, `fuga_activa`…): el nodo publica una nueva e invalida la usada y la anterior. Así una orden repetida
  no se ejecuta más tarde. Quien manda lee la nueva y repite.
- **Orden de las comprobaciones con FR-ORD-05 y FR-ORD-06:** primero la `llave`, después el límite. Una orden `vieja` no
  gasta cupo ni escribe en NVS.

**Por decidir (ampliación propuesta; no está en la decisión del propietario):**

| Orden | Propuesta | Por qué |
|---|---|---|
| `valvula/set` `ejercicio` | Pide llave | Mueve la válvula |
| `medidor/set` `permitir_consumo` y `rearmar_consumo` | Piden llave | Relajan el corte por consumo |
| `config/set` `casa_cerrada` = `true` | **Pasa siempre** | Aumenta la protección; rechazarla dejaría la casa sin el corte |
| `config/set` `casa_cerrada` = `false` | Pide llave | La relaja |
| Los demás `config/set` | Piden llave | Cambian umbrales o sondas; separar subir de bajar por parámetro es fácil de equivocar, y hoy Home Assistant solo manda `casa_cerrada` (comprobarlo al pasarlo al FSD) |

Límite conocido: un `casa_cerrada` = `true` viejo puede llegar después de «Preparar llegada» y volver a activar el modo de casa
cerrada. Queda del lado seguro y Home Assistant lo corrige en 1 min (FR-MED-18).

**Historial de Home Assistant:** `orden/llave` cambia unas 8 640 veces al día. La entidad que la lee se excluye del historial
(`recorder: exclude:`) y del registro. Hoy `ha/` no tiene `recorder`; entra en el PR de `ha/`, sumado al que tenga la casa.

- **FR-ORD-A4** [Must] [user]: `cerrar` y `cortar` no deberán rechazarse nunca por la `llave` (ausente,
  vencida o mala).
- **FR-DIS-A?** [Must] [derived]: Discovery no deberá publicar controles de `abrir`, `permitir` ni `rearmar`: tienen texto
  fijo y no pueden llevar la `llave`. Esas acciones van por guiones de `ha/` y por el Panel Villa, que la leen al momento.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-ORD-A1 | 60 s de reloj simulado; reinicio | 6 llaves distintas; otra al arrancar | Se repite la anterior | host |
| FR-ORD-A2 | `abrir` con llave de 19 s, de 21 s, sin llave, `"llave":5` | Solo la de 19 s abre; las otras, `orden_rechazada` `vieja` | Movimiento con una llave vencida | host y bench |
| FR-ORD-A3 | La misma orden dos veces; `abrir` rechazada `ocupado` y repetida a los 11 s con la misma llave | La segunda, `vieja` | Segundo movimiento; apertura tardía | host |
| FR-ORD-A4 | `cerrar` y `cortar` sin llave y con llave vencida | Se ejecutan | Cualquier rechazo | host |

**Modos de falla a sumar:** orden retenida por un broker colgado (sale vieja: se rechaza); el que manda tiene una llave
atrasada (rechazo visible, se repite la orden); broker caído (nada entra; la palanca de la válvula sigue); Home Assistant sin
actualizar (no puede abrir a distancia: por eso `ha/` entra antes o a la vez).

**Para HARNESS (Panel Villa, H-127):** tópico `orden/llave`, formato de arriba, motivo de rechazo `vieja`. Leer la llave al
momento de pulsar, no guardarla.

## B. A-50 · OTA

### B.1 · Para §22 (firma)

- **FR-BLD-A?** [Must] [user] (27-dic): toda imagen que un nodo acepte por OTA deberá ir firmada. Una llave de **banco**
  (en el equipo del banco, nunca en el repo) y una llave de **producción** (la crea y la guarda el propietario). Una sola
  llave de producción para todos los nodos; cada nodo deberá rechazar una imagen que no sea de su tipo (`error:imagen`).
- La cadena de firma se prueba primero en la ES32-A. La imagen de partida se graba por cable, firmada.
- El nodo de agua baja la imagen de GitHub (sin cambio en §11).
#### FR-SEC-A4 sin quemar eFuses (decisión del propietario, 27-dic; regla del 26-dic)

- **FR-SEC-A4, texto:** la placa de producción deberá instalarse con imagen firmada con la llave del propietario y **sin quemar
  eFuses**. Secure Boot v2 y el cifrado de flash en modo release se deciden al cerrar el mes de ajuste.
- **Línea 2566 (§ de seguridad, «Integridad del firmware»):** «En la placa de producción: imagen firmada, verificada al recibirla
  por OTA; Secure Boot v2 y cifrado de flash, solo si el propietario decide quemarlos al cerrar el mes de ajuste (P14, FR-SEC-A4).»
- **Párrafo de §22:** «Hay dos variantes de build (P14): **desarrollo/banco** (sin Secure Boot ni cifrado, C-SEC-A3) y
  **producción** (firmada; sin Secure Boot ni cifrado hasta que el propietario decida quemar los eFuses).»
- **Filas de prueba** (sustituyen a la de la línea 2637):

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-SEC-A4 | Puerta S2: `espefuse summary` y lectura de la imagen de la placa de producción; una OTA sin firma y otra con la llave de banco | eFuses de Secure Boot y cifrado en 0; la imagen verifica con la llave de producción; las dos OTA, `error:firma` | Arrancar una imagen recibida por OTA sin la firma de producción | field (S2) |
| FR-SEC-A4 (solo si se queman) | Tras el quemado: `espefuse summary`; grabar por USB una imagen sin firmar | Secure Boot v2 y cifrado activos; no arranca | Placa sin protección | field |

**Riesgo que queda hasta cerrar el mes de ajuste:** quien tenga la placa en la mano puede grabar por USB cualquier imagen
(incluido otro bootloader) y leer la flash sin cifrar, con las claves de Wi-Fi y MQTT. La firma solo protege lo que llega por
la red.

### B.2 · Para §11 (confirmar y volver atrás)

Decidido por el propietario (27-dic 7:52 p. m.: 1A, 2B, 3B).

- **FR-OTA-A2, texto ampliado** [Must] [user]: una imagen nueva deberá marcarse como válida solo cuando, en su primer arranque,
  haya restaurado los bloqueos de FR-PER-02, **o arrancado por FR-PER-04 con su `falla_nvs`**, y además lleve el tiempo de
  «bien seguido» en OPERATIVO que usa seguridad (FR-OTA-S3/S5, P24).
- **FR-OTA-A4** [Must] [user]: si no lo logra en **30 min** desde su primer arranque, deberá volver a la imagen anterior. Para
  el nodo de agua sustituye el plazo de 300 s heredado de clima:FR-OTA-07; clima no cambia.
- **FR-OTA-A5** [Must] [user]: si al cumplirse el plazo la válvula está en movimiento, el reinicio deberá esperar a que
  termine, con un tope de **5 min**.
- **FR-OTA-A6** [Must] [user]: una NVS dañada no causa por sí sola la vuelta atrás: la imagen se acepta y se avisa
  (`falla_nvs`), con el permiso de bomba cortado y la vigilancia de fugas activa (FR-PER-04).
- **FR-OTA-A7** [Must] [derived]: una imagen nueva que **no sabe leer** la NVS que dejó la anterior es un defecto de la imagen:
  deberá volver atrás, y mientras esté sin confirmar no deberá borrar la NVS. Cómo se distingue de una NVS dañada: se escribe
  con el código del PR 3.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OTA-A2 | Imagen de prueba que no restaura los bloqueos | Vuelve a la anterior | Imagen marcada válida | host y bench |
| FR-OTA-A4 | Imagen que no llega a OPERATIVO (Wi-Fi guardado perdido) | A los 30 min vuelve; a los 29 min, no | Seguir sin confirmar | host y bench |
| FR-OTA-A5 | Plazo cumplido con la válvula cerrando | Reinicia al terminar, o a los 5 min | Cierre cortado antes del tope | host |
| FR-OTA-A6 | NVS dañada al estrenar, llega a OPERATIVO | Imagen válida y `falla_nvs` | Vuelta atrás solo por la NVS | host |
| FR-OTA-A7 | NVS con un formato que la imagen nueva no sabe leer | Vuelve a la anterior con la NVS intacta | NVS borrada; imagen válida | host |

### B.2 bis · Para §11 y §9 (decisiones b1, b3, c1 y d1 del propietario, 27-dic; a1 sin preguntar aparte)

Detalle y alternativas: `notas-a50-pr3.md`. Completa B.2; donde choque con FR-OTA-A6, vale esto.

- **FR-OTA-A6, se añade** [Must] [derived] (a1): la NVS dañada no exime de llegar a OPERATIVO. El Wi-Fi y el broker están en la
  misma NVS, así que en la práctica una imagen que la encuentra dañada no se conecta y vuelve atrás a los 30 min por falta de
  red, no por la NVS. Mientras tanto protege con la bomba cortada (FR-PER-04).
- **FR-OTA-A7, se añade** [Must] [user] (b1): la vuelta atrás deberá hacerse al arrancar, antes de iniciar la protección y sin
  escribir en la NVS. Si la protección arranca y no aplica un bloqueo guardado, deberá volver en cuanto se vea, con la espera de
  FR-OTA-A5.
- **FR-OTA-A8** [Must] [user] (c1, como FR-OTA-S4 de seguridad): al aceptar `cmd/ota`, antes de descargar, el nodo deberá guardar
  en la NVS qué partes están sanas (los tres ADS1115 y la referencia) y la versión en ejecución, con suma de verificación. La
  imagen nueva solo exige sanas esas partes. Un registro ausente, que no verifica o de otra versión las exige todas. Si no se
  puede guardar, la OTA se rechaza con `error:nvs`.
- **FR-PER-A1** [Must] [user] (b3): el formato de la clave `estado` está congelado (7 bytes, versión 2). Un dato nuevo deberá ir
  en una clave nueva, que la imagen anterior ignora.
- **FR-PER-A2** [Must] [user] (d1): con la imagen ya confirmada, una NVS que no se deja iniciar por falta de páginas o por versión
  se borra en el arranque siguiente, con la bomba cortada y `falla_nvs`. Se pierden también el Wi-Fi, el broker y el total del
  medidor: hay que configurar el nodo en persona, por el portal.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OTA-A7 | `estado` de una versión que la imagen no conoce | Vuelve antes de iniciar la protección; NVS idéntica | Una escritura en la NVS | host y bench |
| FR-OTA-A8 | Lector 0x4A roto antes de la OTA; otra pieza rota después | Con la primera confirma; con la segunda vuelve | Volver por una pieza ya rota | host |
| FR-PER-A1 | Bytes fijos de `estado`, versiones 1 y 2 | Se escriben y se leen igual | Otro tamaño, versión u orden | host |

### B.2 ter · Para §11 (revisión independiente de #317, 28-dic)

Todo es [derived]: no se le ha preguntado al propietario. Completa B.2 y B.2 bis; donde choque con FR-OTA-A8, vale esto.

- **FR-OTA-A9** [Must] [derived] (M1): para marcar válida la imagen, cada sonda activa deberá leerse `seca` o `mojada`. En
  `indeterminada`, `abierta` o `corto` la imagen no vería una fuga, aunque el convertidor responda. No cuentan las sondas inactivas
  ni las que ya estaban así al aceptar `cmd/ota`.
- **FR-OTA-A8, se cambia** [Must] [derived] (M1): las partes que se guardan son los tres ADS1115, la referencia y **las 8 sondas**
  (12 partes). Una inactiva se guarda como sana. El registro pasa al formato 2 (41 bytes, `ota_salud.h`); ninguna imagen de agua
  escribió el formato 1.
- **FR-OTA-A10** [Must] [derived] (M2): las partes exigidas deberán estar sanas durante los mismos 120 s seguidos de
  FR-OTA-A2, y al cumplirse. Se perdonan hasta **5 s** sin salud, sumados, en esos 120 s; si se pasa, o si pasan más de 3 s sin
  mirarla, la cuenta empieza de nuevo. Eso solo no causa la vuelta atrás: la causa no lograrlo en 30 min (FR-OTA-A4).
  *Motivo de los 5 s:* una lectura suelta mala dura hasta la siguiente: 0,25 s, o 1,3 s en el peor ciclo calculado (P54). Con una
  vuelta de 0,1 s a cada lado son 1,5 s; × 3 = 4,5 s. Una imagen sana 0,1 s de cada 10 s acumula 5 s malos en menos de 6 s.
- **FR-OTA-A11** [Must] [derived] (B1): si falla la escritura que marca válida la imagen, deberá repetirse cada **10 s** mientras se
  cumplan las condiciones y no se agoten los 30 min (como mucho unas 180 escrituras). Al agotarse, vuelve atrás.
- **FR-OTA-A5, se añade** [Must] [derived] (B2): la válvula deberá mirarse otra vez justo antes de reiniciar, después de guardar el
  medidor y de marcar la imagen. Si empezó a moverse, espera, dentro del mismo tope de 5 min.
- **FR-OTA-A2, se aclara** [Must] [derived] (B5): una bomba guardada BLOQUEADA y restaurada CORTADA es un bloqueo perdido.
  BLOQUEADA solo se quita en persona (B07); CORTADA se rearma sola (B05) o a distancia (B12).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OTA-A9 | Las 8 sondas, o una, en `indeterminada`, `abierta` o `corto` con los ADS sanos | A los 30 min vuelve; si ya estaba así antes, confirma | Imagen válida | host |
| FR-OTA-A10 | Una parte sana 0,1 s de cada 10 s; lecturas sueltas malas de 1,3 s cada 50 s | Con la primera vuelve; con las segundas confirma a los 120 s | Válida con salud intermitente; retraso por un fallo suelto | host |
| FR-OTA-A11 | La escritura falla 20 veces; falla siempre | Válida al intento 21; vuelve a los 30 min | Dejar de intentarlo; escribir sin pausa | host |
| FR-OTA-A5 | Un cierre empieza al guardar el medidor o al marcar la imagen | Reinicia cuando termina | Cierre cortado antes del tope | host |
| FR-OTA-A2 | BLOQUEADA guardada, la imagen aplica CORTADA | Vuelve en cuanto se ve | Imagen válida | host |

**Pregunta abierta, no programada (B2): ¿la vuelta atrás espera también a una sonda mojada?** Cambia la 1A, que habla solo de la
válvula. *Motivo:* entre que se moja una sonda y empieza el cierre pasa cerca de 1 s (4 muestras); un reinicio ahí atrasa el cierre
lo que tarde en arrancar la imagen anterior, que vuelve a confirmar la fuga desde cero (FR-PER-03).
1. **(Recomendada)** Espera si hay una sonda mojada y la válvula no está cerrada, con el mismo tope de 5 min. Con la válvula ya
   cerrada no espera: reiniciar no abre nada y `bloqueo_fuga` está guardado.
2. Como hoy: solo espera a la válvula.
3. Espera mientras haya cualquier sonda mojada, con el tope de 5 min, aunque la válvula esté cerrada: alarga sin ganar protección.

### B.3 · Para §11 (fuga durante la descarga)

- **FR-OTA-A3** [Must] [user] (27-dic): si durante la descarga una sonda pasa a `mojada` (o retenida como mojada) o la
  válvula empieza a moverse, el nodo deberá cancelar la OTA (`rechazado:ocupado`), sin dejar la imagen nueva como arrancable
  y sin reiniciar. La protección deberá seguir en su ciclo durante toda la descarga (FR-FUG-02).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OTA-A3 | Descarga en curso; mojar una sonda | Orden de cerrar en ≤ 1,5 s; `ota`=`rechazado:ocupado`; sigue la imagen actual | Reinicio; imagen nueva arrancable | host y bench |
