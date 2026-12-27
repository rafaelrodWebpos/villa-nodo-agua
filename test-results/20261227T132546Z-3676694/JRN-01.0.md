# JRN-01.0 — Grabar la imagen de la CI

- commit bajo prueba: `3676694e8fa4448b45223208be3c1b5b2d2306dd`
- imagen: `0.0.0-ddc93aa-bench` (variante bench, run CI None)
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
- Wrote 21264 bytes (13675 compressed) at 0x00000000 in 0.2 seconds (766.2 kbit/s).
- Wrote 3072 bytes (128 compressed) at 0x00008000 in 0.0 seconds (1083.7 kbit/s).
- Wrote 8192 bytes (31 compressed) at 0x0000f000 in 0.0 seconds (2012.1 kbit/s).
- Wrote 1084832 bytes (692495 compressed) at 0x00020000 in 5.1 seconds (1716.5 kbit/s).
- Wrote 24576 bytes (47 compressed) at 0x00009000 in 0.1 seconds (2370.7 kbit/s).

- Reset y captura del arranque: NODO-BENCH-IMAGE, Init complete

## Arranque

- log: `JRN-01.0-boot.log` (111 líneas)
- tras el último `rst:` (109 líneas):
- `NODO-BENCH-IMAGE`: sí
- `Init complete`: sí
- versión en el log: `I (506) nodo: nodo_agua 0.0.0-ddc93aa-bench`

**Resultado: PASS** — 0.0.0-ddc93aa-bench arranca: NODO-BENCH-IMAGE + Init complete
