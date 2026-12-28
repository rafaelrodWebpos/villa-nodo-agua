/* Adaptador de components/ota/ota_confirma: confirmar la imagen nueva o volver a la anterior (FR-OTA-A2).
 * Solo se compila con CONFIG_NODO_OTA. Decide la tarea «gestor», que está en el watchdog de tareas. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"

void ota_confirma_tarea_iniciar(void);             /* app_main, antes de crear «gestor»: ¿imagen PENDIENTE? */
/* app_main, tras nvs_flash_init (err: lo que devolvió) y antes de proteccion_iniciar: anota lo guardado y qué partes se
 * exigen. Si esta imagen no entiende la NVS vuelve atrás aquí mismo (no regresa), antes de que nadie escriba en ella.
 * true: no se puede borrar la NVS, aunque no se deje iniciar; la imagen anterior quizá sí la lee. */
bool ota_confirma_tarea_nvs(esp_err_t err);
void ota_confirma_tarea_proteccion(void);          /* app_main, tras proteccion_iniciar */
void ota_confirma_tarea_latido(bool operativo);    /* tarea de protección: en cada paso; no espera a nadie */
void ota_confirma_tarea_paso(void);                /* gestor: cada vuelta; confirma o vuelve atrás */
uint32_t ota_confirma_tarea_espera_ms(uint32_t max_ms);   /* gestor: cuánto puede esperar hasta la vuelta siguiente */
