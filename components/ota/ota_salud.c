/* L2 ota — registro de la salud de antes de la OTA (como FR-OTA-S4 de seguridad). Ver ota_salud.h. */
#include "ota_salud.h"
#include <string.h>

static uint32_t crc32(const uint8_t *d, size_t n)
{
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) {
        c ^= d[i];
        for (int k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

uint16_t ota_salud_exigidas(const uint8_t *reg, size_t len, const char *version_anterior, uint16_t configuradas)
{
    if (len != OTA_SALUD_LEN || reg[0] != 'O' || reg[1] != 'S' || reg[2] != OTA_SALUD_FORMATO) return configuradas;
    uint32_t crc = 0;
    for (int i = 0; i < 4; i++) crc |= (uint32_t)reg[37 + i] << (8 * i);
    if (crc != crc32(reg, 37) || reg[5 + OTA_VERSION_MAX - 1] != 0) return configuradas;
    if (strcmp((const char *)reg + 5, version_anterior) != 0) return configuradas;
    return (uint16_t)((reg[3] | reg[4] << 8) & configuradas);
}
