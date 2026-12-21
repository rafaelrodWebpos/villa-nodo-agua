#pragma once
#include "freertos/FreeRTOS.h"
void vTaskDelay(TickType_t t);
void xTaskCreate(void (*f)(void *), const char *n, int pila, void *arg, int prio, void *h);
