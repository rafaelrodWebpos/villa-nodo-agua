# TC-WDT-01 — Estabilidad (corrida de humo, 15 min)

- imagen: `0.0.0-d9239fa-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (02:25:59.684 → 02:26:11.209 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- **corrida de humo** (NODO_WDT_HUMO=1): no cuenta como resultado de TC-WDT-01

- ventana: 900 s; cortes de 300 s: broker a t=300 s

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Ventana de 0 h 15 min con 1 cortes; inicio 2026-12-03 22:27:26 -0400
- inicio de la ventana: 2026-12-03 22:27:26 -0400; fin previsto: 2026-12-03 22:42:26 -0400

- Corte de broker 5 min (t=300 s, 2026-12-03 22:32:27 -0400)
- log: `TC-WDT-01-serie.log` (356 líneas)
- log: `TC-WDT-01-suscriptor.log` (2 líneas)
- log: `TC-WDT-01-mqtt.log` (56 líneas)
- log: `TC-WDT-01-banco.log` (0 líneas)
- fin de la ventana: 2026-12-03 22:42:26 -0400 (0.25 h)

- errores transitorios del banco (reintentos 5/10/20 s; no cuentan para el nodo): 0 intentos fallidos, 0 recuperaciones

- log: `TC-WDT-01-banco-transitorios.log` (1 líneas)

## Resultado

- status en vivo: 13 (13 en la ventana); primero: uptime_s=10, reset=usb; último: uptime_s=960, reset=usb
- corte de broker a t=300 s: primer status en vivo a 3.4 s de devolverlo
- reinicios del nodo: ninguno
- reinicios del banco (reset=usb/jtag, no cuentan; #83/#86): ninguno
- reset que cambia sin reinicio: ninguno
- consola: rst: [('0x15', 'USB_UART_CHIP_RESET')]; líneas con task_wdt: 0
- huecos entre status fuera de cortes y reinicios del banco: ninguno
  - del nodo (cuentan): ninguno
  - del suscriptor (perdió la red; el nodo siguió publicando; no cuentan, H-97): ninguno
- reconexiones del suscriptor: ['2026-12-03 22:37:29 -0400']

**Resultado: PASS** — 0.25 h (2026-12-03 22:27:26 -0400 → 2026-12-03 22:42:26 -0400), 1 cortes: 0 reinicios del nodo, 0 del banco, reset=usb
