# TC-BANCO-OP1 — ES32-A en OPERATIVO con AP y broker del banco

- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.x.2` (11:58:01.655-04:00 → 11:58:11.331-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Arrancar el broker del banco
- Reset de la ES32-A y AP del banco arriba (canal 1); debe llegar a OPERATIVO
- Comprobar el status retenido del nodo en el broker (online)
- firmware de la ES32-A (status retenido): 0.0.0-ddc93aa-bench

- ES32-A en OPERATIVO; AP y broker del banco ENCENDIDOS (se apagan con `--apagar`)


**Resultado: PASS** — ES32-A en OPERATIVO (T11), status online retenido; AP y broker del banco encendidos
