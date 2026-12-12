/* H-100: espera constante en milisegundos → ticks de FreeRTOS, comprobada al compilar.
 * Con CONFIG_FREERTOS_HZ=100 un tick son 10 ms y pdMS_TO_TICKS(2) = 0: vTaskDelay(0) no espera
 * nada. ES_TICKS(ms) no compila si la espera constante cae en 0 ticks. Las esperas de 0 a
 * propósito (colas sin bloquear) se escriben como 0, no con esta macro. */
#pragma once
#include "freertos/FreeRTOS.h"

#define ES_TICKS(ms) (__extension__({                                                       \
    _Static_assert(pdMS_TO_TICKS(ms) > 0, "H-100: espera de " #ms " ms = 0 ticks");        \
    pdMS_TO_TICKS(ms);                                                                     \
}))
