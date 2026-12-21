/* TC-IO-A8 · FR-IO-06 (P49) · una lectura perdida de un ADS1115 no cierra el agua. Corre el lector real (es_ads_medir) y
 * el núcleo de protección, con un convertidor falso que pierde las lecturas que diga cada caso. Con «antes» usa la regla
 * anterior (una lectura perdida = caído, reintento a los 5 s) para comprobar que la prueba ve el defecto. */
#include <stdio.h>
#include <string.h>
#include "proteccion.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { int niv, adc, sonda, vref, ciego, fuga; bool cerrado; uint32_t t_adc, t_cierre, t_fuga; int primera; } res_t;
static float g_v[ES_N_ADS][4];
static uint32_t g_ciclo;
static bool (*g_pierde)(int k, uint32_t ciclo);
static bool g_antes, g_varia;                                  /* g_varia: el ciclo se corre hasta 19 ms, como en el nodo */
static int g_lecturas[ES_N_ADS];
static uint32_t g_nivel_malo = 0xFFFFFFFFu;                    /* ciclo con el transductor fuera de rango */

static bool leer(int k, int c, float *v)
{
    if (c == 0) g_lecturas[k]++;
    if (g_pierde(k, g_ciclo) && c == 2) return false;      /* falla a mitad: los canales 0 y 1 ya se leyeron */
    *v = k == 2 && c == 0 && g_ciclo == g_nivel_malo ? 0.3f : g_v[k][c];
    return true;
}

static bool medir_antes(es_ads_t m[ES_N_ADS], uint32_t t)
{
    for (int k = 0; k < ES_N_ADS; k++) {
        if (m[k].decidido && !m[k].ok && t - m[k].intento_ms < 5000u) continue;
        bool bien = true;
        for (int c = 0; c < 4 && bien; c++) bien = leer(k, c, &m[k].v[c]);
        m[k].ok = bien; m[k].decidido = true; m[k].intento_ms = t;
    }
    return true;
}

static res_t correr(bool (*pierde)(int, uint32_t), uint32_t seg, uint32_t t0, uint32_t moja_ms, bool casa_cerrada)
{
    prot_t p; prot_config_t c; prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false };
    es_ads_t m[ES_N_ADS] = { 0 };
    res_t r = { .primera = -1 };
    prot_config_fabrica(&c);
    c.casa_cerrada = casa_cerrada;
    prot_iniciar(&p, &c, &nvs, t0);
    for (int i = 0; i < 8; i++) g_v[i / 4][i % 4] = 1.65f;
    g_v[2][0] = 1.2f; g_v[2][1] = 1.0f; g_v[2][2] = 13.2f / 6.0f; g_v[2][3] = 3.3f;
    g_pierde = pierde; g_ciclo = 0;
    memset(g_lecturas, 0, sizeof g_lecturas);
    for (uint32_t d = 0; d < seg * 1000u; d += 10) {
        uint32_t t = t0 + d;
        prot_entrada_t e = { .t_ms = t, .t_s = d / 1000, .fin_abierta = true, .flotador_agua = true, .red_presente = true, .conectado = true };
        prot_salida_t s;
        if (moja_ms && d == moja_ms) g_v[0][0] = 0.18f * 3.3f;
        if (d % 250 == 0) {
            bool listas = g_antes ? medir_antes(m, t) : es_ads_medir(m, t + (g_varia ? g_ciclo * 7u % 20u : 0), leer);
            g_ciclo++;
            if (listas) {
                if (r.primera < 0) r.primera = (int)d;
                e.hay_medidas = true;
                for (int k = 0; k < ES_N_ADS; k++) { e.ads_ok[k] = m[k].ok; e.ads_repetida[k] = es_ads_repetida(&m[k]); }
                for (int i = 0; i < 8; i++) e.v_sonda[i] = m[i / 4].v[i % 4];
                e.v_nivel = m[2].v[0]; e.v_presion = m[2].v[1]; e.v_bat = m[2].v[2]; e.v_ref = m[2].v[3];
            }
        }
        prot_paso(&p, &e, &s);
        if (d > 5000 && !p.nivel_valido) r.niv++;
        for (int i = 0; i < s.n_ev; i++) {
            if (s.ev[i].tipo == PEV_FALLA_ADC) { if (!r.adc++) r.t_adc = d; }
            if (s.ev[i].tipo == PEV_FALLA_SONDA) r.sonda++;
            if (s.ev[i].tipo == PEV_FALLA_VREF && s.ev[i].a) r.vref++;
            if (s.ev[i].tipo == PEV_CIEGO) r.ciego++;
            if (s.ev[i].tipo == PEV_FUGA) { if (!r.fuga++) r.t_fuga = d; }
        }
        if (s.in1 && !r.cerrado) { r.cerrado = true; r.t_cierre = d; }
    }
    return r;
}

static int K, DESDE, N;                                        /* el ADS K pierde N ciclos desde DESDE */
static bool rafaga(int k, uint32_t c) { return k == K && c >= (uint32_t)DESDE && c < (uint32_t)(DESDE + N); }
static bool salteada(int k, uint32_t c) { return k == K && c >= 20 && c % 3 != 0; }      /* dos de cada tres, sin fin */
static bool todos_uno(int k, uint32_t c) { (void)k; return c == 40; }
static bool uno_de_cinco(int k, uint32_t c) { return k == K && c >= 20 && c % 5 != 0; }
static bool ratos_2s(int k, uint32_t c) { return k == K && c >= 20 && c / 8 % 2; }      /* 2 s sin leer y 2 s bien */
static uint32_t g_azar;
static int PCT;
static bool azar(int k, uint32_t c) { (void)c; if (k != K) return false; g_azar = g_azar * 1103515245u + 12345u; return (int)(g_azar >> 16 & 0x7FFF) % 100 < PCT; }
static bool nada(int k, uint32_t c) { (void)k; (void)c; return false; }
static bool cada_4s(int k, uint32_t c) { return k == K && c >= 20 && c % 16 != 0; }

int main(int argc, char **argv)
{
    g_antes = argc > 1 && !strcmp(argv[1], "antes");
    const uint32_t T0[] = { 0, 0xFFFFFFFFu - 9000u + 1u };       /* y con el reloj de ms dando la vuelta */
    for (int z = 0; z < 2; z++) for (K = 0; K < ES_N_ADS; K++) {
        for (N = 1; N <= 2; N++) for (DESDE = 0; DESDE < 45; DESDE += 11) {     /* 0: desde el arranque */
            res_t r = correr(rafaga, 40, T0[z], 0, true);
            OK(!r.cerrado && !r.adc && !r.sonda && !r.vref && !r.ciego && !r.fuga,
               "ADS %d, %d perdidas desde %d: cerrado=%d adc=%d sonda=%d vref=%d", K, N, DESDE, r.cerrado, r.adc, r.sonda, r.vref);
        }
        res_t r = correr(salteada, 120, T0[z], 0, true);
        OK(!r.cerrado && !r.adc && !r.fuga, "ADS %d salteado: cerrado=%d adc=%d", K, r.cerrado, r.adc);
        N = 100000; DESDE = 40;                                      /* caído de verdad a los 10 s: FR-IO-06 */
        r = correr(rafaga, 40, T0[z], 0, true);
        OK(r.adc == 1 && r.t_adc - 10000u <= 2000u, "ADS %d caído: adc=%d a %u ms", K, r.adc, (unsigned)r.t_adc);
        OK(r.sonda == (K < 2 ? 4 : 0), "ADS %d caído: falla_sonda=%d", K, r.sonda);
        OK(r.cerrado && r.t_cierre - 10000u <= (K < 2 ? 2500u : 6100u), "ADS %d caído: cierre a %u ms", K, (unsigned)r.t_cierre);
        OK(g_lecturas[K] >= 40 + 3 + 27 && g_lecturas[K] <= 40 + 3 + 30, "ADS %d: %d intentos, uno por segundo", K, g_lecturas[K]);
        r = correr(rafaga, 40, T0[z], 0, false);
        OK(!r.cerrado && r.adc == 1, "ADS %d caído con la casa abierta: cerrado=%d", K, r.cerrado);
        DESDE = 0;                                                   /* caído desde el arranque: se decide y protege */
        r = correr(rafaga, 40, T0[z], 0, true);
        OK(r.adc == 1 && r.t_adc <= 2000u && r.primera == 500 && r.cerrado, "ADS %d muerto al arrancar: adc=%d a %u, primera %d", K, r.adc, (unsigned)r.t_adc, r.primera);
        r = correr(cada_4s, 60, T0[z], 0, true);                     /* responde un ciclo cada 4 s: cae, no se esconde */
        OK(r.adc == 1 && r.cerrado && r.t_cierre <= 11100u, "ADS %d casi muerto: adc=%d cierre a %u ms", K, r.adc, (unsigned)r.t_cierre);
        r = correr(uno_de_cinco, 300, T0[z], 0, true);               /* una buena suelta no lo levanta: el nodo se protege */
        OK(r.adc == 1 && r.cerrado && r.t_cierre <= 11100u, "ADS %d uno de cinco: adc=%d cierre a %u ms", K, r.adc, (unsigned)r.t_cierre);
        r = correr(ratos_2s, 300, T0[z], 0, true);
        OK(r.adc >= 1 && r.cerrado && r.t_cierre <= 15000u, "ADS %d a ratos de 2 s: adc=%d cierre a %u ms", K, r.adc, (unsigned)r.t_cierre);
        g_azar = 7; PCT = 50;
        r = correr(azar, 600, T0[z], 0, true);
        OK(r.cerrado && r.adc <= 100, "ADS %d, la mitad perdidas al azar 10 min: adc=%d cerrado=%d", K, r.adc, r.cerrado);
        N = 8; DESDE = 40;                                           /* 2 s caído: vuelve tras 3 lecturas buenas seguidas */
        r = correr(rafaga, 40, T0[z], 0, false);
        OK(r.adc == 1 && !r.vref, "ADS %d 2 s caído y vuelve: adc=%d vref=%d", K, r.adc, r.vref);
    }
    res_t r = correr(todos_uno, 40, 0, 0, true);                     /* un golpe en el bus: los tres a la vez */
    OK(!r.cerrado && !r.adc && !r.vref, "los tres una vez: cerrado=%d adc=%d", r.cerrado, r.adc);
    r = correr(nada, 40, 0, 0, true);
    OK(!r.cerrado && !r.adc && r.primera == 0, "sin pérdidas: primera medida a %d ms", r.primera);
    /* 0x4A: los 3 s de comprobación también cuentan para los 5 s de falla_vref; los cortes cortos no llegan */
    K = 2; DESDE = 40;
    int corte = 0;
    for (N = 3; N < 40 && !corte; N++) if (correr(rafaga, 40, 0, 0, true).cerrado) corte = N * 250;
    OK(corte == 3750, "corte del 0x4A que ya cierra: %d ms", corte);
    /* Una lectura mala del nivel y dos perdidas detrás siguen siendo UNA lectura mala (P40) */
    K = 2; N = 2; DESDE = 41; g_nivel_malo = 40;
    r = correr(rafaga, 40, 0, 0, true);
    OK(!r.niv, "nivel no válido con una sola lectura mala repetida (%d pasos)", r.niv);
    g_nivel_malo = 0xFFFFFFFFu;
    /* Las perdidas no guardan valores a medias: el canal 0 ya leído no se usa */
    es_ads_t m[ES_N_ADS] = { 0 };
    g_pierde = nada; es_ads_medir(m, 0, leer);
    K = 0; N = 100000; DESDE = 0; g_pierde = rafaga; g_v[0][0] = 9.0f; es_ads_medir(m, 250, leer);
    OK(m[0].v[0] < 9.0f && es_ads_repetida(&m[0]) && !es_ads_repetida(&m[1]), "lectura a medias guardada");
    /* Levantarlo pide 3 buenas SEGUIDAS, una por segundo */
    es_ads_medir(m, 500, leer); es_ads_medir(m, 750, leer);
    OK(!m[0].ok && !es_ads_repetida(&m[0]), "a los 3 fallos está caído");
    const bool SALE[] = { true, true, false, true, true, true };
    for (int i = 0; i < 6; i++) { g_pierde = SALE[i] ? nada : rafaga; es_ads_medir(m, 1750u + 1000u * (uint32_t)i, leer);
        OK(m[0].ok == (i == 5), "levantado en el intento %d", i); OK(i == 5 || m[0].fallos >= ES_ADS_FALLOS, "la autoprueba lo ve caído"); }
    /* La fuga se sigue viendo aunque se pierdan lecturas: 0 a 2 perdidas en cualquier punto de la confirmación */
    K = 0;
    for (N = 0; N <= 2; N++) for (DESDE = 40; DESDE < 46; DESDE++) {
        r = correr(rafaga, 20, 0, 10000, true);
        OK(r.fuga == 1 && r.cerrado && r.t_fuga - 10000u <= 1250u + 250u * (uint32_t)N, "fuga con %d perdidas en %d: a %u ms", N, DESDE, (unsigned)(r.t_fuga - 10000u));
    }
    /* TC-FUG-A9 · FR-FUG-01: la sonda se moja con su convertidor cayéndose, en cualquier punto del corte, con la casa abierta */
    const int CORTES[] = { 3, 4, 5, 6, 7, 8, 20, 40, 120 };
    for (int j = 0; j < 2; j++) {
        uint32_t agua = 0, vuelta = 0;
        g_varia = j;
        for (int i = 0; i < 9; i++) for (DESDE = 34; DESDE <= 44; DESDE++) for (uint32_t moja = 10000; moja < 10250; moja += 60) {
            N = CORTES[i];
            r = correr(rafaga, 60, 0, moja, false);
            uint32_t fin = (uint32_t)(DESDE + N) * 250u;
            OK(r.fuga >= 1 && r.cerrado, "fuga con un corte de %d ciclos en %d: no cierra", N, DESDE);
            if (N <= 8 && r.t_cierre - moja > agua) agua = r.t_cierre - moja;
            if (N > 8 && r.t_cierre > fin && r.t_cierre - fin > vuelta) vuelta = r.t_cierre - fin;
        }
        OK(agua <= 7000, "cortes de hasta 2 s: cierre a los %u ms del agua", (unsigned)agua);
        OK(vuelta <= 5000, "cortes largos: cierre a los %u ms de volver", (unsigned)vuelta);
        printf("fuga con el convertidor cayéndose: %u ms desde el agua, %u ms desde que vuelve\n", (unsigned)agua, (unsigned)vuelta);
        int c2 = 0;
        K = 2;
        for (int d = 40; d < 44; d++) for (N = 3; N < 40; N++) { DESDE = d; if (correr(rafaga, 40, 0, 0, true).cerrado) { if (!c2 || N * 250 < c2) c2 = N * 250; break; } }
        OK(c2 >= 2500 && c2 <= 4000, "corte del 0x4A que cierra: %d ms", c2);
        printf("corte del 0x4A que cierra: %d ms\n", c2);
        K = 0;
    }
    g_varia = false;
    printf("test_ads_sueltos%s: %d fallos\n", g_antes ? " (regla anterior)" : "", fallos);
    return fallos != 0;
}
