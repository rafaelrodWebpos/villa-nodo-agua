# A-31 — diagnóstico y sondas quietas en el banco (24-dic-2026)

**Nivel de riesgo:** IMPORTANTE · **Regla:** 4.1. ES32-A con la imagen `0.0.0-c6aa677-bench`; no se grabó nada.

| Prueba | Criterio, declarado antes | Resultado |
|---|---|---|
| `sondas_quietas.sh`, 6:43–6:53 a. m. (RD) | `PASA`: cero líneas `son:` y s1–s8 en «seca» | **NO CONCLUYENTE**: cero líneas `son:` y sin huecos, pero el búfer no trae el estado de s5–s8 |
| `diagnostico.sh TB-DIAG-NIV-01`, 7:06 a. m. (RD), lo corrió el propietario | `PASA TB-DIAG-NIV-01: …` | **PASA**: `AGU-NIV-01 falta/fija, primera causa borne_flojo` |

Evidencia: `test-results/diagnostico/20261224T110607Z-TB-DIAG-NIV-01-7f79a18.json`.

## Qué significa el PASA

La falla **la puso la prueba**: el MCP4728 dio 12 mA (nivel válido, 250 cm), a los 60 s bajó a 0 mA (`valido: false` en las grabaciones de 120 y 180 s) y al final volvió a 12 mA. El motor la clasificó como se esperaba. `borne_flojo` es la primera causa de la lista del procedimiento, **no** algo medido en el banco. No hay señal de un borne o cable del nivel malo, así que no se pide ningún paso físico.

La espera de A-29 funcionó en el banco: el historial empieza con nivel válido.

## Otras observaciones

- Las zonas `fuga/1` a `fuga/8` salieron «seca» por MQTT en esta grabación (7:06). Es un dato aparte: **no** cambia el veredicto de la ventana.
- **6:03 a. m.:** s1–s4 pasaron a «mojada» y volvieron a «seca» dos veces en 6 s. Causa no determinada. El intento físico de la regla 4.11 ya se usó el 23-dic: queda aparcado.
- Batería «crítica» (0,04 V): en esta corrida no se simuló la batería. El 23-dic salió igual.
- `valvula/state` dice `cerrada_por: bateria`; en las dos grabaciones del 23-dic decía `fuga`. No se investigó.

## Pendiente de la herramienta

`sondas_quietas.sh` da NO CONCLUYENTE cuando las sondas llevan horas quietas, porque su último cambio ya salió del búfer. Propuesta: que tome el estado inicial de los retenidos `fuga/N` por MQTT o de un registro anterior del mismo arranque. No se ha hecho.
