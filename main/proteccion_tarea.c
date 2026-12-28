/* Adaptador de la protección: lee los drivers (es_hw), llama al núcleo (proteccion) cada
 * 10 ms y aplica sus salidas. Sin llamadas de red (§2.3): los eventos solo se registran
 * en el log hasta que exista el publicador de §13 (Fase 2). */
#include "proteccion_tarea.h"
#include <stdatomic.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_task_wdt.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "es_ticks.h"
#include "nvs.h"
#include "es_hw.h"
#include "proteccion.h"
#include "vigia.h"
#include "medidor.h"
#include "fugas.h"
#include "diag_autoprueba.h"
#include "diag_nivel.h"

static const char *TAG = "nodo";

#define MEDIDAS_MS    250u      /* FR-FUG-01: una muestra de cada sonda cada 250 ms */
#define PINZA_MS      1000u
#define ANA_MS        60000u    /* A4: cada ciclo de medidas (FR-PUB-03) */
#define NVS_ESPACIO   "proteccion"
#define NVS_CLAVE     "estado"

static proteccion_ganchos_t s_g;
static prot_t s_prot;
static SemaphoreHandle_t s_mux;
static struct { uint32_t seq; bool ads_ok[ES_N_ADS], repetida[ES_N_ADS], fresca[ES_N_ADS]; float v[12];
                int fallos_seguidos[ES_N_ADS], intentos[ES_N_ADS]; } s_med;   /* 8 sondas + nivel, presión, Vbat, referencia; intentos para la autoprueba */
_Static_assert(ES_N_ADS == DIAG_AP_N_ADS, "la autoprueba nombra los 3 ADS1115 de ES_ADS_DIRS");
static struct { uint32_t seq; float i_rms; } s_pin;
static volatile uint32_t s_vueltas_med;         /* P54: vueltas de la tarea de medidas, también con el bus trabado */
static RTC_NOINIT_ATTR vigia_rtc_t s_vigia_rtc;
static vigia_t s_vigia;
static uint32_t s_escrituras;

static uint32_t seg(void);

/* ---- Medidor testigo (§6.7): no toca la válvula ni la bomba (FR-MED-07); el corte por consumo (§6.8) lo decide corte.c ---- */
#define MED_ESPACIO "medidor"
#define MED_CLAVE   "total"
/* ver 1: total en la unidad anterior (antes de P-07); ver 2: total en galones. Se lee cualquiera, se escribe la 2. */
typedef struct __attribute__((packed)) { uint8_t ver; uint32_t pulsos; double total; } med_blob_t;
static SemaphoreHandle_t s_mmux;
static med_pulso_t s_mp;
static med_total_t s_mt;
static med_guardado_t s_mg;
static med_consumo_t s_mc;
static med_falla_t s_mf;
static med_periodo_t s_periodo;                 /* FR-MED-06, en RAM */
static struct { double galones_por_pulso; int alerta_gal, ventana_min, margen_min, diario_gal; } s_mcfg =
    { 1.0, 5, 60, 120, 13 };                   /* §19, valores de fábrica */
static atomic_uint s_med_perdidos;             /* eventos que no cupieron en s_q_med (FR-PUB-05) */
static QueueHandle_t s_q_med;                   /* eventos MQTT hacia el publicador (sin red aquí, §2.3) */
static QueueHandle_t s_q_ord, s_q_resp;         /* órdenes de §13.1 y sus respuestas (FR-ORD-01) */
static prot_foto_t s_foto;                      /* bajo s_mux */
static cfg_t s_cfg;                             /* parámetros de campo vigentes (§19), bajo s_mux */
static volatile bool s_cfg_nueva;               /* la tarea de protección la aplica en su paso */
static bool s_modo_rx, s_cerro;                 /* §6.8, bajo s_mux: llegó casa_cerrada; pasó de false a true */
static double s_cor_gal; static bool s_cor_permitido;   /* del medidor al paso siguiente de la protección (misma tarea) */
#define CFG_ESPACIO "config"
#define CFG_CLAVE   "valores"
#define CFG_VER 3                               /* 2: p_min_psi (antes p_min_bar, versión 1); 3: consumos en galones (P-07 fase 2; la 1 y la 2 en la unidad anterior) */
typedef struct { uint8_t ver, n; cfg_t c; } cfg_blob_t;       /* sin packed: c alineado */

static void cfg_a_prot(const cfg_t *c, prot_config_t *pc)
{
    pc->t_carrera_max_s = (uint32_t)c->v[CFG_T_CARRERA_MAX_S];
    pc->ejercicio_dias = (int)c->v[CFG_EJERCICIO_DIAS];
    pc->ejercicio_hora = (int)c->v[CFG_EJERCICIO_HORA];
    pc->casa_cerrada = c->v[CFG_CASA_CERRADA] != 0;
    pc->zumbador_activo = c->v[CFG_ZUMBADOR_ACTIVO] != 0;
    pc->zumbador_min = (uint32_t)c->v[CFG_ZUMBADOR_MIN];
    pc->nivel_critico_pct = (int)c->v[CFG_NIVEL_CRITICO_PCT];
    pc->nivel_rearme_pct = (int)c->v[CFG_NIVEL_REARME_PCT];
    pc->t_rearme_s = (uint32_t)c->v[CFG_T_REARME_MIN] * 60u;
    pc->intentos_max = (int)c->v[CFG_INTENTOS_MAX];
    pc->p_min_psi = (float)c->v[CFG_P_MIN_PSI];
    pc->t_seco_s = (uint32_t)c->v[CFG_T_SECO_S];
    pc->ciclado_max = (int)c->v[CFG_CICLADO_MAX];
    pc->ciclado_ventana_s = (uint32_t)c->v[CFG_CICLADO_VENTANA_MIN] * 60u;
    pc->nivel_flotador_pct = (int)c->v[CFG_NIVEL_FLOTADOR_PCT];
    pc->corte_gal = c->v[CFG_CONSUMO_CORTE_GAL];
    pc->corte_ventana_s = (uint32_t)c->v[CFG_CONSUMO_CORTE_VENTANA_MIN] * 60u;
    pc->cisterna_gal_por_cm = c->v[CFG_CISTERNA_GAL_POR_CM];
}

/* ---- Parámetros del nodo del portal (§19) ---- */
#define NODO_ESPACIO "nodo"
#define NODO_CLAVE   "param"                    /* FR-LOC-06 borra solo «cfg»: esta clave queda */
typedef struct { uint8_t ver; bool pendiente; portal_nodo_t p; } nodo_blob_t;
static nodo_blob_t s_nodo;                      /* bajo s_mux */

static void nodo_leer(void)
{
    s_nodo = (nodo_blob_t){ .ver = 1 };
    portal_nodo_fabrica(&s_nodo.p);
    nvs_handle_t h; nodo_blob_t b; size_t n = sizeof b;
    if (nvs_open(NODO_ESPACIO, NVS_READONLY, &h) != ESP_OK) return;
    if (nvs_get_blob(h, NODO_CLAVE, &b, &n) == ESP_OK && n == sizeof b && b.ver == 1 && portal_nodo_valido(&b.p)) s_nodo = b;
    nvs_close(h);
}

static bool nodo_escribir(const nodo_blob_t *b)
{
    nvs_handle_t h;
    if (nvs_open(NODO_ESPACIO, NVS_READWRITE, &h) != ESP_OK) return false;
    bool ok = nvs_set_blob(h, NODO_CLAVE, b, sizeof *b) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    return ok;
}

void nodo_actual(portal_nodo_t *p)
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    *p = s_nodo.p;
    xSemaphoreGive(s_mux);
}

bool nodo_guardar(const portal_nodo_t *p)       /* se aplica al reiniciar, tras T05 */
{
    nodo_blob_t b = { 1, true, *p };
    return nodo_escribir(&b);
}

bool nodo_sondas_pendiente(bool inactivas[8])
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    bool pend = s_nodo.pendiente;
    for (int i = 0; i < 8; i++) inactivas[i] = !s_nodo.p.sonda_activa[i];
    xSemaphoreGive(s_mux);
    return pend;
}

void nodo_sondas_hecho(void)
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    s_nodo.pendiente = false;
    nodo_blob_t b = s_nodo;
    xSemaphoreGive(s_mux);
    nodo_escribir(&b);
}

void proteccion_mojadas(bool m[8])
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    for (int i = 0; i < 8; i++) m[i] = s_foto.sonda[i] == SON_MOJADA;
    xSemaphoreGive(s_mux);
}

static void cfg_leer(void)                      /* al arrancar: la de NVS si es válida; si no, la de fábrica */
{
    cfg_fabrica(&s_cfg);
    nvs_handle_t h; cfg_blob_t b; size_t n = sizeof b;
    if (nvs_open(CFG_ESPACIO, NVS_READONLY, &h) != ESP_OK) return;
    /* Un blob de antes de un parámetro nuevo es más corto: se leen los que trae (cfg_cargar) */
    if (nvs_get_blob(h, CFG_CLAVE, &b, &n) == ESP_OK && n >= offsetof(cfg_blob_t, c)
        && n == offsetof(cfg_blob_t, c) + (size_t)b.n * sizeof b.c.v[0])
        cfg_cargar(&s_cfg, b.ver, b.n, b.c.v);
    nvs_close(h);
}

static void nvs_escritura_fallida(void);           /* FR-PER-04 */
static volatile bool s_nvs_falla;                  /* FR-LOC-07: hasta el siguiente reinicio */

void config_actual(cfg_t *c)
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    *c = s_cfg;
    xSemaphoreGive(s_mux);
}

bool config_guardar_y_aplicar(const cfg_t *c)
{
    cfg_blob_t b = { CFG_VER, CFG_N, *c };
    nvs_handle_t h;
    if (nvs_open(CFG_ESPACIO, NVS_READWRITE, &h) != ESP_OK) { nvs_escritura_fallida(); return false; }   /* R-03 */
    bool ok = nvs_set_blob(h, CFG_CLAVE, &b, sizeof b) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    if (!ok) { nvs_escritura_fallida(); return false; }   /* FR-CFG-A2: sin NVS no se aplica; FR-PER-04 */
    xSemaphoreTake(s_mux, portMAX_DELAY);
    if (c->v[CFG_CASA_CERRADA] != 0 && s_cfg.v[CFG_CASA_CERRADA] == 0) s_cerro = true;   /* aunque vuelva a cambiar antes del paso */
    s_cfg = *c;
    s_cfg_nueva = true;
    xSemaphoreGive(s_mux);
    return true;
}

void config_modo_recibido(void)
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    s_modo_rx = true;
    xSemaphoreGive(s_mux);
}
static double s_caudal;                         /* último caudal de A8 */

static void med_encolar(const char *tipo, const char *extra, uint32_t t_ms, bool ts_valido, uint32_t ts)
{
    cev_t ev = { .tipo = tipo, .t_ms = t_ms, .ts_valido = ts_valido, .ts = ts };
    snprintf(ev.extra, sizeof ev.extra, "%s", extra);
    if (!s_q_med || xQueueSend(s_q_med, &ev, 0) == pdTRUE) return;
    unsigned n = atomic_fetch_add(&s_med_perdidos, 1u) + 1u;   /* el publicador lleva mucho parado: nunca en silencio */
    ESP_LOGW(TAG, "eve: %s sin sitio hacia el publicador, total=%u", tipo, n);
}

uint32_t proteccion_ev_perdidos(void) { return atomic_load(&s_med_perdidos); }

bool proteccion_evento(cev_t *ev, uint32_t espera_ms)
{
    return s_q_med && xQueueReceive(s_q_med, ev, pdMS_TO_TICKS(espera_ms)) == pdTRUE;
}

/* Evento de la protección con la hora de ahora (FR-PUB-04: ts solo si era válida) */
static void ev_prot(const char *tipo, const char *extra)
{
    int h; uint32_t ts = 0;
    bool ok = s_g.hora && s_g.hora(&h, &ts);
    med_encolar(tipo, extra, (uint32_t)(esp_timer_get_time() / 1000), ok, ts);
}

/* FR-PER-04: una escritura de NVS fallida, un solo evento por arranque */
static void nvs_escritura_fallida(void)
{
    static bool ya;
    if (!prot_nvs_escritura_fallida(&ya)) return;
    s_nvs_falla = true;                                                                    /* FR-LOC-07 */
    ESP_LOGE(TAG, "eve: falla_nvs motivo=escritura");                                       /* A9 */
    ev_prot("falla_nvs", "\"motivo\":\"escritura\"");
}

void proteccion_foto(prot_foto_t *f)
{
    xSemaphoreTake(s_mux, portMAX_DELAY);
    *f = s_foto;
    xSemaphoreGive(s_mux);
}

bool proteccion_orden(int pord) { return s_q_ord && xQueueSend(s_q_ord, &pord, 0) == pdTRUE; }

bool proteccion_respuesta(prot_resp_t *r, uint32_t espera_ms)
{
    return s_q_resp && xQueueReceive(s_q_resp, r, pdMS_TO_TICKS(espera_ms)) == pdTRUE;
}

static void foto(prot_t *p)                     /* en la tarea de protección, tras cada paso */
{
    prot_foto_t f = { .val_estado = p->val.estado, .bloqueo_fuga = p->val.bloqueo_fuga, .cerrada_por = p->val.cerrada_por,
                      .t_cierre_ms = p->t_cierre_ms, .t_apertura_ms = p->t_apertura_ms, .bom_estado = p->bom.estado,
                      .bom_motivo = p->bom.estado == BOM_CORTADA ? p->bom.motivo : BMOT_NINGUNO,
                      .intentos = bom_intentos_24h(&p->bom, seg()), .calibrada = p->cfg.i_seco_a > 0.0f };
    for (int i = 0; i < 8; i++) f.sonda[i] = !p->cfg.sonda_activa[i] ? -3 : p->clase[i];
    f.flotador_agua = p->flotador_real; f.red_presente = p->red_presente;
    f.bateria_conocida = p->bateria_conocida; f.bateria = p->bateria; f.vbat = p->vbat;
    f.nivel_valido = p->nivel_valido; f.nivel_cm = p->nivel_cm; f.nivel_pct = p->nivel_pct;
    f.presion_valida = p->presion_valida; f.presion_psi = p->presion_psi; f.i_rms = p->i_rms;
    f.vis_vref = p->vis_vref.estado; f.vis_lector = p->vis_lector.estado; f.ciego = p->ciego_activo;
    f.bloqueo_consumo = p->corte.bloqueo; f.solo_persona = p->corte.solo_persona;
    f.modo_recibido = p->corte.modo_recibido; f.corte = cor_estado(&p->corte);
    xSemaphoreTake(s_mux, portMAX_DELAY);
    s_foto = f;
    xSemaphoreGive(s_mux);
}

void medidor_lectura(med_lectura_t *l)
{
    xSemaphoreTake(s_mmux, portMAX_DELAY);
    *l = (med_lectura_t){ s_mt.total_gal, s_caudal, s_mt.pulsos, s_mcfg.galones_por_pulso, false, 0 };
    xSemaphoreGive(s_mmux);
}

med_resultado_t medidor_permitir(int min, int *hasta_min)
{
    xSemaphoreTake(s_mmux, portMAX_DELAY);
    med_resultado_t r = med_permitir(&s_periodo, seg(), min, s_mcfg.margen_min, hasta_min);
    xSemaphoreGive(s_mmux);
    return r;
}

static void med_leer(void)
{
    nvs_handle_t h; med_blob_t b; size_t n = sizeof b;
    if (nvs_open(MED_ESPACIO, NVS_READONLY, &h) != ESP_OK) return;
    if (nvs_get_blob(h, MED_CLAVE, &b, &n) == ESP_OK && n == sizeof b)
        med_total_cargar(b.ver, b.pulsos, b.total, &s_mt);          /* ver 1 en la unidad anterior → galones (P-07) */
    nvs_close(h);
}

static void med_escribir(uint32_t t_s)          /* llamar con s_mmux tomado */
{
    med_blob_t b = { 2, s_mt.pulsos, s_mt.total_gal };
    nvs_handle_t h;
    if (nvs_open(MED_ESPACIO, NVS_READWRITE, &h) != ESP_OK) return;
    if (nvs_set_blob(h, MED_CLAVE, &b, sizeof b) == ESP_OK && nvs_commit(h) == ESP_OK) med_guardado(&s_mg, t_s, s_mt.pulsos);
    nvs_close(h);
}

void medidor_guardar_ya(void)
{
    if (!s_mmux) return;
    xSemaphoreTake(s_mmux, portMAX_DELAY);
    if (!s_mg.hecho || s_mg.pulsos != s_mt.pulsos) med_escribir(seg());
    xSemaphoreGive(s_mmux);
}

/* Un paso del medidor: muestra del reed cada 10 ms y, con medidas nuevas o cada segundo sin ellas, avisos */
static void med_paso(uint32_t t_ms, uint32_t t_s, bool cerrado, bool evaluar, bool hora, uint32_t ahora_s, const prot_t *p)
{
    char x[CEV_EXTRA_LEN];
    xSemaphoreTake(s_mmux, portMAX_DELAY);
    if (med_muestra(&s_mp, t_ms, cerrado)) {                                  /* FR-MED-01 */
        double gal = med_sumar(&s_mt, s_mcfg.galones_por_pulso);                /* FR-MED-02 */
        med_consumo_pulso(&s_mc, t_s, gal, !med_dentro(&s_periodo, t_s));
        med_falla_pulso(&s_mf);
        s_cor_gal += gal;                                                     /* §6.8: lo cuenta el paso siguiente */
    }
    s_cor_permitido = med_dentro(&s_periodo, t_s);
    if (evaluar) {
        med_aviso_t a = med_consumo_evaluar(&s_mc, t_s, p->cfg.casa_cerrada, s_mcfg.ventana_min, s_mcfg.alerta_gal, s_mcfg.diario_gal);
        if (a.hora) {                                                         /* A9, FR-MED-05 */
            ESP_LOGW(TAG, "eve: consumo_casa_cerrada motivo=hora gal=%.1f ventana_min=%d", a.gal_hora, s_mcfg.ventana_min);
            snprintf(x, sizeof x, "\"motivo\":\"hora\",\"gal\":%.1f,\"ventana_min\":%d", a.gal_hora, s_mcfg.ventana_min);
            med_encolar("consumo_casa_cerrada", x, t_ms, hora, ahora_s);
        }
        if (a.dia) {                                                          /* A9, FR-MED-09 */
            ESP_LOGW(TAG, "eve: consumo_casa_cerrada motivo=diario gal=%.1f", a.gal_dia);
            snprintf(x, sizeof x, "\"motivo\":\"diario\",\"gal\":%.1f", a.gal_dia);
            med_encolar("consumo_casa_cerrada", x, t_ms, hora, ahora_s);
        }
        if (p->nivel_valido && med_falla_nivel(&s_mf, p->nivel_cm)) {         /* A9, FR-MED-08 */
            ESP_LOGW(TAG, "eve: medidor_falla");
            med_encolar("medidor_falla", "", t_ms, hora, ahora_s);
        }
    }
    if (med_toca_guardar(&s_mg, t_s, s_mt.pulsos)) med_escribir(t_s);         /* FR-MED-03 */
    xSemaphoreGive(s_mmux);
}

static void log_med(uint32_t t_s)              /* A8 y caudal (FR-MED-04) */
{
    static double total0; static uint32_t t0; static bool hay0;
    xSemaphoreTake(s_mmux, portMAX_DELAY);
    double caudal = hay0 ? med_caudal_gph(s_mt.total_gal - total0, t_s - t0) : 0.0;
    s_caudal = caudal;
    total0 = s_mt.total_gal; t0 = t_s; hay0 = true;
    ESP_LOGI(TAG, "med: pulsos=%lu total_gal=%.2f caudal_gph=%.0f nvs=%d", (unsigned long)s_mt.pulsos, s_mt.total_gal, caudal,
             s_mg.hecho && s_mg.pulsos == s_mt.pulsos);
    xSemaphoreGive(s_mmux);
}

static uint32_t ms(void) { return (uint32_t)(esp_timer_get_time() / 1000); }
static uint32_t seg(void) { return (uint32_t)(esp_timer_get_time() / 1000000); }

/* ---- NVS (FR-PER-01/02) ---- */
typedef struct __attribute__((packed)) { uint8_t ver, bloqueo, cerrada_por, bomba, motivo, n_cortes, rearme; } nvs_blob_t;
/* V31: en clave aparte, para que un firmware anterior (rollback) siga leyendo los bloqueos */
#define NVS_CLAVE_CIERRE "cierre"
/* §6.8 (AGU-MF-76): también aparte; en `estado` queda `orden`, que un firmware anterior conoce */
#define NVS_CLAVE_CONSUMO "consumo"
#define NVS_CLAVE_REARME  "rearme_rem"
#define NVS_CLAVE_VENTANA "cor_ventana"
#define NVS_CLAVE_RELOJ   "cor_reloj"
/* Los bloqueos no se pudieron leer y falta que alguien lo confirme en persona. Aparte, porque `estado` no se pisa hasta entonces:
 * si en el arranque siguiente `estado` sí se lee, es de antes de lo que haya pasado mientras tanto (una fuga, por ejemplo) */
#define NVS_CLAVE_DUDOSO  "dudoso"
#define NVS_REINTENTO_S 60u
#define NVS_LECTURAS 5            /* un fallo suelto no es una falla: 5 lecturas en 0,4 s */
#define NVS_ESPERA_MS 100u
#define NVS_BLOB_V1 6   /* tamaño de la versión 1, sin `rearme` */

/* true si la clave existe; *ok: se leyó entera */
static bool nvs_clave(nvs_handle_t h, const char *clave, void *v, size_t tam, bool *ok)
{
    size_t n = tam;
    esp_err_t r = nvs_get_blob(h, clave, v, &n);
    *ok = r == ESP_OK && n == tam;
    return r != ESP_ERR_NVS_NOT_FOUND;
}

static bool s_dudoso_nvs;         /* la clave `dudoso` está en la NVS, o puede estar */
static bool s_estado_visto;       /* `estado` existía en alguna lectura de este arranque: si se daña a medias, ESP-IDF lo borra al leerlo */
static uint8_t s_cierre_nvs;      /* `cierre` tal como se leyó; 0 si no está o no se pudo leer */

/* Una lectura de todo. false: algo que existe no se pudo leer o no se entiende, y vale la pena repetirla */
static bool nvs_leer_una(prot_persistente_t *p)
{
    *p = (prot_persistente_t){ false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0, { 0 }, false, false };
    s_cierre_nvs = 0; s_dudoso_nvs = false;
    nvs_handle_t h;
    esp_err_t r = nvs_open(NVS_ESPACIO, NVS_READONLY, &h);
    if (r == ESP_ERR_NVS_NOT_FOUND) return true;                    /* nodo nuevo */
    if (r != ESP_OK) { p->dudoso = s_dudoso_nvs = true; return false; }
    nvs_blob_t b = { 0 };
    size_t n = sizeof b;
    r = nvs_get_blob(h, NVS_CLAVE, &b, &n);
    const bool falta = r == ESP_ERR_NVS_NOT_FOUND;
    bool entera = r == ESP_OK && ((n == sizeof b && b.ver == 2) || (n == NVS_BLOB_V1 && b.ver == 1)), saneado = false;
    if (entera) {
        *p = (prot_persistente_t){ b.bloqueo != 0, (val_cerrada_por_t)b.cerrada_por, (bom_estado_t)b.bomba,
                                   (bom_motivo_t)b.motivo, b.n_cortes, b.ver == 2 && b.rearme != 0, 0, { 0 }, false, false };
        saneado = prot_persistente_sanear(p);                       /* S1-04; un valor fuera de rango tampoco se entiende */
        entera = !saneado && b.bloqueo <= 1 && b.rearme <= 1;
    }
    uint8_t c = 0, d = 0;
    const esp_err_t rc = nvs_get_u8(h, NVS_CLAVE_CIERRE, &c), rd = nvs_get_u8(h, NVS_CLAVE_DUDOSO, &d);
    if (rc == ESP_OK) p->cierre = s_cierre_nvs = c;
    prot_consumo_nvs_t co = { 0 }; prot_remoto_nvs_t re = { 0 }; bool co_ok, re_ok;
    const bool hay_co = nvs_clave(h, NVS_CLAVE_CONSUMO, &co, sizeof co, &co_ok), hay_re = nvs_clave(h, NVS_CLAVE_REARME, &re, sizeof re, &re_ok);
    nvs_close(h);
    /* `estado` se escribe antes que estas tres: si están y él no, se perdió (la NVS borra sola una entrada dañada) */
    if (!falta) s_estado_visto = true;
    const bool perdido = falta && (s_estado_visto || rc != ESP_ERR_NVS_NOT_FOUND || hay_co || hay_re);
    s_dudoso_nvs = rd != ESP_ERR_NVS_NOT_FOUND;
    p->dudoso = perdido || (!falta && !entera) || s_dudoso_nvs;
    if (prot_persistente_sanear(p) || saneado) ESP_LOGW(TAG, "nvs: bloqueos fuera de rango, saneados");   /* S1-04 */
    prot_de_nvs(p, hay_co ? &co : NULL, co_ok, hay_re ? &re : NULL, re_ok);
    return !perdido && (falta || entera) && (rc == ESP_OK || rc == ESP_ERR_NVS_NOT_FOUND) &&
           (rd == ESP_OK || rd == ESP_ERR_NVS_NOT_FOUND) && (!hay_co || co_ok) && (!hay_re || re_ok);
}

static prot_persistente_t nvs_leer(void)
{
    prot_persistente_t p;
    s_estado_visto = false;
    for (int i = 1; !nvs_leer_una(&p) && i < NVS_LECTURAS; i++) vTaskDelay(ES_TICKS(NVS_ESPERA_MS));
    return p;
}

/* Sin confirmar: solo la marca y, si cambió, el cierre a medias (V31), que se lee aparte. Ni `estado`, ni `consumo`, ni `rearme_rem` */
static bool nvs_escribir_dudoso(const prot_persistente_t *p)
{
    nvs_handle_t h;
    if (nvs_open(NVS_ESPACIO, NVS_READWRITE, &h) != ESP_OK) { nvs_escritura_fallida(); return false; }
    s_dudoso_nvs = true;
    const bool ok = (p->cierre == s_cierre_nvs || nvs_set_u8(h, NVS_CLAVE_CIERRE, p->cierre) == ESP_OK) &&
                    nvs_set_u8(h, NVS_CLAVE_DUDOSO, 1) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    if (ok) s_cierre_nvs = p->cierre;
    else nvs_escritura_fallida();
    return ok;
}

/* Confirmado y con todo lo demás ya guardado. Si no se puede borrar, un reinicio vuelve a pedir la confirmación */
static bool nvs_borrar_dudoso(nvs_handle_t h)
{
    if (!s_dudoso_nvs) return true;
    const esp_err_t r = nvs_erase_key(h, NVS_CLAVE_DUDOSO);
    if ((r != ESP_OK && r != ESP_ERR_NVS_NOT_FOUND) || nvs_commit(h) != ESP_OK) return false;
    s_dudoso_nvs = false;
    return true;
}

/* El orden importa (proteccion.h): primero lo de FR-PER-01 y el cierre, luego el rearme y al final la marca */
static bool nvs_escribir(prot_persistente_t pv)
{
    if (pv.dudoso) return nvs_escribir_dudoso(&pv);
    prot_consumo_nvs_t co; prot_remoto_nvs_t re;
    prot_a_nvs(&pv, &co, &re);
    const prot_persistente_t *p = &pv;
    bool ok = false;
    nvs_blob_t b = { 2, p->bloqueo_fuga, (uint8_t)p->cerrada_por, (uint8_t)p->bomba, (uint8_t)p->motivo,
                     (uint8_t)p->n_cortes, p->rearme_reciente };
    nvs_handle_t h;
    if (nvs_open(NVS_ESPACIO, NVS_READWRITE, &h) != ESP_OK) { nvs_escritura_fallida(); return false; }
    if (nvs_set_blob(h, NVS_CLAVE, &b, sizeof b) == ESP_OK && nvs_set_u8(h, NVS_CLAVE_CIERRE, p->cierre) == ESP_OK &&
        nvs_set_blob(h, NVS_CLAVE_REARME, &re, sizeof re) == ESP_OK && nvs_set_blob(h, NVS_CLAVE_CONSUMO, &co, sizeof co) == ESP_OK &&
        nvs_commit(h) == ESP_OK && nvs_borrar_dudoso(h)) {
        ok = true;
        ESP_LOGI(TAG, "nvs: bloqueos escritos (%lu)", (unsigned long)++s_escrituras);   /* A5 */
    } else nvs_escritura_fallida();                                                        /* FR-PER-04 */
    nvs_close(h);
    return ok;
}

static bool s_nvs_pend; static uint32_t s_nvs_t;    /* los bloqueos no se pudieron guardar: se reintenta */
static void persistir(uint32_t t_s) { s_nvs_pend = !nvs_escribir(prot_persistente(&s_prot)); s_nvs_t = t_s; }

static bool clave_escribir(const char *clave, const void *v, size_t n)
{
    nvs_handle_t h;
    if (nvs_open(NVS_ESPACIO, NVS_READWRITE, &h) != ESP_OK) { nvs_escritura_fallida(); return false; }
    bool ok = nvs_set_blob(h, clave, v, n) == ESP_OK && nvs_commit(h) == ESP_OK;
    nvs_close(h);
    if (!ok) nvs_escritura_fallida();
    return ok;
}

/* FR-MED-15: el rearme a distancia, guardado antes de borrar la marca */
static bool rearme_guardar(void)
{
    prot_persistente_t p = prot_persistente(&s_prot); prot_consumo_nvs_t co; prot_remoto_nvs_t re;
    p.consumo.remoto = true;
    prot_a_nvs(&p, &co, &re);
    return clave_escribir(NVS_CLAVE_REARME, &re, sizeof re);
}

/* FR-MED-16: la ventana (≈ 1 kB, como mucho cada 60 s y solo si cambió) y su reloj. Solo la tarea de protección */
static cor_ventana_nvs_t s_ventana;
static void corte_guardar(uint32_t t_s, bool ya)
{
    if (ya || cor_toca_ventana(&s_prot.corte, t_s)) {
        size_t n = cor_exportar(&s_prot.corte, t_s, &s_ventana);
        cor_guardada(&s_prot.corte, t_s, clave_escribir(NVS_CLAVE_VENTANA, &s_ventana, n));
    }
    if (ya || cor_toca_reloj(&s_prot.corte, t_s)) {
        cor_reloj_nvs_t r = cor_exportar_reloj(&s_prot.corte, t_s);
        cor_reloj_guardado(&s_prot.corte, t_s, clave_escribir(NVS_CLAVE_RELOJ, &r, sizeof r));
    }
}

static void corte_leer(uint32_t t_s)              /* tras prot_iniciar */
{
    nvs_handle_t h; cor_reloj_nvs_t r; size_t n = sizeof s_ventana; bool r_ok;
    if (nvs_open(NVS_ESPACIO, NVS_READONLY, &h) != ESP_OK) return;
    bool v_ok = nvs_get_blob(h, NVS_CLAVE_VENTANA, &s_ventana, &n) == ESP_OK;
    nvs_clave(h, NVS_CLAVE_RELOJ, &r, sizeof r, &r_ok);
    nvs_close(h);
    cor_restaurar(&s_prot.corte, v_ok ? &s_ventana : NULL, n, r_ok ? &r : NULL, t_s);
}

/* ---- Tarea de medidas: 3 ADS1115 cada 250 ms ---- */
static bool leer_ads(int k, int canal, float *v)
{
    int16_t cu;
    if (!es_hw_ads_leer(k, canal, &cu)) return false;
    *v = es_ads_voltios(cu);
    return true;
}

/* El paso de las lecturas a la protección, con s_mux tomado (lo prueba tests/host/test_foto.c) */
static void dejar_medidas(const es_ads_t ads[ES_N_ADS], bool listas)
{
    for (int k = 0; k < ES_N_ADS; k++) {
        s_med.ads_ok[k] = ads[k].ok;
        s_med.repetida[k] = es_ads_repetida(&ads[k]);
        s_med.fresca[k] = ads[k].fresca;
        s_med.fallos_seguidos[k] = ads[k].fallos;
        s_med.intentos[k] = ads[k].intentos;
        memcpy(&s_med.v[k * ES_ADS_CANALES], ads[k].v, sizeof ads[k].v);
    }
    if (listas) s_med.seq++;       /* al arrancar, sin una lectura de los tres (o su falla) no hay medidas */
}

static void tomar_medidas(prot_entrada_t *e, uint32_t *seq)
{
    if (s_med.seq == *seq) return;
    *seq = s_med.seq;
    e->hay_medidas = true;
    memcpy(e->ads_ok, s_med.ads_ok, sizeof e->ads_ok);
    memcpy(e->ads_repetida, s_med.repetida, sizeof e->ads_repetida);
    memcpy(e->ads_fresca, s_med.fresca, sizeof e->ads_fresca);
    memcpy(e->v_sonda, s_med.v, sizeof e->v_sonda);
    e->v_nivel = s_med.v[8]; e->v_presion = s_med.v[9]; e->v_bat = s_med.v[10]; e->v_ref = s_med.v[11];
}

static void tarea_medidas(void *arg)
{
    (void)arg;
    es_ads_t ads[ES_N_ADS] = { 0 };
    TickType_t ultimo = xTaskGetTickCount();
    for (;;) {
        bool listas = es_ads_medir(ads, ms(), leer_ads);
        xSemaphoreTake(s_mux, portMAX_DELAY);
        dejar_medidas(ads, listas);
        xSemaphoreGive(s_mux);
        s_vueltas_med = s_vueltas_med + 1;                     /* NFR-WDT-A1: la vigila la tarea de protección (vigia.h) */
        /* con el bus trabado el ciclo se pasa de 250 ms: no se recuperan de golpe los ciclos atrasados */
        if (!xTaskDelayUntil(&ultimo, ES_TICKS(MEDIDAS_MS))) ultimo = xTaskGetTickCount();
    }
}

/* ---- Tarea de la pinza: RMS de 10 ciclos cada segundo (FR-IO-04) ---- */
static void tarea_pinza(void *arg)
{
    (void)arg;
    static int16_t mv[ES_RMS_MUESTRAS];
    bool hay = es_hw_pinza_iniciar();
    if (!hay) ESP_LOGW(TAG, "pinza: ADC1 sin calibrar; corriente = 0");
    for (;;) {
        float i = (hay && es_hw_pinza_muestras(mv, ES_RMS_MUESTRAS)) ? es_rms_amperios(mv, ES_RMS_MUESTRAS) : 0.0f;
        xSemaphoreTake(s_mux, portMAX_DELAY);
        s_pin.i_rms = i;
        s_pin.seq++;
        xSemaphoreGive(s_mux);
        vTaskDelay(ES_TICKS(PINZA_MS));
    }
}

/* ---- Log de los eventos (A1–A3 y avisos) ---- */
static const char *NOMBRE_BOM[] = { "PERMITIDA", "CORTADA", "BLOQUEADA" };
static const char *EV_BOM[] = { "seco", "flotador_sin_agua", "nivel", "cortar", "rearme", "rearmar", "permitir", "pulsacion", "consumo" };
static const char *NOMBRE_BAT[] = { "ok", "baja", "critica" };
static const char *NOMBRE_CP[] = { "ninguno", "fuga", "orden", "bateria", "ejercicio", "sondas", "consumo" };

static void registrar(const prot_evento_t *e)
{
    char x[CEV_EXTRA_LEN];
    switch (e->tipo) {
    case PEV_VAL:
        ESP_LOGI(TAG, "val: %s -> %s (%s)", val_nombre_estado(e->b), val_nombre_estado(e->c), val_nombre_evento(e->d));
        break;
    case PEV_BOM:
        ESP_LOGI(TAG, "bom: %s -> %s (%s)", NOMBRE_BOM[e->b], NOMBRE_BOM[e->c], EV_BOM[e->d]);
        if (e->a == 1) { ESP_LOGW(TAG, "eve: bomba_seco"); ev_prot("bomba_seco", ""); }   /* A9 del corte por seco (B01) */
        break;
    case PEV_SON:
        ESP_LOGI(TAG, "son: s%d %s", e->a, e->b < 0 ? "falla" : son_nombre(e->b));
        break;
    case PEV_FUGA:
        ESP_LOGW(TAG, "eve: fuga s%d", e->a);
        snprintf(x, sizeof x, "\"sonda\":%d", e->a); ev_prot("fuga", x);
        break;
    case PEV_FALLA_SONDA:
        ESP_LOGW(TAG, "eve: falla_sonda s%d %s", e->a, e->b < 0 ? "falla" : son_nombre(e->b));
        snprintf(x, sizeof x, "\"sonda\":%d,\"clase\":\"%s\"", e->a, e->b < 0 ? "falla" : son_nombre(e->b));
        ev_prot("falla_sonda", x);
        break;
    case PEV_FALLA_VALVULA: ESP_LOGW(TAG, "eve: falla_valvula"); ev_prot("falla_valvula", ""); break;
    case PEV_MOVIMIENTO_MANUAL: ESP_LOGW(TAG, "eve: movimiento_manual"); ev_prot("movimiento_manual", ""); break;
    case PEV_BOMBA_BLOQUEADA: ESP_LOGW(TAG, "eve: bomba_bloqueada"); ev_prot("bomba_bloqueada", ""); break;
    case PEV_CICLADO:
        ESP_LOGW(TAG, "eve: ciclado_anormal n=%d valvula=%s", e->a, e->b ? "abierta" : "cerrada");
        snprintf(x, sizeof x, "\"n\":%d,\"valvula\":\"%s\"", e->a, e->b ? "abierta" : "cerrada");
        ev_prot("ciclado_anormal", x);
        break;
    case PEV_BATERIA:
        ESP_LOGW(TAG, "eve: bateria_%s", NOMBRE_BAT[e->a]);
        if (e->a == ENE_BAJA) ev_prot("bateria_baja", "");
        if (e->a == ENE_CRITICA) ev_prot("bateria_critica", "");
        break;
    case PEV_FALLA_ADC:
        ESP_LOGW(TAG, "eve: falla_adc 0x%02x", 0x48 + e->a);
        snprintf(x, sizeof x, "\"ads\":\"0x%02x\"", 0x48 + e->a); ev_prot("falla_adc", x);
        break;
    case PEV_RECHAZO:
        ESP_LOGW(TAG, "loc: pulsacion_larga rechazada (%s)",
                 e->a == 1 ? "fuga_activa" : e->a == 3 ? "sondas_en_falla" : e->a == 4 ? "nivel_bajo" :
                 e->a == 5 ? "bateria_critica" : e->a == 6 ? "estado" : e->a == 7 ? "consumo" : "sin_agua");
        break;
    case PEV_FLOTADOR_FALLA:
        if (e->a) { ESP_LOGW(TAG, "eve: flotador_falla"); ev_prot("flotador_falla", ""); }
        else ESP_LOGI(TAG, "bom: flotador sin falla");
        break;
    case PEV_FLOTADOR_PEGADO:                                                            /* FR-BOM-11 */
        if (e->a) { ESP_LOGW(TAG, "eve: flotador_pegado"); ev_prot("flotador_pegado", ""); }
        else ESP_LOGI(TAG, "bom: flotador sin pegado");
        break;
    case PEV_VREF: ESP_LOGW(TAG, "son: vref %s", e->a ? "nominal" : "medida"); break;
    case PEV_PORTAL: ESP_LOGW(TAG, "loc: reentrada_portal"); break;                    /* A10 */
    case PEV_ESTADO:                                                                     /* A11 */
        ESP_LOGI(TAG, "est: cerrada_por=%s bloqueo_fuga=%d intentos=%d", NOMBRE_CP[e->a], e->b, e->c);
        break;
    case PEV_CONSUMO:                                                                    /* FR-MED-11/13 */
        ESP_LOGW(TAG, "eve: consumo_anormal motivo=%s gal=%.1f ventana_min=%d fuente=%s", e->a ? "corte" : "solo_aviso",
                 e->b / 10.0, e->c, e->d ? "nivel" : "medidor");
        snprintf(x, sizeof x, "\"motivo\":\"%s\",\"gal\":%.1f,\"ventana_min\":%d,\"fuente\":\"%s\"", e->a ? "corte" : "solo_aviso",
                 e->b / 10.0, e->c, e->d ? "nivel" : "medidor");
        ev_prot("consumo_anormal", x);
        break;
    case PEV_REARME_CONSUMO: ESP_LOGW(TAG, "med: corte por consumo rearmado %s", e->a ? "en persona" : "a distancia"); break;
    case PEV_CONFIRMADO: ESP_LOGW(TAG, "loc: bloqueos sin leer, confirmados en persona"); break;
    case PEV_CIEGO:                                                                      /* FR-SON-06 */
        if (e->a) { ESP_LOGW(TAG, "eve: ciego"); ev_prot("ciego", ""); }
        else ESP_LOGI(TAG, "son: sin ciego");
        break;
    case PEV_FALLA_VREF:
        if (e->a) { ESP_LOGW(TAG, "eve: falla_vref"); ev_prot("falla_vref", ""); }
        else ESP_LOGI(TAG, "son: vref sin falla");
        break;
    }
}

static void log_ana(const prot_t *p)   /* A4 */
{
    char niv[16], pre[16];
    if (p->nivel_valido) snprintf(niv, sizeof niv, "%.0f", p->nivel_cm); else strcpy(niv, "falla");
    if (p->presion_valida) snprintf(pre, sizeof pre, "%.1f", p->presion_psi); else strcpy(pre, "falla");
    ESP_LOGI(TAG, "ana: niv=%s p=%s i=%.2f vbat=%.2f red=%d", niv, pre, p->i_rms, p->vbat, p->red_presente);
}

/* ---- Línea «autoprueba» (decisión de Rafael del 12-dic, punto 11; formato v=1 común con el piloto):
 * al arrancar, en cuanto cada ADS1115 respondió o falló 3 veces seguidas (tope 60 s), y cada hora. */
static void autoprueba(const prot_t *p, uint32_t t_ms, uint32_t t0_ms)
{
    static bool hecha = false;
    static uint32_t ultima = 0;
    diag_ap_entrada_t a = { 0 };
    xSemaphoreTake(s_mux, portMAX_DELAY);
    for (int k = 0; k < ES_N_ADS; k++) a.ads_ultimo_ok[k] = s_med.ads_ok[k] && s_med.fallos_seguidos[k] == 0;
    memcpy(a.ads_fallos_seguidos, s_med.fallos_seguidos, sizeof a.ads_fallos_seguidos);
    memcpy(a.ads_intentos, s_med.intentos, sizeof a.ads_intentos);
    xSemaphoreGive(s_mux);
    if (hecha ? t_ms - ultima < DIAG_AP_PERIODO_MS
              : !diag_ap_arranque_listo(&a) && t_ms - t0_ms < DIAG_AP_ESPERA_ARR_MS) return;
    a.flotador_agua = p->flotador_real; a.flotador_falla = p->flotador_falla;
    a.fin_abierta = p->ar_abierta.estable; a.fin_cerrada = p->ar_cerrada.estable;
    char l[160];
    bool falla = diag_ap_linea(l, sizeof l, !hecha, &a);
    if (falla) ESP_LOGW(TAG, "autoprueba: %s", l);
    else ESP_LOGI(TAG, "autoprueba: %s", l);
    hecha = true;
    ultima = t_ms;
}

/* ---- Tarea de protección: cada 10 ms ---- */
static void tarea_proteccion(void *arg)
{
    (void)arg;
    esp_task_wdt_add(NULL);                                    /* NFR-WDT-A1 */
    uint32_t seq_med = 0, seq_pin = 0, ultimo_ana = ms(), t0_tarea = ultimo_ana;
    static prot_entrada_t e;
    static prot_salida_t s;
    static diag_niv_t niv;
    diag_niv_iniciar(&niv);
    TickType_t ultimo = xTaskGetTickCount();
    for (;;) {
        memset(&e, 0, sizeof e);
        e.t_ms = ms();
        e.t_s = seg();
        es_hw_digitales_t d = es_hw_digitales();
        e.fin_abierta = d.fin_abierta; e.fin_cerrada = d.fin_cerrada; e.flotador_agua = d.flotador_agua;
        e.red_presente = d.red_presente; e.boton = d.boton;
        bool med_cerrado = d.medidor;
        static bool s_rearme, s_rearme_ok;                                /* FR-MED-15: su NVS se escribió al final del paso anterior */
        int ord;
        if (s_rearme) { s_rearme = false; e.orden = PORD_REARMAR_CONSUMO; e.rearme_guardado = s_rearme_ok; }
        else if (xQueueReceive(s_q_ord, &ord, 0) == pdTRUE) {             /* FR-ORD-01: una por paso */
            if (ord == PORD_REARMAR_CONSUMO && s_prot.arrancado && !s_prot.dudoso && cor_remoto_puede(&s_prot.corte) == CREA_OK) s_rearme = true;
            else e.orden = ord;
        }
        e.consumo_gal = s_cor_gal; s_cor_gal = 0; e.consumo_permitido = s_cor_permitido;
        if (s_cfg_nueva) {                                                /* FR-CFG-A1: efecto inmediato */
            xSemaphoreTake(s_mux, portMAX_DELAY);
            cfg_t c = s_cfg; s_cfg_nueva = false;
            xSemaphoreGive(s_mux);
            prot_config_t pc = s_prot.cfg;
            cfg_a_prot(&c, &pc);
            prot_reconfigurar(&s_prot, &pc);
            xSemaphoreTake(s_mmux, portMAX_DELAY);
            s_mcfg.galones_por_pulso = c.v[CFG_GALONES_POR_PULSO];
            s_mcfg.alerta_gal = (int)c.v[CFG_CONSUMO_ALERTA_GAL]; s_mcfg.ventana_min = (int)c.v[CFG_CONSUMO_VENTANA_MIN];
            s_mcfg.margen_min = (int)c.v[CFG_CONSUMO_MARGEN_MIN]; s_mcfg.diario_gal = (int)c.v[CFG_CONSUMO_DIARIO_GAL];
            xSemaphoreGive(s_mmux);
        }
        xSemaphoreTake(s_mux, portMAX_DELAY);
        tomar_medidas(&e, &seq_med);
        e.modo_recibido = s_modo_rx; e.casa_cerro = s_cerro; s_modo_rx = s_cerro = false;
        if (s_pin.seq != seq_pin) { seq_pin = s_pin.seq; e.hay_corriente = true; e.i_rms = s_pin.i_rms; }
        xSemaphoreGive(s_mux);
        if (e.hay_medidas) e.hora_valida = s_g.hora && s_g.hora(&e.hora_local, &e.ahora_s);
        e.conectado = s_g.conectado && s_g.conectado();
        e.nvs_falla = s_nvs_falla;
        prot_paso(&s_prot, &e, &s);
        static bool s_sin_med;
        if (s_prot.sin_medidas != s_sin_med) {                 /* P54: se distingue de tres ADS caídos */
            s_sin_med = s_prot.sin_medidas;
            if (s_sin_med) ESP_LOGE(TAG, "medidas: sin lecturas nuevas en %u ms", (unsigned)PROT_SIN_MEDIDAS_MS);
            else ESP_LOGI(TAG, "medidas: vuelven");
        }
        if (e.hay_medidas) {                                   /* FR-NIV-02: observable del cambio */
            char nl[48];
            if (s_prot.niv_conocido && diag_niv_cambio(&niv, s_prot.nivel_valido, e.ads_ok[2], es_nivel_ma(e.v_nivel), nl, sizeof nl)) {
                if (s_prot.nivel_valido) ESP_LOGI(TAG, "%s", nl); else ESP_LOGW(TAG, "%s", nl);
            }
        }
        if (s.persistir_antes) persistir(e.t_s);
        es_hw_salidas(s.in1, s.in2, s.rele, s.led_verde, s.led_rojo, s.zumbador);
        if (s.hay_resp) {
            prot_resp_t r = { s.resp_bomba, s.resp_medidor, s.resp_fila, s.resp_rechazo };
            xQueueSend(s_q_resp, &r, 0);
        }
        foto(&s_prot);
        static uint32_t s_ult_med;                             /* sin medidas, los avisos del medidor siguen cada segundo */
        bool evaluar = e.hay_medidas || e.t_ms - s_ult_med >= 1000u, hora = e.hora_valida;
        uint32_t ahora = e.ahora_s;
        int h;
        if (evaluar) { s_ult_med = e.t_ms; if (!e.hay_medidas) hora = s_g.hora && s_g.hora(&h, &ahora); }
        med_paso(e.t_ms, e.t_s, med_cerrado, evaluar, hora, ahora, &s_prot);
        for (int i = 0; i < s.n_ev; i++) registrar(&s.ev[i]);
        if (s.n_ev_perdidos > 0) {                              /* nunca en silencio (P07-2); debe quedar en 0 */
            static uint32_t s_ev_descartados;
            s_ev_descartados += (uint32_t)s.n_ev_perdidos;
            ESP_LOGW(TAG, "eve: descartados=%d total=%u", s.n_ev_perdidos, (unsigned)s_ev_descartados);
        }
        if ((s.persistir && !s.persistir_antes) || (s_nvs_pend && e.t_s - s_nvs_t >= NVS_REINTENTO_S)) persistir(e.t_s);
        if (s_rearme) s_rearme_ok = rearme_guardar();          /* con las salidas ya puestas: no retrasa una fuga (FR-MED-20) */
        else if (!s.in1 && !s.in2) corte_guardar(e.t_s, false);
        for (int i = 0; i < s.n_ev; i++)                       /* FR-LOC-06, tras guardar FR-PER-01 */
            if (s.ev[i].tipo == PEV_PORTAL && s_g.reentrada_portal) { medidor_guardar_ya(); corte_guardar(e.t_s, true); s_g.reentrada_portal(); }
        if (e.t_ms - ultimo_ana >= ANA_MS) { ultimo_ana = e.t_ms; log_ana(&s_prot); log_med(e.t_s); }
        if (s_prot.arrancado) autoprueba(&s_prot, e.t_ms, t0_tarea);
        bool alimentar = vigia_paso(&s_vigia, e.t_ms, s_vueltas_med, !s.in1 && !s.in2, s_prot.cfg.casa_cerrada);
        if (alimentar && !(s_g.wdt_bloquear && *s_g.wdt_bloquear)) esp_task_wdt_reset();
        vTaskDelayUntil(&ultimo, ES_TICKS(PROT_PERIODO_MS));
    }
}

void proteccion_iniciar(const proteccion_ganchos_t *g)
{
    s_g = *g;
    s_mux = xSemaphoreCreateMutex();
    s_mmux = xSemaphoreCreateMutex();
    s_q_med = xQueueCreate(CEV_CAP, sizeof(cev_t));            /* el peor ciclo da 13 eventos MQTT; con 16 no cabían dos seguidos */
    s_q_ord = xQueueCreate(4, sizeof(int));
    s_q_resp = xQueueCreate(4, sizeof(prot_resp_t));
    med_leer();                                                /* FR-MED-03: restaurar total y pulsos */
    med_guardado(&s_mg, seg(), s_mt.pulsos);
    prot_config_t cfg;
    prot_config_fabrica(&cfg);
    cfg_leer();                                                /* §19: parámetros de campo de la NVS */
    cfg_a_prot(&s_cfg, &cfg);
    nodo_leer();                                               /* §19: parámetros del nodo del portal */
    for (int i = 0; i < 8; i++) cfg.sonda_activa[i] = s_nodo.p.sonda_activa[i];
    cfg.rango_transductor_cm = s_nodo.p.rango_cm; cfg.altura_util_cm = s_nodo.p.altura_cm;
    cfg.i_marcha_a = s_nodo.p.i_marcha_a; cfg.i_seco_a = s_nodo.p.i_seco_a;
    s_mcfg.galones_por_pulso = s_cfg.v[CFG_GALONES_POR_PULSO];
    s_mcfg.alerta_gal = (int)s_cfg.v[CFG_CONSUMO_ALERTA_GAL]; s_mcfg.ventana_min = (int)s_cfg.v[CFG_CONSUMO_VENTANA_MIN];
    s_mcfg.margen_min = (int)s_cfg.v[CFG_CONSUMO_MARGEN_MIN]; s_mcfg.diario_gal = (int)s_cfg.v[CFG_CONSUMO_DIARIO_GAL];
    prot_persistente_t nvs = nvs_leer();                       /* FR-PER-02 */
    const char *falla = prot_arranque_nvs(&nvs, (prot_nvs_t)g->nvs_estado);   /* FR-PER-04 */
    if (falla) {
        char ex[32];
        snprintf(ex, sizeof ex, "\"motivo\":\"%s\"", falla);
        ESP_LOGE(TAG, "eve: falla_nvs motivo=%s", falla);                                   /* A9 */
        s_nvs_falla = true;                                                                /* FR-LOC-07 */
        ev_prot("falla_nvs", ex);
    }
    prot_iniciar(&s_prot, &cfg, &nvs, seg());
    if (nvs.dudoso && g->nvs_estado == PNVS_OK) persistir(seg());   /* que un reinicio no cuente como confirmación */
    corte_leer(seg());                                         /* FR-MED-16 */
    es_hw_salidas(false, false, prot_persistente(&s_prot).bomba != BOM_PERMITIDA, false, false, false);   /* FR-BOM-02 */
    esp_log_level_set("i2c.master", ESP_LOG_NONE);             /* un ADS ausente se informa con falla_adc */
    char ack[32];
    es_hw_i2c_iniciar(ack, sizeof ack);
    ESP_LOGI(TAG, "i2c: scan sda=%d scl=%d hz=%d ack=%s", ES_GPIO_SDA, ES_GPIO_SCL, ES_I2C_HZ, ack);   /* A7 */
    vigia_iniciar(&s_vigia, &s_vigia_rtc, esp_reset_reason() == ESP_RST_TASK_WDT, ms());
    xTaskCreate(tarea_medidas, "medidas", 3072, NULL, 5, NULL);
    xTaskCreate(tarea_pinza, "pinza", 3072, NULL, 2, NULL);
    xTaskCreate(tarea_proteccion, "proteccion", 4096, NULL, 7, NULL);
}
