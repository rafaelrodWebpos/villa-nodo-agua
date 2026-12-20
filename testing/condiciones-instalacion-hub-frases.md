# Condiciones de instalación del hub de frases (P07-4, FR-VIG-09)

Documento, no código. Salen de la auditoría U-09 sobre el PR #215. Se cumplen **antes de instalar** el hub en la casa; la prueba en la villa es TC-VIG-A7.

1. **El hub corre en la Pi** (decisión A = 1). Hoy `diagnostico/frases_visibilidad.py` es una biblioteca de host: falta el proceso que se suscribe al broker, llama a `aplicar` con cada mensaje del nodo y publica en `<base>/hub/frase` (retenido). Sin él no sale ninguna frase; el vigilante externo (FR-VIG-01) cubre la Pi caída.
2. **Reloj (ventana de estabilización).** El proceso llama a `evaluar` con un reloj, **cada 5 s o menos**, además de en cada mensaje. Sin reloj, una causa nueva no se publica hasta el siguiente mensaje.
3. **M1 · Sesión persistente.** El hub se suscribe con `clean_session=false`, QoS 1 y un client-id fijo, para que el broker le guarde los eventos no retenidos (`falla_vref`, `falla_adc`, `ciego`) mientras esté caído. Además lee los retenidos al arrancar: `config/state`, `valvula/state`, `fuga/<n>`, `nivel`, `bateria`, `red`.
4. **M2 · Sembrar `previo`.** Al arrancar, el hub lee su propio `hub/frase` retenido y arma `previo` con `previo_desde_retenido`; así no repite la frase vigente ni deja una vieja si la causa terminó mientras estuvo caído.
5. **M4 · Un nodo de agua por casa.** El sensor `sensor.agua_frase_visibilidad` y el ayudante `agua_frase_episodio` son únicos. Con dos nodos de agua hay que generar un sensor y un ayudante por nodo desde `casa.yaml` (`scripts/casa/ha_agua.py`) antes de instalar el segundo.
6. **ACL del broker.** Solo el hub puede publicar en `+/+/agua-*/hub/frase` (cualquier otro cliente haría salir un Telegram con su texto).
7. **`script.agua_aviso`** vive en `ha/paquetes/mantenimiento_agua.yaml`: instalar los dos paquetes juntos.
8. **Telegram sin internet.** Comprobar en TC-VIG-A7 si `script.villa_mensaje` guarda el mensaje hasta que vuelva la red; el paquete marca el episodio como enviado antes de mandar.
9. **Se mide en TC-VIG-A7:** el plazo de ≤ 1 min (12 s de ventana más el viaje), el mensaje real en el teléfono y en la tablet, y qué publica el nodo en cada `fuga/<n>` cuando cae y vuelve la referencia.
