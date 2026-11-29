# TC-MED-A10 — Evento consumo_permitido

- imagen: `0.0.0-2bbc93e-bench` (variante bench, run CI 46171976513)
- broker del banco (abierto); tópicos bajo `sitio1/zona1/agua-7f9af8/` y `homeassistant/+/agua-7f9af8/`

- Precondiciones: grabar la imagen de la CI en SLOT2
- Precondiciones: P-NVS-ERASE y reset; el DUT debe arrancar en PORTAL
- El banco se une al AP abierto agua-7f9af8 (intento 1)
- sta_join intento 1: ip del banco `192.168.4.2` (07:03:54.797 → 07:04:06.929 UTC)
- Precondiciones: POST / con los datos de un AP desechable nuevo
- precondición: DUT configurado contra un AP desechable nuevo (redactado); AP del banco apagado

- Resetear el DUT y levantar el AP desechable (canal 1); esperar T11
- Publicar medidor/set permitir_consumo min=30
- Publicar medidor/set permitir_consumo min=60
- Publicar medidor/set permitir_consumo min=10
- log: `TC-MED-A10-serie.log` (155 líneas)
- log: `TC-MED-A10-mqtt.log` (91 líneas)

## Resultado

- orden 1 (min=30): 1 evento(s), a +0.05 s, hasta_min=150
- orden 2 (min=60): 1 evento(s), a +0.05 s, hasta_min=180
- orden 3 (min=10): 0 evento(s)
- líneas A9 de consumo_permitido: 2

**Resultado: PASS** — hasta_min 150 y 180 en ≤ 1 s; ninguno con la orden de 10 min
