# A-33 — repetir en el banco lo que quedó NO PROBADO (24-dic-2026)

**Nivel de riesgo:** IMPORTANTE (NIV) · **Regla:** 4.1. ES32-A con la imagen instalada `0.0.0-c6aa677-bench`; no se grabó nada. Plan: `testing/banco-a33-plan.md`.

**En todos los resultados: el código actual queda NO PROBADO** (la imagen del banco es anterior).

| Prueba | Criterio, declarado antes | Resultado | Evidencia |
|---|---|---|---|
| `diagnostico.sh TB-DIAG-NIV-02`, ~7:41 a. m. (RD), lo corrió el propietario | `PASA TB-DIAG-NIV-02: AGU-NIV-02 …` | **PASA**: `AGU-NIV-02 falta/intermitente, primera causa borne_flojo` (código actual NO PROBADO) | `test-results/diagnostico/20261224T114118Z-TB-DIAG-NIV-02-ab3140d.json` |

La falla de NIV-02 **la puso la prueba** (lazo de 12 mA a 0 mA por turnos). El JSON muestra el nivel pasando varias veces de válido (250 cm) a no válido. `borne_flojo` es la primera causa de la lista del procedimiento, no algo medido en el banco.
