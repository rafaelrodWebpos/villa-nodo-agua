# ha/ — vistas y paquetes de Home Assistant (HA 2026.12, solo tarjetas nativas)

| Archivo | Qué es |
|---|---|
| `vistas/agua.yaml` | Vista «Agua» del panel BETA 0.3: cisterna en % (umbral del 25 %, rojo por debajo), presión, consumo del día (pendiente), válvula general y sensores de fuga |
| `vistas/tiempo.yaml` | Vista «Tiempo»: estación exterior WS69 por el SDR |
| `paquetes/estacion_tiempo.yaml` | Sensores de la estación desde rtl_433 por MQTT, lluvia hoy/24 h/7 días, «lluvia próxima» y aviso de pila baja |

Pruebas: `tests/ha/test_vistas.py` (CI, job `ha-config`), sin HA real.

## Instalación (nada de esto va al repositorio)

1. Paquete: en `configuration.yaml`, `homeassistant: packages: !include_dir_named packages`, y copiar
   `paquetes/estacion_tiempo.yaml` a `packages/`.
2. Vistas: en un panel en modo YAML, `views: [!include vistas/agua.yaml, !include vistas/tiempo.yaml]`;
   o pegar cada archivo en «Editar panel → Editor de configuración en bruto».
3. IDs de las entidades del nodo de agua. La vista usa el ID canónico `<dominio>.agua_<objeto>`
   (por ejemplo `sensor.agua_nivel_pct`, `valve.agua_valvula`, `binary_sensor.agua_fuga_1`), donde
   `<objeto>` es el del discovery del firmware. Hasta que el firmware lo fije solo (pendiente 1),
   se renombran una vez en Ajustes → Entidades. Ahí mismo se pone el nombre de la zona de cada sonda.
4. rtl_433 en el hub, con salida de eventos al broker:
   `-F "mqtt://<broker>:1883,user=<usuario>,pass=<clave>,events=rtl_433/estacion/events"`
   (credenciales fuera del repositorio).
5. En HA, poner en `input_text.est_ws69_id` y `input_text.est_wh32b_id` los IDs que rtl_433 da
   a los sensores propios. Así se ignoran los vecinos. El ID del WS69 cambia al cambiar las pilas.

## Notas

- **Cerrar la válvula:** tile con acento rojo (contorno, nunca relleno) y confirmación. Las tres
  tiles de la válvula tienen los cuatro gestos explícitos (toque, toque del ícono, pulsación larga y
  doble toque): ninguno abre los controles, que cerrarían sin confirmar. Un borde rojo literal no
  existe en las tarjetas nativas (haría falta card-mod); `color: red` tiñe el ícono.
- **Datos de la estación:** plantillas por disparador sobre el tópico de eventos. Solo los mensajes
  del modelo y del ID propios las actualizan; si pasan 5 min (WS69) o 10 min (WH32B) sin uno, quedan
  «no disponible». Los nombres de modelo son los de rtl_433 (`src/devices/fineoffset.c`); el WS69
  se recibió así en la prueba del SDR del 2026-11-14.
- **Lluvia:** el WS69 manda un contador acumulado (`rain_mm`). Se muestra en pulgadas, sin
  `device_class`, para que HA en sistema métrico no lo pase a mm. Al cambiar las pilas el contador
  vuelve a cero: «hoy» lo maneja bien; las ventanas de 24 h y 7 días pueden salir negativas una vez.
- **Lluvia próxima, sin nube:** el WS69 no tiene barómetro, así que se usa el del WH32B que ya
  recibe el SDR. Está encendido si la presión baja ≥ 2 hPa en 24 h y la humedad está ≥ 85 %. Se
  compara contra 24 h atrás para quitar la marea diaria de la presión del trópico. Es aproximado y
  los umbrales son propuestos. La alternativa más simple y fiable usa la nube: la integración
  met.no de HA, gratis y sin clave.
- **Pila baja:** pasados 30 min con la pila baja, avisa por `script.villa_mensaje` (canal de
  Telegram de HARNESS) con el dato `mensaje`. Mientras ese script no exista, el aviso queda en las
  notificaciones de HA.

## Pendientes del firmware (no inventados en la vista)

1. **ID estable de las entidades:** anunciar `default_entity_id` = `<dominio>.agua_<objeto>` en el
   discovery (`components/ha_discovery`), para no tener que renombrar a mano.
2. **Consumo del día:** el nodo publica `medidor` (`total_l`, FR-MED-04), pero no lo anuncia
   a HA. Falta la entidad del discovery `sensor` `medidor_total` (L, `device_class: water`,
   `state_class: total_increasing`). Con ella, la vista suma un `utility_meter` diario.
