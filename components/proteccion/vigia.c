#include "vigia.h"

#define MAGIA 0x56494731u

void vigia_iniciar(vigia_t *v, vigia_rtc_t *rtc, bool por_wdt, uint32_t t_ms)
{
    if (!por_wdt || rtc->magia != MAGIA) *rtc = (vigia_rtc_t){ MAGIA, 0, 0 };
    if (rtc->pedido && rtc->reinicios < VIGIA_RAPIDOS) rtc->reinicios++;
    rtc->pedido = 0;
    *v = (vigia_t){ rtc, 0, t_ms, t_ms };
}

bool vigia_paso(vigia_t *v, uint32_t t_ms, uint32_t vueltas, bool motor_parado, bool casa_cerrada)
{
    if (vueltas != v->vueltas) { v->vueltas = vueltas; v->ultima_ms = t_ms; }
    uint32_t callada = t_ms - v->ultima_ms;
    if (callada < VIGIA_COLGADA_MS) {
        if (t_ms - v->sana_ms >= VIGIA_SANA_MS) { v->sana_ms = t_ms; v->rtc->reinicios = 0; }
        v->rtc->pedido = 0;
        return true;
    }
    v->sana_ms = t_ms;
    uint32_t espera = v->rtc->reinicios < VIGIA_RAPIDOS ? VIGIA_COLGADA_MS : casa_cerrada ? VIGIA_LARGA_MS : VIGIA_ABIERTA_MS;
    v->rtc->pedido = motor_parado && callada >= espera;
    return !v->rtc->pedido;
}
