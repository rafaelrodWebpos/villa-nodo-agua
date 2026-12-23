# Trazas reales del nodo-agua para pruebas de host (22-dic-2026)

Imagen de la ES32-A: `0.0.0-c6aa677-bench`; lazo simulado con el DAC (no es el sensor real). Horas de RD.

| Archivo | Qué es | Tramos |
|---|---|---|
| `20261222-consola-es32a-niv04.log` | Consola de TB-DIAG-NIV-04 | 19:30:27 `falla_adc 0x4a` y `niv: valido -> falla ads`; 19:30:32 `falla_vref` y sondas 1–8 `abierta`; 19:30:48 sondas `seca` otra vez; 19:32:48 `niv: falla -> valido` (cable repuesto) |
| `../diagnostico/20261222T232843Z-TB-DIAG-NIV-04-d277975.json` | MQTT de la misma corrida | t≈102 s `evento falla_adc`; t≈107 s `falla_vref` y `falla_sonda` |
| `20261222-consola-es32a-rondas.log` | Consola de las 5 rondas de tiempo (21:20–21:24) | Cada ronda: `falla_adc 0x4a`, `niv: valido -> falla ads`, unos 5 s después `falla_vref`, y la recuperación (`vref sin falla`, `niv: falla -> valido`). En la ronda 1 salió además `falla_adc 0x48`; al reponer en la 3, `falla_adc 0x48` y `0x49` |
| `../tiempos/*-falla_adc-0x4a.json` | Tiempos de las 5 rondas (reloj de la laptop) | cota = Enter del operador → línea en `/api/udplog` |

De las rondas no hay MQTT grabado, solo consola.
