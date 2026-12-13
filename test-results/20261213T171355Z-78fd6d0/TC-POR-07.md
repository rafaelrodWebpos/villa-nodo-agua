# TC-POR-07 — Redirecciones del portal cautivo

- Precondiciones: reset; el DUT debe arrancar en PORTAL
- Precondiciones: el DUT tiene configuración; P-NVS-ERASE y reset
- DUT en PORTAL: `agua-xxxxxx`, fw `0.0.0-7de661e-bench`
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (13:16:45.392-04:00 → 13:16:59.468-04:00)
- GET http://192.168.4.1/generate_204
- GET /generate_204: 13:16:59.477-04:00 → 13:16:59.633-04:00
- GET http://192.168.4.1/hotspot-detect.html
- GET /hotspot-detect.html: 13:16:59.643-04:00 → 13:16:59.745-04:00
- log: `TC-POR-07-serie.log` (422 líneas)
- arranques del DUT (hora del banco, hora de RD):
  - 13:16:06.165-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0xa (SPI_FAST_FLASH_BOOT)`
  - 13:16:06.165-04:00 `I (503) nodo: boot: agua-xxxxxx fw=0.0.0-7de661e-bench reset=usb part=ota_0 img=valida`
  - 13:16:20.127-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0xa (SPI_FAST_FLASH_BOOT)`
  - 13:16:20.127-04:00 `I (503) nodo: boot: agua-xxxxxx fw=0.0.0-7de661e-bench reset=usb part=ota_0 img=valida`
  - 13:16:41.911-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0xa (SPI_FAST_FLASH_BOOT)`
  - 13:16:41.911-04:00 `I (503) nodo: boot: agua-xxxxxx fw=0.0.0-7de661e-bench reset=usb part=ota_0 img=valida`
- /generate_204: respuesta final HTTP 200, 5806 bytes, formulario=True
- /hotspot-detect.html: respuesta final HTTP 200, 5806 bytes, formulario=True

**Resultado: PASS** — /generate_204 y /hotspot-detect.html terminan en el formulario del portal
