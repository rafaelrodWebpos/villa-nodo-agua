# TC-DIAG-A2 — Línea autoprueba al arrancar

- Precondiciones: slot presente
- Reset de la ES32-A (SLOT2) y espera de la autoprueba (intento 1)
- log: `TC-DIAG-A2-serie.log` (254 líneas)
- línea: `I (653) nodo: autoprueba: v=1 motivo=arranque res=ok ads48=ok ads49=ok ads4a=ok flotador=ok:sin_agua fin=ok:ninguna`
- a 0.0 s de «nodo: boot:» (tope del firmware 60 s)
- líneas de arranque en el último arranque: 1
- escaneo del I²C: `I (543) nodo: i2c: scan sda=8 scl=9 hz=100000 ack=0x48,0x49,0x4a`

**Resultado: PASS** — autoprueba de arranque a 0.0 s: ads 48/49/4a ok, flotador ok:sin_agua, fin ninguna
