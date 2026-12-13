# JRN-01.0 — Grabar la imagen de la CI

- commit bajo prueba: `78fd6d0d8a1f529248faf101b0c315ec51099992`
- imagen: `0.0.0-7de661e-bench` (variante bench, run CI None)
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
- Wrote 21264 bytes (13676 compressed) at 0x00000000 in 0.2 seconds (770.2 kbit/s).
- Wrote 3072 bytes (128 compressed) at 0x00008000 in 0.0 seconds (1080.1 kbit/s).
- Wrote 8192 bytes (31 compressed) at 0x0000f000 in 0.0 seconds (2025.3 kbit/s).
- Wrote 1071968 bytes (683606 compressed) at 0x00020000 in 4.9 seconds (1737.4 kbit/s).
- Wrote 24576 bytes (47 compressed) at 0x00009000 in 0.1 seconds (2324.3 kbit/s).

- Reset y captura del arranque: NODO-BENCH-IMAGE, Init complete

## Arranque

- log: `JRN-01.0-boot.log` (132 líneas)
- tras el último `rst:` (130 líneas):
- `NODO-BENCH-IMAGE`: sí
- `Init complete`: sí
- versión en el log: `I (503) nodo: nodo_agua 0.0.0-7de661e-bench`

**Resultado: PASS** — 0.0.0-7de661e-bench arranca: NODO-BENCH-IMAGE + Init complete
