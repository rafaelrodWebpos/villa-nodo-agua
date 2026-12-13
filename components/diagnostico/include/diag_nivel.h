/* L1 diagnostico — línea «niv:» de la consola: observable del paso del nivel de válido a falla y de
 * vuelta (FR-NIV-02; decisión de Rafael del 13-dic-2026, opción a). Sin ella, la falla solo se veía
 * en la publicación de medidas y en la línea A4, cada 60 s.
 *
 *   niv: inicio|valido|falla -> valido|falla i=<mA con 2 decimales> | ads
 *
 * Sale con la primera medida tras el arranque («inicio -> …») y en cada cambio de validez; «ads»
 * cuando el ADS1115 del nivel (0x4A) no respondió. Núcleo puro; lo compila tests/host. */
#pragma once
#include <stdbool.h>
#include <stddef.h>

typedef struct { int previo; } diag_niv_t;   /* -1 = sin medida aún; 0 = falla; 1 = válido */

void diag_niv_iniciar(diag_niv_t *d);
/* Tras cada medida nueva. Devuelve true (y escribe la línea en buf, sin la etiqueta de ESP_LOG) si es
 * la primera o si la validez cambió; false sin tocar buf si sigue igual. */
bool diag_niv_cambio(diag_niv_t *d, bool valido, bool ads_ok, float ma, char *buf, size_t cap);
