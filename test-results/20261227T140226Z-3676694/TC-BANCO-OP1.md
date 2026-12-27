# TC-BANCO-OP1 — ES32-A en OPERATIVO con AP y broker del banco

- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.x.2` (10:02:50.802-04:00 → 10:03:01.070-04:00)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Arrancar el broker del banco
- Reset de la ES32-A y AP del banco arriba (canal 1); debe llegar a OPERATIVO
- ES32-A con red y apuntando al puente de TC-PUB-A7; AP y broker del banco ENCENDIDOS


**Resultado: PASS** — ES32-A en OPERATIVO (T11), status online retenido; AP y broker del banco encendidos
