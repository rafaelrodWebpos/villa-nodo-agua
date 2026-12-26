# A-33 — repetir en el banco lo que quedó NO PROBADO (24-dic-2026)

**Nivel de riesgo:** IMPORTANTE (NIV) · **Regla:** 4.1. ES32-A con la imagen instalada `0.0.0-c6aa677-bench`; no se grabó nada. Plan: `testing/banco-a33-plan.md`.

**En todos los resultados: el código actual queda NO PROBADO** (la imagen del banco es anterior).

| Prueba | Criterio, declarado antes | Resultado | Evidencia |
|---|---|---|---|
| `diagnostico.sh TB-DIAG-NIV-02`, empezó ~7:41 a. m. (RD), lo corrió el propietario | `PASA TB-DIAG-NIV-02: AGU-NIV-02 …` | **PASA**: `AGU-NIV-02 falta/intermitente, primera causa borne_flojo` (código actual NO PROBADO) | `test-results/diagnostico/20261224T114118Z-TB-DIAG-NIV-02-ab3140d.json` |
| `diagnostico.sh TB-DIAG-NIV-06`, empezó ~8:01 a. m. (RD), lo corrió el propietario | `PASA TB-DIAG-NIV-06: AGU-NIV-06 …` | **PASA**: `AGU-NIV-06 fuera_rango/deriva, primera causa fuga_cisterna` (código actual NO PROBADO) | `test-results/diagnostico/20261224T120114Z-TB-DIAG-NIV-06-ab3140d.json` |

La falla de NIV-02 **la puso la prueba** (lazo de 12 mA a 0 mA por turnos). El JSON muestra el nivel pasando varias veces de válido (250 cm) a no válido. `borne_flojo` es la primera causa de la lista del procedimiento, no algo medido en el banco.

La deriva de NIV-06 **la puso la prueba** (lazo bajando poco a poco, sin consumo): el JSON muestra el nivel de 250 a 238 cm en 31 min, siempre válido, y el medidor en 0 L. `fuga_cisterna` es la primera causa de la lista, **no** una fuga real.

## Cierre de la jornada (26-dic, RD)

- NIV-02 y NIV-06: PASA (arriba). Código actual NO PROBADO: la imagen del banco es anterior.
- TC-VAL-B2 (a): queda la corrida del 18-dic. Un intento del 26-dic se cortó a medias por los pasos físicos (se pedían dos manos): **no concluyente**. Entra en la pasada del firmware candidato porque la protección cambió.
- NIV-05 y NIV-04: **no corridas**; siguen NO PROBADO.
- La restauración del montaje queda pendiente; se hace antes de la próxima prueba.
