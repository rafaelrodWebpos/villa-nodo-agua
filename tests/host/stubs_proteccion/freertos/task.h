#pragma once
#include "freertos/FreeRTOS.h"
typedef void *TaskHandle_t;
void vTaskDelay(TickType_t t);
void vTaskDelayUntil(TickType_t *t, TickType_t n);
int xTaskDelayUntil(TickType_t *t, TickType_t n);
TickType_t xTaskGetTickCount(void);
int xTaskCreate(void (*f)(void *), const char *n, int pila, void *arg, int prio, void *h);
