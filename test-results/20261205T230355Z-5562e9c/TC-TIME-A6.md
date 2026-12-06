# TC-TIME-A6 — Sin ningún servidor de hora

- imagen: `0.0.0-15965e0-bench` (variante bench, run CI None)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (23:06:07.879 → 23:06:17.569 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- AP arriba, captura del tráfico del DUT 600 s y reset; esperar T11

**Resultado: FAIL** — AssertionError: sin T11 tras el reset
assert None
 +  where None = esperar('con:\\ CONECTANDO_BROKER\\ \\->\\ OPERATIVO\\ \\(mqtt_up\\)', 150)
 +    where esperar = <benchlib.Registro object at 0x7e004c81cfe0>.esperar
 +    and   'con:\\ CONECTANDO_BROKER\\ \\->\\ OPERATIVO\\ \\(mqtt_up\\)' = <function escape at 0x7e004da3d580>('con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)')
 +      where <function escape at 0x7e004da3d580> = re.escape
