/* P54, NFR-WDT-A1: reinicio por la tarea de medidas colgada, sin cortar un movimiento de la válvula. Núcleo puro.
 * La tarea de protección, que sí está en el TWDT, deja de alimentarlo mientras las medidas sigan colgadas y el motor
 * esté parado: el nodo se reinicia tras 30 s seguidos así. Si el motor arranca o las medidas vuelven, alimenta otra vez. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define VIGIA_COLGADA_MS 5000u         /* sin una vuelta de la tarea de medidas; como PROT_SIN_MEDIDAS_MS */
#define VIGIA_RAPIDOS    3u            /* reinicios seguidos sin espera (como P26) */
#define VIGIA_LARGA_MS   600000u       /* después, uno cada 10 min con la casa cerrada: el nodo se queda en línea avisando */
#define VIGIA_ABIERTA_MS 120000u      /* con la casa abierta, cada 2 min: el agua sigue abierta y no se ven fugas [user, 2026-12-22] */
#define VIGIA_SANA_MS    60000u        /* tanto tiempo dando vueltas borra la cuenta */

typedef struct { uint32_t magia, reinicios, pedido; } vigia_rtc_t;   /* RAM del RTC: aguanta el reinicio, no el corte de corriente */
typedef struct { vigia_rtc_t *rtc; uint32_t vueltas, ultima_ms, sana_ms; } vigia_t;

/* por_wdt: el último reinicio fue `task_wdt`. Con otra causa, o con basura en `rtc`, la cuenta empieza en 0. */
void vigia_iniciar(vigia_t *v, vigia_rtc_t *rtc, bool por_wdt, uint32_t t_ms);
/* En cada paso de la protección, con las vueltas que lleva la tarea de medidas: true = alimentar el watchdog. */
bool vigia_paso(vigia_t *v, uint32_t t_ms, uint32_t vueltas, bool motor_parado, bool casa_cerrada);
