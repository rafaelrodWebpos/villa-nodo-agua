/* A-22 · TC-PUB-A5 · FR-IO-07: el enlace entre el núcleo y el publicador, `foto()` de main/proteccion_tarea.c de verdad.
 * Solo se corren foto() y proteccion_foto(). El hardware, la NVS y FreeRTOS son falsos que abortan si alguien los llama. */
#include <setjmp.h>
#include <stdlib.h>
#include "../../main/proteccion_tarea.c"

int64_t esp_timer_get_time(void) { return 0; }
#pragma GCC diagnostic ignored "-Wunused-parameter"     /* solo los falsos de abajo */
#define NO(firma) firma { abort(); }
/* P54, NFR-WDT-A1: la tarea de medidas de verdad, tres vueltas; se sale en la espera del ciclo */
int g_wdt_altas, g_wdt_vueltas;
static jmp_buf s_salir;
static int s_ciclos = -1, s_altas_al_leer = -1;
bool es_hw_ads_leer(int k, int canal, int16_t *cuentas)
{
    if (s_ciclos < 0) abort();
    if (s_altas_al_leer < 0) s_altas_al_leer = g_wdt_altas;
    *cuentas = 0;
    return true;
}
int xTaskDelayUntil(TickType_t *t, TickType_t n)
{
    if (s_ciclos < 0) abort();
    s_ciclos++;
    if (g_wdt_vueltas != s_ciclos) { printf("FALLO: %d vueltas del watchdog en %d ciclos\n", g_wdt_vueltas, s_ciclos); exit(1); }
    if (s_ciclos == 3) longjmp(s_salir, 1);
    return 1;
}
TickType_t xTaskGetTickCount(void) { return 0; }
NO(es_hw_digitales_t es_hw_digitales(void))
NO(void es_hw_i2c_iniciar(char *ack, int cap))
NO(bool es_hw_pinza_iniciar(void))
NO(bool es_hw_pinza_muestras(int16_t *mv, int n))
NO(void es_hw_salidas(bool in1, bool in2, bool rele, bool led_verde, bool led_rojo, bool zumbador))
NO(esp_err_t nvs_open(const char *e, int m, nvs_handle_t *h))
NO(esp_err_t nvs_get_blob(nvs_handle_t h, const char *k, void *v, size_t *n))
NO(esp_err_t nvs_set_blob(nvs_handle_t h, const char *k, const void *v, size_t n))
NO(esp_err_t nvs_commit(nvs_handle_t h))
NO(void nvs_close(nvs_handle_t h))
NO(void vTaskDelay(TickType_t t))
NO(void vTaskDelayUntil(TickType_t *t, TickType_t n))
NO(int xTaskCreate(void (*f)(void *), const char *n, int pila, void *arg, int prio, void *h))
NO(QueueHandle_t xQueueCreate(int n, size_t tam))
NO(int xQueueSend(QueueHandle_t q, const void *d, TickType_t t))
NO(int xQueueReceive(QueueHandle_t q, void *d, TickType_t t))

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void)
{
    s_ciclos = 0;
    if (!setjmp(s_salir)) tarea_medidas(NULL);
    OK(g_wdt_altas == 1 && s_altas_al_leer == 1 && s_ciclos == 3, "la tarea de medidas no está en el watchdog desde antes de leer: %d %d", g_wdt_altas, s_altas_al_leer);
    s_ciclos = -1;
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
