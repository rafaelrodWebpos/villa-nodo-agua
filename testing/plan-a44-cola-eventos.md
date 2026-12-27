# A-44 · Propuesta: con la cola llena, que salga primero un aviso repetido

Solo propuesta. No cambia código ni el FSD.

## El problema
Sin red, el nodo guarda hasta 32 eventos críticos (FR-PUB-04/05). Con la cola llena descarta el más antiguo que no sea `fuga`.
Una sonda con el cable flojo repite `falla_sonda` en cada ida y vuelta: con dos sondas que alternan 6 s mal y 5 s bien, el único
`ciego` del episodio sale de la cola entre los 3 y los 4 minutos, y con él pueden salir otros críticos (auditoría U-32, U32-1).
La válvula cierra igual: lo que se pierde es el aviso y su hora.

## La regla propuesta (cambia FR-PUB-05)
Con la cola llena, contando el evento que llega:
1. Sale primero **una repetición**: un evento que no sea `fuga`, con el mismo tipo y los mismos campos que otro más antiguo de la
   cola (misma sonda, misma clase). Se conserva **la primera vez** de cada uno, con su hora. Si hay varias, sale la más antigua.
2. Si no hay repetidos, todo sigue como hoy.

Lo descartado se sigue contando en `eventos_perdidos`. Con la cola sin llenar no cambia nada: se guardan todos.

- Con el caso de arriba quedan la primera falla de cada sonda, el `ciego` y lo demás; las repeticiones se van cayendo.
- Se pierden las horas intermedias de una sonda floja. El estado actual no se pierde: va retenido (`valvula/state`, `fuga/<n>`,
  `visibilidad`).
- Los eventos con cifras que cambian (`consumo_anormal`) casi nunca son iguales: se tratan como hoy.

## La otra opción
Limitar `falla_sonda` a una por sonda en la cola, aunque haya sitio. Es más corta, pero borra datos sin necesidad y solo arregla
`falla_sonda`; si mañana se repite otro evento, vuelve el problema. **Recomendada: la regla de arriba.**

## Qué PR lleva
Uno solo, de firmware (riesgo alto: auditoría y «autorizo»):
- `components/eventos/cola_eventos.c` y su cabecera;
- FSD: FR-PUB-05, con su entrada de versión y la fila 16 de §4.18, que hoy dice «queda pendiente»;
- pruebas de host en `tests/host/test_cola_eventos.c`: el caso de las dos sondas durante 10 minutos conserva el `ciego`; `fuga`
  nunca sale por esta regla; se conserva la primera hora; sin repetidos, igual que hoy; `eventos_perdidos` cuenta bien.

## Banco y vuelta atrás
No pide banco: la regla es lógica pura y se prueba en la laptop. Entra al nodo con la siguiente grabación; se quita grabando la
imagen anterior. No cambia tópicos ni formato de mensajes.
