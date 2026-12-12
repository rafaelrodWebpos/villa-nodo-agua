/* H-100 · ES_TICKS: esperas constantes que no pueden caer en 0 ticks (reloj de 100 Hz del proyecto).
 * El caso negativo (ES_TICKS(2) no compila) lo corre CMake: tests/host/es_ticks_cero.c. */
#include <stdio.h>
#include "es_ticks.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void)
{
    OK(configTICK_RATE_HZ == 100, "el reloj del sdkconfig (CONFIG_FREERTOS_HZ) debe ser 100 Hz: si cambia, revisar las esperas y este caso");
    OK(ES_TICKS(10) == 1, "10 ms = 1 tick");
    OK(ES_TICKS(20) == 2, "20 ms = 2 ticks");
    OK(ES_TICKS(250) == 25, "250 ms = 25 ticks");
    OK(ES_TICKS(5000) == 500, "5 s = 500 ticks");
    OK(pdMS_TO_TICKS(2) == 0, "el caso de H-100: 2 ms = 0 ticks con pdMS_TO_TICKS a secas");
    printf(fallos ? "H-100 ES_TICKS: %d fallos\n" : "H-100 ES_TICKS: OK\n", fallos);
    return fallos != 0;
}
