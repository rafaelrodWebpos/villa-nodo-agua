/* L1 diagnostico — línea «autoprueba» (ver diag_autoprueba.h). Núcleo puro. */
#include <stdio.h>
#include "diag_autoprueba.h"

static const char *const NOMBRE_ADS[DIAG_AP_N_ADS] = { "ads48", "ads49", "ads4a" };

diag_ap_estado_t diag_ap_ads(const diag_ap_entrada_t *e, int k)
{
    if (k < 0 || k >= DIAG_AP_N_ADS || e->ads_intentos[k] <= 0) return DIAG_AP_NA;
    if (e->ads_ultimo_ok[k]) return DIAG_AP_OK;
    return e->ads_fallos_seguidos[k] >= DIAG_AP_FALLOS_ADS ? DIAG_AP_FALLA : DIAG_AP_NA;
}

bool diag_ap_arranque_listo(const diag_ap_entrada_t *e)
{
    for (int k = 0; k < DIAG_AP_N_ADS; k++)
        if (diag_ap_ads(e, k) == DIAG_AP_NA) return false;
    return true;
}

bool diag_ap_linea(char *buf, size_t cap, bool arranque, const diag_ap_entrada_t *e)
{
    const char *pieza[DIAG_AP_N_ADS + 2];
    bool falla = false;
    for (int k = 0; k < DIAG_AP_N_ADS; k++) {
        diag_ap_estado_t s = diag_ap_ads(e, k);
        falla |= s == DIAG_AP_FALLA;
        pieza[k] = s == DIAG_AP_OK ? "ok"
                 : s == DIAG_AP_FALLA ? "falla:sin_respuesta"
                 : e->ads_intentos[k] > 0 ? "na:reintento" : "na:sin_leer";
    }
    /* Flotador: digital, siempre da un valor; el cable cortado se lee «sin agua» (el lado seguro).
     * Lo incoherente es FR-BOM-10: sin agua con el transductor válido y nivel suficiente. */
    pieza[DIAG_AP_N_ADS] = e->flotador_falla ? "falla:incoherente"
                         : e->flotador_agua ? "ok:agua" : "ok:sin_agua";
    falla |= e->flotador_falla;
    /* Fin de carrera: los dos a la vez es imposible en una válvula (V03b). Ninguno es normal
     * a mitad de recorrido o sin fines de carrera conectados. */
    bool ambas = e->fin_abierta && e->fin_cerrada;
    pieza[DIAG_AP_N_ADS + 1] = ambas ? "falla:ambas" : e->fin_abierta ? "ok:abierta"
                             : e->fin_cerrada ? "ok:cerrada" : "ok:ninguna";
    falla |= ambas;
    if (cap) buf[0] = '\0';
    snprintf(buf, cap, "v=1 motivo=%s res=%s %s=%s %s=%s %s=%s flotador=%s fin=%s",
             arranque ? "arranque" : "hora", falla ? "falla" : "ok",
             NOMBRE_ADS[0], pieza[0], NOMBRE_ADS[1], pieza[1], NOMBRE_ADS[2], pieza[2],
             pieza[DIAG_AP_N_ADS], pieza[DIAG_AP_N_ADS + 1]);
    return falla;
}
