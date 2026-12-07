# TC-CFG-A2 — config/set

- imagen: `0.0.0-b44201e-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (01:53:59.126 → 01:54:09.817 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- t_seco_s=15
- Rechazos: t_seco_s=0, 9999; xyz=1; sonda_activa[1], mqtt_host, wifi_ssid, i_marcha_a, i_seco_a, rango, altura
- casa_cerrada: true → false, false → false, false → true
- Reiniciar el nodo y esperar T11: config/state debe traer t_seco_s=15
- log: `TC-CFG-A2-serie.log` (324 líneas)
- log: `TC-CFG-A2-mqtt.log` (144 líneas)

## Resultado

- config/state tras t_seco_s=15: t_seco_s=15
- rechazos: 12 de 10; config/state publicados con los rechazos: 0
- eventos casa_cerrada: [(False, True)]; config/state: 1
- tras el reinicio: t_seco_s=15, casa_cerrada=False

**Resultado: FAIL** — AssertionError: rechazos 12/10; estados 0
assert (12 == 10)
 +  where 12 = len([(1796608482.8215404, {'edad_s': 0, 'motivo': 'payload', 'orden': 'config/set', 'tipo': 'orden_rechazada'}), (17966084...da'}), (1796608487.9951994, {'edad_s': 0, 'motivo': 'payload', 'orden': 'config/set', 'tipo': 'orden_rechazada'}), ...])
 +  and   10 = len(['{"param":"t_seco_s","v":0}', '{"param":"t_seco_s","v":9999}', '{"param":"xyz","v":1}', '{"param":"sonda_activa[1]","v":false}', '{"param":"mqtt_host","v":1}', '{"param":"wifi_ssid","v":1}', ...])
