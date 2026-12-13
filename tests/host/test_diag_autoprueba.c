/* TC-DIAG-A1 · línea «autoprueba» (decisión de Rafael del 12-dic, punto 11; formato común con el
 * piloto, v=1) (host): formato contra el regex del lector, un fallo suelto no es falla (§7.2),
 * 3 seguidos sí, el ADS vuelve a ok, flotador incoherente (FR-BOM-10), fines de carrera a la vez,
 * y nada que parezca un ID de nodo o una MAC. */
#include <regex.h>
#include <stdio.h>
#include <string.h>
#include "diag_autoprueba.h"

static int fallos;
#define ESPERA(cond, ...) do { if (!(cond)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)

static const char *RE_LECTOR =
    "^.*autoprueba: v=1 motivo=(arranque|hora) res=(ok|falla)( [a-z0-9_]+=(ok|falla|na)(:[A-Za-z0-9_.+-]+)?)*$";

static diag_ap_entrada_t sano(void)
{
    diag_ap_entrada_t e = { 0 };
    for (int k = 0; k < DIAG_AP_N_ADS; k++) { e.ads_ultimo_ok[k] = true; e.ads_intentos[k] = 10; }
    e.flotador_agua = true;
    return e;
}

static void linea(char *out, size_t cap, bool arr, const diag_ap_entrada_t *e, bool *falla)
{
    char cuerpo[200];
    *falla = diag_ap_linea(cuerpo, sizeof cuerpo, arr, e);
    snprintf(out, cap, "I (1234) prot: autoprueba: %s", cuerpo);
}

static bool casa(const char *re, const char *s)
{
    regex_t r;
    if (regcomp(&r, re, REG_EXTENDED | REG_NOSUB)) return false;
    bool ok = regexec(&r, s, 0, NULL, 0) == 0;
    regfree(&r);
    return ok;
}

int main(void)
{
    char l[256];
    bool f;
    diag_ap_entrada_t e = sano();

    linea(l, sizeof l, true, &e, &f);
    ESPERA(!f && strcmp(l, "I (1234) prot: autoprueba: v=1 motivo=arranque res=ok ads48=ok ads49=ok ads4a=ok flotador=ok:agua fin=ok:ninguna") == 0, "sano: '%s'", l);
    ESPERA(casa(RE_LECTOR, l), "sano no casa con el regex: '%s'", l);
    ESPERA(diag_ap_arranque_listo(&e), "sano: arranque listo");

    /* Sin leer aún: na:sin_leer y la línea de arranque espera */
    diag_ap_entrada_t v = sano(); v.ads_intentos[1] = 0; v.ads_ultimo_ok[1] = false;
    linea(l, sizeof l, true, &v, &f);
    ESPERA(!f && strstr(l, "ads49=na:sin_leer") && !diag_ap_arranque_listo(&v), "sin leer: '%s'", l);

    /* §7.2: 1 y 2 fallos seguidos no son falla (na:reintento, res=ok); 3 sí */
    for (int n = 1; n <= 3; n++) {
        diag_ap_entrada_t a = sano(); a.ads_ultimo_ok[2] = false; a.ads_fallos_seguidos[2] = n;
        linea(l, sizeof l, false, &a, &f);
        if (n < DIAG_AP_FALLOS_ADS)
            ESPERA(!f && strstr(l, "res=ok") && strstr(l, "ads4a=na:reintento") && !diag_ap_arranque_listo(&a), "%d fallo(s): '%s'", n, l);
        else
            ESPERA(f && strstr(l, "motivo=hora res=falla") && strstr(l, "ads4a=falla:sin_respuesta") && diag_ap_arranque_listo(&a), "3 fallos: '%s'", l);
        ESPERA(casa(RE_LECTOR, l), "%d fallos no casa: '%s'", n, l);
    }
    /* Vuelve: un intento bueno tras la falla → ok */
    diag_ap_entrada_t b = sano(); b.ads_fallos_seguidos[0] = 0; b.ads_intentos[0] = 50;
    ESPERA(diag_ap_ads(&b, 0) == DIAG_AP_OK, "vuelve a ok");
    ESPERA(diag_ap_ads(&b, -1) == DIAG_AP_NA && diag_ap_ads(&b, 3) == DIAG_AP_NA, "índice fuera de rango → na");

    /* Flotador: sin agua es un estado válido; FR-BOM-10 es falla */
    diag_ap_entrada_t c = sano(); c.flotador_agua = false;
    linea(l, sizeof l, false, &c, &f);
    ESPERA(!f && strstr(l, "flotador=ok:sin_agua"), "sin agua: '%s'", l);
    c.flotador_falla = true;
    linea(l, sizeof l, false, &c, &f);
    ESPERA(f && strstr(l, "flotador=falla:incoherente"), "incoherente: '%s'", l);

    /* Fines de carrera */
    diag_ap_entrada_t d = sano(); d.fin_abierta = true;
    linea(l, sizeof l, false, &d, &f); ESPERA(!f && strstr(l, "fin=ok:abierta"), "abierta: '%s'", l);
    d.fin_abierta = false; d.fin_cerrada = true;
    linea(l, sizeof l, false, &d, &f); ESPERA(!f && strstr(l, "fin=ok:cerrada"), "cerrada: '%s'", l);
    d.fin_abierta = true;
    linea(l, sizeof l, false, &d, &f); ESPERA(f && strstr(l, "fin=falla:ambas"), "ambas: '%s'", l);
    ESPERA(casa(RE_LECTOR, l), "ambas no casa: '%s'", l);

    /* Nada de ID de nodo ni MAC en ninguna variante */
    ESPERA(!casa("(agua|clima)[-_][0-9a-f]{6}|([0-9A-Fa-f]{2}:){5}", l), "ID o MAC en la línea: '%s'", l);

    /* Búfer corto: termina en '\0' y no se sale */
    char corto[16];
    memset(corto, 'X', sizeof corto);
    diag_ap_linea(corto, sizeof corto, true, &e);
    ESPERA(corto[sizeof corto - 1] == '\0' && strlen(corto) == sizeof corto - 1, "búfer corto: '%s'", corto);

    printf("TC-DIAG-A1: %s\n", fallos ? "FALLO" : "ok");
    return fallos != 0;
}
