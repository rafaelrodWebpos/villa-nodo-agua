/* L2 ota — guardas del nodo de agua (FSD §11, FR-OTA-A1). Núcleo puro. */
#include "ota_guarda.h"
#if __has_include("sdkconfig.h")
#include "sdkconfig.h"          /* en ESP-IDF; en host no existe y la OTA queda apagada */
#endif

ota_motivo_t ota_guarda_nodo(bool valvula_en_movimiento, bool alguna_mojada)
{
    return (valvula_en_movimiento || alguna_mojada) ? OTA_RECHAZADO_OCUPADO : OTA_OK;
}

bool ota_compilada(void)
{
#if defined(CONFIG_NODO_OTA) && CONFIG_NODO_OTA
    return true;
#else
    return false;
#endif
}
