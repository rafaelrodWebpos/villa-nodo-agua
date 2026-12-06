# TC-TIME-A6 — Sin ningún servidor de hora

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (23:46:35.660 → 23:46:47.363 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- AP arriba, captura del tráfico del DUT 600 s y reset; esperar T11
- log: `TC-TIME-A6-serie.log` (178 líneas)
- log: `TC-TIME-A6-mqtt.log` (157 líneas)
- T11: status MQTT a 2000 ms del arranque

## Flujos del DUT (captura de cabeceras)

- UDP → 192.168.4.1:53 (unicast): 29
- UDP → 192.168.4.1:123 (unicast): 31
- TCP → 192.168.4.1:1883 (unicast): 175
- UDP → 192.168.4.1:5555 (unicast): 118
- UDP → 255.255.255.255:67 (broadcast): 2

## Resultado

- «sntp: inicio» en 9 min: 53; hueco máximo 10.0 s
- rachas por servidor: 18 (192.168.4.1 → pool.ntp.org → 192.168.4.1 → pool.ntp.org → 192.168.4.1 → pool.ntp.org…); cambios sin fallo previo: 0
- transiciones de conectividad tras T11: []
- status: 11, hora_valida = ['False']
- medidas desde t0 + 60 s: {'nivel': 9, 'presion': 9, 'corriente_bomba': 9, 'medidor': 9}; con ts no nulo: []

**Resultado: PASS** — 18 rachas alternas, hueco máx 10.0 s; solo destinos del banco; ts nulo
