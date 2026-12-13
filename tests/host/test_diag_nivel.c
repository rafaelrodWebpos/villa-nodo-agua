/* TC-NIV-A2 · FR-NIV-02 (host) — línea «niv:» de la consola, observable del cambio de validez del nivel
 * (decisión de Rafael del 13-dic, opción a): sale con la primera medida y en cada cambio, nunca con la
 * misma validez repetida; «ads» si el 0x4A no respondió; formato contra el regex del lector de banco
 * (TC-NIV-B1); un buffer corto no se desborda. */
#include <regex.h>
#include <stdio.h>
#include <string.h>
#include "diag_nivel.h"

static int fallos;
#define ESPERA(cond, ...) do { if (!(cond)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)

static const char *RE_LECTOR = "^niv: (inicio|valido|falla) -> (valido|falla) (i=-?[0-9]+\\.[0-9]{2}|ads)$";

static bool casa(const char *s)
{
    regex_t r;
    if (regcomp(&r, RE_LECTOR, REG_EXTENDED | REG_NOSUB)) return false;
    bool ok = regexec(&r, s, 0, NULL, 0) == 0;
    regfree(&r);
    return ok;
}

int main(void)
{
    diag_niv_t d;
    char l[64];
    diag_niv_iniciar(&d);

    ESPERA(diag_niv_cambio(&d, true, true, 12.0f, l, sizeof l), "la primera medida no dio línea");
    ESPERA(strcmp(l, "niv: inicio -> valido i=12.00") == 0 && casa(l), "primera: '%s'", l);

    strcpy(l, "sin tocar");
    for (int i = 0; i < 100; i++)
        ESPERA(!diag_niv_cambio(&d, true, true, 12.0f + 0.01f * i, l, sizeof l), "válido repetido dio línea (%d)", i);
    ESPERA(strcmp(l, "sin tocar") == 0, "tocó buf sin cambio: '%s'", l);

    ESPERA(diag_niv_cambio(&d, false, true, 3.5f, l, sizeof l), "3,5 mA no dio línea");
    ESPERA(strcmp(l, "niv: valido -> falla i=3.50") == 0 && casa(l), "a falla: '%s'", l);
    ESPERA(!diag_niv_cambio(&d, false, true, 21.0f, l, sizeof l), "falla → falla (21 mA) dio línea");

    ESPERA(diag_niv_cambio(&d, true, true, 4.0f, l, sizeof l), "vuelta a válido no dio línea");
    ESPERA(strcmp(l, "niv: falla -> valido i=4.00") == 0 && casa(l), "vuelta: '%s'", l);

    ESPERA(diag_niv_cambio(&d, false, false, 0.0f, l, sizeof l), "ADS caído no dio línea");
    ESPERA(strcmp(l, "niv: valido -> falla ads") == 0 && casa(l), "ads: '%s'", l);

    diag_niv_iniciar(&d);                                  /* arranque con el lazo cortado (0 mA) */
    ESPERA(diag_niv_cambio(&d, false, true, 0.0f, l, sizeof l) && strcmp(l, "niv: inicio -> falla i=0.00") == 0,
           "arranque en falla: '%s'", l);

    diag_niv_iniciar(&d);                                  /* lazo abierto: el ADS da un poco por debajo de 0 */
    ESPERA(diag_niv_cambio(&d, false, true, -0.04f, l, sizeof l) && casa(l), "corriente negativa: '%s'", l);

    char corto[8];                                         /* sin desborde con un buffer corto */
    memset(corto, 'x', sizeof corto);
    ESPERA(diag_niv_cambio(&d, true, true, 20.0f, corto, sizeof corto - 2), "buffer corto: no avisó el cambio");
    ESPERA(corto[sizeof corto - 3] == '\0' && corto[sizeof corto - 2] == 'x', "buffer corto desbordado");
    ESPERA(diag_niv_cambio(&d, false, true, 25.0f, NULL, 0), "buf NULL: no avisó el cambio");

    printf("%s (%d fallos)\n", fallos ? "FALLA" : "OK", fallos);
    return fallos ? 1 : 0;
}
