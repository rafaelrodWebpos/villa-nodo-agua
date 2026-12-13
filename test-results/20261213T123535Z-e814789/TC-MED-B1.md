# TC-MED-B1 — Medidor en reposo con pull-up en GPIO 18

- Precondiciones: slot presente
- Lectura de 2 líneas «med:» seguidas, sin reset (tope 360 s)
- log: `TC-MED-B1-serie.log` (24 líneas)
- `I (1320552) nodo: med: pulsos=0 total_l=0.00 caudal_lh=0 nvs=1`
- `I (1380552) nodo: med: pulsos=0 total_l=0.00 caudal_lh=0 nvs=1`
- el nivel del pin no lo publica el firmware: 0 pulsos estables descartan un pin al aire, no un cable a GND

**Resultado: PASS** — 2 lecturas a 60 s: pulsos=0 sin cambios
