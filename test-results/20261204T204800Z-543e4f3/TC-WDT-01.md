# TC-WDT-01 — Estabilidad 24 h

- imagen: `0.0.0-d9239fa-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (20:48:39.215 → 20:48:50.081 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- ventana: 86400 s; cortes de 300 s: broker a t=7200 s, wifi a t=21600 s, broker a t=36000 s, wifi a t=50400 s, broker a t=64800 s

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Ventana de 24 h 0 min con 5 cortes; inicio 2026-12-04 16:50:07 -0400
- inicio de la ventana: 2026-12-04 16:50:07 -0400; fin previsto: 2026-12-05 16:50:07 -0400

- Corte de broker 5 min (t=7207 s, 2026-12-04 18:50:14 -0400)
- Corte de wifi 5 min (t=21622 s, 2026-12-04 22:50:29 -0400)
- Corte de broker 5 min (t=36011 s, 2026-12-05 02:50:18 -0400)
- Corte de wifi 5 min (t=50428 s, 2026-12-05 06:50:35 -0400)
- Corte de broker 5 min (t=64815 s, 2026-12-05 10:50:22 -0400)
- log: `TC-WDT-01-serie.log` (13352 líneas)
- log: `TC-WDT-01-suscriptor.log` (4 líneas)
- log: `TC-WDT-01-mqtt.log` (1553 líneas)
- log: `TC-WDT-01-banco.log` (0 líneas)
- fin de la ventana: 2026-12-05 16:50:07 -0400 (24.00 h)

- errores transitorios del banco (reintentos 5/10/20 s; no cuentan para el nodo): 1 intentos fallidos, 1 recuperaciones

- log: `TC-WDT-01-banco-transitorios.log` (2 líneas)

## Resultado

- status en vivo: 1422 (1422 en la ventana); primero: uptime_s=10, reset=usb; último: uptime_s=86460, reset=usb
- corte de broker a t=7207 s: primer status en vivo a 3.4 s de devolverlo
- corte de wifi a t=21622 s: primer status en vivo a 26.4 s de devolverlo
- corte de broker a t=36011 s: primer status en vivo a 3.5 s de devolverlo
- corte de wifi a t=50428 s: primer status en vivo a 26.3 s de devolverlo
- corte de broker a t=64815 s: primer status en vivo a 3.5 s de devolverlo
- reinicios del nodo: ninguno
- reinicios del banco (reset=usb/jtag, no cuentan; #83/#86): ninguno
- reset que cambia sin reinicio: ninguno
- consola: rst: [('0x15', 'USB_UART_CHIP_RESET')]; líneas con task_wdt: 0
- huecos entre status fuera de cortes y reinicios del banco: ninguno
  - del nodo (cuentan): ninguno
  - del suscriptor (perdió la red; el nodo siguió publicando; no cuentan, H-97): ninguno
- reconexiones del suscriptor: ['2026-12-04 18:55:16 -0400', '2026-12-05 02:55:20 -0400', '2026-12-05 10:55:24 -0400']

**Resultado: PASS** — 24.00 h (2026-12-04 16:50:07 -0400 → 2026-12-05 16:50:07 -0400), 5 cortes: 0 reinicios del nodo, 0 del banco, reset=usb
