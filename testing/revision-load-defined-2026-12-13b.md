# Revisiones independientes — FSD 0.8.23 → 0.8.24 (13-dic-2026)

Dos revisiones hechas por un subagente que no recibió la conclusión del autor. Se revisó contra la puerta 01-load-defined y la plantilla de modos de falla del propietario.

## 1.ª revisión — diff `origin/main..bc79d27`: SHUT

Las comprobaciones mecánicas pasaron: los 134 IDs tienen contrato y no hay «(propuesto», «(assumed)» ni `{{…}}`.

| # | Sev. | Hallazgo | Resolución (ac7b6f6) |
|---|---|---|---|
| 1 | alta | FR-BOM-11 no decía si usa el flotador leído o el sustituido por FR-BOM-10 (con FR-BOM-10 activa daría un aviso falso) | Dice «leído en el GPIO10, nunca el sustituido»; caso negativo (g) en el contrato host |
| 2 | alta | El contrato de C-HW-34 pedía una línea «autoprueba» que el FSD no define | Usa el tópico `flotador` de §13.1 |
| 3 | media | La cuenta de 10 min no decía cuál de los dos umbrales manda | Empieza por debajo de `nivel_flotador_pct` − 10 y sigue mientras el nivel esté por debajo de `nivel_flotador_pct`; casos negativos (b)–(g) |
| 4 | media | Electrónica del opto: faltaban el TVS, la resistencia, el diodo inverso, la pull-up y las corrientes | TVS ≥ 15 V (SMBJ15CA), 1 kΩ ½ W en el nodo, diodo en antiparalelo, 10 kΩ + 100 nF, 8 mA a 10 V |
| 5 | media | Avisos al teléfono y «alguien en la casa» sin un requisito que los pida | FR-VIG-06 nuevo; se quitó «alguien en la casa» |
| 6 | media | P40 al arrancar estaba solo en §4.7 | Ahora está en FR-NIV-02, P37, A12 y el contrato host |
| 7 | baja | `ejercicio_dias` cuando la casa tiene otra ventana (D25) | Nota en P41 |
| 8 | baja | El contrato field de FR-MAN-02 mojaba una sonda y eso causaba un cierre real | Ahora usa la válvula cerrada antes con `cerrar` |
| 9 | baja | El contrato de banco de FR-BOM-11 no decía que el relé lo corta B03 | Agregado |
| 10 | baja | La fila C-HW-34 estaba fuera de orden | Movida |

## 2.ª revisión — diff `bc79d27..ac7b6f6`: OPEN

Los hallazgos 1–6 y 8–10 quedaron resueltos; el 7, en parte. El firmware de la rama `fw-flotador-pegado` coincide con el FSD.

| # | Sev. | Hallazgo | Resolución |
|---|---|---|---|
| N1 | baja | «Periodo + 1 día» daba 36 con la ventana de fábrica, no 35; además, la conducta de HA no tenía un FR | Queda «= el periodo más largo»; FR-MAN-04 va a `fsd_pending` |
| N2 | baja | Las corrientes del LED a 12 V y a 14,6 V (11 y 13 mA) y la redacción de la pull-up | Corregido |
| N3 | baja | La fila del contrato de FR-VIG-06 estaba fuera de su grupo | Movida junto a FR-VIG-05 |
