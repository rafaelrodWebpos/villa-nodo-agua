/* Stub de host del publicador: el log no se imprime, pero sus argumentos se comprueban al compilar */
#pragma once
#include <stdio.h>
#define ESP_LOGI(tag, ...) do { if (0) { (void)(tag); printf(__VA_ARGS__); } } while (0)
#define ESP_LOGW ESP_LOGI
