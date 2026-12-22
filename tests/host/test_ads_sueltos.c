/* TC-IO-A8 · FR-IO-06 (P49) · una lectura perdida de un ADS1115 no cierra el agua. Corre el lector real (es_ads_medir) y
 * el núcleo de protección, con un convertidor falso que pierde las lecturas que diga cada caso. Con «antes» usa la regla
 * anterior (una lectura perdida = caído, reintento a los 5 s) para comprobar que la prueba ve el defecto. */
#include <stdio.h>
#include <string.h>
#include "proteccion.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { int niv, adc, sonda, vref, ciego, fuga; bool cerrado; int cierres; uint32_t t_adc, t_cierre, t_fuga; int primera; } res_t;
static float g_v[ES_N_ADS][4];
static uint32_t g_ciclo;
static bool (*g_pierde)(int k, uint32_t ciclo);
static bool g_antes;
static int g_varia;                                            /* el ciclo se corre hasta 19 ms, como en el nodo: 1 con un patrón, 2 al azar */
static int g_seca_cada, g_buenas;                              /* una de cada N lecturas buenas de la sonda mojada sale seca */
static uint32_t g_dado = 1;
static uint32_t corre(uint32_t ciclo) { if (g_varia < 2) return g_varia ? ciclo * 7u % 20u : 0; g_dado = g_dado * 1103515245u + 12345u; return (g_dado >> 16) % 20u; }
static int g_lecturas[ES_N_ADS];
static uint32_t g_nivel_malo = 0xFFFFFFFFu;                    /* ciclo con el transductor fuera de rango */

static bool leer(int k, int c, float *v)
{
    if (c == 0) g_lecturas[k]++;
    if (g_pierde(k, g_ciclo) && c == 2) return false;      /* falla a mitad: los canales 0 y 1 ya se leyeron */
    if (k == 0 && c == 0 && g_seca_cada && !g_pierde(k, g_ciclo) && ++g_buenas % g_seca_cada == 0) { *v = 1.65f; return true; }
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
    prot_t p; prot_config_t c; prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    es_ads_t m[ES_N_ADS] = { 0 };
    res_t r = { .primera = -1 };
    bool in1 = false;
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
        if (moja_ms && d >= moja_ms) g_v[0][0] = 0.18f * 3.3f;
        if (d % 250 == 0) {
            bool listas = g_antes ? medir_antes(m, t) : es_ads_medir(m, t + corre(g_ciclo), leer);
            g_ciclo++;
            if (listas) {
                if (r.primera < 0) r.primera = (int)d;
                e.hay_medidas = true;
                for (int k = 0; k < ES_N_ADS; k++) { e.ads_ok[k] = m[k].ok; e.ads_repetida[k] = es_ads_repetida(&m[k]); e.ads_fresca[k] = m[k].fresca; }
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
        if (s.in1 && !in1) r.cierres++;
        in1 = s.in1;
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

/* n ciclos de medidas directos al núcleo con el 0x48 caído: `fresca` = llegó una lectura; devuelve los eventos `fuga` */
static uint32_t n_t, n_zum;                                    /* n_zum: pasos con el zumbador sonando */
static bool n_boton;
static int n_k;                                                /* el convertidor caído: 0x48 o 0x49 */
static int caido(prot_t *p, int n, bool fresca, float x)
{
    int f = 0;
    for (int i = 0; i < n * 25; i++, n_t += 10) {
        prot_entrada_t e = { .t_ms = n_t, .t_s = n_t / 1000, .fin_abierta = true, .flotador_agua = true, .red_presente = true, .conectado = true, .boton = n_boton };
        prot_salida_t s;
        if (i % 25 == 0) {
            e.hay_medidas = true;
            for (int k = 0; k < ES_N_ADS; k++) e.ads_ok[k] = e.ads_fresca[k] = k != n_k;
            e.ads_fresca[n_k] = fresca;
            for (int c = 0; c < 8; c++) e.v_sonda[c] = 1.65f;
            e.v_sonda[n_k * 4] = x * 3.3f;
            e.v_nivel = 1.2f; e.v_presion = 1.0f; e.v_bat = 13.2f / 6.0f; e.v_ref = 3.3f;
        }
        prot_paso(p, &e, &s);
        n_zum += s.zumbador;
        for (int j = 0; j < s.n_ev; j++) f += s.ev[j].tipo == PEV_FUGA;
    }
    return f;
}
static void nucleo_caido(void)                                 /* P52 */
{
    prot_t p; prot_config_t c; prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    prot_config_fabrica(&c);
    c.casa_cerrada = false;
    prot_iniciar(&p, &c, &nvs, 0);
    OK(caido(&p, 40, false, 0.18f) == 0, "un valor viejo, sin lectura nueva, cuenta para la fuga");
    OK(!prot_sonda_mojada(&p), "un valor viejo cuenta como mojada para abrir");
    OK(caido(&p, 3, true, 0.18f) == 0 && prot_sonda_mojada(&p), "caído y con una lectura nueva mojada, se puede abrir (P53)");
    OK(caido(&p, 40, false, 0.5f) == 0, "confirma con 3");
    OK(prot_sonda_mojada(&p) && !p.val.bloqueo_fuga, "caído, se olvida que la última lectura fue mojada (P53)");
    OK(caido(&p, 1, true, 0.18f) == 1 && p.val.bloqueo_fuga && p.val.cerrada_por == VCP_FUGA, "la cuarta no cierra");
    OK(caido(&p, 5, false, 0.5f) + caido(&p, 5, true, 0.18f) == 0, "la misma fuga repite el evento");
    OK(caido(&p, 1, true, 0.5f) == 0 && caido(&p, 4, true, 0.18f) == 1, "una fuga nueva tras secarse no avisa");
    p.val.bloqueo_fuga = false; p.val.estado = VAL_ABIERTA;    /* alguien quitó el bloqueo y abrió con la sonda aún mojada */
    OK(caido(&p, 3, false, 0.18f) == 0 && caido(&p, 1, true, 0.18f) == 1 && p.val.bloqueo_fuga, "abierta sin bloqueo y mojada: no vuelve a cerrar");
    c.sonda_activa[0] = false; prot_reconfigurar(&p, &c); caido(&p, 2, true, 0.18f);
    c.sonda_activa[0] = true; prot_reconfigurar(&p, &c);
    OK(caido(&p, 3, true, 0.18f) == 0 && caido(&p, 1, true, 0.18f) == 1, "tras activarla de nuevo empieza de cero");
}
/* La fuga ya dicha se olvida tras 60 s sin lecturas buenas: se secó sin que nadie lo viera, se abrió con la palanca y hay otra */
static void fuga_nueva_tras_un_corte(void)
{
    for (n_k = 0; n_k < 2; n_k++) for (int largo = 0; largo < 2; largo++) {
        prot_t p; prot_config_t c; prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
        prot_config_fabrica(&c);
        c.casa_cerrada = false;
        n_t = largo ? 0xFFFFFFFFu - 30000u : 0;                /* y con el reloj de ms dando la vuelta */
        prot_iniciar(&p, &c, &nvs, n_t);
        caido(&p, 8, false, 0.18f);                            /* los finales de carrera se estabilizan */
        OK(caido(&p, 4, true, 0.18f) == 1 && p.val.bloqueo_fuga, "la primera fuga no cierra");
        p.val.estado = VAL_ABIERTA;                            /* V15: la palanca abre y el bloqueo sigue */
        int f = caido(&p, largo ? 244 : 220, false, 0.18f) + caido(&p, 3, true, 0.18f);
        OK(f == 0 && p.val.estado == VAL_ABIERTA, "una fuga nueva con menos de 4 muestras: %d", f);
        f += caido(&p, 1, true, 0.18f);
        OK(f == largo && (p.val.estado != VAL_ABIERTA) == largo, "corte de %d s: %d fugas, estado %d", largo ? 61 : 55, f, p.val.estado);
    }
}
/* Válvula trabada (V20) y un convertidor casi muerto que da una lectura mojada cada 65 s, 1 h: un intento cada 4 lecturas, no uno por lectura */
static void trabada_casi_muerto(void)
{
    n_k = 0;
    prot_t p; prot_config_t c; prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    prot_config_fabrica(&c);
    c.casa_cerrada = false;
    prot_iniciar(&p, &c, &nvs, n_t);
    caido(&p, 8, false, 0.18f);
    int f = 0;
    for (int i = 0; i < 4; i++) f += caido(&p, 259, false, 0.18f) + caido(&p, 1, true, 0.18f);
    OK(f == 1, "la primera fuga, con una lectura cada 65 s: %d", f);
    for (int i = 0; i < 55; i++) f += caido(&p, 259, false, 0.18f) + caido(&p, 1, true, 0.18f);
    OK(p.val.estado == VAL_FALLA && f > 1 && f <= 15, "trabada: %d eventos en 1 h, estado %d", f, p.val.estado);
}
/* FR-LOC-01/02 con el convertidor contestando a ratos: suena seguido, la pulsación lo calla y no empieza de nuevo */
static void alarma_a_ratos(void)
{
    for (int k = 0; k < 2; k++) {
        prot_t p; prot_config_t c; prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
        prot_config_fabrica(&c);
        c.casa_cerrada = false;
        prot_iniciar(&p, &c, &nvs, n_t);
        caido(&p, 8, false, 0.18f);
        OK(caido(&p, 4, true, 0.18f) == 1, "alarma: la fuga no se confirma");
        n_zum = 0;
        for (int i = 0; i < 40; i++) { caido(&p, 4, false, 0.18f); caido(&p, 1, true, 0.18f); }      /* 50 s */
        OK(n_zum >= 2400 && n_zum <= 2600, "suena %u de 5000 pasos", (unsigned)n_zum);
        if (k) { n_boton = true; caido(&p, 2, false, 0.18f); n_boton = false; caido(&p, 2, false, 0.18f); }
        else for (int i = 0; i < (int)c.zumbador_min * 48; i++) { caido(&p, 4, false, 0.18f); caido(&p, 1, true, 0.18f); }
        n_zum = 0;
        for (int i = 0; i < 200; i++) { caido(&p, 4, false, 0.18f); caido(&p, 1, true, 0.18f); }
        OK(n_zum == 0, "%s: sigue sonando (%u)", k ? "tras la pulsación" : "pasados los minutos", (unsigned)n_zum);
        OK(caido(&p, 1, true, 0.5f) == 0 && !p.fuga_activa, "seca: la alarma sigue");
    }
}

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
    for (int j = 0; j < 3; j++) {
        uint32_t agua = 0, vuelta = 0;
        g_varia = j;
        for (N = 3; N <= 120; N += N < 20 ? 1 : 20) for (DESDE = 34; DESDE <= 44; DESDE++) for (uint32_t moja = 10000; moja < 10250; moja += 60) {
            r = correr(rafaga, 60, 0, moja, false);
            uint32_t fin = (uint32_t)(DESDE + N) * 250u;
            OK(r.fuga == 1 && r.cierres == 1, "corte de %d ciclos en %d: fuga %d, cierres %d", N, DESDE, r.fuga, r.cierres);
            if (N <= 8 && r.t_cierre - moja > agua) agua = r.t_cierre - moja;
            if (N > 8 && r.t_cierre > fin && r.t_cierre - fin > vuelta) vuelta = r.t_cierre - fin;
        }
        OK(agua <= 8000, "cortes de hasta 2 s: cierre a los %u ms del agua", (unsigned)agua);
        OK(vuelta <= 6000, "cortes largos: cierre a los %u ms de volver", (unsigned)vuelta);
        printf("fuga con el convertidor cayéndose: %u ms desde el agua, %u ms desde que vuelve\n", (unsigned)agua, (unsigned)vuelta);
        /* P52: un convertidor que contesta a ratos y no se levanta nunca. Cierra una vez, con un evento, y no insiste con el motor */
        struct { const char *n; bool (*f)(int, uint32_t); } RATOS[] = { { "2 s sí y 2 s no", ratos_2s }, { "1 de cada 5", uno_de_cinco }, { "la mitad al azar", azar } };
        DESDE = 40;
        for (int i = 0; i < 3; i++) {
            uint32_t peor = 0;
            for (uint32_t moja = 10000; moja < 14000; moja += 210) {
                g_azar = 7 + moja; PCT = 50;
                r = correr(RATOS[i].f, 600, 0, moja, false);
                OK(r.fuga == 1 && r.cierres == 1, "%s, agua a los %u: fuga %d, cierres %d", RATOS[i].n, (unsigned)moja, r.fuga, r.cierres);
                if (r.t_cierre - moja > peor) peor = r.t_cierre - moja;
            }
            printf("%s: cierre a los %u ms\n", RATOS[i].n, (unsigned)peor);
            OK(peor <= 60000, "%s: %u ms", RATOS[i].n, (unsigned)peor);
            g_azar = 7;                                           /* seca: ni fuga ni cierre con la casa abierta */
            r = correr(RATOS[i].f, 600, 0, 0, false);
            OK(!r.fuga && !r.cerrado && r.adc >= 1, "%s, seca: fuga %d, cerrado %d", RATOS[i].n, r.fuga, r.cerrado);
        }
        /* Una lectura seca entre las mojadas borra la cuenta, también caído */
        g_seca_cada = 4;
        r = correr(ratos_2s, 600, 0, 10000, false);
        OK(!r.fuga && !r.cerrado, "mojada y seca a ratos: fuga %d", r.fuga);
        g_seca_cada = 5;
        r = correr(ratos_2s, 60, 0, 10000, false);
        OK(r.fuga >= 1 && r.cerrado, "cuatro mojadas y una seca: no cierra");
        g_seca_cada = 0;
        int c2 = 0;
        K = 2;
        for (int d = 40; d < 44; d++) for (N = 3; N < 40; N++) { DESDE = d; if (correr(rafaga, 40, 0, 0, true).cerrado) { if (!c2 || N * 250 < c2) c2 = N * 250; break; } }
        OK(c2 >= 2500 && c2 <= 4000, "corte del 0x4A que cierra: %d ms", c2);
        printf("corte del 0x4A que cierra: %d ms\n", c2);
        K = 0;
    }
    g_varia = 0;
    nucleo_caido();
    fuga_nueva_tras_un_corte();
    trabada_casi_muerto();
    alarma_a_ratos();
    printf("test_ads_sueltos%s: %d fallos\n", g_antes ? " (regla anterior)" : "", fallos);
    return fallos != 0;
}
