# Servicio del hub de frases (`agua-hub-frases`)

**No está instalado.** Antes de instalarlo se cumplen las condiciones de `testing/condiciones-instalar-agua.md` (entre ellas el bloqueo 0).

Necesita en la Pi: `python3`, `python3-paho-mqtt` y `python3-yaml`. Copia del repo en `/opt/villa/nodo-agua`
(bastan `diagnostico/` y `ha/avisos_texto.yaml`).

1. Broker: `persistence true` y `autosave_interval 30` en mosquitto (sin lo segundo guarda cada 30 min y un corte
   de luz pierde la cola de eventos); un usuario propio para el hub; y en la ACL:
   - el hub lee `+/+/+/#` y **solo él** escribe `+/+/+/hub/frase` (nadie más: cualquier cliente haría salir un Telegram con su texto);
   - en la ACL, `+` cubre también `agua-<id>`; si la ACL nombra nodos, repetir por cada nodo de agua.
2. `/etc/villa/agua-hub-frases.env` a partir de `agua-hub-frases.env.ejemplo` (dueño root, permisos 600).
3. `cp agua-hub-frases.service /etc/systemd/system/ && systemctl enable --now agua-hub-frases`.
4. El hub guarda su última frase en `/var/lib/agua-hub-frases/`. Si dice que faltan datos del nodo, revisar la ACL y el broker.
5. Se ve con `journalctl -u agua-hub-frases`: a los 10 s debe decir `hub listo`.

Si un nodo vuelve a un firmware sin el tópico `visibilidad`: borrar ese retenido (publicarlo vacío) y reiniciar el servicio.

Lo que todavía **no** hace: la frase 9 (`nivel_invalido`) la calcula Home Assistant y aún no se la pasa al hub (condición H3).
