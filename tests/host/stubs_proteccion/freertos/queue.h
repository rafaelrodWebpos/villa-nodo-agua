#pragma once
#include "freertos/FreeRTOS.h"
#ifndef pdTRUE
#define pdTRUE 1
#endif
typedef void *QueueHandle_t;
QueueHandle_t xQueueCreate(int n, size_t tam);
int xQueueSend(QueueHandle_t q, const void *d, TickType_t t);
int xQueueReceive(QueueHandle_t q, void *d, TickType_t t);
