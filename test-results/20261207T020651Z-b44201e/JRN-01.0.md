# JRN-01.0 — Grabar la imagen de la CI

- commit bajo prueba: `b44201ea1ff986e6a0222f15593e94b084e22a5a`
- imagen: `0.0.0-b44201e-bench` (variante bench, run CI None)
- slot: SLOT2

- Precondiciones: slot presente

## Flasheo

- `0x0` bootloader.bin
- `0x8000` partition-table.bin
- `0x9000` nvs_blank.bin
- `0xf000` ota_data_initial.bin
- `0x20000` nodo_agua.bin

- Grabando 5 imágenes en SLOT2 (NVS en blanco)
- respuesta: ok=True returncode=0
- Wrote 21264 bytes (13675 compressed) at 0x00000000 in 0.2 seconds (770.9 kbit/s).
- Wrote 3072 bytes (128 compressed) at 0x00008000 in 0.0 seconds (1079.5 kbit/s).
- Wrote 8192 bytes (31 compressed) at 0x0000f000 in 0.0 seconds (2074.3 kbit/s).
- Wrote 1069568 bytes (682016 compressed) at 0x00020000 in 5.0 seconds (1724.1 kbit/s).
- Wrote 24576 bytes (47 compressed) at 0x00009000 in 0.1 seconds (2357.8 kbit/s).

- Reset y captura del arranque: NODO-BENCH-IMAGE, Init complete

## Arranque

- log: `JRN-01.0-boot.log` (120 líneas)
- tras el último `rst:` (118 líneas):
- `NODO-BENCH-IMAGE`: sí
- `Init complete`: sí
- versión en el log: `I (502) nodo: nodo_agua 0.0.0-b44201e-bench`

**Resultado: PASS** — 0.0.0-b44201e-bench arranca: NODO-BENCH-IMAGE + Init complete
