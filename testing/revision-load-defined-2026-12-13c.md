# Revisión independiente — puerta 01 (Load defined), FSD 0.8.25 (13-dic-2026)

Ronda: finales de la válvula y medidor DAE por optoacoplador a 12 V (P42, C-HW-35). Revisor: subagente
independiente que recibió el diff y la decisión del propietario, no la conclusión del autor.

## 1.ª revisión — diff 9d0af38..a46e7f0: SHUT

| # | Sev. | Hallazgo | Resolución (cc33dbe) |
|---|---|---|---|
| 1 | media | Finales con hilo común o junto al motor: un roce del motor quema el opto; falta cómo cablear un común | C-HW-21: finales libres de potencial en cable propio; C-HW-35: común por una sola 1 kΩ, un opto por final; fila 12 de §4.8 |
| 2 | media | Contrato C-HW-35 / TC-OPT-F1: el hilo suelto solo se ve en el final activo; el medidor sin agua no puede fallar | Palanca en cada extremo; medidor con agua pasando |
| 3 | media | Al perder un final, V15 pone `palanca` y V22/V24 no cierran; el borne común de 12 V afecta al flotador; «sigue protegiendo» exageraba | Escrito en las filas 3, 12 y 20; fsd_pending para el propietario (seguridad) |
| 4 | baja | P28 contradice C-HW-32; comentario viejo en es.h | P28 anota que P42 lo reemplaza; es.h a fsd_pending (próximo PR de firmware) |
| 5 | baja | Umbral 0,75 × VDD → 1,39 ms; apagado del PC817 50–150 µs | Números corregidos en P42 |
| 6 | baja | Falta el margen de CTR | Agregado en P42 |
| 7 | baja | Consumo ≈ 0,6 W; sin presupuesto de batería | Corregido; presupuesto a fsd_pending |
| 8 | baja | Sin plan B si el reed no aguanta 15 mA | 2,2 kΩ en C-HW-32 |

## 2.ª revisión — diff a46e7f0..cc33dbe: OPEN

Los 8 resueltos o en fsd_pending, comprobados contra valvula.c y las tablas V y B. Mecánicas de la puerta,
`yaml.safe_load` y datos privados limpios. Tres bajas nuevas:
1. Columna «No debe ocurrir» del contrato C-HW-35 sin los casos simétricos → agregados.
2. Plan B de 2,2 kΩ solo con 14,6 V → «≈ 4 mA con 10 V» y la nota en la fila 19 de §4.8.
3. El comentario de es.h queda en fsd_pending para el próximo PR de firmware (observación).
