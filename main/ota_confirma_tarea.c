/* Adaptador de la confirmación de la imagen nueva (FSD §11, FR-OTA-A2). Ver ota_confirma_tarea.h. */
#include "sdkconfig.h"
#if CONFIG_NODO_OTA
#include <stdatomic.h>
#include <string.h>
#include "esp_app_desc.h"
#include "esp_log.h"
#include "esp_ota_ops.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "spi_flash_mmap.h"
#include "bomba.h"
#include "fugas.h"
#include "ota_confirma.h"
#include "ota_salud.h"
#include "ota_confirma_tarea.h"
#include "proteccion.h"
#include "proteccion_tarea.h"

static const char *TAG = "nodo";

#define VUELTA_MS 100u          /* con la imagen PENDIENTE; la primera foto se ve antes de los 3 s de un rearme a mano (FR-LOC-03) */
#define LECTURAS 3              /* un fallo suelto de la NVS no es una falla */
#define AVISO_MS 60000          /* como S17 de seguridad */

/* Qué se encontró en la NVS:
 * LEIDA: se compara lo guardado con lo que aplica la protección.
 * DANADA: la flash falla o no quedan páginas; la protección arranca por FR-PER-04 y lo avisa con `falla_nvs`. Se acepta.
 * AJENA: esta imagen no la sabe leer (o no se sabe por qué). Es defecto de la imagen: se vuelve atrás antes de arrancar la
 * protección, que escribiría encima de los bloqueos de la anterior. */
typedef enum { NVS_AJENA, NVS_DANADA, NVS_LEIDA } nvs_vista_t;

static ota_confirma_t s_conf;                   /* app_main hasta s_lista; después, solo «gestor» (antes solo mira `activa` y el plazo) */
static ota_bloqueos_t s_guardado;               /* con s_vista: los escribe app_main antes de s_lista */
static nvs_vista_t s_vista;
static atomic_bool s_lista;                     /* la protección arrancó: ya hay foto y medidor */
static ota_racha_t s_racha;                     /* solo la toca la tarea de protección; sale por los dos de abajo */
static atomic_uint_least32_t s_desde_ms, s_ultimo_ms;
static atomic_bool s_latio;
static int64_t s_aviso_ms;
static bool s_invalidada;                       /* ya quedó escrito que se vuelve a la anterior: solo falta reiniciar */

static int64_t ahora_ms(void) { return esp_timer_get_time() / 1000; }

void ota_confirma_tarea_iniciar(void)
{
    esp_ota_img_states_t st;
    bool pendiente = esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK &&
                     st == ESP_OTA_IMG_PENDING_VERIFY;
    ota_confirma_iniciar(&s_conf, pendiente, 0, OTA_P_TODAS);     /* el plazo cuenta desde el arranque (reloj en 0) */
    s_aviso_ms = 0;
    s_invalidada = false;
    s_racha = (ota_racha_t){ 0 };
    atomic_store(&s_latio, false);
    atomic_store(&s_lista, false);
}

static void clave(nvs_handle_t h, const char *nombre, ota_clave_t *c)
{
    esp_err_t e = ESP_OK;
    for (int i = 0; i < LECTURAS; i++) {
        c->n = sizeof c->b;
        e = nvs_get_blob(h, nombre, c->b, &c->n);
        if (e == ESP_OK || e == ESP_ERR_NVS_NOT_FOUND) break;
    }
    c->hay = e != ESP_ERR_NVS_NOT_FOUND;
    if (e != ESP_OK) c->n = 0;
}

/* Las claves de main/proteccion_tarea.c, leídas aparte: si las leyera la protección, un fallo suyo no se vería */
static nvs_vista_t leer(void)
{
    ota_clave_t estado = { 0 }, consumo = { 0 }, rearme = { 0 };
    nvs_handle_t h;
    esp_err_t e = ESP_OK;
    for (int i = 0; i < LECTURAS; i++) {
        e = nvs_open("proteccion", NVS_READONLY, &h);
        if (e == ESP_OK || e == ESP_ERR_NVS_NOT_FOUND) break;
    }
    if (e == ESP_OK) {
        clave(h, "estado", &estado);
        clave(h, "consumo", &consumo);
        clave(h, "rearme_rem", &rearme);
        nvs_close(h);
    } else if (e != ESP_ERR_NVS_NOT_FOUND) return NVS_AJENA;      /* NOT_FOUND: nunca hubo un bloqueo que guardar */
    return ota_bloqueos_leer(&estado, &consumo, &rearme, &s_guardado) ? NVS_LEIDA : NVS_AJENA;
}

/* Qué piezas se exigen sanas: las que lo estaban al aceptar la OTA (ota_salud.h). Sin registro legible, todas */
static uint16_t exigidas(void)
{
    uint8_t reg[OTA_SALUD_LEN];
    size_t n = 0;
    nvs_handle_t h;
    if (nvs_open("ota", NVS_READONLY, &h) == ESP_OK) {
        esp_err_t e = ESP_FAIL;
        for (int i = 0; i < LECTURAS && e != ESP_OK && e != ESP_ERR_NVS_NOT_FOUND; i++) {
            n = sizeof reg;
            e = nvs_get_blob(h, "salud", reg, &n);
        }
        if (e != ESP_OK) n = 0;
        nvs_close(h);
    }
    esp_app_desc_t d;                                             /* la anterior está en la otra partición: solo hay dos */
    const esp_partition_t *otra = esp_ota_get_next_update_partition(NULL);
    if (!otra || esp_ota_get_partition_description(otra, &d) != ESP_OK) return OTA_P_TODAS;
    char anterior[OTA_VERSION_MAX] = { 0 };
    memcpy(anterior, d.version, sizeof anterior - 1);
    const uint16_t x = ota_salud_exigidas(reg, n, anterior, OTA_P_TODAS);
    if (x != OTA_P_TODAS) ESP_LOGW(TAG, "ota: piezas ya rotas antes de la OTA, no cuentan: 0x%03x", OTA_P_TODAS & ~x);
    return x;
}

static void volver(void);

bool ota_confirma_tarea_nvs(esp_err_t err)
{
    if (!s_conf.activa) return false;
    switch (err) {
    case ESP_OK: s_vista = leer(); break;
    case ESP_ERR_NVS_NO_FREE_PAGES:                               /* páginas dañadas o llenas */
    case ESP_ERR_FLASH_OP_FAIL:
    case ESP_ERR_FLASH_OP_TIMEOUT: s_vista = NVS_DANADA; break;
    default: s_vista = NVS_AJENA; break;                          /* ESP_ERR_NVS_NEW_VERSION_FOUND: sana, con otro formato */
    }
    if (err != ESP_OK) ESP_LOGE(TAG, "ota: nvs %s (%s), no se borra", s_vista == NVS_DANADA ? "dañada" : "que no se entiende", esp_err_to_name(err));
    if (s_vista == NVS_AJENA) {
        ESP_LOGE(TAG, "ota: nvs que no se entiende, pide volver atrás sin arrancar la protección");
        volver();                                                 /* regresa solo si no hay imagen anterior */
    } else if (s_vista == NVS_LEIDA) s_conf.exigidas = exigidas();
    return true;
}

void ota_confirma_tarea_proteccion(void) { atomic_store(&s_lista, true); }

void ota_confirma_tarea_latido(bool operativo)
{
    if (!operativo) return;                                       /* «bien seguido» es en OPERATIVO */
    ota_racha_ciclo(&s_racha, (uint32_t)ahora_ms());
    atomic_store(&s_desde_ms, s_racha.desde_ms);                  /* antes que el último: quien lea este ve también el otro */
    atomic_store(&s_ultimo_ms, s_racha.ultimo_ms);
    atomic_store(&s_latio, true);
}

static bool foto_leer(prot_foto_t *f)
{
    if (!atomic_load(&s_lista)) return false;
    proteccion_foto(f);
    return f->t_cierre_ms != 0 || f->t_apertura_ms != 0;          /* 0 los dos: aún no dio su primer paso (después, -1 o lo medido) */
}

static void mirar_bloqueos(const prot_foto_t *f)
{
    if (s_conf.visto) return;
    const ota_bloqueos_t a = { f->bloqueo_fuga, f->bom_estado != BOM_PERMITIDA, f->bloqueo_consumo, f->solo_persona, f->bom_estado == BOM_BLOQUEADA };
    bool bien = s_vista == NVS_LEIDA ? ota_bloqueos_siguen(&s_guardado, &a) : a.bomba_cortada;   /* FR-PER-04 */
    ota_confirma_bloqueos(&s_conf, bien);
    if (!bien) ESP_LOGE(TAG, "ota: bloqueos sin restaurar, pide volver atrás");
}

static uint16_t salud(const prot_foto_t *f)                       /* -1: ADS en falla; -2: sin lectura todavía; -3: inactiva */
{
    uint16_t s = OTA_P_ADS48 | OTA_P_ADS49;
    for (int i = 0; i < 8; i++) {
        const int c = f->sonda[i];
        if (c == SON_SECA || c == SON_MOJADA || c == -3) s |= (uint16_t)(OTA_P_SONDA1 << i);
        if (c == -1 || c == -2) s &= (uint16_t)~(i < 4 ? OTA_P_ADS48 : OTA_P_ADS49);
    }
    if (f->vis_lector == PVIS_OK) s |= OTA_P_ADS4A;
    if (f->vis_vref == PVIS_OK) s |= OTA_P_VREF;
    return s;
}

static bool ventana(void)
{
    ota_racha_t r = { .visto = atomic_load(&s_latio) };
    r.ultimo_ms = atomic_load(&s_ultimo_ms);
    r.desde_ms = atomic_load(&s_desde_ms);
    uint32_t t = (uint32_t)ahora_ms();                            /* después de leer: nunca anterior al último ciclo */
    return ota_racha_cumplida(&r, t);
}

static bool en_movimiento(const prot_foto_t *f) { return f->val_estado == VAL_CERRANDO || f->val_estado == VAL_ABRIENDO; }

static void volver(void)
{
    const bool lista = atomic_load(&s_lista);
    if (lista) medidor_guardar_ya();                              /* FR-MED-03; sin medidor leído escribiría ceros */
    if (!s_invalidada) {
        esp_err_t e = esp_ota_mark_app_invalid_rollback();        /* comprueba entera la imagen anterior: tarda */
        if (e == ESP_ERR_OTA_ROLLBACK_FAILED) {                   /* no hay otra imagen: seguir protegiendo es lo que queda */
            ESP_LOGE(TAG, "ota: sin imagen anterior, sigue la nueva sin confirmar");
            ota_confirma_cerrar(&s_conf);
            return;
        }
        s_invalidada = true;                                      /* con otro error sigue PENDIENTE: al reiniciar, el bootloader la descarta */
        if (e == ESP_OK) ESP_LOGW(TAG, "ota: rollback");          /* clima:E9 */
        else ESP_LOGE(TAG, "ota: no se pudo marcar (%s); reinicia y decide el bootloader", esp_err_to_name(e));
    }
    prot_foto_t f;                                                /* mientras tanto pudo empezar un cierre: se vuelve a mirar (FR-OTA-A5) */
    if (foto_leer(&f)) {
        const ota_confirma_ahora_t a = { .valvula_en_movimiento = en_movimiento(&f) };
        if (ota_confirma_evaluar(&s_conf, &a, ahora_ms()) == OTA_CONFIRMA_ESPERAR) return;      /* se repite en la vuelta siguiente */
    }
    esp_restart();
}

void ota_confirma_tarea_paso(void)
{
    if (!s_conf.activa) return;
    prot_foto_t f;
    ota_confirma_ahora_t a = { 0 };
    if (foto_leer(&f)) {
        mirar_bloqueos(&f);
        a = (ota_confirma_ahora_t){ ventana(), salud(&f), en_movimiento(&f) };
    }
    const int64_t t = ahora_ms();
    switch (ota_confirma_evaluar(&s_conf, &a, t)) {
    case OTA_CONFIRMA_MARCAR: {
        esp_err_t e = esp_ota_mark_app_valid_cancel_rollback();
        ota_confirma_marcada(&s_conf, e == ESP_OK, t);
        if (e == ESP_OK) ESP_LOGI(TAG, "ota: imagen validada");   /* clima:E9 */
        else ESP_LOGE(TAG, "ota: no se pudo validar (%s)", esp_err_to_name(e));
        return;
    }
    case OTA_CONFIRMA_VOLVER: volver(); return;
    case OTA_CONFIRMA_ESPERAR: break;
    }
    if (t - s_aviso_ms >= AVISO_MS) {
        s_aviso_ms = t;
        const uint8_t q = ota_confirma_faltan(&s_conf, &a);
        ESP_LOGI(TAG, "ota: pendiente faltan=%s%s%s%s sin_salud=0x%03x (%lld s)", q & OTA_F_BLOQUEOS ? "bloqueos " : "", q & OTA_F_VENTANA ? "120_s_operativo " : "",
                 q & OTA_F_SALUD ? "120_s_salud " : "", s_conf.vencida ? "valvula" : "", (unsigned)(s_conf.exigidas & ~a.sanas), (long long)(t / 1000));
    }
}

uint32_t ota_confirma_tarea_espera_ms(uint32_t max_ms) { return s_conf.activa && max_ms > VUELTA_MS ? VUELTA_MS : max_ms; }
#endif
