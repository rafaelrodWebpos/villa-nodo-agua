/* TC-PUB-A4 · FR-PUB-04/05 (FSD 0.7.1, P23) en host: orden de llegada, edad_s, ts solo con
 * hora válida, solo eventos críticos, y con la cola de 32 llena nunca se pierde un `fuga`
 * mientras quede otro evento que descartar. */
#include <stdio.h>
#include <string.h>
#include "cola_eventos.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static cev_t ev(const char *tipo, int n, uint32_t t_ms)
{
    cev_t e = { .tipo = tipo, .t_ms = t_ms };
    snprintf(e.extra, sizeof e.extra, "\"n\":%d", n);
    return e;
}

int main(void)
{
    cola_ev_t c;
    cev_t s;
    char buf[160];

    /* orden, edad_s y ts */
    cev_iniciar(&c);
    cev_t a = ev("fuga", 3, 1000); a.ts_valido = true; a.ts = 1795000000u;
    OK(cev_poner(&c, &a), "fuga no crítico");
    cev_t b = ev("falla_sonda", 6, 7000);
    OK(cev_poner(&c, &b), "falla_sonda no crítico");
    cev_t r = ev("orden_rechazada", 0, 8000);
    OK(!cev_poner(&c, &r) && c.n == 2, "orden_rechazada guardada");
    OK(cev_sacar(&c, &s) && !strcmp(s.tipo, "fuga"), "orden de llegada (1)");
    OK(cev_json(buf, sizeof buf, &s, 181000) > 0 &&
       !strcmp(buf, "{\"tipo\":\"fuga\",\"n\":3,\"ts\":1795000000,\"edad_s\":180}"), "json fuga: %s", buf);
    OK(cev_sacar(&c, &s) && !strcmp(s.tipo, "falla_sonda"), "orden de llegada (2)");
    OK(cev_json(buf, sizeof buf, &s, 181000) > 0 && !strcmp(buf, "{\"tipo\":\"falla_sonda\",\"n\":6,\"edad_s\":174}"),
       "json sin hora válida: %s", buf);
    OK(!cev_sacar(&c, &s), "cola vacía");
    cev_t sin = { .tipo = "falla_vref", .t_ms = 0 };
    OK(cev_json(buf, sizeof buf, &sin, 5000) > 0 && !strcmp(buf, "{\"tipo\":\"falla_vref\",\"edad_s\":5}"), "json sin extra: %s", buf);
    OK(cev_json(buf, 10, &a, 0) == -1 && buf[0] == 0, "json que no cabe");

    /* FR-PUB-05: 40 eventos con 2 fuga entre ellos, cola de 32 → 8 perdidos, los 2 fuga siguen */
    cev_iniciar(&c);
    for (int i = 0; i < 40; i++) {
        cev_t e = ev(i == 3 || i == 20 ? "fuga" : "falla_sonda", i, (uint32_t)i * 1000u);
        cev_poner(&c, &e);
    }
    OK(c.n == CEV_CAP && c.perdidos == 8, "n=%d perdidos=%u", c.n, (unsigned)c.perdidos);
    int fugas = 0, previo = -1, ordenado = 1;
    while (cev_sacar(&c, &s)) {
        int n; sscanf(s.extra, "\"n\":%d", &n);
        fugas += !strcmp(s.tipo, "fuga");
        ordenado &= n > previo; previo = n;
    }
    OK(fugas == 2 && ordenado, "fugas conservadas %d, orden %d", fugas, ordenado);

    OK(cev_es_critico("consumo_anormal") && !cev_es_critico("corte_config"), "consumo_anormal es crítico (FR-PUB-04)");
    /* todos fuga: se descarta el fuga más antiguo */
    cev_iniciar(&c);
    for (int i = 0; i < CEV_CAP + 1; i++) { cev_t e = ev("fuga", i, 0); cev_poner(&c, &e); }
    OK(c.perdidos == 1 && cev_sacar(&c, &s) && !strcmp(s.extra, "\"n\":1"), "todos fuga: sale el más antiguo (%s)", s.extra);

    /* FR-PUB-05 (A-44): con la cola llena sale primero una repetición y queda la primera vez de cada uno */
    cev_iniciar(&c);
    cev_t ciego = { .tipo = "ciego", .t_ms = 100 };
    cev_poner(&c, &ciego);
    for (int i = 0; i < 110; i++) {                            /* 10 min: dos sondas, 6 s mal y 5 s bien */
        cev_t e = ev("falla_sonda", i % 2 ? 7 : 2, 1000u + (uint32_t)i * 5500u);
        e.ts_valido = true; e.ts = 1795000000u + (uint32_t)i;
        OK(cev_poner(&c, &e), "crítico no aceptado");
    }
    OK(c.n == CEV_CAP && c.perdidos == 111 - CEV_CAP, "n=%d perdidos=%u", c.n, (unsigned)c.perdidos);
    OK(cev_sacar(&c, &s) && !strcmp(s.tipo, "ciego") && s.t_ms == 100, "se perdió el ciego (%s)", s.tipo);
    OK(cev_sacar(&c, &s) && !strcmp(s.extra, "\"n\":2") && s.ts == 1795000000u, "primera hora de la sonda 2");
    OK(cev_sacar(&c, &s) && !strcmp(s.extra, "\"n\":7") && s.ts == 1795000001u, "primera hora de la sonda 7");

    /* llega uno nuevo: sale la repetición más antigua, no el más antiguo */
    cev_iniciar(&c);
    cev_poner(&c, &ciego);
    for (int i = 0; i < CEV_CAP - 1; i++) {                    /* posiciones 1…31; la 11 y la 21 repiten la 1 */
        cev_t e = ev("falla_sonda", i == 10 || i == 20 ? 0 : i, (uint32_t)i);
        cev_poner(&c, &e);
    }
    cev_t nuevo = { .tipo = "bateria_baja", .t_ms = 999 };
    cev_poner(&c, &nuevo);
    int ceros = 0; uint32_t segundo = 0, ultimo = 0;
    OK(c.n == CEV_CAP && c.perdidos == 1, "n=%d perdidos=%u", c.n, (unsigned)c.perdidos);
    for (int i = 0; cev_sacar(&c, &s); i++) {
        if (i == 0) OK(!strcmp(s.tipo, "ciego"), "salió el ciego sin ser repetición");
        if (!strcmp(s.extra, "\"n\":0") && ceros++ == 1) segundo = s.t_ms;
        ultimo = s.t_ms;
    }
    OK(ceros == 2 && segundo == 20 && ultimo == 999, "salió la repetición equivocada (%d, %u, %u)", ceros, (unsigned)segundo, (unsigned)ultimo);

    /* hay una repetición en la cola y el que llega también repite: sale la de la cola (la más antigua) y el nuevo entra */
    cev_iniciar(&c);
    for (int i = 0; i < CEV_CAP; i++) { cev_t e = ev("falla_sonda", i == 9 ? 0 : i, 1); cev_poner(&c, &e); }
    cev_t rep = ev("falla_sonda", 5, 7);
    cev_poner(&c, &rep);
    int entraron = 0;
    while (cev_sacar(&c, &s)) entraron += s.t_ms == 7;
    OK(entraron == 1 && c.perdidos == 1, "el nuevo no entró habiendo otra repetición más antigua");

    /* la única repetición es el que llega: no entra y se cuenta. Mismo tipo con otros campos, o mismos campos con otro
     * tipo, no es repetición: sale el más antiguo, como antes. Un `fuga` repetido no sale por esta regla */
    static const struct { const char *tipo; int n; int primero; int entra; } CASOS[] = {
        { "falla_sonda", 5, 0, 0 }, { "falla_sonda", 90, 1, 1 }, { "falla_adc", 5, 1, 1 }, { "fuga", 900, 1, 1 },
    };
    for (size_t k = 0; k < sizeof CASOS / sizeof CASOS[0]; k++) {
        cev_iniciar(&c);
        for (int i = 0; i < CEV_CAP; i++) { cev_t e = ev(i == 31 ? "fuga" : "falla_sonda", i == 31 ? 900 : i, 0); cev_poner(&c, &e); }
        cev_t e = ev(CASOS[k].tipo, CASOS[k].n, 7);
        cev_poner(&c, &e);
        int entro = 0, fugas_k = 0, n0 = -1;
        for (int i = 0; cev_sacar(&c, &s); i++) {
            if (i == 0) sscanf(s.extra, "\"n\":%d", &n0);
            entro += s.t_ms == 7;
            fugas_k += !strcmp(s.tipo, "fuga");
        }
        OK(n0 == CASOS[k].primero && entro == CASOS[k].entra && c.perdidos == 1 && fugas_k == 1 + !strcmp(CASOS[k].tipo, "fuga"),
           "caso %zu: primero %d, entró %d, fugas %d, perdidos %u", k, n0, entro, fugas_k, (unsigned)c.perdidos);
    }
    /* bajos de #307: repetición pegada a su original, y repetición en las posiciones 1 y 31 (la primera y la última que
     * pueden serlo). Sale la copia, la original queda */
    static const struct { int copia, original; } PARES[] = { { 17, 16 }, { 1, 0 }, { 31, 0 } };
    for (size_t k = 0; k < sizeof PARES / sizeof PARES[0]; k++) {
        cev_iniciar(&c);
        for (int i = 0; i < CEV_CAP; i++) {
            cev_t e = ev("falla_sonda", i == PARES[k].copia ? PARES[k].original : i, (uint32_t)i);
            cev_poner(&c, &e);
        }
        cev_t otro = ev("bateria_baja", 0, 999);
        cev_poner(&c, &otro);
        int esta_copia = 0, esta_original = 0;
        while (cev_sacar(&c, &s)) {
            esta_copia += s.t_ms == (uint32_t)PARES[k].copia;
            esta_original += s.t_ms == (uint32_t)PARES[k].original;
        }
        OK(!esta_copia && esta_original == 1 && c.perdidos == 1, "par %zu: copia %d, original %d", k, esta_copia, esta_original);
    }

    /* la única repetición es el que llega y repite al último de la cola: no entra */
    cev_iniciar(&c);
    for (int i = 0; i < CEV_CAP; i++) { cev_t e = ev("falla_sonda", i, (uint32_t)i); cev_poner(&c, &e); }
    cev_t ultima = ev("falla_sonda", CEV_CAP - 1, 999);
    OK(cev_poner(&c, &ultima), "crítico no aceptado");
    int n_cola = 0, entro_rep = 0, primero = 0;
    while (cev_sacar(&c, &s)) { primero += s.t_ms == 0; entro_rep += s.t_ms == 999; n_cola++; }
    OK(n_cola == CEV_CAP && !entro_rep && primero == 1 && c.perdidos == 1, "repetición de la última: entró %d", entro_rep);

    /* misma sonda con otra clase (los campos como los arma la protección): no es repetición, sale el más antiguo */
    cev_iniciar(&c);
    for (int i = 0; i < CEV_CAP; i++) {
        cev_t e = { .tipo = "falla_sonda", .t_ms = (uint32_t)i };
        snprintf(e.extra, sizeof e.extra, "\"sonda\":%d,\"clase\":\"abierta\"", i);
        cev_poner(&c, &e);
    }
    cev_t corto = { .tipo = "falla_sonda", .t_ms = 999, .extra = "\"sonda\":5,\"clase\":\"corto\"" };
    cev_poner(&c, &corto);
    OK(cev_sacar(&c, &s) && s.t_ms == 1, "con otra clase no salió el más antiguo (%u)", (unsigned)s.t_ms);

    cev_iniciar(&c);                                           /* sin llenar, las repeticiones se guardan todas */
    for (int i = 0; i < CEV_CAP; i++) { cev_t e = ev("falla_sonda", 2, 0); cev_poner(&c, &e); }
    OK(c.n == CEV_CAP && c.perdidos == 0, "descartó sin estar llena");

    /* los críticos de FR-PUB-04 */
    const char *crit[] = { "fuga", "falla_valvula", "movimiento_manual", "falla_sonda", "falla_adc", "falla_vref",
                           "bomba_seco", "bomba_bloqueada", "ciclado_anormal", "bateria_baja", "bateria_critica", "flotador_falla", "consumo_casa_cerrada", "falla_nvs", "ciego" };
    for (size_t i = 0; i < sizeof crit / sizeof crit[0]; i++) OK(cev_es_critico(crit[i]), "%s no crítico", crit[i]);
    OK(!cev_es_critico("orden_rechazada") && !cev_es_critico(NULL) && !cev_es_critico(""), "no críticos");

    printf("cola_eventos: %d fallos\n", fallos);
    return fallos != 0;
}
