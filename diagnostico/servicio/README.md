# Servicio del hub de frases (`agua-hub-frases`)

**No está instalado.** Antes de instalarlo se cumplen las condiciones de `testing/condiciones-instalar-agua.md` (entre ellas el bloqueo 0).

Necesita en la Pi: `python3`, `python3-paho-mqtt` y `python3-yaml`. Copia del repo en `/opt/villa/nodo-agua`
(bastan `diagnostico/` completa, con `procedimientos/`, y `ha/avisos_texto.yaml`). También `tzdata`.

1. Broker: `persistence true` y `autosave_interval 30` en mosquitto (sin lo segundo guarda cada 30 min y un corte
   de luz pierde la cola de eventos); un usuario propio para el hub; y en la ACL:
   - el hub lee `+/+/+/#` y **solo él** escribe `+/+/+/hub/frase` (nadie más: cualquier cliente haría salir un Telegram con su texto);
     lo mismo con `+/+/+/hub/aviso/+` y `+/+/+/hub/vivo`; `+/+/+/hub/nivel_invalido` lo escribe **solo Home Assistant**;
   - en la ACL, `+` cubre también `agua-<id>`; si la ACL nombra nodos, repetir por cada nodo de agua.
2. `/etc/villa/agua-hub-frases.env` a partir de `agua-hub-frases.env.ejemplo` (dueño root, permisos 600).
3. `cp agua-hub-frases.service /etc/systemd/system/ && systemctl enable --now agua-hub-frases`.
4. El hub guarda su última frase en `/var/lib/agua-hub-frases/`. Si dice que faltan datos del nodo, revisar la ACL y el broker.
5. Se ve con `journalctl -u agua-hub-frases`: a los 10 s debe decir `hub listo`.

Si un nodo vuelve a un firmware sin el tópico `visibilidad`: borrar ese retenido (publicarlo vacío) y reiniciar el servicio.

Lo que todavía **no** hace: la frase 9 (`nivel_invalido`) la calcula Home Assistant; el hub ya la lee en
`hub/nivel_invalido` (retenido, `{"v":true|false}`), y la publica `ha/paquetes/avisos_hub.yaml` (condición H3; falta instalarlo).

## Avisos (A-46)
El mismo proceso corre cada minuto las reglas y publica `<base>/hub/aviso/<regla>` (retenido). El latido `<base>/hub/vivo`,
cada minuto, dice si cada regla está `ok`, `falla`, `apagada` o `espera_hora`, y si el disco está bien. Guarda
`avisos_estado.json` y `avisos_historial.json` en la carpeta de estado. Al retirar un nodo, borrar también sus retenidos
`hub/aviso/*` y `hub/vivo`.

| Variable (0 o 1) | De fábrica | Para encenderla |
|---|---|---|
| `HUB_NIVEL_ATASCADO` | 1 | — |
| `HUB_NIVEL_DERIVA` | 0 | ruido del nivel medido (H9) |
| `HUB_NIVEL_BAJA_SIN_CAUSA` | 0 | H9 y el paquete de Home Assistant del cierre por consumo (#285) instalado |
| `HUB_CONSUMO_NOCTURNO` | 0 | ese mismo paquete (#285) instalado |
