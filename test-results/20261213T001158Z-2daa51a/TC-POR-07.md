# TC-POR-07 — Redirecciones del portal cautivo

- Precondiciones: reset; el DUT debe arrancar en PORTAL
- DUT en PORTAL: `agua-xxxxxx`, fw `0.0.0-2daa51a-bench`
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (20:12:37.682-04:00 → 20:12:52.581-04:00)
- GET http://192.168.4.1/generate_204
- GET /generate_204: 20:12:52.600-04:00 → 20:12:52.817-04:00
- GET http://192.168.4.1/hotspot-detect.html
- GET /hotspot-detect.html: 20:12:52.832-04:00 → 20:12:52.972-04:00
- log: `TC-POR-07-serie.log` (141 líneas)
- arranques del DUT (hora del banco, UTC):
  - 20:12:33.203-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0xa (SPI_FAST_FLASH_BOOT)`
  - 20:12:33.203-04:00 `I (502) nodo: boot: agua-xxxxxx fw=0.0.0-2daa51a-bench reset=usb part=ota_0 img=valida`
- /generate_204: respuesta final HTTP 200, 5806 bytes, formulario=True
- /hotspot-detect.html: respuesta final HTTP 200, 5806 bytes, formulario=True

**Resultado: PASS** — /generate_204 y /hotspot-detect.html terminan en el formulario del portal
