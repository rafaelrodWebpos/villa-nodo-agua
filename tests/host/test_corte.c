/* A-38 · FR-MED-11…17 (FSD §6.8): la lógica pura del corte por consumo. Un caso por argumento, como test_proteccion. */
#include "corte.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d ", __func__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
#define H 3600u
#define SIN -1000.0
#define POCO 0.01                       /* corte activo y sin margen que cuente: el límite es 50 (50,02 con el nivel) */

/* Nodo de prueba: la planta, la NVS y el reloj. Un paso por segundo */
static struct {
    corte_t c; cor_cfg_t cfg; uint32_t t; bool permitido; double cm;      /* cm = SIN: nivel no válido */
    cor_marcas_t m; bool dudoso, nvs_mala;
    cor_ventana_nvs_t v; size_t tam; cor_reloj_nvs_t r; bool hay_r;
    int cortes, avisos, esc_v, esc_r; cor_accion_t ult; uint32_t t_corte;
} N;

static void paso(double gal)
{
    N.t++;
    cor_entrada_t e = { N.t, gal, N.permitido, N.cm != SIN, (float)N.cm };
    cor_accion_t a = cor_paso(&N.c, &e);
    OK(!(a.cortar && a.solo_aviso), "las dos acciones a la vez");
    if (a.cortar) { N.cortes++; N.ult = a; N.t_corte = N.t; }
    if (a.solo_aviso) { N.avisos++; N.ult = a; }
    N.m = cor_marcas(&N.c);
    if (cor_toca_ventana(&N.c, N.t)) {
        if (!N.nvs_mala) { N.tam = cor_exportar(&N.c, N.t, &N.v); N.esc_v++; }
        cor_guardada(&N.c, N.t, !N.nvs_mala);
    }
    if (cor_toca_reloj(&N.c, N.t)) {
        if (!N.nvs_mala) { N.r = cor_exportar_reloj(&N.c, N.t); N.hay_r = true; N.esc_r++; }
        cor_reloj_guardado(&N.c, N.t, !N.nvs_mala);
    }
}
static void esperar(uint32_t s) { while (s--) paso(0); }
/* n galones, uno cada `cada` segundos */
static void agua(int n, uint32_t cada) { while (n--) { paso(1); esperar(cada - 1); } }
static void mover(double hasta, uint32_t s) { double d = (hasta - N.cm) / s; for (uint32_t i = 0; i < s; i++) { N.cm += d; paso(0); } }

static void cortar_corriente(uint32_t apagado)      /* reinicio: queda lo que estaba en la NVS */
{
    (void)apagado;                                  /* el tiempo apagado no se ve en ningún sitio */
    N.t = 5;
    cor_iniciar(&N.c, &N.cfg, &N.m, N.dudoso, N.t);
    cor_restaurar(&N.c, N.tam ? &N.v : NULL, N.tam, N.hay_r ? &N.r : NULL, N.t);
}
static void nuevo(double factor)                    /* corte activo salvo que se diga otra cosa */
{
    memset(&N, 0, sizeof N);
    N.cfg = (cor_cfg_t){ true, 50, 120 * 60, factor };
    N.m.modo_recibido = true;
    N.cm = 100;
    N.t = 4000000000u;                              /* el reloj desborda a mitad de los casos largos: 3,4 días después */
    cor_iniciar(&N.c, &N.cfg, &N.m, false, N.t);
    esperar(120);
}
static void casa(bool cerrada) { N.cfg.casa_cerrada = cerrada; cor_config(&N.c, &N.cfg, false, N.t); }

static void limite(void)
{
    static const struct { int gal; uint32_t en_min; int cortes; } C[] = {
        { 49, 119, 0 }, { 50, 119, 0 }, { 51, 119, 1 }, { 49, 121, 0 }, { 50, 121, 0 }, { 51, 121, 0 } };
    for (size_t i = 0; i < sizeof C / sizeof C[0]; i++) {
        nuevo(POCO);
        paso(1); esperar(C[i].en_min * 60 - 1 - 60); for (int k = 1; k < C[i].gal; k++) paso(1); esperar(300);
        OK(N.cortes == C[i].cortes, "%d gal en %u min: %d cortes", C[i].gal, (unsigned)C[i].en_min, N.cortes);
        if (N.cortes) OK(N.ult.gal > 50.9 && N.ult.gal < 51.1 && N.ult.ventana_min == 120 && !N.ult.por_nivel, "acción: %.2f", N.ult.gal);
    }
    nuevo(POCO); agua(200, 1); OK(N.cortes == 1 && N.c.bloqueo, "con la marca puesta no hay otro: %d", N.cortes);
    nuevo(POCO); for (int i = 0; i < 500; i++) paso(0.1);
    esperar(5); OK(N.cortes == 0, "50,0 gal en pulsos de 0,1 no es más de 50");
    /* igual con el nivel no válido: ahí no hay margen que tape el redondeo */
    nuevo(POCO); N.cm = SIN; esperar(400); for (int i = 0; i < 500; i++) { paso(0.1); esperar(5); }   /* 10 por tramo: la suma da 50,000006 */
    esperar(5); OK(N.cortes == 0, "50,0 gal sin nivel no es más de 50");
    paso(0.1); OK(N.cortes == 1, "50,1 gal sin nivel no cortó");
    paso(0.1); esperar(2); OK(N.cortes == 1, "50,1 gal sí");
    static const double P[] = { 0.2, 0.4, 0.7, 0.3, 0.05, 1.3 };
    for (size_t i = 0; i < sizeof P / sizeof P[0]; i++) {
        nuevo(POCO); N.cfg.corte_gal = 1000 * P[i]; cor_config(&N.c, &N.cfg, false, N.t);
        for (int k = 0; k < 1000; k++) paso(P[i]);
        esperar(2); OK(N.cortes == 0, "1000 pulsos de %.2f justo en el límite", P[i]); paso(P[i]); esperar(2); OK(N.cortes == 1, "y uno más de %.2f", P[i]);
    }
    nuevo(POCO); agua(51, 1); OK(N.t - N.t_corte <= 2, "tardó");
    N.m.solo_persona = true; N.m.bloqueo = false; cortar_corriente(0); OK(!N.c.solo_persona, "solo en persona sin marca");
    /* a 25 gal/h no se llega nunca: 50 en 2 h */
    nuevo(POCO); agua(25 * 30, 144); OK(N.cortes == 0, "25 gal/h cortó");
    nuevo(POCO); agua(27 * 5, 133); OK(N.cortes == 1, "27 gal/h no cortó");
}

static void cuenta_cero(void)
{
    nuevo(POCO); N.permitido = true; agua(60, 10); OK(N.cortes == 0, "dentro del periodo");
    N.permitido = false; esperar(60); OK(N.cortes == 0, "al acabar el periodo");
    nuevo(POCO); agua(40, 5); N.permitido = true; agua(30, 5); N.permitido = false; agua(20, 5); OK(N.cortes == 0, "40 antes y 20 después");
    agua(31, 1); esperar(2); OK(N.cortes == 1, "20 + 31 después del periodo");
    nuevo(POCO); casa(false); agua(60, 5); casa(true); agua(10, 5); OK(N.cortes == 0 && N.avisos == 1, "60 con la casa abierta y 10 cerrada: %d", N.avisos);
    nuevo(POCO); agua(30, 5); casa(true); agua(21, 5); esperar(2); OK(N.cortes == 1, "repetir el modo tocó la cuenta");
    nuevo(POCO); agua(30, 5); cor_config(&N.c, &N.cfg, true, N.t); agua(21, 5); OK(N.cortes == 0, "false y true en el mismo paso");
    nuevo(0); agua(51, 1); esperar(2); N.cfg.gal_por_cm = POCO; cor_config(&N.c, &N.cfg, false, N.t); agua(1, 5); OK(N.cortes == 0, "poner el factor no empezó de cero");
    nuevo(POCO); agua(40, 1); N.cfg.gal_por_cm = 0.02; cor_config(&N.c, &N.cfg, false, N.t); agua(11, 1); esperar(2); OK(N.cortes == 1, "cambiar un factor ya medido no borra la cuenta");
    /* un reinicio borra el periodo: ni lo gastado en él ni el nivel que bajó cortan después */
    nuevo(POCO); agua(40, 5); N.permitido = true; agua(60, 5); N.permitido = false; cortar_corriente(0); agua(20, 5); esperar(2); OK(N.cortes == 0, "reinicio dentro del periodo");
    nuevo(5); N.permitido = true; mover(80, 3000); N.permitido = false; cortar_corriente(0); esperar(300); OK(N.cortes == 0, "nivel bajado en el periodo y reinicio");
    /* pulso en el mismo paso en que acaba el periodo */
    nuevo(POCO); N.permitido = true; esperar(60); N.permitido = false; paso(51); esperar(2); OK(N.cortes == 1, "se perdió el pulso del borde");
}

static void ventana(void)
{
    /* cambiar la ventana: lo ya contado sigue con su edad */
    nuevo(POCO); agua(40, 5); esperar(40 * 60); N.cfg.ventana_s = 30 * 60; cor_config(&N.c, &N.cfg, false, N.t); agua(11, 5); esperar(2);
    OK(N.cortes == 0, "ventana de 30 min contó lo de hace 40");
    nuevo(POCO); N.cfg.ventana_s = 30 * 60; cor_config(&N.c, &N.cfg, false, N.t); agua(26, 60); N.cfg.ventana_s = 1440 * 60; cor_config(&N.c, &N.cfg, false, N.t);
    esperar(20 * H); agua(25, 5); esperar(2); OK(N.cortes == 1, "ventana de 24 h: %d", N.cortes);
    nuevo(POCO); N.cfg.ventana_s = 1440 * 60; cor_config(&N.c, &N.cfg, false, N.t); agua(26, 1); esperar(25 * H); agua(25, 1); OK(N.cortes == 0, "24 h: contó lo de hace 25 h");
    for (int i = 0; i < 40; i++) { N.cfg.ventana_s = (i % 2 ? 30 : 1440) * 60; cor_config(&N.c, &N.cfg, false, N.t); esperar(700); OK(N.c.n >= 1 && N.c.n <= COR_CAP, "tramos: %d", N.c.n); }
}

static void balance(void)
{
    static const struct { double cm; int gal; double factor; int cortes, avisos; bool nivel; } C[] = {
        { -13, 0, 5, 1, 0, true }, { -11, 0, 5, 0, 0, false }, { -6, 40, 5, 1, 0, true }, { 0, 60, 5, 0, 0, false }, { 0, 61, 5, 1, 0, false },
        { 38, 200, 5, 0, 0, false }, { 20, 200, 5, 1, 0, true }, { SIN, 51, 5, 1, 0, false },
        { SIN, 51, 0, 0, 1, false }, { 0, 51, 0, 0, 1, false }, { 38, 51, 0, 0, 1, false }, { -13, 0, 0, 0, 0, false },
        { -1.9, 50, 5, 0, 0, false }, { -1.9, 51, 5, 1, 0, false }, { 1.9, 69, 5, 0, 0, false }, { 1.9, 71, 5, 1, 0, false } };
    for (size_t i = 0; i < sizeof C / sizeof C[0]; i++) {
        nuevo(C[i].factor);
        double d = C[i].cm == SIN ? 0 : C[i].cm / 3600; int g = 0;
        if (C[i].cm == SIN) { N.cm = SIN; esperar(400); }
        for (int s = 1; s <= 3600; s++) {                       /* agua y nivel a la vez, en una hora */
            if (N.cm != SIN) N.cm += d;
            bool p = (double)C[i].gal * s / 3600 >= g + 1; g += p; paso(p);
        }
        esperar(300);
        OK(N.cortes == C[i].cortes && N.avisos == C[i].avisos, "fila %zu: %d cortes, %d avisos", i, N.cortes, N.avisos);
        if (N.cortes) OK(N.ult.por_nivel == C[i].nivel, "fila %zu: fuente", i);
    }
}

/* M2 [user, 2026-12-26]: con el nivel válido, el límite es siempre 50 + 2 cm × factor */
static void margen(void)
{
    /* relleno de 500 gal con el sensor hasta 2 cm bajo o alto: el error aparece mientras sube */
    static const double Q[] = { 2, 5, 10, 20 }, E[] = { 0, 1, 1.5, 2, -1, -1.5, -2 };
    for (size_t q = 0; q < 4; q++) for (size_t k = 0; k < 7; k++) {
        nuevo(13.2); double g = 0; int n = 0;
        while (n < 500) {
            g += Q[q] / 60; bool p = g >= n + 1; n += p;
            double sube = g / 13.2, err = fabs(E[k]) < sube ? fabs(E[k]) : sube;
            N.cm = 100 + sube - (E[k] > 0 ? err : -err); paso(p);
        }
        esperar(3 * H); OK(N.cortes == 0 && N.avisos == 0, "relleno a %g gal/min, sensor %g cm bajo: %d cortes", Q[q], E[k], N.cortes);
    }
    /* sin cambio de nivel corta apenas pasa del límite; en 1,9, 2,0 y 2,1 cm no hay saltos */
    static const struct { double factor, cm; int no, si; } B[] = {
        { 5, 0, 60, 61 }, { 13.2, 0, 76, 77 }, { 20, 0, 90, 91 }, { 13.2, -1.9, 51, 52 }, { 13.2, -2.0, 50, 51 }, { 13.2, -2.1, 48, 49 },
        { 13.2, 1.9, 101, 102 }, { 13.2, 2.0, 102, 103 }, { 13.2, 2.1, 104, 105 }, { 13.2, SIN, 50, 51 } };
    for (size_t i = 0; i < sizeof B / sizeof B[0]; i++) for (int k = 0; k < 2; k++) {
        nuevo(B[i].factor); if (B[i].cm == SIN) N.cm = SIN; else N.cm += B[i].cm;
        esperar(400); agua(k ? B[i].si : B[i].no, 1); esperar(5);
        OK(N.cortes == k, "factor %g, nivel %g cm, %d gal: %d cortes", B[i].factor, B[i].cm, k ? B[i].si : B[i].no, N.cortes);
    }
}

static void lecturas(void)
{
    /* bajada de 65 gal (13 cm) con el sensor que falla a ratos */
    nuevo(5); { double d = -13.0 / 3600; double cm = N.cm; for (int s = 0; s < 3600; s++) { cm += d; N.cm = s % 7 == 3 ? SIN : cm; paso(0); } N.cm = cm; } esperar(120);
    OK(N.cortes == 1 && N.ult.por_nivel, "lecturas malas sueltas: %d", N.cortes);
    for (int k = 0; k < 2; k++) {
        nuevo(5); mover(94, 1800); double cm = N.cm; N.cm = SIN; esperar(k ? 360 : 240); N.cm = cm; mover(87, 1800); esperar(120);
        OK(N.cortes == (k ? 0 : 1), "hueco de %d min: %d cortes", k ? 6 : 4, N.cortes);
        if (k) { agua(51, 1); esperar(2); OK(N.cortes == 1 && !N.ult.por_nivel, "tras el hueco sigue el medidor"); }
    }
    /* pasado el hueco largo, cuando sale de la ventana el nivel vuelve a servir */
    nuevo(5); N.cm = SIN; esperar(360); N.cm = 100; esperar(121 * 60); mover(86, 1800); esperar(120); OK(N.cortes == 1 && N.ult.por_nivel, "el nivel no volvió a servir");
    /* ruido y pico */
    nuevo(5); for (int s = 0; s < 4 * 3600; s++) { N.cm = 100 + (s * 7919 % 21 - 10) / 10.0; paso(0); } OK(N.cortes == 0 && N.avisos == 0, "ruido");
    nuevo(5); N.cm = 60; esperar(10); N.cm = 100; esperar(120); OK(N.cortes == 0, "pico de 10 s");
    /* con el nivel recién caído (≤ 5 min) un relleno no corta; pasados, sí (P58 b) */
    nuevo(5); { double cm = 100; for (int s = 0; s < 3000; s++) { cm += 0.004; N.cm = cm; paso(s % 60 == 0); } N.cm = SIN; esperar(290); OK(N.cortes == 0, "hueco corto"); }
    agua(5, 1); esperar(20); OK(N.cortes == 1 && !N.ult.por_nivel, "hueco largo: sigue el medidor solo");
    /* tras un hueco largo no valen las lecturas de antes: el nivel volvió 20 cm más bajo, y eso no es consumo de la ventana */
    for (uint32_t f = 0; f < 60; f += 5) { nuevo(5); N.cm = SIN; esperar(360 + f); N.cm = 80; esperar(3 * H); OK(N.cortes == 0, "lecturas de antes del hueco (%u)", (unsigned)f); }
    /* con una lectura buena cada 4 min no hay hueco, pero la primera mediana solo vale para los tramos de los últimos 5 min */
    nuevo(5); N.tam = 0; N.hay_r = false; cortar_corriente(0); for (int k = 0; k < 25; k++) { N.cm = SIN; esperar(239); N.cm = 100; paso(0); }
    esperar(120); mover(86, 600); esperar(60); OK(N.cortes == 0, "la primera mediana llegó a tramos de hace más de 5 min");
    /* sensor que aparece después de la primera cuenta */
    nuevo(5); cortar_corriente(0); N.cm = SIN; esperar(100); N.cm = 100; esperar(100); mover(86, 1800); esperar(90); OK(N.cortes == 1, "nivel que llega tarde");
}

static void solo_aviso(void)
{
    nuevo(POCO); casa(false);
    agua(600, 432); OK(N.avisos >= 0 && N.cortes == 0, "goteo de 200 gal al día");      /* 16 gal en 2 h: por debajo */
    nuevo(POCO); casa(false); for (int d = 0; d < 3; d++) { agua(200, 60); esperar(24 * H - 200 * 60); }
    OK(N.avisos == 3 && N.cortes == 0 && !N.c.bloqueo, "3 días con 200 gal: %d avisos", N.avisos);
    nuevo(POCO); casa(false); for (int k = 0; k < 6; k++) { agua(60, 5); esperar(3 * H); } OK(N.avisos == 1, "seis episodios en un día: %d", N.avisos);
    nuevo(POCO); casa(false); agua(60 * 30, 60); OK(N.avisos == 1, "un episodio de 30 h: %d", N.avisos);
    nuevo(POCO); casa(false); agua(60, 5); for (int k = 0; k < 5; k++) { cortar_corriente(0); agua(20, 5); esperar(H); } OK(N.avisos == 1, "un reinicio repite el aviso: %d", N.avisos);
    nuevo(POCO); casa(false); agua(60, 5); esperar(3 * H); cortar_corriente(0); agua(60, 5); OK(N.avisos == 1, "otro episodio tras un reinicio: %d", N.avisos);
}

static void rearme(void)
{
    nuevo(POCO); OK(!cor_rearmar_persona(&N.c, N.t) && !N.c.gracia && cor_remoto_puede(&N.c) == CREA_ESTADO, "sin marca no hay rearme");
    agua(51, 1); esperar(2);
    OK(cor_remoto_puede(&N.c) == CREA_OK && N.c.bloqueo, "puede"); OK(cor_rearmar_remoto(&N.c, N.t) == CREA_OK && !N.c.bloqueo, "a distancia");
    OK(cor_estado(&N.c) == COR_ACTIVO, "un rearme a distancia no da las 24 h"); agua(1, 5); OK(N.cortes == 1, "la cuenta no empezó de cero");
    static const struct { uint32_t h; int reinicio_h; bool danado; cor_rearme_t r; } C[] = {
        { 23, 0, false, CREA_CONSUMO }, { 25, 0, false, CREA_OK }, { 25, 10, false, CREA_CONSUMO }, { 35, 10, false, CREA_OK }, { 25, 0, true, CREA_CONSUMO } };
    for (size_t i = 0; i < sizeof C / sizeof C[0]; i++) {
        nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_remoto(&N.c, N.t);
        uint32_t h = 0;
        if (C[i].reinicio_h) { esperar((uint32_t)C[i].reinicio_h * H); cortar_corriente(0); h = (uint32_t)C[i].reinicio_h; }
        esperar((C[i].h - h) * H - 60); agua(51, 1); esperar(2); OK(N.cortes == 2, "fila %zu: no cortó", i);
        if (C[i].danado) { N.dudoso = true; cortar_corriente(0); }
        OK(cor_remoto_puede(&N.c) == C[i].r, "fila %zu: %d", i, cor_remoto_puede(&N.c));
        esperar(7 * H); cortar_corriente(0); esperar(30 * H);
        OK(C[i].danado || cor_remoto_puede(&N.c) == C[i].r, "fila %zu: a las 30 h y con un reinicio", i);
        cor_rearme_t antes = cor_remoto_puede(&N.c); cor_marcas_t m = cor_marcas(&N.c);
        if (antes == CREA_CONSUMO) { OK(cor_rearmar_remoto(&N.c, N.t) == CREA_CONSUMO && !memcmp(&m, &(cor_marcas_t){ N.c.bloqueo, N.c.solo_persona, N.c.hay_remoto, N.c.modo_recibido }, sizeof m), "el rechazo cambió algo"); }
        OK(cor_rearmar_persona(&N.c, N.t) && !N.c.bloqueo && !N.c.solo_persona, "fila %zu: en persona siempre", i);
    }
    /* un reinicio mucho después no revive un rearme que ya pasó de 24 h */
    nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_remoto(&N.c, N.t); esperar(25 * H); cortar_corriente(0); agua(51, 1); esperar(2);
    OK(cor_remoto_puede(&N.c) == CREA_OK, "rearme viejo revivido");
}

static void gracia(void)
{
    static const struct { uint32_t en_s; int reinicio; bool abre, danado, remoto; int cortes; } C[] = {
        { 1 * H, 0, false, false, false, 0 }, { 24 * H - 120, 0, false, false, false, 0 }, { 24 * H + 60, 0, false, false, false, 1 },
        { 20 * H, 1, false, false, false, 0 }, { 24 * H + 180, 1, false, false, false, 1 }, { 12 * H, 1, false, true, false, 1 },
        { 3 * H, 0, true, false, false, 1 }, { 1 * H, 0, false, false, true, 1 } };
    for (size_t i = 0; i < sizeof C / sizeof C[0]; i++) {
        nuevo(POCO); agua(51, 1); esperar(2); uint32_t t0 = N.t, h = 0;
        if (C[i].remoto) cor_rearmar_remoto(&N.c, N.t); else cor_rearmar_persona(&N.c, N.t);
        N.cortes = 0; paso(0);
        OK(cor_estado(&N.c) == (C[i].remoto ? COR_ACTIVO : COR_REARME_EN_PERSONA), "fila %zu: estado", i);
        if (C[i].reinicio) { esperar(10 * H); h = N.t - t0; if (C[i].danado) N.r.gracia_s = 999999; cortar_corriente(0); }
        if (C[i].abre) { esperar(2 * H); h = N.t - t0; casa(true); OK(N.c.gracia, "repetir el modo acabó las 24 h"); casa(false); casa(true); }
        t0 = N.t; esperar(C[i].en_s - h); agua(51, 1); esperar(2);
        OK(N.cortes == C[i].cortes, "fila %zu: %d cortes", i, N.cortes);
    }
    nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_persona(&N.c, N.t); N.cortes = 0; uint32_t t0 = N.t;
    esperar(24 * H - 3600); agua(49, 10); esperar(t0 + 24 * H + 5 - N.t); agua(2, 5); OK(N.cortes == 0, "49 antes y 2 después");
    /* reinicios seguidos después de acabar: ni otra gracia ni otra cuenta en cero */
    nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_persona(&N.c, N.t); N.cortes = 0; esperar(24 * H + 60);
    for (int k = 0; k < 11; k++) { cortar_corriente(0); OK(!N.c.gracia, "un reinicio la revivió"); agua(5, 5); esperar(120); }
    OK(N.cortes == 1, "reinicios tras las 24 h: %d", N.cortes);
    nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_persona(&N.c, N.t); paso(0); cortar_corriente(0); OK(N.c.gracia, "un reinicio enseguida la perdió");
    esperar(24 * H + 2 - (N.t - 5)); OK(!N.c.gracia, "no acabó"); cortar_corriente(0); OK(!N.c.gracia, "reinicio a los 2 s de acabar");
    /* con caudal seguido, un reinicio (o uno cada 20 h) no las da otra vez (auditoría de #281, M1) */
    for (int k = 0; k < 3; k++) {
        nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_persona(&N.c, N.t); N.cortes = 0; uint32_t min = 0;
        if (k) for (; min < 20 * 60; min++) agua(1, 60);
        if (k) { OK(N.r.gracia_s <= 4 * H + 60, "caudal seguido: en la NVS faltan %u s", (unsigned)N.r.gracia_s); cortar_corriente(0); }
        for (; min < 60 * 60 && !N.cortes; min++) { agua(1, 60); if (k == 2 && min % (20 * 60) == 0) cortar_corriente(0); }
        OK(N.cortes == 1 && min >= 24 * 60 + 50 && min <= 24 * 60 + 54, "caudal seguido, caso %d: corta a los %u min", k, (unsigned)min);
    }
    /* otra pulsación no las alarga */
    nuevo(POCO); agua(51, 1); esperar(2); cor_rearmar_persona(&N.c, N.t); uint32_t fin = N.c.gracia_fin_s; esperar(100); cor_rearmar_persona(&N.c, N.t); OK(N.c.gracia_fin_s == fin, "la pulsación la alargó");
    /* con la casa abierta no hay 24 h */
    nuevo(POCO); agua(51, 1); esperar(2); casa(false); cor_rearmar_persona(&N.c, N.t); OK(!N.c.gracia, "gracia con la casa abierta");
}

static void reinicios(void)
{
    nuevo(POCO); agua(40, 5); esperar(61); cortar_corriente(0); agua(11, 5); esperar(2); OK(N.cortes == 1, "40 + reinicio + 11");
    nuevo(POCO); for (int k = 0; k < 8 && !N.cortes; k++) { agua(10, 5); esperar(250); cortar_corriente(0); } OK(N.cortes == 1, "cada 5 min con 10 gal: %d", N.cortes);
    nuevo(POCO); for (int k = 0; k < 16; k++) { agua(5, 5); esperar(90 * 60 - 25); cortar_corriente(0); } OK(N.cortes == 0, "5 gal cada 90 min con reinicios");
    nuevo(POCO); agua(40, 5); esperar(10 * H); cortar_corriente(0); agua(11, 5); esperar(2); OK(N.cortes == 0, "contó lo de hace 10 h");
    nuevo(POCO); agua(40, 5); esperar(3 * 24 * H); cortar_corriente(0); agua(11, 5); esperar(2); OK(N.cortes == 0, "contó lo de hace 3 días");
    /* el nivel de la ventana también sigue: un relleno antes del reinicio no corta después */
    nuevo(5); { for (int s = 0; s < 3600; s++) { N.cm += 40.0 / 3600; paso(s % 18 == 0); } esperar(61); OK(N.cortes == 0, "relleno"); cortar_corriente(0); esperar(200); OK(N.cortes == 0, "relleno y reinicio"); }
    nuevo(5); mover(93, 1800); esperar(61); cortar_corriente(0); mover(86, 1800); esperar(120); OK(N.cortes == 1 && N.ult.por_nivel, "bajada partida por un reinicio");
    /* hueco largo del nivel antes del reinicio */
    nuevo(5); mover(94, 600); { double cm = N.cm; N.cm = SIN; esperar(400); N.cm = cm; } esperar(130); cortar_corriente(0); mover(86, 1200); esperar(100); OK(N.cortes == 0, "el reinicio borró el hueco");
    /* una hora sin gasto antes del reinicio también cuenta para el hueco: a las 2 h del hueco el nivel vuelve a servir */
    nuevo(5); N.cm = SIN; esperar(360); N.cm = 100; esperar(900); paso(1); esperar(H); cortar_corriente(0); esperar(51 * 60); mover(86, 300); esperar(90);
    OK(N.cortes == 1 && N.ult.por_nivel, "el hueco rejuveneció con el reinicio: %d", N.cortes);
    /* y para el plazo de 24 h entre avisos */
    nuevo(POCO); casa(false); agua(60, 5); esperar(10 * H); cortar_corriente(0); esperar(15 * H); agua(60, 5); esperar(2); OK(N.avisos == 2, "el aviso rejuveneció con el reinicio: %d", N.avisos);
    /* dos reinicios sin gasto ni nivel entre medias: las 3 h entre los dos cuentan */
    nuevo(POCO); N.cm = SIN; agua(40, 5); esperar(61); cortar_corriente(0); esperar(3 * H); cortar_corriente(0); agua(11, 5); esperar(2); OK(N.cortes == 0, "tras dos reinicios contó lo de hace 3 h");
    /* la cuenta en cero también se guarda */
    nuevo(POCO); casa(false); agua(49, 1); casa(true); paso(0); cortar_corriente(0); agua(10, 5); OK(N.cortes == 0, "el cero no se guardó");
    /* sin luz entre las dos escrituras: el reloj es de una ventana anterior y no vale */
    nuevo(POCO); agua(40, 5); esperar(61); N.r.sec--; N.r.pasado_s = 10 * H; cortar_corriente(0); agua(11, 5); esperar(2); OK(N.cortes == 1, "reloj de otra ventana");
    /* marca y corte tras el reinicio */
    nuevo(POCO); agua(51, 1); esperar(2); cortar_corriente(0); esperar(60); OK(N.c.bloqueo && N.cortes == 1, "la marca se perdió");
}

static void danada(void)
{
    for (int k = 0; k < 9; k++) {
        nuevo(POCO); agua(45, 5); esperar(61);
        if (k == 0) N.tam = 0;
        if (k == 1) N.v.ver = 9;
        if (k == 2) N.v.n = 0;
        if (k == 3) N.v.n = 200;
        if (k == 4) N.tam -= 3;
        if (k == 5) N.v.tr[0].gal = NAN;
        if (k == 6) N.v.tr[0].gal = -500;
        if (k == 7) N.v.tr[0].gal = 1e9f;
        if (k == 8) N.v.tr[1].edad_2s = 65000;
        cortar_corriente(0); OK(N.c.n >= 1 && N.c.n <= COR_CAP, "tramos"); esperar(5); OK(N.cortes == 0, "dato %d: cortó con basura", k);
        agua(10, 5); esperar(2); OK(N.cortes == 0, "dato %d", k); agua(41, 5); esperar(2); OK(N.cortes == 1, "dato %d: no volvió a contar", k);
    }
    /* la NVS no escribe: corta igual y no se intenta en cada paso */
    nuevo(POCO); N.nvs_mala = true; int n = 0; for (int s = 0; s < 600; s++) { uint32_t f = N.c.fallo_s; paso(s < 51); n += N.c.fallo_s != f; }
    OK(N.cortes == 1 && n >= 8 && n <= 12, "NVS mala: %d cortes, %d intentos en 10 min", N.cortes, n);
}

static void estados(void)
{
    static const struct { bool modo, cerrada; double factor; bool gracia; cor_estado_t e; const char *n; } C[] = {
        { false, false, 0, true, COR_SIN_MODO, "sin_modo" }, { true, false, 0, true, COR_CASA_ABIERTA, "casa_abierta" },
        { true, true, 0, true, COR_SIN_FACTOR, "sin_factor" }, { true, true, 5, true, COR_REARME_EN_PERSONA, "rearme_en_persona" },
        { true, true, 5, false, COR_ACTIVO, "activo" } };
    for (size_t i = 0; i < sizeof C / sizeof C[0]; i++) {
        nuevo(C[i].factor); N.c.modo_recibido = C[i].modo; N.c.cfg.casa_cerrada = C[i].cerrada; N.c.gracia = C[i].gracia; N.c.gracia_fin_s = N.t + 9999;
        OK(cor_estado(&N.c) == C[i].e && !strcmp(cor_nombre_estado(C[i].e), C[i].n), "fila %zu", i);
        agua(70, 1); OK(N.cortes == (C[i].e == COR_ACTIVO) && N.avisos == (C[i].e != COR_ACTIVO), "fila %zu: %d cortes, %d avisos", i, N.cortes, N.avisos);
    }
}

static void desgaste(void)
{
    nuevo(POCO); int v = N.esc_v, r = N.esc_r; esperar(4 * 24 * H);
    OK(N.esc_v - v <= 1 && N.esc_r - r <= 1441, "casa cerrada sin agua, 4 días: %d ventanas, %d relojes", N.esc_v - v, N.esc_r - r);
    r = N.esc_r; esperar(24 * H); OK(N.esc_r == r, "el reloj no para: %d", N.esc_r - r);
    nuevo(POCO); casa(false); v = N.esc_v; agua(600, 6); OK(N.esc_v - v <= 62, "una hora de agua: %d", N.esc_v - v);
    printf("ventana: %zu bytes; estado: %zu bytes\n", COR_VENTANA_TAM(COR_TRAMOS + 1), sizeof(corte_t));
}

int main(int n, char **a)
{
    static const struct { const char *n; void (*f)(void); } T[] = {
        { "limite", limite }, { "cuenta_cero", cuenta_cero }, { "ventana", ventana }, { "balance", balance }, { "margen", margen }, { "lecturas", lecturas },
        { "solo_aviso", solo_aviso }, { "rearme", rearme }, { "gracia", gracia }, { "reinicios", reinicios }, { "danada", danada },
        { "estados", estados }, { "desgaste", desgaste } };
    int hechos = 0;
    for (size_t i = 0; i < sizeof T / sizeof T[0]; i++) if (n < 2 || !strcmp(a[1], T[i].n)) { T[i].f(); hechos++; }
    printf("corte: %d casos, %d fallos\n", hechos, fallos);
    return fallos || !hechos;
}
