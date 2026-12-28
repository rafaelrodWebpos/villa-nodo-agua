/* L2 ota — confirmar la imagen nueva o volver a la anterior (FR-OTA-A2; reglas de FR-OTA-S3/S5 de seguridad). Núcleo puro. */
#include "ota_confirma.h"

void ota_racha_ciclo(ota_racha_t *r, uint32_t t_ms)
{
    if (!r->visto || t_ms - r->ultimo_ms > OTA_HUECO_MS) r->desde_ms = t_ms;
    r->visto = true;
    r->ultimo_ms = t_ms;
}

bool ota_racha_cumplida(const ota_racha_t *r, uint32_t t_ms)
{
    return r->visto && t_ms - r->ultimo_ms <= OTA_HUECO_MS && t_ms - r->desde_ms >= OTA_VENTANA_MS;
}

void ota_tramo_ver(ota_tramo_t *r, bool sana, int64_t t_ms)
{
    const int64_t dt = t_ms - r->ultimo_ms;
    if (r->corre) {
        if (!sana || !r->sana) r->malo_ms += dt;              /* en la duda, el rato entre dos vistas cuenta como malo */
        if (dt > OTA_HUECO_MS || r->malo_ms > OTA_MALO_MS) r->corre = false;
    }
    if (!r->corre && sana) *r = (ota_tramo_t){ .corre = true, .desde_ms = t_ms };
    r->sana = sana;
    r->ultimo_ms = t_ms;
}

/* sana implica que la cuenta corre */
bool ota_tramo_cumplido(const ota_tramo_t *r) { return r->sana && r->ultimo_ms - r->desde_ms >= OTA_VENTANA_MS; }

void ota_confirma_iniciar(ota_confirma_t *c, bool pendiente, int64_t inicio_ms, uint16_t exigidas)
{
    *c = (ota_confirma_t){ .inicio_ms = inicio_ms, .activa = pendiente, .exigidas = exigidas };
}

void ota_confirma_bloqueos(ota_confirma_t *c, bool bien)
{
    if (c->visto) return;
    c->visto = true;
    c->bloqueos = bien;
}

uint8_t ota_confirma_faltan(const ota_confirma_t *c, const ota_confirma_ahora_t *a)
{
    return (uint8_t)((c->bloqueos ? 0 : OTA_F_BLOQUEOS) | (a->ventana ? 0 : OTA_F_VENTANA) |
                     (ota_tramo_cumplido(&c->salud) ? 0 : OTA_F_SALUD));
}

ota_confirma_accion_t ota_confirma_evaluar(ota_confirma_t *c, const ota_confirma_ahora_t *a, int64_t ahora_ms)
{
    if (!c->activa) return OTA_CONFIRMA_ESPERAR;
    const int64_t lleva = ahora_ms - c->inicio_ms;
    if (!c->vencida) {
        ota_tramo_ver(&c->salud, (a->sanas & c->exigidas) == c->exigidas, ahora_ms);
        if (lleva <= OTA_TOPE_MS && !ota_confirma_faltan(c, a) && ahora_ms >= c->reintento_ms) return OTA_CONFIRMA_MARCAR;     /* en 30 min justos aún vale */
        const bool perdidos = c->visto && !c->bloqueos;       /* no se arregla esperando, y cada cambio pisa lo guardado */
        if (lleva < OTA_TOPE_MS && !perdidos) return OTA_CONFIRMA_ESPERAR;
        c->vencida = true;                                    /* lo que se logre después ya no cuenta */
        c->vencida_ms = ahora_ms;
    }
    if (a->valvula_en_movimiento && ahora_ms - c->vencida_ms < OTA_VALVULA_MS) return OTA_CONFIRMA_ESPERAR;
    return OTA_CONFIRMA_VOLVER;
}

void ota_confirma_marcada(ota_confirma_t *c, bool ok, int64_t ahora_ms)
{
    if (ok) c->activa = false;
    else c->reintento_ms = ahora_ms + OTA_REINTENTO_MS;
}

void ota_confirma_cerrar(ota_confirma_t *c) { c->activa = false; }

/* `estado`: ver, bloqueo, cerrada_por, bomba, motivo, n_cortes y, desde la versión 2, rearme */
bool ota_bloqueos_leer(const ota_clave_t *estado, const ota_clave_t *consumo, const ota_clave_t *rearme, ota_bloqueos_t *g)
{
    *g = (ota_bloqueos_t){ 0 };
    if (estado->hay) {
        if (!((estado->n == 7 && estado->b[0] == 2) || (estado->n == 6 && estado->b[0] == 1))) return false;
        g->bloqueo_fuga = estado->b[1] != 0;
        g->bomba_cortada = estado->b[3] != 0;                           /* 0 = PERMITIDA */
        g->bomba_bloqueada = estado->b[3] == 2;
    } else if (consumo->hay || rearme->hay) return false;               /* siempre se escriben detrás de `estado`: se perdió */
    if (consumo->hay) {                                                 /* ver, bloqueo, cruce, modo */
        bool c_ok = consumo->n == 4 && consumo->b[0] == 1 && consumo->b[1] <= 1 && consumo->b[2] <= 3 && consumo->b[3] <= 1;
        bool r_ok = rearme->hay && rearme->n == 3 && rearme->b[0] == 1 && rearme->b[1] <= 1 && rearme->b[2] <= 1;
        g->bloqueo_consumo = !c_ok || consumo->b[1];                    /* ilegible: la protección lo pone (AGU-MF-76) */
        g->solo_persona = g->bloqueo_consumo && (!c_ok || !r_ok || rearme->b[1]);
    }
    return true;
}

bool ota_bloqueos_siguen(const ota_bloqueos_t *g, const ota_bloqueos_t *a)
{
    return (!g->bloqueo_fuga || a->bloqueo_fuga) && (!g->bomba_cortada || a->bomba_cortada) &&
           (!g->bloqueo_consumo || a->bloqueo_consumo) && (!g->solo_persona || a->solo_persona) &&
           (!g->bomba_bloqueada || a->bomba_bloqueada);
}
