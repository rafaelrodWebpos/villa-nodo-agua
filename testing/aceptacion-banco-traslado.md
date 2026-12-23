# Aceptación del banco del agua después de un traslado

**Nivel de riesgo:** IMPORTANTE · **Regla que lo permite:** 4.1 y 4.11. Sin grabar, sin regresión corta, sin pruebas de 30 min. **Este texto no se ha corrido tal cual:** sale de lo que se hizo el 23-dic.

**Qué acepta:** que el banco sobrevivió el viaje. **No** prueba el código actual ni la seguridad del nodo.

**Terminal:** todos los comandos van en **Ubuntu** (no PowerShell) y sin `!`. Desde Claude, la sesión AGUA corre solo `protoboard.sh` y las lecturas. Las pruebas de banco no usan Windows.

## Criterio, declarado antes de medir

El banco **pasa** si salen bien los pasos 1 a 6 y la ventana del paso 7 tiene **cero** líneas `son:` nuevas con s1–s8 en «seca».

## Pasos, en orden

| # | Qué | Comando (desde `/home/rafael_rodriguez/villa/villa-nodo-agua`) | Debes ver |
|---|---|---|---|
| 1 | Llave del banco | `export SSH_AUTH_SOCK=~/.ssh/agent.sock; ssh-add -t 8h ~/.ssh/id_ed25519_banco` | Pide la frase y dice `Identity added` |
| 2 | Autodiagnóstico (runbook del viaje, B1–B6) | `bash scripts/bench/autodiagnostico_banco.sh --rapido; echo "código: $?"` | `Banco sano…` y `código: 0` |
| 3 | Placa correcta, **antes** de configurarla | La guarda de `pasos-banco-niv-22dic.md`, A.2 | `ES32-A: COINCIDE` |
| 4 | Dejarla operativa (borra la configuración; sin `--grabar`) | `scripts/bench/dejar_operativo.sh` | `1 passed` |
| 5 | Nivel (≈ 3 min). Antes: el nivel debe llevar 2 min válido | `scripts/bench/protoboard.sh nivel_fijo`, esperar 2 min y `scripts/bench/diagnostico.sh TB-DIAG-NIV-01` | `PASA TB-DIAG-NIV-01: …` |
| 6 | Salidas (≈ 1 min). Va **después** del paso 5 porque deja el canal A en 0 V | `scripts/bench/protoboard.sh salidas` | `salidas: PASA` |
| 7 | Sondas quietas, 10 min. Nadie toca el banco. Anota la hora de inicio y la de fin | `scripts/bench/leer_udplog.sh --todo` al final | Ninguna línea `son:` posterior a la hora de inicio; el nodo sí siguió escribiendo |

## Qué cuenta como qué

- **Pasa:** lo medido cumple lo de «Debes ver».
- **No pasa:** se midió y no lo cumple.
- **No concluyente:** no se pudo medir (`NO SE PUDO MEDIR`, llave vencida, candado tomado, disco temporal lleno, registro sin líneas del nodo). No cuenta como pasa ni como falla: se arregla la causa y se repite el paso.

## Cuándo se repite

- **Paso 5:** una sola vez, y solo si falló porque había un «inválido» guardado de antes (así pasó el 22 y el 23-dic).
- **Paso 7:** una sola ronda más. La primera queda anotada aunque la segunda salga limpia.
- **Pieza o cable del banco:** un intento de 15 min (regla 4.11) y se aparca; lo que dependa de eso queda NO CONCLUYENTE (ver `troubleshooting-banco.md`).

## Queda sin probar con este mínimo

NIV-02, NIV-04, NIV-05, NIV-06, TC-VAL-B2, IN1/IN2 en alto, el cable del flotador y el código actual. Se anota así, no como pasado.
