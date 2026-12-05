/* L2 conectividad — caídas sin reinicio (FSD §13.3, G2: FR-CAI-A1…A4). Núcleo puro, sin
 * ESP-IDF; lo compila tests/host. El adaptador (main.c) llama a caidas_transicion() con cada
 * fila aplicada de §6.3, antes de ejecutar su acción, y lee el estado para el `status`.
 * Los contadores viven en RAM: solo un arranque los vuelve a 0 (FR-CAI-A3). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "conectividad.h"

typedef enum { CAI_RED, CAI_BROKER } cai_tipo_t;

typedef struct {
    uint32_t red, broker;              /* FR-CAI-A2; se quedan en 2³² − 1 */
    bool hay_ultima;                   /* ultima_caida = null hasta que termina la primera */
    cai_tipo_t ult_tipo;
    uint32_t ult_inicio_uptime_s, ult_duracion_s;
    bool abierta;                      /* caída empezada y sin T11 todavía */
    cai_tipo_t ab_tipo;
    int64_t ab_inicio_ms;              /* reloj monótono (FR-TIME-A4) */
} caidas_t;

void caidas_iniciar(caidas_t *c);
/* Una fila de §6.3 aplicada (origen → siguiente por evento) a la hora monótona ahora_ms.
 * Empieza una caída al salir de OPERATIVO (u OTA_DESCARGA) por wifi_down o mqtt_down; termina
 * en la siguiente entrada a OPERATIVO (T11). Lo demás no cuenta. */
void caidas_transicion(caidas_t *c, con_estado_t origen, con_estado_t siguiente, con_evento_t ev, int64_t ahora_ms);
const char *caidas_nombre_tipo(cai_tipo_t t);
/* FR-CAI-A4: `inicio` en segundos Unix de la última caída, a partir de la hora de publicación
 * y los uptimes; false (→ null) si la hora no es válida, no hay caída o daría antes del build. */
bool caidas_inicio(const caidas_t *c, bool hora_valida, int64_t ahora_unix, uint32_t uptime_s, int64_t build,
                   int64_t *inicio);
