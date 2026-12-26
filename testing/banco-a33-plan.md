# A-33 — plan de corrida del banco (24-dic-2026), sin correr todavía

**Nivel de riesgo:** IMPORTANTE (NIV) y CRÍTICO (TC-VAL-B2, válvula) · **Regla:** 4.1 y 4.11.
ES32-A con la imagen `0.0.0-c6aa677-bench`. El plan **no graba** firmware.

Terminal: **Ubuntu** (no PowerShell). Antes de cada `diagnostico.sh`:
`cd ~/villa/villa-nodo-agua && export SSH_AUTH_SOCK=~/.ssh/agent.sock`

| Orden | Prueba | Quién y comando | Pasa solo si | Tiempo |
|---|---|---|---|---|
| 1 | NIV-02 | Propietario: `scripts/bench/diagnostico.sh TB-DIAG-NIV-02` | `PASA TB-DIAG-NIV-02: AGU-NIV-02 …` | ~14 min |
| 2 | NIV-06 | Propietario: `scripts/bench/diagnostico.sh TB-DIAG-NIV-06` | `PASA TB-DIAG-NIV-06: AGU-NIV-06 …` | ~33 min |
| 3 | TC-VAL-B2 (a) | AGUA: `protoboard.sh final_perdido`; el propietario mueve el puente de GPIO 6 y el VDD de la Azul-2 cuando se le diga | el script termina en PASA (expect de `test-plan.yaml`) | ~10 min |
| 4 | NIV-05 (solo si la línea DAE está puesta) | Propietario: `scripts/bench/diagnostico.sh TB-DIAG-NIV-05` y sopla 5 galones | `PASA TB-DIAG-NIV-05: AGU-NIV-05 …` | ~13 min |
| 5 | NIV-04 (opcional) | Propietario: `… TB-DIAG-NIV-04`; suelta un solo cable (SDA de la Azul-3, 4.º pin desde VDD) | `PASA TB-DIAG-NIV-04: AGU-NIV-04 …` | ~6 min |

**Debes ver en cada `diagnostico.sh`:** `nivel válido estable: empieza la grabación` y al final la línea `PASA …`.

**Veredictos:** `FALLA` = no pasa. `NO SE PUDO MEDIR` o `BLOQUEADO` = no concluyente; una sola repetición. Pieza o cable: un intento de 15 min y se aparca (4.11).

**Por resolver antes de la 3:** la válvula está en «falla» (batería «crítica» porque no se simula). Hay que simular la batería y dejarla «abierta»; preparar ese paso y comprobarlo antes de pedir nada físico.
**Por resolver antes de la 4:** no está documentado si la línea del medidor DAE está montada.
