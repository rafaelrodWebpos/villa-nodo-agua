#pragma once
extern int g_wdt_altas, g_wdt_vueltas;     /* los cuenta test_foto.c */
#define esp_task_wdt_add(t) ((void)(t), (void)g_wdt_altas++)
#define esp_task_wdt_reset() ((void)g_wdt_vueltas++)
