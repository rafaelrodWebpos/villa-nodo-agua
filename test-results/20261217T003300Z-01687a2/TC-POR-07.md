# TC-POR-07 — Redirecciones del portal cautivo

- Precondiciones: reset; el DUT debe arrancar en PORTAL
- Precondiciones: el DUT tiene configuración; P-NVS-ERASE y reset
- DUT en PORTAL: `agua-xxxxxx`, fw `0.0.0-c6aa677-bench`
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (20:35:54.018-04:00 → 20:36:05.738-04:00)
- GET http://192.168.4.1/generate_204
- GET /generate_204: 20:36:05.747-04:00 → 20:36:06.902-04:00
- GET http://192.168.4.1/hotspot-detect.html
- GET /hotspot-detect.html: 20:36:06.910-04:00 → 20:36:07.096-04:00
- log: `TC-POR-07-serie.log` (424 líneas)
- arranques del DUT (hora del banco, hora de RD):
  - 20:35:14.934-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0x2b (SPI_FAST_FLASH_BOOT)`
  - 20:35:14.934-04:00 `I (503) nodo: boot: agua-xxxxxx fw=0.0.0-c6aa677-bench reset=usb part=ota_0 img=valida`
  - 20:35:28.897-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0x2b (SPI_FAST_FLASH_BOOT)`
  - 20:35:28.897-04:00 `I (503) nodo: boot: agua-xxxxxx fw=0.0.0-c6aa677-bench reset=usb part=ota_0 img=valida`
  - 20:35:50.684-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0x2b (SPI_FAST_FLASH_BOOT)`
  - 20:35:50.684-04:00 `I (503) nodo: boot: agua-xxxxxx fw=0.0.0-c6aa677-bench reset=usb part=ota_0 img=valida`
- /generate_204: respuesta final HTTP 200, 5806 bytes, formulario=True
- /hotspot-detect.html: respuesta final HTTP 200, 5806 bytes, formulario=True

**Resultado: PASS** — /generate_204 y /hotspot-detect.html terminan en el formulario del portal
