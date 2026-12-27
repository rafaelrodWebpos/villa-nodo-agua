# TC-POR-07 — Redirecciones del portal cautivo

- Precondiciones: reset; el DUT debe arrancar en PORTAL
- Precondiciones: el DUT tiene configuración; P-NVS-ERASE y reset
- DUT en PORTAL: `agua-xxxxxx`, fw `0.0.0-ddc93aa-bench`
- El banco se une al AP abierto agua-xxxxxx (intento 1)
- sta_join intento 1: ip del banco `192.168.x.2` (09:28:41.799-04:00 → 09:28:54.053-04:00)
- GET http://192.168.x.1/generate_204
- GET /generate_204: 09:28:54.062-04:00 → 09:28:54.204-04:00
- GET http://192.168.x.1/hotspot-detect.html
- GET /hotspot-detect.html: 09:28:54.213-04:00 → 09:28:54.366-04:00
- log: `TC-POR-07-serie.log` (351 líneas)
- arranques del DUT (hora del banco, hora de RD):
  - 09:28:02.143-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0x2b (SPI_FAST_FLASH_BOOT)`
  - 09:28:02.143-04:00 `I (506) nodo: boot: agua-xxxxxx fw=0.0.0-ddc93aa-bench reset=usb part=ota_0 img=valida`
  - 09:28:16.070-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0x2b (SPI_FAST_FLASH_BOOT)`
  - 09:28:16.070-04:00 `I (506) nodo: boot: agua-xxxxxx fw=0.0.0-ddc93aa-bench reset=usb part=ota_0 img=valida`
  - 09:28:37.887-04:00 `rst:0x15 (USB_UART_CHIP_RESET),boot:0x2b (SPI_FAST_FLASH_BOOT)`
  - 09:28:37.887-04:00 `I (506) nodo: boot: agua-xxxxxx fw=0.0.0-ddc93aa-bench reset=usb part=ota_0 img=valida`
- /generate_204: respuesta final HTTP 200, 5806 bytes, formulario=True
- /hotspot-detect.html: respuesta final HTTP 200, 5806 bytes, formulario=True

**Resultado: PASS** — /generate_204 y /hotspot-detect.html terminan en el formulario del portal
