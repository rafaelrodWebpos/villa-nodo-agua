/* L2 conectividad — caídas sin reinicio (FSD §13.3). Ver conectividad_caidas.h. */
#include <string.h>
#include "conectividad_caidas.h"

void caidas_iniciar(caidas_t *c)
{
    memset(c, 0, sizeof *c);
}

static void sumar(uint32_t *n)
{
    if (*n < UINT32_MAX) (*n)++;                   /* FR-CAI-A3: al llegar a 2³² − 1 se queda */
}

void caidas_transicion(caidas_t *c, con_estado_t origen, con_estado_t siguiente, con_evento_t ev, int64_t ahora_ms)
{
    bool sale = (origen == CON_OPERATIVO || origen == CON_OTA_DESCARGA) && siguiente != origen;
    if (sale && !c->abierta && (ev == CON_EV_WIFI_DOWN || ev == CON_EV_MQTT_DOWN)) {
        c->abierta = true;                         /* T16/T22 por wifi_down, T15/T22 por mqtt_down */
        c->ab_tipo = ev == CON_EV_WIFI_DOWN ? CAI_RED : CAI_BROKER;
        c->ab_inicio_ms = ahora_ms;
        sumar(c->ab_tipo == CAI_RED ? &c->red : &c->broker);
        return;
    }
    if (siguiente == CON_OPERATIVO && origen != CON_OPERATIVO && c->abierta) {   /* T11 */
        c->abierta = false;
        c->hay_ultima = true;
        c->ult_tipo = c->ab_tipo;
        c->ult_inicio_uptime_s = (uint32_t)(c->ab_inicio_ms / 1000);
        int64_t d = ahora_ms - c->ab_inicio_ms;
        c->ult_duracion_s = d > 0 ? (uint32_t)(d / 1000) : 0;          /* truncado */
    }
}

const char *caidas_nombre_tipo(cai_tipo_t t)
{
    return t == CAI_BROKER ? "broker" : "red";
}

bool caidas_inicio(const caidas_t *c, bool hora_valida, int64_t ahora_unix, uint32_t uptime_s, int64_t build,
                   int64_t *inicio)
{
    if (!c->hay_ultima || !hora_valida || uptime_s < c->ult_inicio_uptime_s) return false;
    int64_t x = ahora_unix - (int64_t)(uptime_s - c->ult_inicio_uptime_s);
    if (build >= 0 && x < build) return false;     /* clima:FR-TIME-03: nunca antes del build */
    *inicio = x;
    return true;
}
