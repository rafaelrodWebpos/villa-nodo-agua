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

## FSD 0.8.27 (A-05) — revisión del diff 4188216..e66e757: OPEN

Decisión del propietario (16-dic): `nivel_atascado` cuenta solo tramos con `casa_cerrada`=true o bomba cortada;
`nivel_deriva` con ventana móvil de 14 días (código en `diagnostico/avisos_lectura.py`). Revisor independiente,
sin la conclusión del autor. Mecánicas de la puerta y 8 pruebas de host en verde. Hallazgos y resolución:

| # | Sev. | Hallazgo | Resolución |
|---|---|---|---|
| 1 | media | Con la casa cerrada siguen entrando galones por el riego y el relleno de la piscina (D7, P32): el falso positivo no se va del todo | Pregunta al propietario en fsd_pending antes de conectar al hub real |
| 2 | media | Un nivel que dejó de llegar (dato viejo) con el medidor contando daba `nivel_atascado` | Un tramo solo cuenta con ≥ 1 lectura válida del nivel por hora; FR-VIG-08 y prueba negativa |
| 3, 4 | baja | `casa_cerrada` o bomba viejos; `casa_cerrada` como texto de HA | FR-VIG-08 dice «último valor recibido»; el código acepta «true»/«on» (prueba) |
| 5 | baja | Selector «Puenteado»: `cortada` con la bomba trabajando | Límite en §4.9 fila 14 y fsd_pending |
| 6–8 | baja/nit | TC-VIG-A5 en la fila 12; par que cruza el inicio de la ventana móvil; línea sobrante en la prueba | Resueltos |

Las bajas y la media 2 se cerraron con los arreglos que el propio revisor indicó, sin otra pasada (diff chico,
solo esas líneas); el siguiente «revisa» del PM los audita.

## FSD 0.8.28 (A-07) y 0.8.29 (A-08): OPEN las dos

Revisor independiente por cada diff (HEAD~1..HEAD), sin la conclusión del autor. Mecánicas de la puerta 01 en verde.

| Versión | Hallazgos | Resolución |
|---|---|---|
| 0.8.28 (`nivel_atascado` sin periodo permitido) | baja: evento `consumo_permitido` perdido sin documentar; baja: NaN/inf/bool en el fin del periodo; 2 detalles de redacción | FSD fila 14 y FR-VIG-08 lo dicen; el código filtra valores no finitos y `muestra_consumo_permitido` rechaza los raros; docstrings |
| 0.8.29 (`nivel_deriva` con el mismo filtro, ≥ 24 h por semana) | media: `_tramos_sin_consumo` cuadrático (3–5 min con muestras cada minuto); baja: nombres de pruebas y caso (k) del mínimo de 24 h; info: filtro `subida_max_cm` inclina hacia la caída con ruido (ya existía) | series armadas una vez y `valor_en` con bisect (prueba de tiempo); caso (k) en contrato y prueba; el ruido y la semana abierta a fsd_pending |

Las bajas se cerraron con los arreglos que indicó el revisor, sin otra pasada; el siguiente «revisa» del PM las audita.

## FSD 0.8.30 (A-09, parte de HA de FR-VIG-07): SHUT, SHUT, OPEN (3 rondas)

El disparador MQTT de HA no expone `retain`, así que FR-VIG-07 pasó de «marca retain» a «frescura» (FSD 0.8.30).

| Ronda | Veredicto | Hallazgo principal | Resolución |
|---|---|---|---|
| 1.ª | SHUT | Un retenido duplicado (reconexión < 60 s, mismo `ts` reciente) contaba como la segunda publicación; las `variables` de HA corren antes de las `conditions`; el reloj desfasado > 150 s silenciaba el aviso; script después de marcar el episodio | `ts` posterior al último contado, continuidad de 120 s, `p` blindado, ventana de 150 s fuera, script primero; pruebas nuevas |
| 2.ª | SHUT | La excepción «`ts` retrocede > 600 s cuenta» dejaba contar un retenido viejo de la base del broker, y el FSD no la decía | Un retroceso > 10 min no cuenta, fija el punto de partida y reinicia los contadores; FSD y prueba |
| 3.ª | OPEN | Detalle opcional: el FSD no dice que el `ts` del retroceso pasa a ser el punto de partida | Anotado aquí; solo está en el comentario del paquete |

Anotado sin acción (info del revisor): los ayudantes son únicos para todos los nodos `agua-*` (con dos nodos de agua se mezclarían); el simulador de la prueba no pasa las variables por `literal_eval` como HA (el revisor comprobó las plantillas a mano).
