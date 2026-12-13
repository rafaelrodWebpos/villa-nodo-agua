# JRN-01.1 — Portal sin configuración

- slot: SLOT2; id esperado (FR-ID-01, MAC de dut.identity): `agua-xxxxxx`

- Precondiciones: AP del banco apagado (el escaneo comparte la radio)
- Reset y escaneo hasta ver agua-xxxxxx (≤ 10 s)

## Escaneos (solo SSID agua-*)

- t=5.6 s: [('agua-xxxxxx', 'OPEN')]

- log: `JRN-01.1-boot.log` (241 líneas)
- `agua-xxxxxx` visto a los 5.6 s (cota superior desde la petición de reset), auth OPEN
- T02 en el reloj del DUT: boot: → con: en 470 ms (límite 10000 ms)
- FR-ID-01: reinicio 2 de 3
- log: `JRN-01.1-boot2.log` (120 líneas)
- FR-ID-01: reinicio 3 de 3
- log: `JRN-01.1-boot3.log` (120 líneas)
- ids en 3 arranques: ['agua-xxxxxx', 'agua-xxxxxx', 'agua-xxxxxx']

**Resultado: PASS** — PORTAL en 5.6 s, agua-xxxxxx abierto, id estable en 3 arranques
