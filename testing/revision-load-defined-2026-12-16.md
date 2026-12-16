# Revisión independiente — puerta 01 (Load defined), FSD 0.8.26 (16-dic-2026)

Ronda: los 4 avisos de lectura (`nivel_invalido`, `presion_invalida`, `nivel_atascado`, `nivel_deriva`) en §13.1,
FR-VIG-07 y FR-VIG-08, modos de falla §4.9 (cola A-03). Decisión de diseño de la ronda: **no son eventos del
nodo**; los calculan HA y el hub con lo que el nodo ya publica; el firmware no cambia. Revisor: subagente
independiente que recibió el diff y la puerta, no la conclusión del autor (3 pasadas, cada una sobre el diff
desde la versión ya revisada).

## 1.ª revisión — diff eecddd4..a945e31: SHUT

| # | Sev. | Hallazgo | Resolución (ad91b29) |
|---|---|---|---|
| 1 | alta | Caso negativo (e) de FR-VIG-08 (llenado a mitad sin aviso) contradice `motor.py` (`_regla_deriva` salta el llenado; simulado) | (e) pasa a positivo; casos (f) y (g) nuevos |
| 2 | media | «Consumo» vs entrada del medidor (§6.7): falso positivo de `nivel_atascado` con el flotador rellenando | Dice «entrada»; textos al propietario; límite en §4.9 fila 14 y fsd_pending |
| 3 | media | Contrato field de FR-VIG-07 no montable con el nodo en línea | Lazo abierto de verdad o nodo fuera del broker |
| 4 | media | §4.9 fila 3: V24 solo con `casa_cerrada`=true; un transductor en falla no corta la bomba | Fila corregida (FR-SON-04, FR-BOM-06) |
| 5–9 | baja | Retenido solo en la fila; «60 s» vs «dos publicaciones»; sin fin de episodio; umbrales fijos y fila 10; fila 9 con cita errónea y zona horaria | Todos resueltos en FR-VIG-07/08 y §4.9 |

## 2.ª revisión — diff a945e31..ad91b29: SHUT

Los 9 resueltos (comprobado con simulación contra `motor.py`). N1 media: `nivel_deriva` tiene el mismo falso
positivo por entrada vs consumo; N2 ventana móvil de 14 días y caso (h); N3 cómo se reconoce el retenido;
N4 redacción de las filas 2, 3 y 11. Resueltos en cc7ee68.

## 3.ª revisión — diff ad91b29..cc7ee68: OPEN

N1–N4 resueltos (caso (h) simulado: dos avisos). Dos bajas de redacción en la tabla de §13.1 (resueltas) y una
observación: `_regla_deriva` cuenta desde la primera muestra, no con ventana móvil; va a fsd_pending para la
implementación del aviso en el hub (TC-VIG-A4, xfail). Mecánicas de la puerta, `yaml.safe_load` y datos
privados limpios en las tres pasadas.
