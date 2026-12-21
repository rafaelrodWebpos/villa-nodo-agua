/* Stub de host de la tarea de protección: no imprime, pero comprueba los argumentos al compilar */
#pragma once
#include <stdio.h>
#define ESP_LOG_NONE 0
#define esp_log_level_set(t, n) ((void)(t), (void)(n))
#define ESP_LOGI(tag, ...) do { if (0) { (void)(tag); printf(__VA_ARGS__); } } while (0)
#define ESP_LOGW ESP_LOGI
#define ESP_LOGE ESP_LOGI
