# A-47 · Propuesta: que una orden vieja de abrir, permitir o rearmar no se ejecute

Solo propuesta. No cambia código, ni el FSD, ni nada instalado. **Cerrar y cortar no se rechazan nunca.**

## El problema
Con el broker **parado**, Home Assistant marca las entidades «no disponibles» y no sale nada. Con el broker **colgado** y Home
Assistant sin notarlo, la orden queda guardada y sale sola al volver: a los 25 s (colgado 30 s, también con `qos` 0) y a los
195 s (colgado 200 s, `qos` 1). Medido con Home Assistant real en el repositorio del tablero. El nodo no mira la edad de una orden.

Órdenes que relajan: `valvula/set` `abrir` y `ejercicio`; `bomba/set` `permitir` y `rearmar`; `medidor/set`
`permitir_consumo` y `rearmar_consumo`; `config/set`. Las tres últimas hoy no las manda nada de Home Assistant.

## Las cuatro opciones
**a) El nodo rechaza lo que relaja durante N s tras reconectarse**, y detecta el broker colgado con su keepalive.
**b) Orden en dos pasos.** El nodo publica un número al azar en `orden/llave` (retenido) y solo acepta una orden que relaja si
lo repite. Cambia cada 10 s con su reloj monótono, haya broker o no, y vale el actual y el anterior: **edad máxima 20 s**.
También cambia tras cada orden aceptada y en cada arranque. No necesita hora.
**c) Quitar de Discovery los controles que relajan** y dejarlos solo en el Panel Villa.
**d) `qos` 0** en las órdenes, como complemento.

| Caso | a | b | c | d |
|---|---|---|---|---|
| Broker parado | ya no sale nada | ya no sale nada | ya no sale nada | ya no sale nada |
| Colgado 30 s (sale a los 25 s) | **no**: el nodo no llega a notarlo | sí | sí, si el Panel no manda sin eco | **no** (medido) |
| Colgado 200 s (sale a los 195 s) | solo si el nodo se reconectó y la orden llega dentro de N | sí | igual que arriba | sin medir |
| Corte corto entre broker y nodo (la orden espera en la conexión) | **no** | sí | **no** | **no** |
| Orden vieja mandada a mano o por otra automatización | no | sí | no | no |
| Reinicio del nodo | sí | sí | — | — |

«El Panel Villa pide un eco antes de mandar» es del tablero; no lo comprobé.

## Qué rompe, cuánto es y cómo se prueba
| | Rompe | Líneas (aprox.) | Pruebas |
|---|---|---|---|
| a | Nada a la vista. Un keepalive corto da más reconexiones, y justo después de un corte una orden buena se rechaza | 30 de firmware | host: reconexión, ventana, cerrar y cortar pasan; con HA real, broker colgado 30 y 200 s |
| b | Las entidades de Discovery tienen texto fijo: `abrir`, `permitir` y `rearmar` pasan a guiones o entidades de plantilla en `ha/` que leen `orden/llave`; cambian `ha/vistas/agua.yaml:119,126` y el FSD §13.1 (tópico y motivo `vieja`). La ventana de ejercicio (`mantenimiento_agua.yaml:210`) también debe mandar el número. El Panel Villa tiene que mandarlo | 80 de firmware y 60 de HA, más el Panel | host: número vencido, repetido, ausente, tras reinicio, cerrar y cortar sin número; con HA real, los dos cuelgues |
| c | La válvula deja de ser una entidad de válvula (queda estado y «cerrar»); el interruptor de bomba queda en «cortar»; desaparece el botón de rearmar; la vista pierde «Abrir el agua». Sin Panel no se puede abrir desde el teléfono | 20 de firmware y 30 de HA | host: Discovery; vistas; con HA real |
| d | Cerrar y cortar también pasan a `qos` 0: podrían perderse en una red mala | 4 | host: Discovery |

U-18 (el hub de frases) no se toca con ninguna: el hub solo lee estados.

## `cmd/ota` (`mantenimiento_agua.yaml:145-150`)
Sale con `qos` 1 y podría llegar tarde. Hoy el nodo no se suscribe a `cmd/ota`, así que no pasa nada. Cuando se conecte, que
exija el mismo número (b): el guion lo lee al momento de pedir la OTA. Además, la imagen va firmada.

## Recomendación
**b, y con ella quitar de Discovery los tres controles que no pueden llevar el número** (la parte de c que hace falta).
Es la única que cubre todos los casos, incluido el corte entre broker y nodo, y no depende de la hora. La protección queda en
el nodo, no en manos de cada tablero. **a** no cubre el cuelgue corto; **d** no resuelve el problema medido: no la pondría.

Límite de b: una orden retrasada menos de 20 s sí se ejecuta, que es lo que espera quien la pidió hace un momento.

## Qué PR lleva
1. Firmware y FSD (riesgo alto): número, rechazo y Discovery.
2. Home Assistant (guiones, vista y ventana de ejercicio) y el Panel, **antes o a la vez**: con el firmware nuevo y sin esto no
   se puede abrir desde fuera de la casa. La palanca de la válvula sigue funcionando.
3. Grabación y prueba con HA real de los dos cuelgues.
