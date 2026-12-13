/* L1 diagnostico — línea «niv:» (FR-NIV-02, observable del cambio de validez). Ver diag_nivel.h. */
#include "diag_nivel.h"
#include <stdio.h>

static const char *NOMBRE[] = { "falla", "valido" };

void diag_niv_iniciar(diag_niv_t *d) { d->previo = -1; }

bool diag_niv_cambio(diag_niv_t *d, bool valido, bool ads_ok, float ma, char *buf, size_t cap)
{
    int ahora = valido ? 1 : 0;
    if (d->previo == ahora) return false;
    const char *antes = d->previo < 0 ? "inicio" : NOMBRE[d->previo];
    d->previo = ahora;
    if (!buf || cap == 0) return true;
    if (!ads_ok) snprintf(buf, cap, "niv: %s -> %s ads", antes, NOMBRE[ahora]);
    else snprintf(buf, cap, "niv: %s -> %s i=%.2f", antes, NOMBRE[ahora], (double)ma);
    return true;
}
