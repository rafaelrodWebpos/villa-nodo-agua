/* L2 ota — confirmar la imagen nueva o volver a la anterior (FR-OTA-A2). Núcleo puro. Sale de components/ota_conf de
 * villa-nodo-seguridad (FR-OTA-S3 y S5, P24, P25), con las partes de agua: la tarea de protección, OPERATIVO en lugar del
 * PUBACK (y dentro de los 120 s), los bloqueos de FR-PER-02 y la espera por la válvula.
 * En su primer arranque la imagen está PENDIENTE. Se marca válida cuando se cumplen a la vez: bloqueos restaurados,
 * 120 s seguidos en OPERATIVO con la protección en ciclo y esos mismos 120 s con las partes exigidas sanas. Si no lo logra
 * en 30 min se vuelve a la anterior; si perdió un bloqueo, en cuanto se ve. Si el nodo se reinicia antes, el bootloader vuelve él solo: nada que recordar entre arranques.
 * Tiempos en ms del reloj monotónico; nunca la hora del día. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define OTA_TOPE_MS 1800000         /* P24 de seguridad: 30 min desde el primer arranque (decisión del propietario, 27-dic) */
#define OTA_VENTANA_MS 120000u      /* P25: seguidos en OPERATIVO con la protección en ciclo */
#define OTA_HUECO_MS 3000u          /* P25: sin un ciclo en OPERATIVO más de esto, los 120 s empiezan de nuevo */
#define OTA_VALVULA_MS 300000       /* la vuelta atrás espera a la válvula como mucho 5 min (decisión del propietario, 27-dic) */
#define OTA_REINTENTO_MS 10000      /* entre escrituras fallidas de «válida»: en 30 min, 180 como mucho (no gastar la flash) */
/* Tiempo sin salud que se perdona en los 120 s: un fallo suelto no es una falla. Una lectura mala dura hasta la siguiente:
 * 0,25 s, o 1,3 s en el peor ciclo calculado (PROT_SIN_MEDIDAS_MS), más una vuelta de «gestor» a cada lado: 1,5 s × 3 = 4,5 s.
 * Pasarse no vuelve atrás: la cuenta de los 120 s empieza de nuevo. */
#define OTA_MALO_MS 5000

/* Partes que se exigen sanas (FR-OTA-S3 d). Sin registro de la salud previa (ota_salud.h) se exigen todas.
 * Una sonda está sana si se lee `seca` o `mojada`: con `indeterminada`, `abierta` o `corto` no se vería una fuga. */
enum { OTA_P_ADS48 = 1u << 0, OTA_P_ADS49 = 1u << 1, OTA_P_ADS4A = 1u << 2, OTA_P_VREF = 1u << 3, OTA_P_SONDA1 = 1u << 4,
       OTA_P_TODAS = 0x0fff };      /* bits 4…11: sondas 1…8 */
/* Bits de ota_confirma_faltan() */
enum { OTA_F_BLOQUEOS = 1u << 0, OTA_F_VENTANA = 1u << 1, OTA_F_SALUD = 1u << 2 };

/* Racha de la tarea de protección. La lleva ella misma, un ciclo en OPERATIVO cada vez; quien evalúa solo la lee. */
typedef struct { bool visto; uint32_t desde_ms, ultimo_ms; } ota_racha_t;
void ota_racha_ciclo(ota_racha_t *r, uint32_t t_ms);
bool ota_racha_cumplida(const ota_racha_t *r, uint32_t t_ms);

/* Lo mismo para la salud, vista en cada vuelta de quien evalúa: 120 s con OTA_MALO_MS sin ella como mucho, y sana al final */
typedef struct { bool corre, sana; int64_t desde_ms, ultimo_ms, malo_ms; } ota_tramo_t;
void ota_tramo_ver(ota_tramo_t *r, bool sana, int64_t t_ms);
bool ota_tramo_cumplido(const ota_tramo_t *r);

typedef enum { OTA_CONFIRMA_ESPERAR, OTA_CONFIRMA_MARCAR, OTA_CONFIRMA_VOLVER } ota_confirma_accion_t;

typedef struct {
    int64_t inicio_ms, vencida_ms;
    bool activa;                        /* imagen PENDIENTE y sin decidir */
    bool vencida;                       /* pasó el tope o se perdió un bloqueo: ya solo queda volver */
    bool visto, bloqueos;               /* visto: ya se comprobaron los bloqueos; vale la primera vez */
    uint16_t exigidas;
    ota_tramo_t salud;
    int64_t reintento_ms;               /* antes de esto no se repite la escritura de «válida» */
} ota_confirma_t;

typedef struct { bool ventana; uint16_t sanas; bool valvula_en_movimiento; } ota_confirma_ahora_t;   /* en este instante */

/* pendiente = false (imagen ya válida o grabada por cable): nunca pide nada. */
void ota_confirma_iniciar(ota_confirma_t *c, bool pendiente, int64_t inicio_ms, uint16_t exigidas);
/* Solo cuenta el primero: después una persona puede rearmar, y un bloqueo perdido no se arregla volviendo a aparecer. */
void ota_confirma_bloqueos(ota_confirma_t *c, bool bien);
uint8_t ota_confirma_faltan(const ota_confirma_t *c, const ota_confirma_ahora_t *a);   /* la salud, según el último evaluar */
ota_confirma_accion_t ota_confirma_evaluar(ota_confirma_t *c, const ota_confirma_ahora_t *a, int64_t ahora_ms);
void ota_confirma_marcada(ota_confirma_t *c, bool ok, int64_t ahora_ms);   /* tras MARCAR; un fallo se repite dentro del plazo */
void ota_confirma_cerrar(ota_confirma_t *c);                           /* tras VOLVER, si no hay imagen a la que volver */

/* ---- ¿Restauró los bloqueos? ----
 * Lo guardado en la NVS, leído aparte antes de arrancar la protección, frente a lo que la protección aplica. FR-PER-02:
 * ningún reinicio pone `bloqueo_fuga` ni `bloqueo_consumo` en 0 ni el permiso de la bomba en PERMITIDA. */
/* bomba_bloqueada: BLOQUEADA solo se quita en persona; CORTADA se rearma sola o a distancia. Pasar de una a otra es perderla. */
typedef struct { bool bloqueo_fuga, bomba_cortada, bloqueo_consumo, solo_persona, bomba_bloqueada; } ota_bloqueos_t;

/* Una clave de la NVS: hay = existe; n = bytes leídos (0 si existe y no se pudo leer entera). */
typedef struct { bool hay; size_t n; uint8_t b[8]; } ota_clave_t;

/* Mismo formato que escribe main/proteccion_tarea.c (claves `estado`, `consumo` y `rearme_rem`).
 * false: `estado` está y no se entiende, o falta estando las otras: no se puede afirmar que se restauró. */
bool ota_bloqueos_leer(const ota_clave_t *estado, const ota_clave_t *consumo, const ota_clave_t *rearme, ota_bloqueos_t *g);
/* true: todo bloqueo guardado sigue puesto. Uno de más no molesta (más cerrado). */
bool ota_bloqueos_siguen(const ota_bloqueos_t *guardado, const ota_bloqueos_t *aplicado);
