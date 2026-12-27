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
- **FR-ORD-A2** [Must] [derived]: estas órdenes deberán ejecutarse solo con una `llave` vigente: `valvula/set` `abrir` y
  `ejercicio`; `bomba/set` `permitir` y `rearmar`; `medidor/set` `permitir_consumo` y `rearmar_consumo`; todo `config/set`;
  `cmd/ota`. Sin `llave`, con una vencida o con una mal formada: sin efecto y evento `orden_rechazada` con
  `"motivo":"vieja"`.
- **FR-ORD-A3** [Must] [derived]: tras aceptar una orden con `llave`, el nodo deberá publicar una nueva e invalidar la usada
  y la anterior. Así una orden repetida no se ejecuta dos veces.
- **FR-ORD-A4** [Must] [user]: `cerrar`, `cortar` y `posponer_ejercicio` no deberán rechazarse nunca por la `llave` (ausente,
  vencida o mala).
- **FR-DIS-A?** [Must] [derived]: Discovery no deberá publicar controles de `abrir`, `permitir` ni `rearmar`: tienen texto
  fijo y no pueden llevar la `llave`. Esas acciones van por guiones de `ha/` y por el Panel Villa, que la leen al momento.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-ORD-A1 | 60 s de reloj simulado; reinicio | 6 llaves distintas; otra al arrancar | Se repite la anterior | host |
| FR-ORD-A2 | `abrir` con llave de 19 s, de 21 s, sin llave, `"llave":5` | Solo la de 19 s abre; las otras, `orden_rechazada` `vieja` | Movimiento con una llave vencida | host y bench |
| FR-ORD-A3 | La misma orden dos veces | La segunda, `vieja` | Segundo movimiento | host |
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
- **FR-SEC-A4, cambio:** la placa de producción se instala con imagen firmada y **sin quemar eFuses**; Secure Boot v2 y el
  cifrado de flash se deciden al cerrar el mes de ajuste (regla del 26-dic; decisión del propietario, 27-dic).

### B.2 · Para §11 (confirmar y volver atrás)

- **FR-OTA-A2, texto ampliado:** una imagen nueva deberá marcarse como válida solo cuando, en su primer arranque, haya
  restaurado los bloqueos de FR-PER-02 **y** alcanzado OPERATIVO. Si no lo logra en **300 s** (heredado de FR-OTA-07), deberá
  volver a la imagen anterior.

### B.3 · Para §11 (fuga durante la descarga)

- **FR-OTA-A3** [Must] [user] (27-dic): si durante la descarga una sonda pasa a `mojada` (o retenida como mojada) o la
  válvula empieza a moverse, el nodo deberá cancelar la OTA (`rechazado:ocupado`), sin dejar la imagen nueva como arrancable
  y sin reiniciar. La protección deberá seguir en su ciclo durante toda la descarga (FR-FUG-02).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OTA-A3 | Descarga en curso; mojar una sonda | Orden de cerrar en ≤ 1,5 s; `ota`=`rechazado:ocupado`; sigue la imagen actual | Reinicio; imagen nueva arrancable | host y bench |
| FR-OTA-A2 | Imagen de prueba que no alcanza OPERATIVO | A los 300 s vuelve a la anterior | Imagen marcada válida | host y bench |

### B.4 · Reglas que el FSD no tiene y que hay que decidir

Ninguna se programa sin decidirla.

1. **Vuelta atrás con la válvula en movimiento.** El reinicio de los 300 s podría cortar un cierre. Propuesta: esperar a que la
   válvula termine (tope 5 min) y entonces reiniciar. Una sonda mojada no frena la vuelta atrás: los bloqueos se guardan.
2. **¿300 s bastan si el broker está caído?** Con la regla heredada, una imagen buena vuelve atrás si la Pi está apagada justo
   después de la OTA. Propuesta: dejarlo así (es el lado seguro) y avisarlo en el manual de la OTA. Seguridad usa otra regla
   (120 s bien seguidos, tope 30 min).
3. **«Restaurar los bloqueos» cuando la NVS está dañada** (`falla_nvs`). Propuesta: no confirmar; volver atrás.
