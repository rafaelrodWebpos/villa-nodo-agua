/* A-22 · TC-PUB-A5 · FR-IO-07: el enlace entre el núcleo y el publicador, `foto()` de main/proteccion_tarea.c de verdad.
 * Solo se corren foto() y proteccion_foto(). El hardware, la NVS y FreeRTOS son falsos que abortan si alguien los llama. */
#include <stdlib.h>
#include "../../main/proteccion_tarea.c"

int64_t esp_timer_get_time(void) { return 0; }
#pragma GCC diagnostic ignored "-Wunused-parameter"     /* solo los falsos de abajo */
#define NO(firma) firma { abort(); }
NO(bool es_hw_ads_leer(int k, int canal, int16_t *cuentas))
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
NO(int xTaskDelayUntil(TickType_t *t, TickType_t n))
NO(TickType_t xTaskGetTickCount(void))
NO(int xTaskCreate(void (*f)(void *), const char *n, int pila, void *arg, int prio, void *h))
NO(QueueHandle_t xQueueCreate(int n, size_t tam))
NO(int xQueueSend(QueueHandle_t q, const void *d, TickType_t t))
NO(int xQueueReceive(QueueHandle_t q, void *d, TickType_t t))

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void)
{
    static prot_t p;
    prot_foto_t f;
    static const prot_vis_estado_t E[] = { PVIS_SIN_DATO, PVIS_OK, PVIS_FALLA };
    for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) for (int c = 0; c < 2; c++) {
        p.vis_vref.estado = E[i]; p.vis_lector.estado = E[j]; p.ciego_activo = c;
        foto(&p);
        proteccion_foto(&f);
        OK(f.vis_vref == (int)E[i] && f.vis_lector == (int)E[j] && f.ciego == (bool)c, "foto(%d, %d, %d) = %d, %d, %d", i, j, c, f.vis_vref, f.vis_lector, f.ciego);
    }
    printf("foto: %d fallos\n", fallos);
    return fallos != 0;
}
