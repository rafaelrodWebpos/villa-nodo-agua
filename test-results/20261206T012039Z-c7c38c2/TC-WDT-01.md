# TC-WDT-01 — Estabilidad 24 h

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (01:21:18.017 → 01:21:28.522 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- ventana: 86400 s; cortes de 300 s: broker a t=7200 s, wifi a t=21600 s, broker a t=36000 s, wifi a t=50400 s, broker a t=64800 s

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Ventana de 24 h 0 min con 5 cortes; inicio 2026-12-05 21:22:46 -0400
- inicio de la ventana: 2026-12-05 21:22:46 -0400; fin previsto: 2026-12-06 21:22:46 -0400

- Corte de broker 5 min (t=7209 s, 2026-12-05 23:22:54 -0400)
- Corte de wifi 5 min (t=21615 s, 2026-12-06 03:23:00 -0400)
- Corte de broker 5 min (t=36001 s, 2026-12-06 07:22:46 -0400)
- Corte de wifi 5 min (t=50416 s, 2026-12-06 11:23:02 -0400)
- Corte de broker 5 min (t=64804 s, 2026-12-06 15:22:49 -0400)
- log: `TC-WDT-01-serie.log` (14793 líneas)
- log: `TC-WDT-01-suscriptor.log` (5 líneas)
- log: `TC-WDT-01-mqtt.log` (7355 líneas)
- log: `TC-WDT-01-banco.log` (0 líneas)
- fin de la ventana: 2026-12-06 21:22:46 -0400 (24.00 h)

- errores transitorios del banco (reintentos 5/10/20 s; no cuentan para el nodo): 15 intentos fallidos, 1 recuperaciones

- log: `TC-WDT-01-banco-transitorios.log` (16 líneas)

## Resultado

- status en vivo: 1419 (1419 en la ventana); primero: uptime_s=11, reset=usb; último: uptime_s=86460, reset=usb
- corte de broker a t=7209 s: primer status en vivo a 3.5 s de devolverlo
- corte de wifi a t=21615 s: primer status en vivo a 26.1 s de devolverlo
- corte de broker a t=36001 s: primer status en vivo a 3.5 s de devolverlo
- corte de wifi a t=50416 s: primer status en vivo a 26.1 s de devolverlo
- corte de broker a t=64804 s: primer status en vivo a 3.5 s de devolverlo
- reinicios del nodo: ninguno
- reinicios del banco (reset=usb/jtag, no cuentan; #83/#86): ninguno
- reset que cambia sin reinicio: ninguno
- consola: rst: [('0x15', 'USB_UART_CHIP_RESET')]; líneas con task_wdt: 0
- huecos entre status fuera de cortes y reinicios del banco: [(1796540385.3, 239.9)]
  - del nodo (cuentan): ninguno
  - del suscriptor (perdió la red; el nodo siguió publicando; no cuentan, H-97): [('2026-12-06 02:59:45 -0400', 239.9, (20280, 20460, 20520), 37.8)]
- reconexiones del suscriptor: ['2026-12-05 23:27:57 -0400', '2026-12-06 03:03:23 -0400', '2026-12-06 07:27:48 -0400', '2026-12-06 15:27:51 -0400']

**Resultado: PASS** — 24.00 h (2026-12-05 21:22:46 -0400 → 2026-12-06 21:22:46 -0400), 5 cortes: 0 reinicios del nodo, 0 del banco, reset=usb
