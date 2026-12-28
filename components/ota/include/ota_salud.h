/* L2 ota — registro de la salud de antes de la OTA: una pieza que ya estaba rota no cuenta para volver atrás. Núcleo puro.
 * Como el de villa-nodo-seguridad (components/ota_conf/ota_salud.h: FR-OTA-S4, C-OTA-S1), con los bits OTA_P_* de agua
 * (ota_confirma.h), que no caben en su único byte: por eso aquí es el formato 2. El 1 no lo escribió ninguna imagen de agua.
 * Aquí solo se lee; escribirlo al aceptar `cmd/ota` es del PR 4 de A-50.
 * Formato 2, fijo; si un día hace falta otro, va en otra clave:
 *   [0..1] 'O' 'S'  [2] formato = 2  [3..4] partes sanas, primero el byte bajo
 *   [5..36] versión en ejecución, terminada en NUL  [37..40] CRC-32 (IEEE) de [0..36], primero el byte bajo */
#pragma once
#include <stddef.h>
#include <stdint.h>

#define OTA_SALUD_LEN 41
#define OTA_SALUD_FORMATO 2
#define OTA_VERSION_MAX 32          /* con el NUL */

/* Partes que la imagen nueva debe encontrar sanas. Registro válido y de `version_anterior`: las sanas de entonces que sigan
 * en `configuradas`. Ausente (len 0), corto, con la suma mala, de otro formato o de otra versión: todas las configuradas. */
uint16_t ota_salud_exigidas(const uint8_t *reg, size_t len, const char *version_anterior, uint16_t configuradas);
