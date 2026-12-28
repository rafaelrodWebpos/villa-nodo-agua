/* A-22 · TC-PUB-A5 · FR-IO-07: el enlace entre el núcleo y el publicador, `foto()` de main/proteccion_tarea.c de verdad.
 * También TC-IO-A10 (P54): la tarea de protección real, con una válvula, una NVS y un watchdog falsos. Lo que no se usa aborta. */
#include <math.h>
#include <setjmp.h>
#include <stdlib.h>
#include "../../main/proteccion_tarea.c"

static uint32_t s_t;                                    /* reloj falso, ms */
int64_t esp_timer_get_time(void) { return (int64_t)s_t * 1000; }
#pragma GCC diagnostic ignored "-Wunused-parameter"     /* solo los falsos de abajo */
#define NO(firma) firma { abort(); }
int g_wdt_altas, g_wdt_vueltas;
static jmp_buf s_salir;
static int s_ciclos = -1;
static bool s_bus_mudo;
bool es_hw_ads_leer(int k, int canal, int16_t *cuentas) { if (s_ciclos < 0) abort(); *cuentas = 0; return !s_bus_mudo; }
int xTaskDelayUntil(TickType_t *t, TickType_t n)
{
    if (s_ciclos < 0) abort();
    if (++s_ciclos == 3) longjmp(s_salir, 1);
    return 1;
}
TickType_t xTaskGetTickCount(void) { return 0; }

/* Planta de la tarea de protección real: válvula con sus finales, medidas cada 250 ms, watchdog de 30 s y NVS */
static struct { double pos, carrera_ms; bool trabada, casa_abierta; uint32_t cuelga, vuelve, hasta, abrir_ms, llegan_ms, ult_wdt, motor_ms; int vueltas_wdt, fallas_val, consumo; bool motor, bucle, pulsos;
                int p3; double por_pulso; int n_anormal; char anormal[100]; uint32_t rearme_ms; const char *resp; int n_resp;
                struct { char k[16]; char v[1100]; size_t n; } nvs[12]; int n_claves; bool nvs_rota; const char *rota; int ven_motor; int escr[12]; char orden_nvs[200]; uint32_t boton_ms, suelta_ms, cerro_ms;
                const char *lee_mal, *borra_mal; uint32_t abre_rw; int lee_veces, abre_mal, esperas, orden, n_falla; char falla[40]; bool mojada; } P;
enum { SALIO = 1, REINICIO };
es_hw_digitales_t es_hw_digitales(void)
{
    if (!P.bucle) abort();
    return (es_hw_digitales_t){ .fin_abierta = !P.trabada && P.pos >= 1, .fin_cerrada = !P.trabada && P.pos <= 0, .flotador_agua = true, .red_presente = true, .boton = s_t >= P.boton_ms && s_t < P.suelta_ms,
                                .medidor = P.pulsos && (P.por_pulso ? s_t % 1000 < 500 : s_t % 10000 < 5000) };
}
void es_hw_salidas(bool in1, bool in2, bool rele, bool led_verde, bool led_rojo, bool zumbador)
{
    if (!P.bucle) abort();
    P.motor = in1 || in2;
    if (P.motor) P.motor_ms += 10;
    if (in1 && !P.trabada) P.pos = P.pos < 10 / P.carrera_ms ? 0 : P.pos - 10 / P.carrera_ms;
    if (in2 && !P.trabada) P.pos = P.pos > 1 - 10 / P.carrera_ms ? 1 : P.pos + 10 / P.carrera_ms;
}
void vTaskDelayUntil(TickType_t *t, TickType_t n)
{
    if (!P.bucle) abort();
    if (g_wdt_vueltas != P.vueltas_wdt) { P.vueltas_wdt = g_wdt_vueltas; P.ult_wdt = s_t; }
    s_t += 10;
    if (P.llegan_ms && s_t == P.llegan_ms) s_prot.cfg.casa_cerrada = false;
    if (P.cerro_ms && s_t == P.cerro_ms) s_cerro = true;
    if (s_t - P.ult_wdt >= 30000) longjmp(s_salir, REINICIO);
    if (s_t >= P.hasta) longjmp(s_salir, SALIO);
    if (s_t % 250 == 0 && (s_t < P.cuelga || s_t >= P.vuelve)) {
        const float V[12] = { P.mojada ? 0.6f : 1.65f, 1.65f, 1.65f, 1.65f, 1.65f, 1.65f, 1.65f, 1.65f, 1.8f, 1.5f, 2.2f, 3.3f };
        es_ads_t a[ES_N_ADS] = { 0 };
        for (int k = 0; k < ES_N_ADS; k++) { a[k].ok = a[k].fresca = true; memcpy(a[k].v, &V[k * ES_ADS_CANALES], sizeof a[k].v); }
        dejar_medidas(a, true);
        s_vueltas_med = s_vueltas_med + 1;
    }
}
esp_err_t nvs_open(const char *e, int m, nvs_handle_t *h)
{
    *h = !strcmp(e, NVS_ESPACIO);
    if (*h && m == NVS_READONLY && P.abre_mal) { P.abre_mal--; return -1; }     /* las próximas `abre_mal` veces */
    if (*h && m == NVS_READWRITE && s_t < P.abre_rw) return -1;                 /* hasta ese instante */
    if (*h && m == NVS_READONLY && !P.n_claves) return ESP_ERR_NVS_NOT_FOUND;   /* nodo nuevo: el espacio no existe */
    return ESP_OK;
}
esp_err_t nvs_get_blob(nvs_handle_t h, const char *k, void *v, size_t *n)
{
    for (int i = 0; h && i < P.n_claves; i++) if (!strcmp(P.nvs[i].k, k)) {
        if (*n < P.nvs[i].n) return -1;
        if (P.lee_mal && P.lee_veces && !strcmp(P.lee_mal, k)) { P.lee_veces--; return -1; }
        memcpy(v, P.nvs[i].v, P.nvs[i].n); *n = P.nvs[i].n;
        return ESP_OK;
    }
    return ESP_ERR_NVS_NOT_FOUND;
}
esp_err_t nvs_set_blob(nvs_handle_t h, const char *k, const void *v, size_t n)
{
    if (!h) return ESP_OK;
    P.ven_motor += P.motor && !strcmp(k, NVS_CLAVE_VENTANA);
    if (P.nvs_rota || (P.rota && !strcmp(P.rota, k))) return -1;
    if (n > sizeof P.nvs[0].v || strlen(k) > 15) abort();       /* la NVS no admite claves de más de 15 letras */
    int i = 0; while (i < P.n_claves && strcmp(P.nvs[i].k, k)) i++;
    if (i == P.n_claves) { if (++P.n_claves > 12) abort(); strcpy(P.nvs[i].k, k); }
    memcpy(P.nvs[i].v, v, n); P.nvs[i].n = n; P.escr[i]++;
    if (strlen(P.orden_nvs) < 180) { strcat(P.orden_nvs, k); strcat(P.orden_nvs, " "); }
    return ESP_OK;
}
esp_err_t nvs_get_u8(nvs_handle_t h, const char *k, uint8_t *v) { size_t n = 1; return nvs_get_blob(h, k, v, &n); }
esp_err_t nvs_set_u8(nvs_handle_t h, const char *k, uint8_t v) { return nvs_set_blob(h, k, &v, 1); }
esp_err_t nvs_erase_key(nvs_handle_t h, const char *k)
{
    if (!h) abort();
    if (P.nvs_rota || (P.borra_mal && !strcmp(P.borra_mal, k))) return -1;
    for (int i = 0; i < P.n_claves; i++) if (!strcmp(P.nvs[i].k, k)) { P.n_claves--; P.nvs[i] = P.nvs[P.n_claves]; P.escr[i] = P.escr[P.n_claves]; P.escr[P.n_claves] = 0; return ESP_OK; }
    return ESP_ERR_NVS_NOT_FOUND;
}
esp_err_t nvs_commit(nvs_handle_t h) { return ESP_OK; }
void nvs_close(nvs_handle_t h) { }
int xQueueReceive(QueueHandle_t q, void *d, TickType_t t)
{
    if (P.rearme_ms && s_t == P.rearme_ms) { *(int *)d = PORD_REARMAR_CONSUMO; return pdTRUE; }
    if (!P.abrir_ms || s_t != P.abrir_ms) return 0;
    *(int *)d = P.orden ? P.orden : PORD_ABRIR;
    return pdTRUE;
}
static bool s_cola_llena;
static int s_puestos;                                    /* tamaño pedido para la cola de eventos */
int xQueueSend(QueueHandle_t q, const void *d, TickType_t t)
{
    if (q == s_q_resp) { P.resp = ((const prot_resp_t *)d)->rechazo; P.n_resp += ((const prot_resp_t *)d)->medidor; }
    if (q != s_q_med) return 1;
    if (s_cola_llena) return 0;
    if (!strcmp(((const cev_t *)d)->tipo, "consumo_anormal")) { P.n_anormal++; strcpy(P.anormal, ((const cev_t *)d)->extra); }
    const char *x = ((const cev_t *)d)->tipo;
    if (!strcmp(x, "falla_nvs")) { P.n_falla++; strcpy(P.falla, ((const cev_t *)d)->extra); }
    P.fallas_val += !strcmp(x, "falla_valvula"); P.consumo += !strcmp(x, "consumo_casa_cerrada");
    return 1;
}
static bool s_por_wdt;
esp_reset_reason_t esp_reset_reason(void) { return s_por_wdt ? ESP_RST_TASK_WDT : ESP_RST_POWERON; }
void es_hw_i2c_iniciar(char *ack, int cap) { ack[0] = 0; }
NO(bool es_hw_pinza_iniciar(void))
NO(bool es_hw_pinza_muestras(int16_t *mv, int n))
void vTaskDelay(TickType_t t) { if (P.bucle && s_t) abort(); P.esperas += (int)(t * 1000 / configTICK_RATE_HZ); }   /* solo al arrancar */
int xTaskCreate(void (*f)(void *), const char *n, int pila, void *arg, int prio, void *h) { return 1; }
QueueHandle_t xQueueCreate(int n, size_t tam) { static char c[3]; static int i; if (tam == sizeof(cev_t)) s_puestos = n; return &c[i++ % 3]; }

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

/* Un arranque de la tarea de protección de verdad, hasta `hasta` o hasta que salte el watchdog. true = reinicio */
static bool arranque(bool por_wdt, uint32_t cuelga, uint32_t vuelve, uint32_t hasta)
{
    s_t = 0; P.ult_wdt = 0; P.cuelga = cuelga; P.vuelve = vuelve; P.hasta = hasta; P.bucle = true;
    memset(&s_med, 0, sizeof s_med); s_vueltas_med = 0;
    memset(&s_mc, 0, sizeof s_mc); memset(&s_mp, 0, sizeof s_mp);
    proteccion_ganchos_t g = s_g; s_por_wdt = por_wdt;
    s_nvs_pend = false; s_nvs_falla = false;
    proteccion_iniciar(&g);                                    /* el de verdad; después, la configuración de la prueba */
    prot_config_t c; prot_config_fabrica(&c);
    c.casa_cerrada = !P.casa_abierta; if (P.p3) c.t_carrera_max_s = (uint32_t)P.p3;
    const bool d0 = s_dudoso_nvs; const uint8_t c0 = s_cierre_nvs;
    prot_persistente_t n = nvs_leer();
    s_dudoso_nvs = d0; s_cierre_nvs = c0;                      /* lo que sabe proteccion_iniciar(), que en el nodo es la única lectura */
    if (P.por_pulso) { c.cisterna_gal_por_cm = 0.01;   /* sin margen que cuente */ s_mcfg.galones_por_pulso = P.por_pulso; }
    prot_iniciar(&s_prot, &c, &n, 0);
    corte_leer(0);
    s_cor_gal = 0; s_cor_permitido = false;
    int r = setjmp(s_salir);
    if (!r) tarea_proteccion(NULL);
    P.bucle = false; P.motor = false;
    return r == REINICIO;
}
static void planta(double carrera_s, int p3) { memset(&P, 0, sizeof P); P.pos = 1; P.carrera_ms = carrera_s * 1000; P.p3 = p3; memset(&s_vigia_rtc, 0xa5, sizeof s_vigia_rtc); }

#define NUNCA 0xffffffffu
/* TC-IO-A10 (P54): el reinicio por la tarea de medidas no corta el cierre, y la cuenta de reinicios frena el bucle */
static void reinicio_por_medidas(void)
{
    static const struct { double carrera; int p3; } C[] = { { 3, 0 }, { 20, 0 }, { 26, 0 }, { 29, 0 }, { 46, 60 }, { 58, 60 }, { 115, 120 } };
    for (unsigned i = 0; i < sizeof C / sizeof *C; i++) {      /* un solo cuelgue: cierra entero, y después se reinicia */
        planta(C[i].carrera, C[i].p3);
        OK(arranque(false, 10000, NUNCA, 300000), "carrera %g: no se reinicia", C[i].carrera);
        uint32_t fin = 15000 + (uint32_t)(C[i].carrera * 1000);
        OK(P.pos <= 0 && s_t >= fin + 29000 && s_t <= fin + 31000, "carrera %g: queda en %.2f, reinicio a los %u ms", C[i].carrera, P.pos, s_t);
        OK(!arranque(true, NUNCA, NUNCA, 120000) && s_prot.val.estado == VAL_CERRADA && !P.fallas_val, "carrera %g: tras el reinicio, %s", C[i].carrera, val_nombre_estado(s_prot.val.estado));
        OK(s_prot.val.cerrada_por == VCP_SONDAS && s_vigia_rtc.reinicios == 0, "causa %d, cuenta %u", s_prot.val.cerrada_por, s_vigia_rtc.reinicios);
    }
    planta(3, 0); P.casa_abierta = true;                       /* sin motor: 5 s de cuelgue y 30 s de watchdog */
    OK(arranque(false, 10000, NUNCA, 300000) && s_t >= 44000 && s_t <= 46000 && !P.motor_ms, "casa abierta: %u ms", s_t);
    planta(26, 0); P.casa_abierta = true; P.pos = 0; P.abrir_ms = 30000;   /* una apertura en plena cuenta atrás tampoco se corta */
    OK(arranque(false, 10000, NUNCA, 300000) && P.pos >= 1 && s_t >= 85000 && s_t <= 87000, "apertura: queda en %.2f, reinicio a los %u ms", P.pos, s_t);
    volatile bool bloquear = true;                             /* E13 wdt-test: con todo bien, deja de alimentar */
    planta(3, 0); s_g.wdt_bloquear = &bloquear;
    OK(arranque(false, NUNCA, NUNCA, 60000) && s_t <= 30010, "wdt_bloquear no para el watchdog: %u ms", s_t);
    s_g.wdt_bloquear = NULL;
    planta(3, 0);                                              /* vuelve antes de los 30 s: no hay reinicio ni cuenta */
    OK(!arranque(false, 10000, 40000, 300000) && !s_vigia_rtc.pedido && !s_vigia_rtc.reinicios, "se reinicia aunque volvió");
    /* cuelgue en cada arranque y válvula trabada, 4 h: cierre y un reintento por arranque */
    planta(3, 0); P.trabada = true;
    uint64_t total = 0; int n = 0; bool wdt = false;
    while (total < 4 * 3600000ull) { wdt = arranque(wdt, 1000, NUNCA, 3600000); OK(wdt, "deja de reiniciarse"); total += s_t; n++; if (n <= 4) OK(P.fallas_val == 2 * n, "arranque %d: %d falla_valvula", n, P.fallas_val);
        if (n == 3) OK(total < 300000, "los 3 primeros no son rápidos: %u", (unsigned)total);
        if (n > 3) OK(s_t >= 630000 && s_t <= 640000, "arranque %d: %u ms", n, s_t); }
    OK(P.motor_ms < total / 9 && P.fallas_val == 2 * n, "motor %u ms de %u, %d fallas en %d arranques", P.motor_ms, (unsigned)total, P.fallas_val, n);
    planta(3, 0); P.casa_abierta = true; wdt = false;          /* casa abierta: tras los 3 rápidos, uno cada 2 min */
    for (n = 1; n <= 8; n++) { wdt = arranque(wdt, 1000, NUNCA, 3600000); OK(wdt && (n <= 3 ? s_t < 40000 : s_t >= 150000 && s_t <= 152000), "casa abierta, arranque %d: %u ms", n, s_t); }
    OK(!P.motor_ms, "casa abierta: mueve el motor");
    planta(3, 0); P.llegan_ms = 300000; s_vigia_rtc = (vigia_rtc_t){ 0x56494731u, 3, 0 };   /* llega gente a mitad de la espera de 10 min */
    OK(arranque(true, 1000, NUNCA, 3600000) && s_t >= 329000 && s_t <= 331000, "de cerrada a abierta en la espera: %u ms", s_t);
    P.llegan_ms = 0;
    arranque(true, 70000, NUNCA, 75000); OK(!s_vigia_rtc.reinicios, "60 s sanos no borran la cuenta");
    s_vigia_rtc.reinicios = 3; arranque(true, 50000, NUNCA, 75000); OK(s_vigia_rtc.reinicios == 3, "50 s sanos la borran");
    s_vigia_rtc.reinicios = 3; arranque(true, 50000, 57000, 75000); OK(s_vigia_rtc.reinicios == 3, "un cuelgue en medio no empieza de nuevo los 60 s");
    memset(&s_vigia_rtc, 0xa5, sizeof s_vigia_rtc); arranque(true, 1000, NUNCA, 2000); OK(!s_vigia_rtc.reinicios, "cuenta la basura de la RAM");
    s_vigia_rtc.reinicios = 3; arranque(false, 1000, NUNCA, 2000); OK(!s_vigia_rtc.reinicios, "otra causa de reinicio no borra la cuenta");
    s_vigia_rtc.reinicios = 2; s_vigia_rtc.pedido = 0; arranque(true, 1000, NUNCA, 2000); OK(s_vigia_rtc.reinicios == 2, "cuenta un task_wdt ajeno");
    /* el reloj de ms se desborda */
    vigia_rtc_t r = { 0 }; vigia_t v; vigia_iniciar(&v, &r, false, 0xfffff000u);
    OK(vigia_paso(&v, 0xfffff000u, 1, true, true) && vigia_paso(&v, 0xfffff000u + 4990, 1, true, true) && !vigia_paso(&v, 0xfffff000u + 5000, 1, true, true) &&
       vigia_paso(&v, 0xfffff000u + 5010, 1, false, true) && vigia_paso(&v, 0xfffff000u + 5020, 2, true, true), "desborde");
    /* con las medidas colgadas, el medidor sigue avisando del consumo con la casa cerrada */
    planta(3, 0); P.pulsos = true; s_vigia_rtc = (vigia_rtc_t){ 0x56494731u, 3, 0 };
    arranque(true, 1000, NUNCA, 120000); OK(P.consumo >= 1, "sin aviso de consumo: %d", P.consumo);
}

/* A-38 · TC-MED-C-tarea: el corte de punta a punta en la tarea de verdad, con la NVS por claves (FR-MED-11/15/16/17) */
static const char *nvs_de(const char *k) { for (int i = 0; i < P.n_claves; i++) if (!strcmp(P.nvs[i].k, k)) return P.nvs[i].v; return NULL; }
static int escrituras(const char *k) { for (int i = 0; i < P.n_claves; i++) if (!strcmp(P.nvs[i].k, k)) return P.escr[i]; return 0; }
static void casa(double gal) { planta(3, 0); P.pulsos = true; P.por_pulso = gal; config_modo_recibido(); }
static double gal_de(const cor_ventana_nvs_t *v) { double g = 0; for (int i = 0; v && i < v->n; i++) g += v->tr[i].gal; return g; }
static double gal_vivos(void) { double g = 0; for (int i = 0; i < s_prot.corte.n; i++) g += s_prot.corte.tr[i].gal; return g; }
static int s_portales; static double s_gal_portal, s_gal_nvs;
static void al_portal(void) { s_portales++; s_gal_portal = gal_vivos(); s_gal_nvs = gal_de((const cor_ventana_nvs_t *)nvs_de(NVS_CLAVE_VENTANA)); }
/* Lo que la tarea hace alrededor del corte: al arrancar, al volver al portal y con lo que llega por la red */
static void corte_alrededor(void)
{
    /* proteccion_iniciar(), tal cual, recupera la ventana y lo que falta de las 24 h (FR-MED-15/16) */
    casa(0.25); arranque(false, NUNCA, NUNCA, 125000);
    s_prot.corte.gracia = true; s_prot.corte.gracia_fin_s = seg() + 5000; corte_guardar(seg(), true);
    double antes = gal_vivos(); OK(antes > 25, "precondición: %.1f gal", antes);
    memset(&s_prot, 0, sizeof s_prot); s_t = 7000; P.bucle = true;
    proteccion_ganchos_t g = s_g; proteccion_iniciar(&g); P.bucle = false;
    OK(fabs(gal_vivos() - antes) < 0.01, "al arrancar: %.1f gal de %.1f", gal_vivos(), antes);
    OK(s_prot.corte.gracia && s_prot.corte.gracia_fin_s == 7 + 5000, "al arrancar: faltan %d s de las 24 h", (int)(s_prot.corte.gracia_fin_s - 7));
    /* la casa que se cierra a los 30 s pone la cuenta en cero: 51 gal desde ahí, no desde el arranque */
    casa(1); P.cerro_ms = 30000; arranque(false, NUNCA, NUNCA, 75000); OK(!s_prot.corte.bloqueo, "cerrar la casa no puso la cuenta en cero");
    casa(1); P.cerro_ms = 30000; arranque(false, NUNCA, NUNCA, 90000); OK(s_prot.corte.bloqueo, "tras cerrar la casa no corta");
    /* de vuelta al portal, la ventana queda guardada al día antes de reiniciar (FR-LOC-06) */
    casa(0.25); s_portales = 0; P.boton_ms = 40000; P.suelta_ms = 51000; s_g.reentrada_portal = al_portal; arranque(false, NUNCA, NUNCA, 53000); s_g.reentrada_portal = NULL;
    OK(s_portales == 1 && s_gal_portal > 10 && fabs(s_gal_portal - s_gal_nvs) < 0.01, "portal: %d veces, %.1f gal, %.1f en la NVS", s_portales, s_gal_portal, s_gal_nvs);
    /* un rearme a distancia antes de las primeras medidas no se atiende ni gasta el de las 24 h (FR-MED-15) */
    casa(1); arranque(false, NUNCA, NUNCA, 60000); P.pulsos = false; P.n_resp = 0; P.rearme_ms = 20; arranque(false, NUNCA, NUNCA, 8000);
    OK(s_prot.corte.bloqueo && !cor_marcas(&s_prot.corte).remoto && !((const prot_remoto_nvs_t *)nvs_de(NVS_CLAVE_REARME))->remoto, "un rearme al arrancar quedó como hecho");
}
static void corte_en_la_tarea(void)
{
    casa(1);                                                   /* 1 gal por segundo: el 51 llega a los 51 s */
    OK(!arranque(false, NUNCA, NUNCA, 49900) && !s_prot.corte.bloqueo && P.pos >= 1 && s_prot.corte.modo_recibido, "corta antes de 50 gal, o no llegó el modo");
    OK(escrituras(NVS_CLAVE_CONSUMO) == 1 && ((const prot_consumo_nvs_t *)nvs_de(NVS_CLAVE_CONSUMO))->modo == 1, "modo_casa_recibido sin guardar");
    casa(1); arranque(false, NUNCA, NUNCA, 53500);
    OK(s_prot.corte.bloqueo && s_prot.val.cerrada_por == VCP_CONSUMO && P.motor_ms > 0 && P.n_anormal == 1, "no corta: %d eventos", P.n_anormal);
    OK(!strcmp(P.anormal, "\"motivo\":\"corte\",\"gal\":51.0,\"ventana_min\":120,\"fuente\":\"medidor\""), "%s", P.anormal);
    prot_foto_t f; proteccion_foto(&f);
    OK(f.bloqueo_consumo && !f.solo_persona && f.modo_recibido && f.corte == COR_ACTIVO && f.cerrada_por == VCP_CONSUMO && f.bom_motivo == BMOT_CONSUMO, "la foto del corte");
    const char *o = strstr(P.orden_nvs, "estado cierre rearme_rem consumo "); OK(o && nvs_de("estado")[2] == VCP_ORDEN && nvs_de("estado")[4] == BMOT_ORDEN, "orden en la NVS: %s", P.orden_nvs);
    arranque(false, NUNCA, NUNCA, 10000);                      /* reinicio con el cierre a medias: lo termina, y nada reabre */
    OK(P.pos <= 0 && s_prot.val.estado == VAL_CERRADA && s_prot.corte.bloqueo && s_prot.bom.motivo == BMOT_CONSUMO && P.n_anormal == 1, "tras el reinicio");
    /* a distancia con la NVS del rearme rota: ocupado y la marca sigue; sana: se borra, y un reinicio no la devuelve */
    P.pulsos = false; P.rota = NVS_CLAVE_REARME; P.rearme_ms = 5000; arranque(false, NUNCA, NUNCA, 8000);
    OK(P.n_resp == 1 && P.resp && !strcmp(P.resp, "ocupado") && s_prot.corte.bloqueo, "NVS rota: %s", P.resp ? P.resp : "ok");
    P.rota = NULL; P.orden_nvs[0] = 0; arranque(false, NUNCA, NUNCA, 8000);
    OK(P.n_resp == 2 && !P.resp && !s_prot.corte.bloqueo && strstr(P.orden_nvs, "rearme_rem estado cierre rearme_rem consumo "), "rearme: %s, %s", P.resp ? P.resp : "ok", P.orden_nvs);
    P.rearme_ms = 0; P.motor_ms = 0; arranque(false, NUNCA, NUNCA, 8000);
    OK(!s_prot.corte.bloqueo && cor_marcas(&s_prot.corte).remoto && P.pos <= 0 && !P.motor_ms && s_prot.bom.estado == BOM_CORTADA, "el rearme no quedó guardado, o movió algo");
    int e0 = escrituras(NVS_CLAVE_REARME); P.rearme_ms = 5000; arranque(false, NUNCA, NUNCA, 8000); OK(P.resp && !strcmp(P.resp, "estado") && escrituras(NVS_CLAVE_REARME) == e0, "sin marca: %s", P.resp ? P.resp : "ok");
    /* la ventana sobrevive al reinicio: 30 gal guardados, 18 más no llegan, y 25 más sí (solos, no llegarían) */
    casa(0.25); arranque(false, NUNCA, NUNCA, 125000);
    int v1 = escrituras(NVS_CLAVE_VENTANA); OK(v1 >= 2 && v1 <= 4, "ventana escrita %d veces en 2 min", v1);
    arranque(false, NUNCA, NUNCA, 75000); OK(!s_prot.corte.bloqueo, "corta con menos de 50");
    arranque(false, NUNCA, NUNCA, 100000); OK(s_prot.corte.bloqueo, "la ventana se perdió al reiniciar");
    casa(0.25); P.rota = NVS_CLAVE_VENTANA; arranque(false, NUNCA, NUNCA, 210000); OK(s_prot.corte.bloqueo, "sin poder guardar la ventana no corta");
    casa(0.86); arranque(false, NUNCA, NUNCA, 66000);          /* corta a los 59 s: el guardado de los 60 s espera a que pare el motor */
    OK(s_prot.corte.bloqueo && P.pos <= 0 && !P.ven_motor && escrituras(NVS_CLAVE_VENTANA) == 2, "la ventana con el motor en marcha: %d, %d", P.ven_motor, escrituras(NVS_CLAVE_VENTANA));
    /* sin gasto no se escribe la ventana */
    casa(1); P.pulsos = false; arranque(false, NUNCA, NUNCA, 1800000); OK(escrituras(NVS_CLAVE_VENTANA) <= 1, "ventana escrita %d veces sin gasto", escrituras(NVS_CLAVE_VENTANA));
    int v0 = escrituras(NVS_CLAVE_VENTANA); for (int i = 0; i < 5; i++) arranque(false, NUNCA, NUNCA, 90000);
    OK(escrituras(NVS_CLAVE_VENTANA) - v0 <= 5, "sin gasto, más de una escritura de la ventana por arranque: %d", escrituras(NVS_CLAVE_VENTANA) - v0);
    /* NVS que no escribe nada: cierra y corta igual; al volver, se guarda en ≤ 60 s */
    casa(1); P.nvs_rota = true; arranque(false, NUNCA, NUNCA, 60000);
    OK(P.pos <= 0 && s_prot.corte.bloqueo && s_prot.bom.estado == BOM_CORTADA && !P.n_claves, "con la NVS rota");
    P.nvs_rota = false; int r = setjmp(s_salir); P.bucle = true; P.hasta = s_t + 62000; if (!r) tarea_proteccion(NULL); P.bucle = false;
    OK(nvs_de(NVS_CLAVE_CONSUMO) && nvs_de(NVS_CLAVE_CONSUMO)[1] == 1 && nvs_de("estado"), "no reintenta guardar el corte");
    /* un periodo permitido no cuenta; al nodo que se actualiza (sin la clave) le falta el modo y solo avisa */
    casa(1); int hasta; memset(&s_periodo, 0, sizeof s_periodo); s_t = 0; medidor_permitir(1, &hasta); arranque(false, NUNCA, NUNCA, 110000); OK(!s_prot.corte.bloqueo && !P.n_anormal, "corta en un periodo permitido");
    memset(&s_periodo, 0, sizeof s_periodo);
    planta(3, 0); P.pulsos = true; P.por_pulso = 1; arranque(false, NUNCA, NUNCA, 60000);
    OK(!s_prot.corte.bloqueo && P.pos >= 1 && P.n_anormal == 1 && strstr(P.anormal, "solo_aviso") && s_foto.corte == COR_SIN_MODO, "nodo que se actualiza: %s", P.anormal);
    /* clave de la marca ilegible: marca puesta y solo en persona */
    casa(1); P.n_claves = 1; strcpy(P.nvs[0].k, NVS_CLAVE_CONSUMO); P.nvs[0].v[0] = 1;   /* más corta o más larga, aunque lo que trae valga */
    for (int k = 0; k < 2; k++) {
        P.n_claves = 1; P.nvs[0].n = k ? 200 : 3; arranque(false, NUNCA, NUNCA, 3000);
        OK(s_prot.corte.bloqueo && s_prot.corte.solo_persona && s_prot.bom.estado == BOM_CORTADA, "clave dañada %d", k);
        P.nvs[0].v[0] = 1; P.nvs[0].v[1] = 0;
    }
    /* se corta la luz justo después de guardar el rearme: cuenta como hecho, con la marca puesta */
    casa(1); arranque(false, NUNCA, NUNCA, 60000); P.pulsos = false; P.rota = "estado"; P.rearme_ms = 5000; arranque(false, NUNCA, NUNCA, 8000);
    OK(((const prot_remoto_nvs_t *)nvs_de(NVS_CLAVE_REARME))->remoto == 1 && nvs_de(NVS_CLAVE_CONSUMO)[1] == 1, "el rearme no se guardó antes que la marca");
    /* un cierre de la casa pone la cuenta en cero una sola vez */
    casa(1); s_cerro = true; arranque(false, NUNCA, NUNCA, 60000); OK(s_prot.corte.bloqueo, "casa_cerrada sigue poniendo la cuenta en cero");
    /* false y true antes de que la tarea lo vea: la cuenta empieza en cero */
    cfg_t c; cfg_fabrica(&c); s_cerro = false; c.v[CFG_CASA_CERRADA] = 1; config_guardar_y_aplicar(&c); OK(!s_cerro, "repetir true cuenta como cierre");
    c.v[CFG_CASA_CERRADA] = 0; config_guardar_y_aplicar(&c); OK(!s_cerro, "abrir cuenta como cierre"); c.v[CFG_CASA_CERRADA] = 1; config_guardar_y_aplicar(&c); OK(s_cerro, "se pierde un false → true");
    s_cfg_nueva = s_cerro = false;
    prot_config_t pc; prot_config_fabrica(&pc); c.v[CFG_CONSUMO_CORTE_GAL] = 77; c.v[CFG_CONSUMO_CORTE_VENTANA_MIN] = 33; c.v[CFG_CISTERNA_GAL_POR_CM] = 4.5; cfg_a_prot(&c, &pc);
    OK(pc.corte_gal == 77 && pc.corte_ventana_s == 33 * 60 && pc.cisterna_gal_por_cm == 4.5, "parámetros del corte");
}

/* TC-PER-A6: `estado` existe y no se puede leer o no se entiende (decisión del propietario del 27-dic) */
static void nvs_pon(const char *k, const void *v, size_t n) { nvs_set_blob(1, k, v, n); for (int i = 0; i < P.n_claves; i++) if (!strcmp(P.nvs[i].k, k)) P.escr[i] = 0; }
static const uint8_t SANO[7] = { 2 }, CON_FUGA[7] = { 2, 1, VCP_FUGA };
static void casa_con(const void *estado, size_t n, double pos) { planta(3, 0); P.casa_abierta = true; P.pos = pos; if (estado) nvs_pon("estado", estado, n); }
static bool corre(uint32_t ms) { P.motor_ms = 0; P.n_falla = 0; P.falla[0] = 0; P.esperas = 0; return arranque(false, NUNCA, NUNCA, ms); }
static void sigue(uint32_t ms) { P.hasta = s_t + ms; P.bucle = true; if (!setjmp(s_salir)) tarea_proteccion(NULL); P.bucle = false; P.motor = false; }
static bool quieto(void) { return s_prot.dudoso && !P.motor_ms && s_prot.bom.estado == BOM_CORTADA && P.n_falla == 1 && !strcmp(P.falla, "\"motivo\":\"ilegible\""); }
static void boton(uint32_t a, uint32_t b) { P.boton_ms = a; P.suelta_ms = b; }
#define SI_ESTA(k) (nvs_de(k) != NULL)
static void estado_ilegible(void)
{
    static const struct { const char *que; uint8_t b[9]; size_t n; const char *mal, *otra; } K[] = {
        { "error de lectura", { 2 }, 7, "estado", NULL }, { "corto", { 2 }, 5, NULL, NULL }, { "largo", { 2 }, 9, NULL, NULL },
        { "versión 3", { 3 }, 7, NULL, NULL }, { "versión 0", { 0 }, 7, NULL, NULL }, { "v2 con tamaño de v1", { 2 }, 6, NULL, NULL }, { "v1 con tamaño de v2", { 1 }, 7, NULL, NULL },
        { "bloqueo 2", { 2, 2 }, 7, NULL, NULL }, { "cerrada_por 99", { 2, 0, 99 }, 7, NULL, NULL }, { "bomba 9", { 2, 0, 0, 9 }, 7, NULL, NULL },
        { "motivo 99", { 2, 0, 0, 0, 99 }, 7, NULL, NULL }, { "cortes 200", { 2, 0, 0, 0, 0, 200 }, 7, NULL, NULL }, { "rearme 7", { 2, 0, 0, 0, 0, 0, 7 }, 7, NULL, NULL },
        { "falta, y está cierre", { 0 }, 0, NULL, "cierre" }, { "falta, y está consumo", { 0 }, 0, NULL, "consumo" }, { "falta, y está rearme_rem", { 0 }, 0, NULL, "rearme_rem" },
        { "marca de un arranque anterior", { 2 }, 7, NULL, "dudoso" }, { "marca que no se lee", { 2 }, 7, "dudoso", "dudoso" } };
    static const uint8_t OTRA[4] = { 0 }, CONSUMO0[4] = { 1, 0, 0, 0 }, REARME0[3] = { 1, 0, 0 };
    for (unsigned i = 0; i < sizeof K / sizeof *K; i++) for (int ab = 0; ab < 2; ab++) {
        casa_con(K[i].n ? K[i].b : NULL, K[i].n, ab);
        if (K[i].otra) { const bool c = !strcmp(K[i].otra, "consumo"), r = !strcmp(K[i].otra, "rearme_rem"); nvs_pon(K[i].otra, c ? CONSUMO0 : r ? REARME0 : OTRA, c ? sizeof(prot_consumo_nvs_t) : r ? sizeof(prot_remoto_nvs_t) : 1); }
        P.lee_mal = K[i].mal; P.lee_veces = -1; P.abrir_ms = 9000;
        for (int v = 0; v < 3; v++) {                          /* arranques seguidos: lo mismo, y avisa en cada uno */
            corre(15000);
            OK(quieto() && P.pos == ab && s_nvs_falla, "%s, abierta %d, arranque %d: dudoso %d, motor %u ms, bomba %d, %d avisos %s", K[i].que, ab, v, s_prot.dudoso, P.motor_ms, s_prot.bom.estado, P.n_falla, P.falla);
            OK(!escrituras("estado") && SI_ESTA("estado") == (K[i].n > 0) && (!K[i].n || !memcmp(nvs_de("estado"), K[i].b, K[i].n)), "%s: `estado` pisado", K[i].que);
            OK((!SI_ESTA("consumo") || !escrituras("consumo")) && (!SI_ESTA("rearme_rem") || !escrituras("rearme_rem")) && SI_ESTA("dudoso"), "%s: otras claves pisadas, o sin la marca", K[i].que);
            OK(P.esperas <= 2 * 500, "%s: espera %d ms al arrancar", K[i].que, P.esperas);
        }
        P.abrir_ms = 0; boton(5000, 9000); corre(15000);       /* en persona */
        OK(!s_prot.dudoso && P.pos >= 1 && s_prot.bom.estado == BOM_PERMITIDA && SI_ESTA("estado") && nvs_de("estado")[0] == 2 && !SI_ESTA("dudoso"), "%s: la pulsación larga no lo deja sano", K[i].que);
        boton(0, 0); P.lee_mal = NULL; corre(8000);
        OK(!s_prot.dudoso && !P.n_falla && s_prot.bom.estado == BOM_PERMITIDA && P.pos >= 1 && !P.motor_ms, "%s: el arranque siguiente no está sano", K[i].que);
    }
    /* `estado` ilegible a la primera y borrado por ESP-IDF al leerlo, sin ninguna otra clave */
    casa_con(SANO, 7, 1); s_estado_visto = false; P.lee_mal = "estado"; P.lee_veces = 1; prot_persistente_t q; OK(!nvs_leer_una(&q) && q.dudoso, "error suelto");
    P.n_claves = 0; nvs_pon("cor_reloj", OTRA, 4); OK(!nvs_leer_una(&q) && q.dudoso, "existía y ya no: cuenta como nodo nuevo");
    /* nodo nuevo, o uno al que solo le falta `estado` y las claves de la cuenta del consumo: como hoy */
    casa_con(NULL, 0, 1); corre(8000); OK(!s_prot.dudoso && !P.n_falla && s_prot.bom.estado == BOM_PERMITIDA && !P.motor_ms && !P.esperas && !SI_ESTA("dudoso"), "nodo nuevo");
    casa_con(NULL, 0, 0); nvs_pon("cor_reloj", OTRA, 4); P.abrir_ms = 5000; corre(12000); OK(!s_prot.dudoso && !P.n_falla && P.pos >= 1, "nodo nuevo con la cuenta del consumo");
    static const uint8_t V1[6] = { 1, 1, VCP_FUGA }; casa_con(V1, 6, 0); corre(8000); OK(!s_prot.dudoso && s_prot.val.bloqueo_fuga && !P.esperas, "la versión 1 se entiende");
    /* un fallo suelto no es una falla: hasta 4 seguidos se recupera, y con lo guardado */
    for (int abre = 0; abre < 2; abre++) for (int n = 1; n <= 5; n++) {
        casa_con(CON_FUGA, 7, 0); P.abre_mal = abre ? n : 0; P.lee_mal = abre ? NULL : "estado"; P.lee_veces = abre ? 0 : n; corre(5000);
        OK(s_prot.dudoso == (n == 5) && P.n_falla == (n == 5) && s_prot.val.bloqueo_fuga && P.esperas == 100 * (n < 5 ? n : 4), "%s, %d fallos: dudoso %d, %d ms", abre ? "abrir" : "leer", n, s_prot.dudoso, P.esperas);
    }
    /* la NVS no abre: igual. Al recuperarse en otro arranque sigue pidiendo la confirmación, aunque `estado` diga que todo va bien */
    casa_con(SANO, 7, 1); P.abre_mal = 10; P.abrir_ms = 9000; corre(15000); OK(quieto() && !escrituras("estado") && SI_ESTA("dudoso"), "no abre");
    P.mojada = true; corre(15000); OK(P.pos <= 0 && s_prot.val.bloqueo_fuga && s_prot.dudoso && !escrituras("estado") && nvs_de("cierre")[0] == 0, "con agua no cierra igual: %.1f", P.pos);
    P.mojada = false; corre(15000); OK(quieto() && P.pos <= 0, "tras la fuga, un `estado` viejo que se lee bien la reabre");
    /* la marca no se pudo escribir: se reintenta cada 60 s */
    casa_con(SANO, 7, 1); P.lee_mal = "estado"; P.lee_veces = -1; P.nvs_rota = true; corre(5000); OK(s_prot.dudoso && !SI_ESTA("dudoso"), "NVS rota");
    P.nvs_rota = false; sigue(62000); OK(SI_ESTA("dudoso") && !escrituras("estado"), "la marca no se reintenta");
    casa_con(SANO, 5, 0); P.rota = "dudoso"; boton(5000, 9000); corre(15000); boton(0, 0);   /* ni se escribió: no hay nada que borrar */
    OK(!s_prot.dudoso && !s_nvs_pend && escrituras("estado") && P.pos >= 1, "confirmado sin haber podido poner la marca");
    casa_con(SANO, 7, 0); nvs_pon("dudoso", OTRA, 1); P.abre_mal = 10; P.abre_rw = 6000; boton(5000, 9000); corre(15000); boton(0, 0);
    OK(!s_prot.dudoso && !SI_ESTA("dudoso"), "la marca que no se llegó a leer se queda puesta");
    /* confirmado, y no se puede escribir o no se puede borrar la marca: vale en este arranque; se reintenta, y un reinicio antes la vuelve a pedir */
    for (int k = 0; k < 2; k++) {
        casa_con(SANO, 5, 0); boton(5000, 9000); P.rota = k ? NULL : "estado"; P.borra_mal = k ? "dudoso" : NULL; corre(15000);
        OK(!s_prot.dudoso && P.pos >= 1 && s_prot.bom.estado == BOM_PERMITIDA && SI_ESTA("dudoso") && s_nvs_pend, "confirmado sin poder guardar, %d", k);
        boton(0, 0); corre(8000); OK(quieto() && P.pos >= 1, "reinicio sin haber guardado la confirmación, %d", k);
        boton(5000, 9000); corre(15000); P.rota = P.borra_mal = NULL; boton(0, 0); sigue(62000);
        OK(!SI_ESTA("dudoso") && nvs_de("estado")[0] == 2 && !nvs_de("estado")[1] && escrituras("estado"), "la confirmación no se reintenta, %d", k);
        corre(8000); OK(!s_prot.dudoso && !P.n_falla, "reintentada, %d", k);
    }
    /* reinicio a medio recorrido. Con un cierre mandado (`cierre`) se termina; sin él, o si tampoco se lee, quieta */
    static const uint8_t UNO = 1, CERO = 0;
    casa_con(SANO, 5, 0.5); nvs_pon("cierre", &UNO, 1); corre(15000);
    OK(P.pos <= 0 && s_prot.val.estado == VAL_CERRADA && s_prot.dudoso && s_prot.bom.estado == BOM_CORTADA && !escrituras("estado") && nvs_de("cierre")[0] == 0, "no termina el cierre: %.1f", P.pos);
    casa_con(SANO, 5, 0.5); nvs_pon("cierre", &UNO, 1); P.trabada = true;       /* no llega nunca: 3 intentos entre reinicios, no sin fin (V32) */
    for (int v = 0; v < 5; v++) corre(1500);
    OK(!P.motor_ms && s_prot.dudoso, "el cierre se reintenta sin fin");
    for (int k = 0; k < 3; k++) {
        casa_con(SANO, 5, 0.5); if (k) nvs_pon("cierre", k == 1 ? &CERO : &UNO, 1);
        P.lee_mal = k == 2 ? "cierre" : NULL; P.lee_veces = -1; P.abrir_ms = 9000; corre(200000);
        OK(quieto() && P.pos == 0.5 && s_prot.val.estado == VAL_DESCONOCIDA && (!k || !escrituras("cierre")), "a medio recorrido %d: %.2f", k, P.pos);
        P.orden = PORD_CERRAR; corre(15000); OK(P.pos <= 0 && s_prot.dudoso, "`cerrar` no cierra a medio recorrido %d", k);
    }
    /* rearme del consumo a distancia: no, y no gasta el de las 24 h */
    casa_con(SANO, 5, 0); static const prot_consumo_nvs_t MARCA = { 1, 1, 0, 1 }; static const prot_remoto_nvs_t LIBRE = { 1, 0, 0 };
    nvs_pon(NVS_CLAVE_CONSUMO, &MARCA, sizeof MARCA); nvs_pon(NVS_CLAVE_REARME, &LIBRE, sizeof LIBRE); P.rearme_ms = 5000; corre(8000);
    OK(P.n_resp == 1 && P.resp && !strcmp(P.resp, "estado") && s_prot.corte.bloqueo && !escrituras(NVS_CLAVE_REARME) && !escrituras(NVS_CLAVE_CONSUMO), "rearme a distancia: %s", P.resp ? P.resp : "ok");
    /* volver al portal (10 s) no confirma */
    casa_con(SANO, 5, 0); s_portales = 0; s_g.reentrada_portal = al_portal; boton(5000, 16000); corre(18000); s_g.reentrada_portal = NULL; boton(0, 0);
    OK(s_portales == 1 && s_prot.dudoso && !escrituras("estado") && SI_ESTA("dudoso"), "el portal confirma");
}

int main(void)
{
    for (int mudo = 0; mudo < 2; mudo++) {                     /* la tarea de medidas de verdad, tres vueltas, con el bus bien y trabado */
        s_bus_mudo = mudo; s_ciclos = 0; s_vueltas_med = 0;
        if (!setjmp(s_salir)) tarea_medidas(NULL);
        OK(s_ciclos == 3 && s_vueltas_med == 3, "%u vueltas en %d ciclos", (unsigned)s_vueltas_med, s_ciclos);
    }
    s_ciclos = -1;
    int altas = g_wdt_altas;
    reinicio_por_medidas();
    corte_en_la_tarea();
    corte_alrededor();
    estado_ilegible();
    OK(g_wdt_altas > altas, "la tarea de protección no está en el watchdog");
    /* A-40 (P23, FR-PUB-05): 32 puestos hacia el publicador, y lo que no cabe se cuenta */
    OK(s_puestos == 32 && CEV_CAP == 32, "cola hacia el publicador de %d puestos", s_puestos);
    uint32_t antes = proteccion_ev_perdidos();
    med_encolar("fuga", "", 0, false, 0);
    OK(proteccion_ev_perdidos() == antes, "contó un evento que sí entró");
    s_cola_llena = true;
    med_encolar("fuga", "", 0, false, 0);
    med_encolar("ciego", "", 0, false, 0);
    s_cola_llena = false;
    OK(proteccion_ev_perdidos() == antes + 2, "perdidos %u, esperados %u", (unsigned)proteccion_ev_perdidos(), (unsigned)antes + 2);
    memset(&s_med, 0, sizeof s_med);
    static prot_t p;
    prot_foto_t f;
    static const prot_vis_estado_t E[] = { PVIS_SIN_DATO, PVIS_OK, PVIS_FALLA };
    for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) for (int c = 0; c < 2; c++) {
        p.vis_vref.estado = E[i]; p.vis_lector.estado = E[j]; p.ciego_activo = c;
        foto(&p);
        proteccion_foto(&f);
        OK(f.vis_vref == (int)E[i] && f.vis_lector == (int)E[j] && f.ciego == (bool)c, "foto(%d, %d, %d) = %d, %d, %d", i, j, c, f.vis_vref, f.vis_lector, f.ciego);
    }
    /* P52: cada marca de cada convertidor llega a la protección, por separado: dejar_medidas() y tomar_medidas() */
    uint32_t seq = 0;
    for (int b = 0; b < 1 << (3 * ES_N_ADS); b++) {
        es_ads_t a[ES_N_ADS] = { 0 };
        prot_entrada_t e = { 0 };
        for (int k = 0; k < ES_N_ADS; k++) {
            a[k].ok = b >> k & 1; a[k].fresca = b >> (3 + k) & 1; a[k].fallos = b >> (6 + k) & 1;
            for (int c = 0; c < ES_ADS_CANALES; c++) a[k].v[c] = (float)(10 * k + c + 1);
        }
        dejar_medidas(a, true);
        tomar_medidas(&e, &seq);
        for (int k = 0; k < ES_N_ADS; k++)
            OK(e.hay_medidas && e.ads_ok[k] == a[k].ok && e.ads_fresca[k] == a[k].fresca && e.ads_repetida[k] == es_ads_repetida(&a[k]), "marcas %d del ADS %d", b, k);
        for (int i = 0; i < 8; i++) OK(e.v_sonda[i] == (float)(10 * (i / 4) + i % 4 + 1), "sonda %d", i + 1);
        OK(e.v_nivel == 21.0f && e.v_presion == 22.0f && e.v_bat == 23.0f && e.v_ref == 24.0f, "nivel, presión, batería y referencia");
        prot_entrada_t otra = { 0 };
        tomar_medidas(&otra, &seq);
        dejar_medidas(a, false);
        tomar_medidas(&otra, &seq);
        OK(!otra.hay_medidas, "una medida ya tomada, o sin listar, cuenta otra vez");
    }
    printf("foto: %d fallos\n", fallos);
    return fallos != 0;
}
