# TC-SEC-A3 — Solo conexiones a los destinos permitidos

- imagen: `0.0.0-89ac952-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (10:52:27.590 → 10:52:40.180 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Captura del tráfico del DUT durante el arranque y 3 ciclos
- status online en el broker a 0.5 s del reset
- log: `TC-SEC-A3-serie.log` (269 líneas)

## Flujos del DUT (captura de cabeceras)

- UDP → 192.168.4.1:53 (unicast): 24
- TCP → 192.168.4.1:1883 (unicast): 115
- UDP → 192.168.4.1:5555 (unicast): 58
- UDP → 255.255.255.255:67 (broadcast): 2

**Resultado: PASS** — TCP solo al broker; UDP solo 53, 5555, 67
