# TC-POR-A2 — Campo sntp_host del portal

- Precondiciones: reset; el DUT debe arrancar en PORTAL
- Precondiciones: el DUT tiene configuración; P-NVS-ERASE y reset
- DUT en PORTAL: `agua-7f9af8`, fw `0.0.0-d9239fa-bench`
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (22:36:21.932 → 22:36:36.187 UTC)
- GET /: el campo sntp_host está y sale vacío
- POST / con sntp_host = 192.0.2.300
- POST / con sntp_host vacío
- log: `TC-POR-A2-log.log` (28 líneas)

## Resultado

- GET /: HTTP 200, sntp_host = None
- POST con 192.0.2.300: HTTP 200, errores [], vuelve con None
- POST con sntp_host vacío: HTTP 200, sin «probando»
- «nvs: config escrita» en el log: 0

**Resultado: FAIL** — AssertionError: el formulario no trae sntp_host vacío: None
assert (200 == 200 and None == '')
 +  where 200 = Response(status_code=200, headers={'Content-Type': 'text/html; charset=utf-8', 'Content-Length': '3518', 'Cache-Contro...tion o(i){var e=document.getElementById(i);e.type=e.type===\'password\'?\'text\':\'password\'}</script></body></html>').status_code
 +  and   None = _valor_sntp('<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-...ction o(i){var e=document.getElementById(i);e.type=e.type===\'password\'?\'text\':\'password\'}</script></body></html>')
 +    where '<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-...ction o(i){var e=document.getElementById(i);e.type=e.type===\'password\'?\'text\':\'password\'}</script></body></html>' = Response(status_code=200, headers={'Content-Type': 'text/html; charset=utf-8', 'Content-Length': '3518', 'Cache-Contro...tion o(i){var e=document.getElementById(i);e.type=e.type===\'password\'?\'text\':\'password\'}</script></body></html>').text
