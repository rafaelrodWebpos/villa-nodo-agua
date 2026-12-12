/* Stub de host: solo lo que usa es_ticks.h, con el reloj del proyecto (sdkconfig: CONFIG_FREERTOS_HZ=100)
 * y la misma fórmula de pdMS_TO_TICKS que ESP-IDF. */
#pragma once
#include <stdint.h>
typedef uint32_t TickType_t;
#ifndef configTICK_RATE_HZ
#error "configTICK_RATE_HZ viene de CONFIG_FREERTOS_HZ de sdkconfig.defaults (tests/host/CMakeLists.txt)"
#endif
#define pdMS_TO_TICKS(x) ((TickType_t)(((uint64_t)(x) * (TickType_t)configTICK_RATE_HZ) / (TickType_t)1000U))
