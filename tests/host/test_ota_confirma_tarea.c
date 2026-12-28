/* TC-OTA-A3 · FR-OTA-A2, FR-PER-02, FR-PER-04, FR-MED-03 — main/ota_confirma_tarea.c con la protección de verdad
 * (main/proteccion_tarea.c: su NVS, su arranque y su foto) sobre una NVS, un reloj y un bootloader falsos. Si alguien cambia
 * el formato de la NVS en la protección y no aquí, esta prueba falla. */
#include <math.h>
#include <setjmp.h>
#include <stdlib.h>
#include "esp_ota_ops.h"
#include "nvs_flash.h"
#include "spi_flash_mmap.h"
#include "esp_system.h"
#include "ota_confirma_tarea.h"
#include "../../main/proteccion_tarea.c"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
#pragma GCC diagnostic ignored "-Wunused-parameter"
#define NO(firma) firma { abort(); }

static int64_t s_ms;                                              /* reloj monotónico falso */
int64_t esp_timer_get_time(void) { return s_ms * 1000; }

/* ---- NVS falsa: por espacio y clave ---- */
static struct { char e[16], k[16]; uint8_t v[1100]; size_t n; } s_nvs[24];
static int s_claves, s_falla_lectura, s_falla_abrir, s_guardados_medidor;
static char s_espacio[8][16];
static int s_espacios;
esp_err_t nvs_open(const char *e, int m, nvs_handle_t *h)
{
    if (s_falla_abrir) { s_falla_abrir--; return -1; }
    int j = 0;
    while (j < s_espacios && strcmp(s_espacio[j], e)) j++;
    if (j == s_espacios) { if (++s_espacios > 8) abort(); snprintf(s_espacio[j], sizeof s_espacio[j], "%s", e); }
    *h = (nvs_handle_t)j;
    if (m == NVS_READWRITE) return ESP_OK;
    for (int i = 0; i < s_claves; i++) if (!strcmp(s_nvs[i].e, e)) return ESP_OK;
    return ESP_ERR_NVS_NOT_FOUND;                                 /* como la de verdad: el espacio no existe */
}
static int busca(nvs_handle_t h, const char *k)
{
    int i = 0;
    while (i < s_claves && (strcmp(s_nvs[i].e, s_espacio[h]) || strcmp(s_nvs[i].k, k))) i++;
    return i;
}
esp_err_t nvs_get_blob(nvs_handle_t h, const char *k, void *v, size_t *n)
{
    int i = busca(h, k);
    if (i == s_claves) return ESP_ERR_NVS_NOT_FOUND;
    if (s_falla_lectura) { s_falla_lectura--; return -1; }
    if (*n < s_nvs[i].n) return -1;
    memcpy(v, s_nvs[i].v, s_nvs[i].n); *n = s_nvs[i].n;
    return ESP_OK;
}
esp_err_t nvs_set_blob(nvs_handle_t h, const char *k, const void *v, size_t n)
{
    int i = busca(h, k);
    if (n > sizeof s_nvs[0].v || i == 24) abort();
    if (i == s_claves) { s_claves++; strcpy(s_nvs[i].e, s_espacio[h]); strcpy(s_nvs[i].k, k); }
    memcpy(s_nvs[i].v, v, n); s_nvs[i].n = n;
    s_guardados_medidor += !strcmp(k, MED_CLAVE);
    return ESP_OK;
}
esp_err_t nvs_get_u8(nvs_handle_t h, const char *k, uint8_t *v) { size_t n = 1; return nvs_get_blob(h, k, v, &n); }
esp_err_t nvs_set_u8(nvs_handle_t h, const char *k, uint8_t v) { return nvs_set_blob(h, k, &v, 1); }
esp_err_t nvs_commit(nvs_handle_t h) { return ESP_OK; }
void nvs_close(nvs_handle_t h) { }

/* ---- Bootloader falso: B es la nueva; una imagen PENDIENTE que se reinicia queda ABORTADA y arranca A ---- */
enum { A, B };
static struct { int corre; esp_ota_img_states_t estado[2]; bool hay_anterior; int valida_falla, vuelve_falla, marcas, vueltas; } s_ota;
static jmp_buf s_reinicio;
static void reiniciar(void)
{
    if (s_ota.estado[s_ota.corre] == ESP_OTA_IMG_PENDING_VERIFY) s_ota.estado[s_ota.corre] = ESP_OTA_IMG_ABORTED;
    if (s_ota.estado[B] != ESP_OTA_IMG_VALID && s_ota.hay_anterior) s_ota.corre = A;
    longjmp(s_reinicio, 1);
}
void esp_restart(void) { reiniciar(); }
const char *esp_err_to_name(int e) { return "error"; }
const esp_partition_t *esp_ota_get_running_partition(void) { static esp_partition_t p[2]; return &p[s_ota.corre]; }
esp_err_t esp_ota_get_state_partition(const esp_partition_t *p, esp_ota_img_states_t *st)
{
    if (s_ota.estado[s_ota.corre] == ESP_OTA_IMG_UNDEFINED) return -1;      /* grabada por cable, sin otadata */
    *st = s_ota.estado[s_ota.corre];
    return ESP_OK;
}
esp_err_t esp_ota_mark_app_valid_cancel_rollback(void)
{
    s_ota.marcas++;
    if (s_ota.valida_falla) { s_ota.valida_falla--; return -1; }
    s_ota.estado[s_ota.corre] = ESP_OTA_IMG_VALID;
    return ESP_OK;
}
esp_err_t esp_ota_mark_app_invalid_rollback_and_reboot(void)
{
    s_ota.vueltas++;
    if (!s_ota.hay_anterior) return ESP_ERR_OTA_ROLLBACK_FAILED;
    if (s_ota.vuelve_falla) return -1;
    s_ota.estado[s_ota.corre] = ESP_OTA_IMG_INVALID;
    reiniciar();
    return ESP_OK;
}

/* ---- Lo demás que pide la protección ---- */
int g_wdt_altas, g_wdt_vueltas;
esp_reset_reason_t esp_reset_reason(void) { return ESP_RST_POWERON; }
void es_hw_salidas(bool in1, bool in2, bool rele, bool lv, bool lr, bool z) { }
void es_hw_i2c_iniciar(char *ack, int cap) { ack[0] = 0; }
int xTaskCreate(void (*f)(void *), const char *n, int pila, void *arg, int prio, void *h) { return 1; }
QueueHandle_t xQueueCreate(int n, size_t tam) { static char c; return &c; }
int xQueueSend(QueueHandle_t q, const void *d, TickType_t t) { return 1; }
NO(bool es_hw_ads_leer(int k, int canal, int16_t *cuentas))
NO(int xTaskDelayUntil(TickType_t *t, TickType_t n))
NO(TickType_t xTaskGetTickCount(void))
NO(es_hw_digitales_t es_hw_digitales(void))
NO(void vTaskDelayUntil(TickType_t *t, TickType_t n))
NO(int xQueueReceive(QueueHandle_t q, void *d, TickType_t t))
NO(bool es_hw_pinza_iniciar(void))
NO(bool es_hw_pinza_muestras(int16_t *mv, int n))
NO(void vTaskDelay(TickType_t t))

/* ---- Un arranque, como app_main, la tarea de protección (10 ms) y «gestor» ---- */
#define NUNCA (-1)
#define T 1800000
typedef struct {
    int64_t foto, operativo, reinicio, rearme, hasta;             /* instantes en ms, o NUNCA; rearme: alguien quita el de fuga */
    int64_t para, sigue;                                          /* la tarea de protección no cicla entre estos dos */
    int64_t cae, vuelve;                                          /* sin OPERATIVO entre estos dos */
    unsigned pulsos;                                              /* del medidor, a los 2 s */
    int64_t mueve, quieta;                                        /* la válvula se mueve entre estos dos */
    bool abre;                                                    /* … abriendo; si no, cerrando */
    esp_err_t nvs;                                                /* lo que devuelve nvs_flash_init */
    bool sin_proteccion;
    int pierde;                                                   /* la imagen que no restaura el bloqueo 0…3 (FSD §11), o NUNCA */
    int rota;                                                     /* parte en falla: 0…7 sonda, 8 lector, 9 referencia, 10 la sonda 4 sin leer; o NUNCA */
} caso_t;
static bool s_reinicio_visto, s_conservar;
static int s_borradas;
static void arrancar(caso_t c)
{
    s_ms = 0; s_reinicio_visto = false;
    memset(&s_foto, 0, sizeof s_foto);
    if (setjmp(s_reinicio)) { s_reinicio_visto = true; return; }
    ota_confirma_tarea_iniciar();
    s_conservar = ota_confirma_tarea_nvs(c.nvs);
    int estado = c.nvs == ESP_OK ? PNVS_OK : PNVS_INIT;
    if (!s_conservar && (c.nvs == ESP_ERR_NVS_NO_FREE_PAGES || c.nvs == ESP_ERR_NVS_NEW_VERSION_FOUND)) { s_borradas++; s_claves = 0; estado = PNVS_BORRADA; }
    if (!c.sin_proteccion) {
        s_falla_abrir = estado == PNVS_INIT ? 99 : 0;             /* sin iniciar, nada se abre */
        proteccion_iniciar(&(proteccion_ganchos_t){ .nvs_estado = estado });
        s_falla_abrir = 0;
        if (c.pierde == 0) s_prot.val.bloqueo_fuga = false;
        if (c.pierde == 1) s_prot.bom.estado = BOM_PERMITIDA;
        if (c.pierde == 2) s_prot.corte.bloqueo = false;
        if (c.pierde == 3) s_prot.corte.solo_persona = false;
        ota_confirma_tarea_proteccion();
    }
    int64_t despierta = 0;
    const val_estado_t quieta = s_prot.val.estado;
    for (; s_ms <= c.hasta; s_ms += 10) {
        if (s_ms == c.reinicio) reiniciar();
        if (c.foto != NUNCA && s_ms >= c.foto && (s_ms < c.para || s_ms >= c.sigue)) {
            if (s_ms == 2000) for (unsigned i = 0; i < c.pulsos; i++) med_sumar(&s_mt, 1.0);
            if (s_ms == c.rearme) s_prot.val.bloqueo_fuga = false;
            if (s_ms == 1000) for (int i = 0; i < 8; i++) s_prot.clase[i] = i == c.rota ? -1 : i == 3 && c.rota == 10 ? -2 : SON_SECA;
            if (s_ms == 1000) { s_prot.vis_lector.estado = c.rota == 8 ? PVIS_FALLA : PVIS_OK; s_prot.vis_vref.estado = c.rota == 9 ? PVIS_FALLA : PVIS_OK; }
            s_prot.val.estado = s_ms >= c.mueve && s_ms < c.quieta ? (c.abre ? VAL_ABRIENDO : VAL_CERRANDO) : quieta;
            ota_confirma_tarea_latido(c.operativo != NUNCA && s_ms >= c.operativo && (s_ms < c.cae || s_ms >= c.vuelve));
            foto(&s_prot);
        }
        if (s_ms >= despierta) { ota_confirma_tarea_paso(); despierta = s_ms + ota_confirma_tarea_espera_ms(5000); }
    }
}
#define NORMAL (caso_t){ .foto = 10, .operativo = 20000, .reinicio = NUNCA, .rearme = NUNCA, .hasta = T + 400000, .pierde = NUNCA, .rota = NUNCA }

static prot_persistente_t guardado(bool fuga, bom_estado_t bomba, bool consumo, bool persona)
{
    return (prot_persistente_t){ .bloqueo_fuga = fuga, .cerrada_por = fuga ? VCP_FUGA : consumo ? VCP_CONSUMO : VCP_NINGUNO,
        .bomba = bomba, .motivo = bomba == BOM_CORTADA ? (consumo ? BMOT_CONSUMO : BMOT_SECO) : BMOT_NINGUNO,
        .consumo = { .bloqueo = consumo, .solo_persona = persona } };
}
static void nueva(const prot_persistente_t *p)
{
    memset(&s_ota, 0, sizeof s_ota);
    s_ota.corre = B; s_ota.hay_anterior = true;
    s_ota.estado[A] = ESP_OTA_IMG_VALID; s_ota.estado[B] = ESP_OTA_IMG_PENDING_VERIFY;
    s_claves = s_falla_lectura = s_falla_abrir = s_borradas = 0;
    memset(&s_mg, 0, sizeof s_mg);
    if (p) OK(nvs_escribir(*p), "no se guardó");                  /* lo escribe la protección de verdad */
    s_guardados_medidor = 0;
}
#define CONFIRMO() (s_ota.estado[B] == ESP_OTA_IMG_VALID && s_ota.corre == B && s_ota.marcas == 1 && !s_ota.vueltas && !s_reinicio_visto)
#define VOLVIO() (s_ota.corre == A && s_ota.estado[B] != ESP_OTA_IMG_VALID && !s_ota.marcas && s_reinicio_visto)
#define ENTRE(a, b) (s_ms >= (a) && s_ms <= (b))
#define AL_TOPE() ENTRE(T, T + 100)

int main(void)
{
    caso_t c;
    const prot_persistente_t todo = guardado(true, BOM_CORTADA, true, true), libre = guardado(false, BOM_PERMITIDA, false, false);

    /* la protección no termina de arrancar: vuelve atrás y no pisa el total del medidor con ceros. */
    s_mmux = 1;
    c = NORMAL; c.sin_proteccion = true; c.foto = NUNCA; nueva(&todo); arrancar(c);
    OK(VOLVIO() && AL_TOPE() && !s_guardados_medidor, "sin protección: %lld ms, medidor guardado %d veces", (long long)s_ms, s_guardados_medidor);

    nueva(NULL); arrancar(NORMAL); OK(CONFIRMO(), "nodo sin nada guardado");
    /* toda combinación guardada por la protección de verdad se reconoce y se confirma; si se pierde uno, no */
    for (int i = 0; i < 24; i++) {
        bool f = i & 1, k = i & 2, s = k && (i & 4); bom_estado_t b = (bom_estado_t)(i / 8);
        if (k && b == BOM_PERMITIDA) b = BOM_CORTADA;             /* así lo deja B17 */
        prot_persistente_t p = guardado(f, b, k, s);
        const bool habia[4] = { f, b != BOM_PERMITIDA, k, s };
        nueva(&p); arrancar(NORMAL); OK(CONFIRMO(), "combinación %d", i);
        for (int m = 0; m < 4; m++) {
            c = NORMAL; c.pierde = m; nueva(&p); arrancar(c);
            if (habia[m]) OK(VOLVIO() && AL_TOPE(), "combinación %d sin el bloqueo %d: %lld ms", i, m, (long long)s_ms);
            else OK(CONFIRMO(), "combinación %d: el bloqueo %d no estaba", i, m);
        }
    }

    /* tarde, nunca y al filo */
    c = NORMAL; c.operativo = T - 121000; nueva(&todo); arrancar(c); OK(CONFIRMO(), "OPERATIVO 121 s antes del tope");
    c = NORMAL; c.operativo = T - 119000; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE(), "OPERATIVO 119 s antes del tope");
    c = NORMAL; c.operativo = T + 500; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE(), "OPERATIVO tarde: %lld ms", (long long)s_ms);

    /* FR-MED-03: los pulsos sin guardar se guardan antes de volver; sin pulsos nuevos no hay nada que escribir */
    c = NORMAL; c.operativo = NUNCA; nueva(&todo); arrancar(c);
    OK(VOLVIO() && !s_guardados_medidor && s_mt.pulsos == s_mg.pulsos, "sin pulsos nuevos: %d escrituras", s_guardados_medidor);
    c.pulsos = 7; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE(), "nunca: %lld ms", (long long)s_ms);
    OK(s_guardados_medidor == 1 && s_mt.pulsos == 7, "FR-MED-03: el medidor se guardó %d veces antes de volver", s_guardados_medidor);
    memset(&s_mt, 0, sizeof s_mt);                                /* A arranca con la RAM limpia */
    arrancar(NORMAL);                                             /* A arranca después: ni confirma ni vuelve otra vez */
    OK(s_ota.corre == A && !s_reinicio_visto && !s_ota.marcas && s_ota.vueltas == 1, "bucle entre A y B");
    OK(s_mt.pulsos == 7, "A lee %lu pulsos, no 7", (unsigned long)s_mt.pulsos);
    prot_foto_t f; proteccion_foto(&f);
    OK(f.bloqueo_fuga && f.bloqueo_consumo && f.solo_persona && f.bom_estado == BOM_CORTADA, "A no conserva los bloqueos");

    /* 120 s seguidos en OPERATIVO con la protección en ciclo (OPERATIVO a los 20 s) */
    c = NORMAL; c.hasta = 139900; nueva(&todo); arrancar(c); OK(!s_ota.marcas, "confirma antes de los 120 s");
    c = NORMAL; c.hasta = 140200; nueva(&todo); arrancar(c); OK(CONFIRMO(), "no confirma a los 120 s");
    for (int red = 0; red < 2; red++) {                           /* se para la protección, o se cae la conexión */
        c = NORMAL; *(red ? &c.cae : &c.para) = 110000; int64_t *fin = red ? &c.vuelve : &c.sigue;
        *fin = 114000; c.hasta = 233900; nueva(&todo); arrancar(c); OK(!s_ota.marcas, "%d: tras 4 s no empieza de nuevo", red);
        c.hasta = 234200; nueva(&todo); arrancar(c); OK(CONFIRMO(), "%d: tras 4 s no confirma 120 s después", red);
        *fin = 112500; c.hasta = 140200; nueva(&todo); arrancar(c); OK(CONFIRMO(), "%d: un hueco de 2,5 s reinicia la cuenta", red);
        *fin = T * 2; c.hasta = T + 1000; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE(), "%d: parada a los 110 s", red);
    }

    /* salud: cada parte en falla, sola */
    for (int i = 0; i < 11; i++) { c = NORMAL; c.rota = i; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE(), "confirma con la parte %d en falla", i); }

    /* la vuelta atrás espera a la válvula, con tope de 5 min */
    c = NORMAL; c.operativo = NUNCA; c.mueve = T - 5000; c.quieta = T + 20000; nueva(&todo); arrancar(c);
    OK(VOLVIO() && ENTRE(T + 20000, T + 20100), "válvula en movimiento: %lld ms", (long long)s_ms);
    c.abre = true; nueva(&todo); arrancar(c); OK(VOLVIO() && ENTRE(T + 20000, T + 20100), "válvula abriendo: %lld ms", (long long)s_ms);
    c.quieta = T * 2; nueva(&todo); arrancar(c); OK(VOLVIO() && ENTRE(T + 300000, T + 300200), "válvula que no para: %lld ms", (long long)s_ms);
    c.operativo = T - 100000; c.quieta = T + 60000; nueva(&todo); arrancar(c); OK(VOLVIO() && ENTRE(T + 60000, T + 60100), "los 120 s cumplidos durante la espera confirman");

    /* reinicio a mitad: el bootloader vuelve a A, y A no cuenta ningún plazo */
    c = NORMAL; c.reinicio = 60000; nueva(&todo); arrancar(c); OK(VOLVIO() && !s_ota.vueltas, "reinicio a mitad");
    c = NORMAL; c.operativo = NUNCA; arrancar(c);
    OK(s_ota.corre == A && !s_reinicio_visto && !s_ota.marcas && !s_ota.vueltas, "A sin red tras el reinicio a mitad");
    c = NORMAL; c.reinicio = 200000; nueva(&todo); arrancar(c);   /* reinicio ya confirmada: sigue B */
    OK(s_ota.corre == B && s_ota.estado[B] == ESP_OTA_IMG_VALID && s_ota.marcas == 1, "reinicio después de confirmar");
    c = NORMAL; c.operativo = NUNCA; arrancar(c); OK(s_ota.corre == B && !s_reinicio_visto && !s_ota.vueltas, "B válida y sin red: vuelve atrás");
    s_ota.estado[B] = ESP_OTA_IMG_UNDEFINED; arrancar(c); OK(!s_reinicio_visto && !s_ota.vueltas, "grabada por cable y sin red: vuelve atrás");

    c = NORMAL; c.foto = NUNCA; nueva(NULL); arrancar(c); OK(VOLVIO() && AL_TOPE(), "la protección no da ni un paso");
    c = NORMAL; c.rearme = 5000; nueva(&todo); arrancar(c); OK(CONFIRMO(), "un rearme a mano a los 5 s estropea la imagen");

    /* NVS DAÑADA (FR-PER-04): se acepta si llega a OPERATIVO, con la bomba cortada, y no se borra nada */
    static const esp_err_t DANO[] = { ESP_ERR_NVS_NO_FREE_PAGES, ESP_ERR_FLASH_OP_FAIL, ESP_ERR_FLASH_OP_TIMEOUT };
    for (int i = 0; i < 3; i++) {
        c = NORMAL; c.nvs = DANO[i]; nueva(&todo); arrancar(c); OK(CONFIRMO() && !s_borradas && s_nvs_falla, "NVS dañada (%x): no se acepta", DANO[i]);
        c.operativo = NUNCA; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE() && !s_borradas, "NVS dañada (%x) y sin OPERATIVO", DANO[i]);
        c = NORMAL; c.nvs = DANO[i]; c.pierde = 1; nueva(&todo); arrancar(c); OK(VOLVIO(), "NVS dañada (%x) con la bomba PERMITIDA", DANO[i]);
    }
    /* NVS sana que esta imagen NO SABE LEER: vuelve atrás, no la borra, y A recupera los bloqueos */
    static const esp_err_t AJENA[] = { ESP_ERR_NVS_NEW_VERSION_FOUND, 0x101 /* sin memoria */, 0x1117 /* llaves */, -1 };
    for (int i = 0; i < 4; i++) {
        c = NORMAL; c.nvs = AJENA[i]; nueva(&todo); arrancar(c); OK(VOLVIO() && AL_TOPE() && !s_borradas, "NVS que no se entiende (%x)", AJENA[i]);
        arrancar(NORMAL); proteccion_foto(&f);
        OK(s_ota.corre == A && f.bloqueo_fuga && f.bloqueo_consumo && f.bom_estado == BOM_CORTADA, "A perdió los bloqueos (%x)", AJENA[i]);
    }
    /* con la imagen ya válida, la NVS que no se deja iniciar se borra como siempre */
    c = NORMAL; c.nvs = ESP_ERR_NVS_NEW_VERSION_FOUND; nueva(&todo); s_ota.estado[B] = ESP_OTA_IMG_VALID; arrancar(c);
    OK(!s_conservar && s_borradas == 1 && !s_reinicio_visto, "imagen válida: la NVS ya no se borra");

    /* la clave `estado`: otro formato, más larga, ilegible, perdida; y los fallos sueltos */
    nueva(&libre); OK(!strcmp(s_nvs[0].k, "estado"), "clave"); s_nvs[0].v[0] = 9; arrancar(NORMAL); OK(VOLVIO(), "`estado` de una versión que no se conoce");
    nueva(&libre); s_nvs[0].n = 12; arrancar(NORMAL); OK(VOLVIO(), "`estado` más largo de lo que se conoce");
    nueva(&libre); strcpy(s_nvs[0].k, "otra"); arrancar(NORMAL); OK(VOLVIO(), "`estado` perdido y las otras claves no");
    nueva(&libre); s_falla_lectura = 3; arrancar(NORMAL); OK(VOLVIO(), "`estado` ilegible");
    nueva(&libre); s_falla_abrir = 3; arrancar(NORMAL); OK(VOLVIO(), "NVS que no abre");
    nueva(&todo); s_falla_lectura = 2; arrancar(NORMAL); OK(CONFIRMO(), "dos fallos sueltos de lectura");
    nueva(&todo); s_falla_abrir = 2; arrancar(NORMAL); OK(CONFIRMO(), "dos fallos sueltos al abrir");

    /* otadata que no se deja escribir */
    nueva(&todo); s_ota.valida_falla = 1; arrancar(NORMAL);
    OK(s_ota.estado[B] == ESP_OTA_IMG_VALID && s_ota.marcas == 2 && !s_reinicio_visto, "un fallo al validar no se repite");
    nueva(&todo); s_ota.valida_falla = 99; arrancar(NORMAL);
    OK(s_ota.marcas == 3 && !s_reinicio_visto, "%d intentos de validar", s_ota.marcas);
    c = NORMAL; c.operativo = NUNCA;
    nueva(&todo); s_ota.vuelve_falla = 1; arrancar(c); OK(VOLVIO() && s_ota.vueltas == 1, "volver atrás por el bootloader");
    nueva(&todo); s_ota.hay_anterior = false; arrancar(c);
    OK(s_ota.vueltas == 1 && !s_reinicio_visto && s_ota.estado[B] == ESP_OTA_IMG_PENDING_VERIFY, "sin imagen anterior: %d intentos", s_ota.vueltas);

    printf("TC-OTA-A3: %s\n", fallos ? "FALLO" : "ok");
    return fallos != 0;
}
