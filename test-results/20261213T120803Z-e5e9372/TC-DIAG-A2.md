# TC-DIAG-A2 — Línea autoprueba al arrancar

- Precondiciones: slot presente
- Reset de la ES32 del SLOT2 y espera de la autoprueba (intento 1)
- log: `TC-DIAG-A2-serie.log` (254 líneas)
- línea: `I (792) nodo: autoprueba: v=1 motivo=arranque res=ok ads48=ok ads49=ok ads4a=ok flotador=ok:sin_agua fin=ok:ninguna`
- a 12.9 s de «nodo: boot:» (tope del firmware 60 s)
- líneas de arranque vistas: 2
- escaneo del I²C: `I (542) nodo: i2c: scan sda=8 scl=9 hz=100000 ack=0x48,0x49,0x4a`

**Resultado: FAIL** — AssertionError: 2 líneas de arranque en un solo arranque
assert 2 == 1
 +  where 2 = len([{'text': 'I (652) nodo: autoprueba: v=1 motivo=arranque res=ok ads48=ok ads49=ok ads4a=ok flotador=ok:sin_agua fin=ok... v=1 motivo=arranque res=ok ads48=ok ads49=ok ads4a=ok flotador=ok:sin_agua fin=ok:ninguna', 'ts': 1797163796.6917064}])
