/* Stub de host: la prueba del adaptador guarda lo que se registra, para comprobar que no afirma lo que aún no pasó */
#pragma once
#include <stdio.h>
#define ESP_LOG_NONE 0
#define esp_log_level_set(t, n) ((void)(t), (void)(n))
void anotar_log(const char *f, ...) __attribute__((format(printf, 1, 2)));
#define ESP_LOGI(tag, ...) do { (void)(tag); anotar_log(__VA_ARGS__); } while (0)
#define ESP_LOGW ESP_LOGI
#define ESP_LOGE ESP_LOGI
