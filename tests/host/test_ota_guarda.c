/* TC-OTA-A1 · FR-OTA-A1 (núcleo) — una orden OTA se rechaza con rechazado:ocupado con la
 * válvula en movimiento o una sonda mojada; y la OTA no está compilada sin CONFIG_NODO_OTA. */
#include <stdio.h>
#include <string.h>
#include "ota_guarda.h"

static int fallos;
#define ESPERA(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)

int main(void)
{
    for (int mov = 0; mov < 2; mov++)
        for (int moj = 0; moj < 2; moj++) {
            ota_motivo_t m = ota_guarda_nodo(mov, moj);
            ota_motivo_t esperado = (mov || moj) ? OTA_RECHAZADO_OCUPADO : OTA_OK;
            ESPERA(m == esperado, "movimiento %d, mojada %d: %s", mov, moj, ota_motivo_texto(m));
        }
    ESPERA(!strcmp(ota_motivo_texto(OTA_RECHAZADO_OCUPADO), "rechazado:ocupado"), "texto del motivo");
    ESPERA(!ota_compilada(), "OTA compilada sin CONFIG_NODO_OTA");
    printf("TC-OTA-A1: %d fallos\n", fallos);
    return fallos != 0;
}
