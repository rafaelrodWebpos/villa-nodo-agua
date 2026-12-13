# JRN-01.0 — Grabar la imagen de la CI

- commit bajo prueba: `e8147893179e3e3112a762770083205126cc5af4`
- imagen: `0.0.0-e814789-bench` (variante bench, run CI None)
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
- Wrote 21264 bytes (13671 compressed) at 0x00000000 in 0.2 seconds (773.2 kbit/s).
- Wrote 3072 bytes (128 compressed) at 0x00008000 in 0.0 seconds (1108.8 kbit/s).
- Wrote 8192 bytes (31 compressed) at 0x0000f000 in 0.0 seconds (1973.2 kbit/s).
- Wrote 1070880 bytes (683009 compressed) at 0x00020000 in 4.9 seconds (1737.4 kbit/s).
- Wrote 24576 bytes (47 compressed) at 0x00009000 in 0.1 seconds (1969.3 kbit/s).

- Reset y captura del arranque: NODO-BENCH-IMAGE, Init complete

## Arranque

- log: `JRN-01.0-boot.log` (131 líneas)
- tras el último `rst:` (129 líneas):
- `NODO-BENCH-IMAGE`: sí
- `Init complete`: sí
- versión en el log: `I (503) nodo: nodo_agua 0.0.0-e814789-bench`

**Resultado: PASS** — 0.0.0-e814789-bench arranca: NODO-BENCH-IMAGE + Init complete
