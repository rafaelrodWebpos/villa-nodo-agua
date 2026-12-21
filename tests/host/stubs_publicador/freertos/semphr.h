#pragma once
#include "freertos/FreeRTOS.h"
typedef int SemaphoreHandle_t;
#define portMAX_DELAY 0xffffffffu
#define xSemaphoreCreateMutex() 1
#define xSemaphoreTake(m, t) ((void)(m), (void)(t))
#define xSemaphoreGive(m) ((void)(m))
