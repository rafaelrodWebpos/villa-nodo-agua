# ha/ — vistas y paquetes de Home Assistant (HA 2026.12, solo tarjetas nativas)

| Archivo | Qué es |
|---|---|
| `vistas/agua.yaml` | Vista «Agua» del panel BETA 0.3: cisterna en % (umbral del 25 %, rojo por debajo), presión, consumo del día en galones, válvula general y sensores de fuga |
| `vistas/tiempo.yaml` | Vista «Tiempo»: estación exterior WS69 por el SDR |
| `paquetes/agua.yaml` | Consumo del día desde el medidor del nodo: galones (`utility_meter` diario) |
| `paquetes/avisos_lectura.yaml` | Avisos de lectura no válida (FR-VIG-07): `nivel_invalido` y `presion_invalida` con dos publicaciones seguidas de `valido`=false; un solo aviso por episodio; usa ayudantes `input_number` e `input_boolean` y `script.agua_aviso` |
| `paquetes/frases_visibilidad.yaml` | Frase de visibilidad (FR-VIG-09, P07-4): reenvía por Telegram (`script.agua_aviso`) y a la tablet (`sensor.agua_frase_visibilidad`) la frase que calcula el hub (`diagnostico/frases_visibilidad.py`) y publica en `<base>/hub/frase`; una vez por episodio; no manda ninguna orden. Con una fuga, la tablet muestra debajo la lista corta de las otras causas (P55); Telegram no. Sin el hub corriendo en la Pi (`diagnostico/hub_frases.py`, ver `diagnostico/servicio/README.md`) no sale ninguna frase. |
| `paquetes/avisos_nodo.yaml` | Avisos al propietario por los eventos del nodo de agua (FR-VIG-02 a FR-VIG-06, con `flotador_pegado`), y los de `fuga` y `falla_valvula` (FR-VIG-10): salen por el evento o, si no llega en 30 s, por `valvula/state`; usan ayudantes de HA y `script.agua_aviso`, sin el hub |
| `paquetes/avisos_consumo.yaml` | Corte por consumo anormal (FR-VIG-13 y parte de FR-VIG-14): corte, solo aviso, recordatorio diario, motivo de un `abrir` rechazado, cambio de ajuste y nodo sin el modo de la casa o sin la cisterna medida; usa `script.agua_aviso`, sin el hub. **No instalar** hasta lo que dice el paso 1 de «Instalación» |
| `paquetes/mantenimiento_agua.yaml` | Ventana de mantenimiento (P41): OTA solo dentro de ella (FR-MAN-01), ejercicio de la válvula con su resultado (FR-MAN-02) y recordatorio de las pruebas del mes (FR-MAN-03). Necesita `binary_sensor.agua_ventana_mantenimiento`, que sale del archivo de la casa con `scripts/casa/ha_agua.py` |
| `paquetes/estacion_tiempo.yaml` | Sensores de la estación desde rtl_433 por MQTT, lluvia hoy/24 h/7 días, «lluvia próxima» y aviso de pila baja |

Pruebas: `tests/ha/test_vistas.py`, `tests/ha/test_mantenimiento.py`, `tests/ha/test_avisos_lectura.py`, `tests/ha/test_avisos_criticos.py`, `tests/ha/test_avisos_consumo.py` y `tests/ha/test_frases_visibilidad.py` (CI, job `ha-config`), sin HA real.

## Instalación (nada de esto va al repositorio)

1. Paquete: en `configuration.yaml`, `homeassistant: packages: !include_dir_named packages`, y copiar
   `paquetes/agua.yaml`, `paquetes/avisos_nodo.yaml`, `paquetes/avisos_consumo.yaml`, `paquetes/avisos_lectura.yaml`, `paquetes/frases_visibilidad.yaml`, `paquetes/mantenimiento_agua.yaml` y
   `paquetes/estacion_tiempo.yaml` a `packages/`, más el paquete de la casa que genera
   `python3 scripts/casa/ha_agua.py <casa.yaml> packages/agua_casa.yaml` (sondas y ventana).
   **`paquetes/avisos_consumo.yaml` no se copia** hasta que el tablero (H-120) tenga las tres cosas: la orden «rearmar el
   corte» en el panel, el envío del modo de la casa al nodo (FR-MED-18) y el aviso cuando el modo «no coincide»
   (FR-VIG-14). Además, las reglas del hub de FR-VIG-11 y FR-VIG-12 (`diagnostico/avisos_consumo_hub.py`) existen, pero
   en la Pi todavía nada las llama: esos dos avisos no llegan al teléfono.
2. Vistas: en un panel en modo YAML, `views: [!include vistas/agua.yaml, !include vistas/tiempo.yaml]`;
   o pegar cada archivo en «Editar panel → Editor de configuración en bruto».
3. IDs de las entidades del nodo de agua: el firmware anuncia `default_entity_id` =
   `<dominio>.agua_<objeto>` (por ejemplo `sensor.agua_nivel_pct`, `valve.agua_valvula`,
   `binary_sensor.agua_fuga_1`), y HA los usa al crear las entidades. Solo vale al crear la entidad:
   si ya existían con otro ID, actualizar el firmware no las cambia; se borran o renombran una vez
   en Ajustes → Entidades. El consumo del día se calcula en galones, sin conversiones de unidad.
   Nombre y zona de cada sonda: salen del archivo de la casa (D25; estructura en
   `casa/casa.ejemplo.yaml`, el real es privado). `python3 scripts/casa/ha_agua.py <casa.yaml>
   packages/agua_sondas.yaml` genera el paquete: nombre «Fuga · <zona>» y atributos `zona_id`,
   `zona_tipo` y `zona_clase`. Las automatizaciones usan el tipo y la clase, nunca el nombre.
4. rtl_433 en el hub, con salida de eventos al broker:
   `-F "mqtt://<broker>:1883,user=<usuario>,pass=<clave>,events=rtl_433/estacion/events"`
   (credenciales fuera del repositorio).
5. En HA, poner en `input_text.est_ws69_id` y `input_text.est_wh32b_id` los IDs que rtl_433 da
   a los sensores propios. Así se ignoran los vecinos. El ID del WS69 cambia al cambiar las pilas.

## Notas

- **Cerrar la válvula:** tile con acento rojo (contorno, nunca relleno) y confirmación. Las tres
  tiles de la válvula tienen los cuatro gestos explícitos (toque, toque del ícono, pulsación larga y
  doble toque): ninguno abre los controles, que cerrarían sin confirmar. Las tarjetas nativas no
  dibujan un borde rojo; `color: red` pinta el ícono de rojo (aceptado por el propietario, sin card-mod).
- **Datos de la estación:** plantillas por disparador sobre el tópico de eventos. Solo los mensajes
  del modelo y del ID propios las actualizan; si pasan 5 min (WS69) o 10 min (WH32B) sin uno, quedan
  «no disponible». Los nombres de modelo son los de rtl_433 (`src/devices/fineoffset.c`); el WS69
  se recibió así en la prueba del SDR del 2026-11-14.
- **Lluvia:** el WS69 manda un contador acumulado (`rain_mm`). Se muestra en pulgadas, sin
  `device_class`, para que HA en sistema métrico no lo pase a mm. Al cambiar las pilas el contador
  vuelve a cero: «hoy» lo maneja bien; las ventanas de 24 h y 7 días pueden salir negativas una vez.
- **Lluvia próxima, sin nube:** el WS69 no tiene barómetro, así que se usa el del WH32B que ya
  recibe el SDR. Está encendido si la presión baja ≥ 2 hPa en 24 h y la humedad está ≥ 85 %. Se
  compara contra 24 h atrás para quitar la marea diaria de la presión del trópico. Es aproximado. Los
  umbrales los aceptó el propietario como propuesta inicial, para ajustarlos con datos reales. Sin nube, por
  decisión del propietario (la alternativa sería la integración met.no de HA).
- **Pila baja:** pasados 30 min con la pila baja, avisa por `script.villa_mensaje` (canal de
  Telegram de HARNESS) con el dato `mensaje`. Mientras ese script no exista, el aviso queda en las
  notificaciones de HA.

## Consumo del día

El nodo cuenta los pulsos del medidor (1 pulso por galón con `galones_por_pulso` = 1,0, P29) y
publica el total en galones (`medidor.total_gal`, FR-MED-04, P-07), anunciado como `sensor.agua_medidor_total`
(unidad `gal`). `paquetes/agua.yaml` saca el consumo del día en galones con un `utility_meter` diario, sin
`device_class`, para que HA en sistema métrico no lo convierta a otra unidad.
