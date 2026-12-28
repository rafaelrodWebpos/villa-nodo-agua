# TC-BANCO-OP1 — ES32-A en OPERATIVO con AP y broker del banco

- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (18:27:38.224-04:00 → 18:27:50.345-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Arrancar el broker del banco
- Reset de la ES32-A y AP del banco arriba (canal 1); debe llegar a OPERATIVO
- Comprobar el status retenido del nodo en el broker (online)

**Resultado: FAIL** — TimeoutError: timed out
