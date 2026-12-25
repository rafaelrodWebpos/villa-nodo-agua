# A-33 — repetir en el banco lo que quedó NO PROBADO (24-dic-2026)

**Nivel de riesgo:** IMPORTANTE (NIV) · **Regla:** 4.1. ES32-A con la imagen instalada `0.0.0-c6aa677-bench`; no se grabó nada. Plan: `testing/banco-a33-plan.md`.

**En todos los resultados: el código actual queda NO PROBADO** (la imagen del banco es anterior).

| Prueba | Criterio, declarado antes | Resultado | Evidencia |
|---|---|---|---|
| `diagnostico.sh TB-DIAG-NIV-02`, empezó ~7:41 a. m. (RD), lo corrió el propietario | `PASA TB-DIAG-NIV-02: AGU-NIV-02 …` | **PASA**: `AGU-NIV-02 falta/intermitente, primera causa borne_flojo` (código actual NO PROBADO) | `test-results/diagnostico/20261224T114118Z-TB-DIAG-NIV-02-ab3140d.json` |
| `diagnostico.sh TB-DIAG-NIV-06`, empezó ~8:01 a. m. (RD), lo corrió el propietario | `PASA TB-DIAG-NIV-06: AGU-NIV-06 …` | **PASA**: `AGU-NIV-06 fuera_rango/deriva, primera causa fuga_cisterna` (código actual NO PROBADO) | `test-results/diagnostico/20261224T120114Z-TB-DIAG-NIV-06-ab3140d.json` |

La falla de NIV-02 **la puso la prueba** (lazo de 12 mA a 0 mA por turnos). El JSON muestra el nivel pasando varias veces de válido (250 cm) a no válido. `borne_flojo` es la primera causa de la lista del procedimiento, no algo medido en el banco.

La deriva de NIV-06 **la puso la prueba** (lazo bajando poco a poco, sin consumo): el JSON muestra el nivel de 250 a 238 cm en 31 min, siempre válido, y el medidor en 0 L. `fuga_cisterna` es la primera causa de la lista, **no** una fuga real.

## Estado al 25-dic (para seguir el sábado 26-dic desde las 4:00 p. m., RD)

- Hechos: NIV-02 y NIV-06. Faltan: TC-VAL-B2(a), NIV-05 (si la línea DAE está puesta) y NIV-04.
- 25-dic: el propietario apagó y desconectó la Pi y el banco. No se corrió nada.
- Antes de empezar: encender Pi y banco, cargar la llave ssh, verificar AP, broker, nodo en línea y válvula. El canal B del MCP4728 se perdió al apagar; `--vbat-dac B` lo vuelve a poner.
- Paso 3a (terminal Ubuntu): `cd ~/villa/villa-nodo-agua && export SSH_AUTH_SOCK=~/.ssh/agent.sock && scripts/bench/protoboard.sh final_perdido --vbat-dac B --confirmar`
  - En `CONFIRMA: PASO 1 de 2`: puente de un pin G al pin 6 de la ES32-A y Enter. Debe verse `CONFIRMA: PASO 2 de 2`.
- PR #270 (A-34) abierto, sin unir, en pausa. Falta abrir el PR de evidencia de A-33 al terminar.
