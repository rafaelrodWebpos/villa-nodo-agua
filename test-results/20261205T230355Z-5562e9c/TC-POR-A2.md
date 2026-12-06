# TC-POR-A2 — Campo sntp_host del portal

- imagen: `0.0.0-15965e0-bench` (variante bench)
- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: reset; el DUT debe arrancar en PORTAL
- Precondiciones: el DUT tiene configuración; P-NVS-ERASE y reset
- DUT en PORTAL: `agua-7f9af8`, fw `0.0.0-15965e0-bench`
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (23:04:57.448 → 23:05:09.022 UTC)
- GET /: el campo sntp_host está y sale vacío
- POST / con sntp_host = 192.0.2.300
- POST / con sntp_host vacío
- log: `TC-POR-A2-log.log` (28 líneas)

## Resultado

- GET /: HTTP 200, sntp_host = ''
- POST con 192.0.2.300: HTTP 200, errores ['sntp_host'], vuelve con '192.0.2.300'
- POST con sntp_host vacío: HTTP 200, probando
- «nvs: config escrita» en el log: 0

**Resultado: PASS** — sntp_host vacío en el formulario; 192.0.2.300 rechazado en su campo sin NVS; vacío aceptado
