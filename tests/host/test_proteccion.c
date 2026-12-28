/* TC-PROT-A1 · la protección completa sobre una planta simulada (FSD §5–§9, §12):
 * válvula con 3 s de carrera y sus finales, 8 lazos, 3 ADS1115, flotador, red, batería,
 * presión, pinza y botón. El núcleo corre cada 10 ms como en el firmware; las medidas
 * llegan cada 250 ms y la corriente cada segundo. Uso: test_proteccion <escenario> [saltos]
 * TC-TIME-A8 (FR-TIME-A4): con «saltos», la hora de pared salta 0, +1 h y −1 h cada 1,7 s y cada
 * escenario tiene que dar lo mismo (todos sus plazos van por el reloj monótono). */
#include <stdio.h>
#include <string.h>
#include "proteccion.h"
#include "ordenes.h"
#include "configuracion.h"
#include "cola_eventos.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

/* ---- Planta ---- */
enum { SECA, MOJADA, ABIERTA, CORTO, LIMITE, INDET };   /* LIMITE: 0,42, seca por poco; INDET: 0,75 */
typedef struct {
    double pos;                 /* 0 = cerrada, 1 = abierta */
    double carrera_ms;
    int sonda[8];
    bool ads_ok[3], fresca[3];  /* P52: caído, pero en este ciclo contestó */
    float nivel_pct_real;       /* sobre altura útil de fábrica: 200 cm de 500 */
    float presion_psi, vbat, i_a;
    float vref_real, v_a3;      /* referencia real de los lazos y lo que lee A3 */
    bool transductor_ok;
    int rep2;                   /* P49: de cada rep2 ciclos, el 0x4A solo lee uno; el resto repite (0 = lee siempre) */
    bool flotador_agua, red, boton;
    bool sin_finales;           /* final perdido: borne de 12 V de los optos suelto, ningún final llega */
    bool nvs_falla;             /* FR-LOC-07 */
    bool sin_medidas;           /* la tarea de medidas no entrega lecturas nuevas */
    bool hora_valida; int hora_local; uint32_t ahora_s;
} planta_t;

static const float F_SONDA[] = { 0.5f, 0.18f, 1.0f, 0.0f, 0.42f, 0.75f };   /* fracción del lazo (C-HW-26) */

typedef struct {
    prot_t p;
    planta_t pl;
    uint32_t t;                 /* ms desde el arranque */
    uint64_t base_ms;           /* reloj monótono saltado sin pasos (dormir) */
    prot_salida_t s;
    bool ambos;                 /* alguna vez IN1 e IN2 a la vez */
    int n_persistir;
    prot_evento_t log[512];
    uint32_t t_log[512];
    int n_log;
    uint32_t motor_movido_ms;   /* primera vez con el motor en marcha (o 0) */
    int orden;                  /* orden para el próximo paso (PORD_*) */
    /* corte por consumo (§6.8) */
    double gal;                 /* pulsos para el próximo paso */
    bool permitido, modo, cerro, no_guarda;   /* no_guarda: la NVS no aceptó el rearme a distancia */
} sim_t;

static void sim_iniciar(sim_t *x, const prot_persistente_t *nvs, double pos)
{
    memset(x, 0, sizeof *x);
    prot_config_t c;
    prot_config_fabrica(&c);
    prot_iniciar(&x->p, &c, nvs, 0);
    x->pl = (planta_t){ .pos = pos, .carrera_ms = 3000, .ads_ok = { true, true, true }, .nivel_pct_real = 50,
                        .presion_psi = 45.0f, .vbat = 13.2f, .flotador_agua = true, .red = true,
                        .vref_real = 3.3f, .v_a3 = 3.3f, .transductor_ok = true };
}

static int g_saltos;           /* TC-TIME-A8 */

static void paso(sim_t *x)
{
    planta_t *pl = &x->pl;
    uint64_t mono = x->base_ms + x->t;
    int k = g_saltos ? (int)((x->t / 1700) % 3) : 0, dh = k == 1 ? 1 : k == 2 ? -1 : 0;
    prot_entrada_t e = { .t_ms = (uint32_t)mono, .t_s = (uint32_t)(mono / 1000),
                         .fin_abierta = !pl->sin_finales && pl->pos >= 1.0, .fin_cerrada = !pl->sin_finales && pl->pos <= 0.0,
                         .flotador_agua = pl->flotador_agua, .red_presente = pl->red, .boton = pl->boton,
                         .conectado = true, .hora_valida = pl->hora_valida, .hora_local = (pl->hora_local + dh + 24) % 24,
                         .ahora_s = pl->ahora_s + (uint32_t)(dh * 3600),
                         .orden = x->orden, .nvs_falla = pl->nvs_falla, .rearme_guardado = !x->no_guarda,
                         .consumo_gal = x->gal, .consumo_permitido = x->permitido, .modo_recibido = x->modo, .casa_cerro = x->cerro };
    x->orden = PORD_NINGUNA; x->gal = 0; x->modo = x->cerro = false;
    if (x->t % 250 == 0 && !pl->sin_medidas) {
        e.hay_medidas = true;
        for (int k = 0; k < 3; k++) { e.ads_ok[k] = pl->ads_ok[k]; e.ads_fresca[k] = pl->ads_ok[k] || pl->fresca[k]; }
        e.ads_repetida[2] = pl->ads_ok[2] && pl->rep2 && x->t / 250 % (uint32_t)pl->rep2;
        for (int i = 0; i < 8; i++) e.v_sonda[i] = F_SONDA[pl->sonda[i]] * pl->vref_real;
        e.v_ref = pl->v_a3;
        float cm = pl->nivel_pct_real / 100.0f * 200.0f;                /* altura útil 200 cm */
        e.v_nivel = pl->transductor_ok ? (4.0f + cm / 500.0f * 16.0f) * 150.0f / 1000.0f : 0.3f;   /* 2 mA si falla */
        e.v_presion = (0.5f + pl->presion_psi / PRE_FONDO_PSI * 4.0f) * 2.0f / 3.0f;
        e.v_bat = pl->vbat / 6.0f;
    }
    if (x->t % 1000 == 0) { e.hay_corriente = true; e.i_rms = pl->i_a; }
    prot_paso(&x->p, &e, &x->s);
    x->ambos |= x->s.in1 && x->s.in2;
    x->n_persistir += x->s.persistir;
    for (int i = 0; i < x->s.n_ev && x->n_log < 512; i++) { x->t_log[x->n_log] = x->t; x->log[x->n_log++] = x->s.ev[i]; }
    if ((x->s.in1 || x->s.in2) && !x->motor_movido_ms) x->motor_movido_ms = x->t ? x->t : 1;
    /* la válvula se mueve con el motor */
    double d = 10.0 / pl->carrera_ms;
    if (x->s.in1) pl->pos = pl->pos - d < 0 ? 0 : pl->pos - d;
    if (x->s.in2) pl->pos = pl->pos + d > 1 ? 1 : pl->pos + d;
    x->t += 10;
}

static void correr(sim_t *x, uint32_t hasta_ms) { while (x->t < hasta_ms) paso(x); }

/* El reloj monótono avanza s segundos sin pasos (planta quieta), y la hora de pared con él */
static void dormir(sim_t *x, uint32_t s) { x->base_ms += (uint64_t)s * 1000; x->pl.ahora_s += s; }

/* Una orden en el paso siguiente; devuelve la salida de ese paso (FR-ORD-01) */
static prot_salida_t ordenar(sim_t *x, int o) { x->orden = o; paso(x); return x->s; }

/* primer instante ≥ desde de un evento de ese tipo (y a, si a ≥ 0); UINT32_MAX si no hay */
static uint32_t cuando(const sim_t *x, prot_ev_tipo_t t, int a, uint32_t desde)
{
    for (int i = 0; i < x->n_log; i++)
        if (x->log[i].tipo == t && (a < 0 || x->log[i].a == a) && x->t_log[i] >= desde) return x->t_log[i];
    return UINT32_MAX;
}
static int cuantos(const sim_t *x, prot_ev_tipo_t t, int a)
{
    int n = 0;
    for (int i = 0; i < x->n_log; i++) n += x->log[i].tipo == t && (a < 0 || x->log[i].a == a);
    return n;
}

static const prot_persistente_t LIMPIO = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };

/* Arranque en ABIERTA, todo seco: V01 sin mover el motor (FR-VAL-06); relé en bajo */
static void arranque(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 10000);
    OK(x.p.val.estado == VAL_ABIERTA && cuantos(&x, PEV_VAL, 1) == 1, "estado %s", val_nombre_estado(x.p.val.estado));
    OK(!x.motor_movido_ms && !x.s.rele && x.n_persistir == 0, "motor %u, relé %d, escrituras %d", x.motor_movido_ms, x.s.rele, x.n_persistir);
    OK(x.s.led_verde && !x.s.led_rojo && !x.s.zumbador, "LED verde fijo (prioridad 5)");
    for (int i = 1; i <= 8; i++) OK(cuantos(&x, PEV_SON, i) == 1, "línea A3 inicial de la sonda %d", i);
}

/* Fuga en la sonda 3: confirmación (FR-FUG-01), IN1 ≤ 500 ms (FR-FUG-02), motor parado
 * ≤ 100 ms tras el final (FR-VAL-05), bloqueo guardado (FR-PER-01), bomba igual (FR-FUG-03),
 * LED rojo fijo y zumbador que una pulsación corta silencia (FR-LOC-01/02) */
static void fuga(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 5000);
    x.pl.sonda[2] = MOJADA;
    uint32_t t0 = x.t;
    uint32_t t_in1 = 0, t_final = 0, t_parado = 0;
    while (x.t < 15000) {
        paso(&x);
        if (x.s.in1 && !t_in1) t_in1 = x.t;
        if (x.pl.pos <= 0 && !t_final) t_final = x.t;
        if (t_final && !x.s.in1 && !t_parado) t_parado = x.t;
    }
    uint32_t t_fuga = cuando(&x, PEV_FUGA, 3, t0);
    OK(t_fuga != UINT32_MAX && t_fuga - t0 <= 1000 + 250, "fuga confirmada a los %u ms (4 muestras de 250 ms)", t_fuga - t0);
    OK(t_in1 && t_in1 - t_fuga <= 500, "IN1 a los %u ms de la confirmación", t_in1 - t_fuga);
    OK(t_parado && t_parado - t_final <= 100, "motor parado a los %u ms del final", t_parado - t_final);
    OK(x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga && x.p.val.cerrada_por == VCP_FUGA, "estado final");
    OK(x.n_persistir >= 1 && x.p.guardado.bloqueo_fuga, "bloqueo guardado en NVS");
    OK(!x.s.rele && x.p.bom.estado == BOM_PERMITIDA, "la fuga cambió el permiso de la bomba");
    OK(x.s.led_rojo && !x.s.led_verde, "LED rojo fijo");
    int z = 0; for (int i = 0; i < 200; i++) { paso(&x); z += x.s.zumbador; }
    OK(z > 50 && z < 150, "zumbador a 1 Hz (%d de 200 pasos)", z);
    x.pl.boton = true; correr(&x, x.t + 500); x.pl.boton = false; correr(&x, x.t + 200);
    z = 0; for (int i = 0; i < 200; i++) { paso(&x); z += x.s.zumbador; }
    OK(z == 0 && x.p.val.estado == VAL_CERRADA, "pulsación corta: zumbador %d, válvula %s", z, val_nombre_estado(x.p.val.estado));
    OK(!x.ambos, "IN1 e IN2 a la vez");
}

/* TC-VAL-A3 (V31/V32, FR-VAL-13, FR-OTA-A1): un reinicio a mitad de un cierre lo termina al arrancar */
static void cierre_a_medias(void)
{
    /* el nodo cierra por una fuga y se reinicia a medio camino: lo guardado dice que hay un cierre */
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 5000);
    x.pl.sonda[2] = MOJADA;
    bool primero = false;
    while (x.t < 15000 && !(x.p.val.estado == VAL_CERRANDO && x.pl.pos < 0.6)) {
        paso(&x);
        if (x.s.persistir_antes) primero = x.s.in1 || x.s.in2;
    }
    OK(primero, "el primer cierre no se guardó antes de mover");
    prot_persistente_t g = x.p.guardado;
    double pos = x.pl.pos;
    OK(g.cierre == 1 && g.cerrada_por == VCP_FUGA && pos > 0 && pos < 1, "cierre guardado %d, posición %.2f", g.cierre, pos);
    OK(prot_ota_ocupado(&x.p), "OTA con la válvula cerrando");
    /* a medio camino, y también con el final «abierta» todavía puesto (reinicio en el primer instante) */
    for (int k = 0; k < 2; k++) {
        static sim_t y; sim_iniciar(&y, &g, k ? 1.0 : pos);
        bool antes = false;
        while (y.t < 6000) { paso(&y); if (y.s.persistir_antes) antes = true; }
        OK(y.p.val.estado == VAL_CERRADA && y.pl.pos <= 0 && !y.s.in1 && !y.s.in2, "el cierre no se terminó (%s, %.2f)",
           val_nombre_estado(y.p.val.estado), y.pl.pos);
        OK(antes, "el reintento no se guardó antes de mover");
        OK(y.p.guardado.cierre == 0 && y.p.val.cerrada_por == VCP_FUGA && y.p.val.bloqueo_fuga, "marcas %d", y.p.guardado.cierre);
    }
    /* sin cierre pendiente no se mueve (FR-VAL-06) */
    static sim_t z; sim_iniciar(&z, &LIMPIO, 0.5);
    correr(&z, 6000);
    OK(!z.motor_movido_ms && z.p.val.estado == VAL_DESCONOCIDA, "se movió sin cierre pendiente");
    /* el motor reinicia el nodo cada vez: tres reintentos y después FALLA, sin mover */
    prot_persistente_t h = g;
    int movidas = 0;
    for (int k = 0; k < 6; k++) {
        static sim_t y; sim_iniciar(&y, &h, 0.5);
        while (y.t < 3000 && !y.motor_movido_ms) paso(&y);
        movidas += y.motor_movido_ms != 0;
        h = y.p.guardado;
        if (k == VAL_CIERRE_REINTENTOS)
            OK(y.p.val.estado == VAL_FALLA && cuantos(&y, PEV_FALLA_VALVULA, 0) == 1, "sin aviso de falla (%s)", val_nombre_estado(y.p.val.estado));
    }
    OK(movidas == VAL_CIERRE_REINTENTOS && h.cierre == 0, "el motor se movió %d veces", movidas);
    /* V32 solo deja de retomar el cierre: una causa activa (aquí una fuga) sigue cerrando, como antes de V31 */
    prot_persistente_t a = g; a.cierre = VAL_CIERRE_REINTENTOS + 1;
    static sim_t u; sim_iniciar(&u, &a, 0.5);
    u.pl.sonda[2] = MOJADA;
    correr(&u, 8000);
    OK(u.p.val.estado == VAL_CERRADA && u.pl.pos <= 0, "con fuga activa no cerró (%s)", val_nombre_estado(u.p.val.estado));
    /* llegó a «cerrada» antes del reinicio: no se mueve y se olvida */
    static sim_t w; sim_iniciar(&w, &g, 0.0);
    correr(&w, 3000);
    OK(!w.motor_movido_ms && w.p.val.estado == VAL_CERRADA && w.p.guardado.cierre == 0, "cerrada: %d", w.p.guardado.cierre);
    /* un valor corrupto se lee como «hay que cerrar» */
    prot_persistente_t m = g; m.cierre = 200;
    OK(prot_persistente_sanear(&m) && m.cierre == 1, "saneado %d", m.cierre);
    /* FR-OTA-A1 con la sonda retenida y el ADS caído (P53) */
    static sim_t r; sim_iniciar(&r, &LIMPIO, 1.0);
    correr(&r, 5000);
    OK(!prot_ota_ocupado(&r.p), "en reposo se puede");
    r.p.retenida[0] = PRET_MOJADA;
    OK(prot_ota_ocupado(&r.p), "OTA con una sonda retenida como mojada");
}

/* TC-VAL-A2 (P53, FR-VAL-07/09/12): con el lector de una sonda caído y su última lectura mojada, no se abre hasta que vuelva y la lea seca */
static bool abre(sim_t *x)                                     /* orden `abrir`; si no abre, el motivo tiene que ser fuga_activa */
{
    prot_salida_t s = ordenar(x, PORD_ABRIR);
    bool ab = x->p.val.estado == VAL_ABRIENDO;
    OK(ab || (s.resp_rechazo && !strcmp(s.resp_rechazo, "fuga_activa")), "rechazo %s", s.resp_rechazo ? s.resp_rechazo : "-");
    OK(ab || !x->s.in2, "rechazada, con el motor abriendo");
    return ab;
}
static void lector_caido(void)
{
    for (int i = 0; i < 8; i++) {                              /* cada sonda, con su convertidor */
        int k = i / 4;
        for (int caso = 0; caso < 11; caso++) {
            static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
            x.p.cfg.casa_cerrada = false;
            correr(&x, 2000); x.pl.sonda[i] = MOJADA; correr(&x, 10000);
            OK(x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga, "no cerró");
            x.pl.ads_ok[k] = false; correr(&x, 11000);
            OK(!abre(&x), "abre con el lector caído y la sonda %d mojada", i + 1);
            x.pl.boton = true; correr(&x, x.t + 3500); x.pl.boton = false; correr(&x, x.t + 500);
            OK(x.p.val.estado == VAL_CERRADA && cuantos(&x, PEV_RECHAZO, 1) == 1, "la pulsación larga abre, o no da el patrón de rechazo");
            x.base_ms += 4ull * 24 * 3600 * 1000;              /* cuatro días después sigue igual */
            correr(&x, x.t + 5000); OK(!abre(&x), "con el tiempo se olvida");
            bool abrira = true;
            if (caso == 0) { x.pl.sonda[i] = SECA; x.pl.ads_ok[k] = true; }
            if (caso == 1) { x.pl.ads_ok[k] = true; abrira = false; }                       /* vuelve y sigue mojada */
            if (caso == 2) { x.pl.sonda[i] = ABIERTA; x.pl.ads_ok[k] = true; abrira = false; }   /* vuelve sin poder leerla */
            if (caso == 3) { x.pl.sonda[i] = SECA; x.pl.fresca[k] = true; abrira = false; } /* lecturas sueltas: el lector no ha vuelto */
            if (caso == 4) { x.pl.ads_ok[1 - k] = false; abrira = false; }
            if (caso == 5) {                                   /* por el portal, que reinicia: con la fuga guardada hacen falta las 4 del lector */
                prot_persistente_t g = prot_persistente(&x.p);
                for (int n = 1; n <= 4; n += 3) {
                    prot_config_t c = x.p.cfg;
                    for (int j = 0; j < n; j++) c.sonda_activa[k * 4 + (i + j) % 4] = false;
                    prot_iniciar(&x.p, &c, &g, x.t / 1000); correr(&x, x.t + 5000);
                    if (n == 1) OK(!abre(&x), "con una sola desactivada, abre");
                }
            }
            if (caso == 6) { x.pl.sonda[i] = ABIERTA; x.pl.ads_ok[k] = true; correr(&x, x.t + 10000); OK(!abre(&x), "cable abierto al volver"); x.pl.sonda[i] = SECA; }
            if (caso == 7) { x.pl.ads_ok[k] = true; correr(&x, x.t + 250); x.pl.sonda[i] = ABIERTA; abrira = false; }   /* volvió y leyó mojada: sigue sin leer seca */
            if (caso > 8) { x.pl.ads_ok[k] = true; correr(&x, x.t + 250); x.pl.sonda[i] = caso == 9 ? CORTO : INDET; abrira = false; }
            if (caso == 8) { x.pl.sonda[i] = SECA; x.pl.ads_ok[k] = true; correr(&x, x.t + 1000); x.pl.ads_ok[k] = false; }
            correr(&x, x.t + 2000);
            OK(abre(&x) == abrira, "sonda %d, caso %d: %s", i + 1, caso, val_nombre_estado(x.p.val.estado));
        }
    }
    /* última lectura seca, o mojada en una sonda inactiva: abre como hoy (P13) */
    for (int caso = 0; caso < 4; caso++) {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 0.0);
        x.p.cfg.casa_cerrada = false;
        x.pl.fresca[0] = caso == 3;                            /* lecturas sueltas secas con el lector caído */
        if (caso == 1) { x.p.cfg.sonda_activa[2] = false; x.pl.sonda[2] = MOJADA; }
        if (caso == 2) x.pl.sonda[2] = ABIERTA;
        correr(&x, 3000); x.pl.ads_ok[0] = false; correr(&x, 6000);
        OK(abre(&x), "caso %d: no abre sin ninguna sonda mojada", caso);
    }
    /* una sola lectura mojada, sin llegar a fuga; o una lectura suelta mojada con el lector ya caído */
    for (int caso = 0; caso < 2; caso++) {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 0.0);
        x.p.cfg.casa_cerrada = false;
        correr(&x, 3000); x.pl.sonda[5] = MOJADA;
        if (caso) { x.pl.ads_ok[1] = false; correr(&x, 4000); x.pl.fresca[1] = true; }
        correr(&x, x.t + 250); x.pl.ads_ok[1] = x.pl.fresca[1] = false; correr(&x, x.t + 3000);
        OK(!x.p.val.bloqueo_fuga && !abre(&x), "caso %d: abre con la última lectura mojada", caso);
    }
    /* reinicio con la fuga sin resolver: hasta que el lector conteste no se sabe; al contestar manda lo que lea (P13) */
    static const prot_persistente_t FUGA = { true, VCP_FUGA, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    for (int lee = 0; lee < 4; lee++) {
        static sim_t x; sim_iniciar(&x, lee == 3 ? &LIMPIO : &FUGA, 0.0);
        x.p.cfg.casa_cerrada = false;
        x.pl.ads_ok[0] = false; correr(&x, 5000);
        if (lee == 3) { OK(abre(&x), "sin fuga guardada y sin lecturas, no abre"); continue; }
        OK(!abre(&x), "tras un reinicio con la fuga sin resolver, abre sin leer las sondas");
        x.pl.sonda[1] = lee == 0 ? SECA : lee == 1 ? MOJADA : ABIERTA;
        x.pl.ads_ok[0] = true; correr(&x, x.t + 500);
        OK(abre(&x) == (lee != 1), "tras el reinicio lee %d", lee);
    }
    /* igual con el bloqueo puesto y otra causa; y una mojada suelta tras el reinicio pide después leerla seca */
    static const prot_persistente_t OTRA = { true, VCP_ORDEN, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    static sim_t r; sim_iniciar(&r, &OTRA, 0.0);
    r.p.cfg.casa_cerrada = false;
    r.pl.ads_ok[0] = false; correr(&r, 5000); OK(!abre(&r), "con el bloqueo puesto y cerrada por orden, abre");
    r.pl.sonda[1] = MOJADA; r.pl.fresca[0] = true; correr(&r, r.t + 250); r.pl.fresca[0] = false;
    r.pl.sonda[1] = ABIERTA; r.pl.ads_ok[0] = true; correr(&r, r.t + 2000); OK(!abre(&r), "abre sin haber leído seca");
    r.pl.sonda[1] = SECA; correr(&r, r.t + 500); OK(abre(&r), "no abre al leer seca");
    /* cerrada por batería y vuelve la luz: tampoco reabre sola (V23) con la última lectura mojada; seca, sí */
    static sim_t b; sim_iniciar(&b, &LIMPIO, 1.0);
    b.p.cfg.casa_cerrada = false;
    correr(&b, 3000); b.pl.red = false; b.pl.vbat = 11.0f; correr(&b, 15000);
    OK(b.p.val.estado == VAL_CERRADA && b.p.val.cerrada_por == VCP_BATERIA, "no cerró por batería");
    b.pl.sonda[0] = MOJADA; correr(&b, b.t + 250); b.pl.ads_ok[0] = false; b.pl.red = true; b.pl.vbat = 13.2f;
    correr(&b, b.t + 15 * 60 * 1000); OK(b.p.val.estado == VAL_CERRADA && !b.p.val.bloqueo_fuga, "reabre sola con el lector caído y mojada");
    b.pl.sonda[0] = SECA; b.pl.ads_ok[0] = true;
    correr(&b, b.t + 15 * 60 * 1000); OK(b.p.val.estado == VAL_ABIERTA, "no reabre al leer seca: %s", val_nombre_estado(b.p.val.estado));
    /* con la palanca se abre siempre */
    static sim_t m; sim_iniciar(&m, &LIMPIO, 1.0);
    m.p.cfg.casa_cerrada = false;
    correr(&m, 2000); m.pl.sonda[0] = MOJADA; correr(&m, 10000); m.pl.ads_ok[0] = false; correr(&m, 11000);
    m.pl.pos = 1.0; m.motor_movido_ms = 0; correr(&m, 20000);
    OK(m.p.val.estado == VAL_ABIERTA && !m.motor_movido_ms, "la palanca no manda");
}

static bool abre_ciega(sim_t *x)                               /* V25: el motivo es sondas_en_falla */
{
    prot_salida_t s = ordenar(x, PORD_ABRIR);
    OK(s.resp_rechazo && !strcmp(s.resp_rechazo, "sondas_en_falla"), "rechazo %s", s.resp_rechazo ? s.resp_rechazo : "-");
    return x->p.val.estado == VAL_ABRIENDO;
}

/* TC-IO-A9 (P54, FR-IO-08): la tarea de medidas deja de entregar. A los 5 s, como si cayeran los tres convertidores */
static void entrega(sim_t *x, uint32_t cada_ms)                /* una sola entrega y vuelve a callar */
{
    x->pl.sin_medidas = false; correr(x, x->t + 250); x->pl.sin_medidas = true; correr(x, x->t + cada_ms - 250);
}
static void sin_medidas(void)
{
    for (int arr = 0; arr < 2; arr++) for (int reloj = 0; reloj < 2; reloj++) {   /* en marcha o desde el arranque; con desborde del reloj */
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
        if (reloj) x.base_ms = 0x100000000ull - 6000;
        if (!arr) correr(&x, 3000);
        uint32_t t0 = x.t; x.pl.sin_medidas = true;
        correr(&x, t0 + 4700); OK(!x.p.sin_medidas && !x.motor_movido_ms, "falla antes de 5 s");
        correr(&x, t0 + 20000);
        OK(x.motor_movido_ms && x.motor_movido_ms - t0 <= 5500, "casa cerrada: cierra a los %u ms", x.motor_movido_ms - t0);
        OK(x.p.val.estado == VAL_CERRADA && x.p.val.cerrada_por == VCP_SONDAS && !x.p.val.bloqueo_fuga, "%s", val_nombre_estado(x.p.val.estado));
        for (int k = 0; k < 3; k++) OK(cuantos(&x, PEV_FALLA_ADC, k) == 1, "falla_adc %d: %d", k, cuantos(&x, PEV_FALLA_ADC, k));
        for (int i = 1; i <= 8; i++) OK(cuantos(&x, PEV_FALLA_SONDA, i) == 1, "falla_sonda %d: %d", i, cuantos(&x, PEV_FALLA_SONDA, i));
        OK(cuantos(&x, PEV_FALLA_VREF, 1) == 1 && cuantos(&x, PEV_CIEGO, 1) == 1, "falla_vref o ciego");
        OK(!x.p.nivel_valido && !x.p.presion_valida && x.p.vis_lector.estado == PVIS_FALLA, "nivel, presión o lector siguen con el dato viejo");
        OK(!abre_ciega(&x), "abre a ciegas con la casa cerrada");
        x.pl.sin_medidas = false; correr(&x, x.t + 500); OK(x.p.sin_medidas, "vuelve con menos de 3 entregas");
        correr(&x, x.t + 260); OK(!x.p.sin_medidas, "no vuelve con la 3.ª entrega");
        correr(&x, x.t + 20000);
        OK(!x.p.sin_medidas && x.p.nivel_valido && x.p.vis_lector.estado == PVIS_OK && !prot_g_ciego(&x.p), "no se recupera sola");
        OK(x.p.val.estado == VAL_CERRADA, "reabre sola");
    }
    /* casa abierta: avisa y no mueve nada; 4,5 s sin entregas no son nada; ni una entrega cada 4 s */
    static sim_t o; sim_iniciar(&o, &LIMPIO, 1.0);
    o.p.cfg.casa_cerrada = false;
    correr(&o, 3000); int n = o.n_log;
    o.pl.sin_medidas = true; correr(&o, o.t + 4500);
    for (int i = 0; i < 10; i++) entrega(&o, 4000);
    OK(!o.p.sin_medidas && o.n_log == n, "un hueco corto da eventos: %d", o.n_log - n);
    correr(&o, o.t + 60000); OK(o.p.sin_medidas && !o.motor_movido_ms, "casa abierta");
    n = o.n_log;                                               /* una entrega cada 6 s: sigue en falla, sin repetir eventos */
    for (int i = 0; i < 20; i++) { entrega(&o, 6000); OK(o.p.sin_medidas, "entregas sueltas la levantan"); }
    OK(o.n_log == n, "repite eventos: %d", o.n_log - n);
    o.pl.sonda[6] = MOJADA;                                    /* P52: lo poco que llega cuenta para la fuga */
    for (int i = 0; i < 4; i++) entrega(&o, 6000);
    OK(cuantos(&o, PEV_FUGA, 7) == 1 && o.p.val.bloqueo_fuga && o.motor_movido_ms, "no ve la fuga");
    /* P53: callada con la última lectura mojada, no abre hasta que vuelva y lea seca */
    static sim_t m; sim_iniciar(&m, &LIMPIO, 0.0);
    m.p.cfg.casa_cerrada = false;
    correr(&m, 3000); m.pl.sonda[5] = MOJADA; correr(&m, 3250); m.pl.sin_medidas = true; correr(&m, 12000);
    OK(!m.p.val.bloqueo_fuga && !abre(&m), "abre con la última lectura mojada");
    m.pl.sonda[5] = SECA; m.pl.sin_medidas = false; correr(&m, m.t + 1500); OK(abre(&m), "no abre al volver seca");
    /* protección lenta: con pasos de hasta 250 ms el plazo sigue siendo 5 s */
    for (uint32_t dt = 20; dt <= 250; dt += 230) {
        prot_t p; prot_config_t c; prot_config_fabrica(&c); prot_iniciar(&p, &c, &LIMPIO, 0);
        static prot_salida_t s; uint32_t t = 0;
        while (!p.sin_medidas && t < 60000) { prot_entrada_t e = { .t_ms = t, .t_s = t / 1000, .flotador_agua = true, .red_presente = true }; prot_paso(&p, &e, &s); t += dt; }
        OK(t >= 5000 && t <= 5500, "con pasos de %u ms detecta a los %u ms", dt, t);
    }
    /* el nodo entero parado (sin pasos) no es la tarea de medidas: al seguir no hay falla */
    static sim_t d; sim_iniciar(&d, &LIMPIO, 1.0);
    correr(&d, 3010); n = d.n_log;
    for (int i = 0; i < 5; i++) { d.base_ms += 60000; correr(&d, d.t + 1010); }
    OK(d.n_log == n && !d.motor_movido_ms, "un salto del reloj da falla: %d", d.n_log - n);
}

/* FR-PER-03: sonda 4 mojada desde antes del arranque, válvula abierta → CERRANDO ≤ 1,5 s */
static void arranque_mojado(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.pl.sonda[3] = MOJADA;
    correr(&x, 3000);
    uint32_t t = UINT32_MAX;
    for (int i = 0; i < x.n_log; i++) if (x.log[i].tipo == PEV_VAL && x.log[i].c == VAL_CERRANDO) { t = x.t_log[i]; break; }
    OK(t <= 1500, "CERRANDO a los %u ms del arranque", t);
}

/* FR-PER-02: NVS con bloqueo_fuga y BLOQUEADA → relé alto desde el primer paso, sin motor, sin rearme */
static void restaurar(void)
{
    static sim_t x;
    prot_persistente_t nvs = { true, VCP_FUGA, BOM_BLOQUEADA, BMOT_NINGUNO, 3, false, 0 };
    sim_iniciar(&x, &nvs, 0.0);
    paso(&x);
    OK(x.s.rele, "relé en bajo en el primer paso");
    correr(&x, 30 * 60 * 1000);
    OK(x.s.rele && x.p.bom.estado == BOM_BLOQUEADA && x.p.val.bloqueo_fuga && x.p.val.estado == VAL_CERRADA && !x.motor_movido_ms,
       "tras 30 min: relé %d, bomba %d, bloqueo %d, válvula %s", x.s.rele, x.p.bom.estado, x.p.val.bloqueo_fuga, val_nombre_estado(x.p.val.estado));
    OK(x.n_persistir == 0, "escrituras de NVS sin cambios: %d", x.n_persistir);
}

/* FR-PER-01/02 (Q-06): el último rearme se guarda y, tras un reinicio, cuenta como ocurrido al
 * arrancar: un seco a los 3 min del arranque bloquea (B15) */
static void rearme_reinicio(void)
{
    prot_config_t cfg; prot_config_fabrica(&cfg);
    prot_t p;
    prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 1, true, 0 };
    prot_iniciar(&p, &cfg, &nvs, 0);
    OK(prot_persistente(&p).rearme_reciente, "rearme reciente no restaurado");
    bom_entrada_t s1 = { BEV_SECO, true, true, 50, 180 };
    bom_accion_t a = bom_evento(&p.bom, &s1);
    OK(a.fila == 15 && p.bom.estado == BOM_BLOQUEADA, "seco a los 3 min del arranque: B%02d, estado %d", a.fila, p.bom.estado);
    nvs.rearme_reciente = false;
    prot_iniciar(&p, &cfg, &nvs, 0);
    a = bom_evento(&p.bom, &s1);
    OK(a.fila == 1, "sin rearme guardado: B%02d (esperada B01)", a.fila);
    /* el rearme deja de ser reciente a los 10 min: un cambio que se guarda (FR-PER-01) */
    p.bom.hay_rearme = true; p.bom.rearme_t = 1000; p.t_s = 1000 + BOM_P20_S;
    OK(prot_persistente(&p).rearme_reciente, "rearme a los 600 s ya no es reciente");
    p.t_s = 1000 + BOM_P20_S + 1;
    OK(!prot_persistente(&p).rearme_reciente, "rearme a los 601 s sigue reciente");
}

/* FR-IO-06: el ADS 0x49 deja de responder → falla_adc, sondas 5–8 en falla ≤ 2 s, sin cierre */
static void ads_caido(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.p.cfg.casa_cerrada = false;                       /* casa ocupada: solo aviso (FR-SON-05) */
    correr(&x, 5000);
    x.pl.ads_ok[1] = false;
    uint32_t t0 = x.t;
    correr(&x, 20000);
    OK(cuantos(&x, PEV_FALLA_ADC, 1) == 1, "falla_adc 0x49: %d", cuantos(&x, PEV_FALLA_ADC, 1));
    for (int s = 5; s <= 8; s++) OK(cuando(&x, PEV_FALLA_SONDA, s, t0) - t0 <= 2000, "sonda %d en falla a los %u ms", s, cuando(&x, PEV_FALLA_SONDA, s, t0) - t0);
    for (int s = 1; s <= 4; s++) OK(cuando(&x, PEV_FALLA_SONDA, s, t0) == UINT32_MAX, "sonda %d en falla", s);
    OK(x.p.val.estado == VAL_ABIERTA && !x.motor_movido_ms, "cierre por el ADS caído");
    OK(x.s.led_rojo || cuantos(&x, PEV_FALLA_SONDA, -1) == 4, "LED de falla");
    /* Con la casa cerrada, las 4 sondas del ADS caído dejan el nodo ciego: V24 */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
    correr(&y, 5000);
    y.pl.ads_ok[1] = false;
    t0 = y.t;
    correr(&y, t0 + 10000);
    uint32_t tc = y.motor_movido_ms;
    OK(tc && tc - t0 <= 2500 && y.p.val.estado == VAL_CERRADA && y.p.val.cerrada_por == VCP_SONDAS && !y.p.val.bloqueo_fuga,
       "casa cerrada + ADS caído: V24 a los %u ms, estado %s", tc - t0, val_nombre_estado(y.p.val.estado));
}

/* FR-SON-05 (FSD 0.7.1, H-93): casa cerrada y ≥ 2 sondas en falla → V24; V25 rechaza la
 * reapertura mientras dura; sin reapertura automática; con la casa ocupada, solo aviso */
static void ciego(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    x.pl.sonda[1] = ABIERTA;
    correr(&x, x.t + 2000);
    x.pl.sonda[6] = ABIERTA;                            /* la segunda, 2 s después */
    uint32_t t2 = x.t;
    correr(&x, t2 + 10000);                             /* 5 s de falla + 500 ms + 3 s de carrera */
    uint32_t f2 = cuando(&x, PEV_FALLA_SONDA, 7, t2);
    OK(f2 != UINT32_MAX && x.motor_movido_ms >= f2 && x.motor_movido_ms - f2 <= 500,
       "V24 a %u ms de la segunda falla", x.motor_movido_ms - f2);
    OK(x.p.val.estado == VAL_CERRADA && x.p.val.cerrada_por == VCP_SONDAS && !x.p.val.bloqueo_fuga, "cerrada por sondas: %s cp=%d",
       val_nombre_estado(x.p.val.estado), x.p.val.cerrada_por);
    OK(!x.ambos, "IN1 e IN2 a la vez");
    x.pl.boton = true; correr(&x, x.t + 3500); x.pl.boton = false; correr(&x, x.t + 500);
    OK(cuantos(&x, PEV_RECHAZO, 3) == 1 && x.p.val.estado == VAL_CERRADA, "V25: pulsación rechazada (%d)", cuantos(&x, PEV_RECHAZO, 3));
    x.pl.sonda[1] = SECA; x.pl.sonda[6] = SECA;
    correr(&x, x.t + 10000);
    OK(x.p.val.estado == VAL_CERRADA, "reapertura automática al quitarse la falla");
    x.pl.boton = true; correr(&x, x.t + 3500); x.pl.boton = false; correr(&x, x.t + 5000);
    OK(x.p.val.estado == VAL_ABIERTA && x.p.val.cerrada_por == VCP_NINGUNO, "reapertura en persona (V10): %s",
       val_nombre_estado(x.p.val.estado));

    /* Una sola sonda en falla no cierra */
    static sim_t u; sim_iniciar(&u, &LIMPIO, 1.0);
    correr(&u, 3000); u.pl.sonda[2] = CORTO; correr(&u, u.t + 10000);
    OK(!u.motor_movido_ms && cuantos(&u, PEV_FALLA_SONDA, 3) == 1, "cierre con una sola sonda en falla");

    /* Casa ocupada: las mismas fallas solo avisan */
    static sim_t o; sim_iniciar(&o, &LIMPIO, 1.0);
    o.p.cfg.casa_cerrada = false;
    correr(&o, 3000); o.pl.sonda[1] = ABIERTA; o.pl.sonda[6] = ABIERTA; correr(&o, o.t + 10000);
    OK(!o.motor_movido_ms && cuantos(&o, PEV_FALLA_SONDA, -1) == 2, "casa ocupada: movimiento o avisos (%d)",
       cuantos(&o, PEV_FALLA_SONDA, -1));
}

/* FR-VIG-09 (FSD 0.8.34): el evento `ciego` sale una vez por episodio, aunque la válvula ya esté CERRADA por una orden
 * (ahí V24 no cambia nada y sin el evento el propietario no se enteraría); con la casa abierta no sale */
static void ciego_evento(void)
{
    /* (a) válvula abierta: dos sondas en falla → un `ciego` a los 5 s y V24 cierra; sin repetir */
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    OK(cuantos(&x, PEV_CIEGO, -1) == 0, "ciego antes de la falla");
    x.pl.sonda[1] = ABIERTA; x.pl.sonda[6] = ABIERTA;
    uint32_t t0 = x.t;
    correr(&x, t0 + 12000);
    uint32_t tc = cuando(&x, PEV_CIEGO, 1, t0);
    OK(cuantos(&x, PEV_CIEGO, 1) == 1 && cuantos(&x, PEV_CIEGO, 0) == 0 && tc - t0 >= 5000 && tc - t0 <= 5500,
       "un ciego a los %u ms (%d)", tc - t0, cuantos(&x, PEV_CIEGO, 1));
    correr(&x, x.t + 30000);
    OK(cuantos(&x, PEV_CIEGO, 1) == 1, "ciego repetido dentro del episodio");
    x.pl.sonda[1] = SECA; x.pl.sonda[6] = SECA;
    correr(&x, x.t + 65000);
    OK(cuantos(&x, PEV_CIEGO, 0) == 1, "fin del episodio: %d", cuantos(&x, PEV_CIEGO, 0));
    x.pl.sonda[1] = ABIERTA; x.pl.sonda[6] = ABIERTA; correr(&x, x.t + 12000);
    OK(cuantos(&x, PEV_CIEGO, 1) == 2, "episodio nuevo: segundo ciego (%d)", cuantos(&x, PEV_CIEGO, 1));

    /* (b) válvula ya CERRADA por una orden: el ciego sale igual y la válvula no se mueve más */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
    correr(&y, 2000);
    ordenar(&y, PORD_CERRAR); correr(&y, y.t + 5000);
    OK(y.p.val.estado == VAL_CERRADA && y.p.val.cerrada_por == VCP_ORDEN, "cerrada por orden");
    y.pl.sonda[1] = ABIERTA; y.pl.sonda[6] = ABIERTA; correr(&y, y.t + 12000);
    OK(cuantos(&y, PEV_CIEGO, 1) == 1 && y.p.val.cerrada_por == VCP_ORDEN, "ciego con la válvula ya cerrada (%d, cp=%d)",
       cuantos(&y, PEV_CIEGO, 1), y.p.val.cerrada_por);

    /* (c) casa abierta: no es ciego, no hay evento */
    static sim_t o; sim_iniciar(&o, &LIMPIO, 1.0);
    o.p.cfg.casa_cerrada = false;
    correr(&o, 3000); o.pl.sonda[1] = ABIERTA; o.pl.sonda[6] = ABIERTA; correr(&o, o.t + 12000);
    OK(cuantos(&o, PEV_CIEGO, -1) == 0, "ciego con la casa abierta (%d)", cuantos(&o, PEV_CIEGO, -1));

    /* (d) la referencia en falla con la casa cerrada también es ciego */
    static sim_t r; sim_iniciar(&r, &LIMPIO, 1.0);
    correr(&r, 3000); r.pl.v_a3 = 2.5f; correr(&r, r.t + 8000);
    OK(cuantos(&r, PEV_CIEGO, 1) == 1, "ciego por referencia (%d)", cuantos(&r, PEV_CIEGO, 1));
}

static void sondas_ciegas(sim_t *x, bool ciegas, uint32_t ms)
{
    x->pl.sonda[1] = x->pl.sonda[6] = ciegas ? ABIERTA : SECA;
    correr(x, x->t + ms);
}

/* F12 (FSD 0.8.44): un g_ciego que va y viene es un solo episodio; la válvula cierra cada vez (V24) */
static void ciego_rearme(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    for (int i = 0; i < 24; i++) {                              /* 2 min: 6 s en falla, ~5 s bien */
        sondas_ciegas(&x, true, 6000);
        OK(prot_g_ciego(&x.p), "vuelta %d: sin ciego", i);
        sondas_ciegas(&x, false, 5000);
        OK(!prot_g_ciego(&x.p) && !x.p.ciego_activo, "vuelta %d: `visibilidad` no sigue a g_ciego", i);
    }
    OK(cuantos(&x, PEV_CIEGO, 1) == 1 && cuantos(&x, PEV_CIEGO, 0) == 0, "parpadeo: %d avisos, %d fines",
       cuantos(&x, PEV_CIEGO, 1), cuantos(&x, PEV_CIEGO, 0));

    /* reabierta por orden entre dos parpadeos: el siguiente ciego la cierra igual, sin otro evento */
    ordenar(&x, PORD_ABRIR); correr(&x, x.t + 5000);
    OK(x.p.val.estado == VAL_ABIERTA, "no reabre: %s", val_nombre_estado(x.p.val.estado));
    sondas_ciegas(&x, true, 10000);
    OK(x.p.val.estado == VAL_CERRADA && x.p.val.cerrada_por == VCP_SONDAS, "no cierra dentro de los 60 s: %s",
       val_nombre_estado(x.p.val.estado));
    OK(cuantos(&x, PEV_CIEGO, 1) == 1, "evento repetido: %d", cuantos(&x, PEV_CIEGO, 1));

    /* la falla tarda 5 s en declararse: 50 s de sondas secas son ~55 s sin g_ciego (no basta); 61 s sí basta */
    sondas_ciegas(&x, false, 50000);
    sondas_ciegas(&x, true, 6000);
    OK(cuantos(&x, PEV_CIEGO, 1) == 1, "se re-armó antes de 60 s: %d", cuantos(&x, PEV_CIEGO, 1));
    sondas_ciegas(&x, false, 61000);
    OK(cuantos(&x, PEV_CIEGO, 0) == 1, "sin fin de episodio: %d", cuantos(&x, PEV_CIEGO, 0));
    sondas_ciegas(&x, true, 6000);
    OK(cuantos(&x, PEV_CIEGO, 1) == 2, "no se re-armó: %d", cuantos(&x, PEV_CIEGO, 1));

    /* U32-2 · la referencia en falla cierra igual con el episodio ya abierto por las sondas */
    static sim_t r; sim_iniciar(&r, &LIMPIO, 1.0);
    correr(&r, 3000);
    sondas_ciegas(&r, true, 10000);
    sondas_ciegas(&r, false, 3000);
    ordenar(&r, PORD_ABRIR); correr(&r, r.t + 5000);
    OK(r.p.val.estado == VAL_ABIERTA, "referencia: no reabre: %s", val_nombre_estado(r.p.val.estado));
    r.pl.v_a3 = 2.5f; correr(&r, r.t + 10000);
    OK(r.p.val.estado == VAL_CERRADA && r.p.val.cerrada_por == VCP_SONDAS && cuantos(&r, PEV_CIEGO, 1) == 1,
       "la referencia no cierra dentro del episodio: %s, %d avisos", val_nombre_estado(r.p.val.estado), cuantos(&r, PEV_CIEGO, 1));

    /* U32-2 · abrir la casa un momento no cierra el episodio (§4.18); la válvula cierra igual al volver */
    static sim_t h; sim_iniciar(&h, &LIMPIO, 1.0);
    correr(&h, 3000);
    sondas_ciegas(&h, true, 10000);
    h.p.cfg.casa_cerrada = false; correr(&h, h.t + 3000);
    OK(!h.p.ciego_activo && cuantos(&h, PEV_CIEGO, 0) == 0, "casa abierta: ciego activo o fin de episodio");
    ordenar(&h, PORD_ABRIR); correr(&h, h.t + 5000);
    OK(h.p.val.estado == VAL_ABIERTA, "casa abierta: no reabre: %s", val_nombre_estado(h.p.val.estado));
    h.p.cfg.casa_cerrada = true; correr(&h, h.t + 5000);
    OK(h.p.val.estado == VAL_CERRADA && cuantos(&h, PEV_CIEGO, 1) == 1, "casa cerrada otra vez: %s, %d avisos",
       val_nombre_estado(h.p.val.estado), cuantos(&h, PEV_CIEGO, 1));

    /* U32-2 · el plazo es de 60 s justos desde el último g_ciego, también con el desborde de 32 bits en medio */
    for (int k = 0; k < 9; k++) {
        static sim_t w; sim_iniciar(&w, &LIMPIO, 1.0);
        if (k) w.base_ms = 0x100000000ull - 10000u * (uint32_t)k;
        correr(&w, 3000);
        sondas_ciegas(&w, true, 7000);
        w.pl.sonda[1] = w.pl.sonda[6] = SECA;
        while (w.p.ciego_activo) paso(&w);
        uint32_t t0 = w.p.ciego_visto_ms - (uint32_t)w.base_ms; /* última lectura con g_ciego */
        OK(cuantos(&w, PEV_CIEGO, 1) == 1, "desborde %d: %d avisos", k, cuantos(&w, PEV_CIEGO, 1));
        correr(&w, t0 + 70000);
        uint32_t f = cuando(&w, PEV_CIEGO, 0, 0);
        OK(cuantos(&w, PEV_CIEGO, 0) == 1 && f - t0 == 60000u, "desborde %d: fin a los %u ms", k, f - t0);
    }

    /* U32-2 · con la válvula en FALLA, cada g_ciego nuevo da su reintento aunque el episodio siga abierto */
    static sim_t v; sim_iniciar(&v, &LIMPIO, 1.0);
    correr(&v, 3000);
    v.pl.carrera_ms = 1e9;                                      /* trabada: ningún final llega */
    sondas_ciegas(&v, true, v.p.cfg.t_carrera_max_s * 1000 * 5);
    OK(v.p.val.estado == VAL_FALLA, "trabada: %s", val_nombre_estado(v.p.val.estado));
    for (int i = 0; i < 3; i++) {
        sondas_ciegas(&v, false, 3000);
        int antes = cuantos(&v, PEV_VAL, -1);
        sondas_ciegas(&v, true, 7000);
        OK(cuantos(&v, PEV_VAL, -1) > antes && v.s.in1, "vuelta %d: sin reintento en FALLA (%s)", i, val_nombre_estado(v.p.val.estado));
        correr(&v, v.t + v.p.cfg.t_carrera_max_s * 1000 * 5);
        OK(v.p.val.estado == VAL_FALLA, "vuelta %d: no vuelve a FALLA: %s", i, val_nombre_estado(v.p.val.estado));
    }
    OK(cuantos(&v, PEV_CIEGO, 1) >= 1, "trabada: sin aviso");
}

/* Los eventos MQTT de fallas en la cola de FR-PUB-04, como sin red */
static void encolar(cola_ev_t *c, const sim_t *x, int *visto)
{
    for (; *visto < x->n_log; (*visto)++) {
        const prot_evento_t *e = &x->log[*visto];
        const char *t = e->tipo == PEV_FALLA_SONDA ? "falla_sonda" : e->tipo == PEV_FALLA_ADC ? "falla_adc"
                      : e->tipo == PEV_FALLA_VREF && e->a ? "falla_vref" : e->tipo == PEV_CIEGO && e->a ? "ciego" : NULL;
        if (!t) continue;
        cev_t ev = { .tipo = t };
        cev_poner(c, &ev);
    }
}

/* P59 (auditoría U-32, U32-1): 60 min sin red con una falla que va y viene; el único `ciego` sigue en la cola, y la detección,
 * `visibilidad` y el cierre de la válvula siguen a la falla en cada vuelta */
enum { VV_SONDAS = 1, VV_VREF = 2, VV_LECTOR = 4, VV_OCHO = 8 };
static void va_y_viene(const char *n, int que, uint32_t mal_ms, uint32_t bien_ms, int sondas, int vrefs, int adcs)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    static cola_ev_t c; cev_iniciar(&c);
    int visto = 0, vuelta = 0;
    correr(&x, 3000);
    while (x.t < 3600000u) {
        for (int mal = 1; mal >= 0; mal--) {
            if (que & VV_SONDAS) x.pl.sonda[1] = x.pl.sonda[6] = mal ? ABIERTA : SECA;
            if (que & VV_OCHO) for (int i = 0; i < 8; i++) x.pl.sonda[i] = mal ? ABIERTA : SECA;
            if (que & VV_VREF) x.pl.v_a3 = mal ? 2.5f : 3.3f;
            if (que & VV_LECTOR) x.pl.ads_ok[0] = !mal;
            correr(&x, x.t + (mal ? mal_ms : bien_ms));
            OK(prot_g_ciego(&x.p) == mal && x.p.ciego_activo == mal, "%s, vuelta %d: g_ciego no sigue a la falla", n, vuelta);
            if (mal) OK(x.p.val.estado == VAL_CERRANDO || x.p.val.estado == VAL_CERRADA, "%s, vuelta %d: no cierra", n, vuelta);
            encolar(&c, &x, &visto);
        }
        if (vuelta++ % 20 == 0) {                               /* reabierta entre dos vueltas: la siguiente la cierra igual */
            ordenar(&x, PORD_ABRIR); correr(&x, x.t + 4000);
            OK(x.p.val.estado == VAL_ABIERTA, "%s, vuelta %d: no reabre", n, vuelta);
        }
        if (x.n_log > 400) x.n_log = visto = 0;                 /* el registro del arnés es de 512 */
    }
    int k[4] = { 0 };
    static const char *const T[] = { "ciego", "falla_sonda", "falla_vref", "falla_adc" };
    cev_t ev;
    while (cev_sacar(&c, &ev)) for (int i = 0; i < 4; i++) k[i] += !strcmp(ev.tipo, T[i]);
    if (sondas < 0) {                                           /* vueltas lentas: la cola se llena de repeticiones */
        OK(k[0] == 1 && c.perdidos > 0, "%s: ciego %d, perdidos %u", n, k[0], (unsigned)c.perdidos);
        return;
    }
    OK(k[0] == 1 && k[1] == sondas && k[2] == vrefs && k[3] == adcs && c.perdidos == 0,
       "%s: ciego %d, falla_sonda %d, falla_vref %d, falla_adc %d, perdidos %u", n, k[0], k[1], k[2], k[3], (unsigned)c.perdidos);
}

static void aviso_rearme(void)
{
    va_y_viene("dos sondas", VV_SONDAS, 6000, 5000, 2, 0, 0);
    va_y_viene("dos sondas lentas", VV_SONDAS, 70000, 5000, -1, 0, 0);      /* A-44: el ciego salía a los 21 min */
    va_y_viene("todo lento", VV_OCHO | VV_VREF | VV_LECTOR, 70000, 5000, -1, 0, 0);
    va_y_viene("ocho sondas", VV_OCHO, 6000, 5000, 8, 0, 0);
    va_y_viene("referencia", VV_VREF, 6000, 5000, 0, 1, 0);
    va_y_viene("lector", VV_LECTOR, 4000, 4000, 4, 0, 1);
    va_y_viene("sondas y lector", VV_SONDAS | VV_LECTOR, 6000, 5000, 5, 0, 1);
    va_y_viene("ocho, referencia y lector", VV_OCHO | VV_VREF | VV_LECTOR, 6000, 5000, 8, 1, 1);

    /* cada falla lleva su cuenta: con el lector 0x48 callado, el 0x49 y la referencia avisan a su hora; fija, a los 60 s */
    static sim_t z; sim_iniciar(&z, &LIMPIO, 1.0);
    z.p.cfg.casa_cerrada = false;
    correr(&z, 3000);
    z.pl.ads_ok[0] = false; correr(&z, z.t + 2000);
    z.pl.ads_ok[0] = true; correr(&z, z.t + 2000);
    z.pl.ads_ok[0] = false; z.pl.ads_ok[1] = false; z.pl.v_a3 = 2.5f;
    uint32_t tz = z.t;
    correr(&z, tz + 5500);
    OK(cuantos(&z, PEV_FALLA_ADC, 0) == 1 && cuando(&z, PEV_FALLA_ADC, 1, tz) - tz <= 250 && cuantos(&z, PEV_FALLA_VREF, 1) == 1,
       "otra falla esperó por la del 0x48");
    correr(&z, tz + 59500);
    OK(cuantos(&z, PEV_FALLA_ADC, 0) == 1, "0x48 avisó antes de 60 s");
    correr(&z, tz + 61000);
    OK(cuantos(&z, PEV_FALLA_ADC, 0) == 2, "0x48 se quedó caído y no avisó");
    z.pl.v_a3 = 3.3f; correr(&z, z.t + 2000);
    z.pl.v_a3 = 2.5f; correr(&z, z.t + 8000);
    z.pl.ads_ok[0] = true; z.pl.ads_ok[1] = true;              /* solo queda la referencia, callada: el LED la sigue diciendo */
    correr(&z, z.t + 2000);
    int rojo = 0; for (int i = 0; i < 400; i++) { paso(&z); rojo += z.s.led_rojo; }
    OK(z.p.av_vref.callada && rojo > 0, "LED apagado con la referencia en falla y el aviso callado (%d)", rojo);
    correr(&z, z.t + 50000);
    OK(cuantos(&z, PEV_FALLA_VREF, 1) == 1, "referencia: avisó antes de 60 s");
    correr(&z, z.t + 2000);
    OK(cuantos(&z, PEV_FALLA_VREF, 1) == 2, "la referencia se quedó en falla y no avisó");

    /* cada sonda lleva su cuenta: otra que falla avisa enseguida; y la primera, solo tras 60 s sin falla */
    for (int k = 0; k < 9; k++) {
        static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
        if (k) y.base_ms = 0x100000000ull - 10000u * (uint32_t)k;
        y.p.cfg.casa_cerrada = false;
        correr(&y, 3000);
        y.pl.sonda[1] = ABIERTA; correr(&y, y.t + 7000);
        y.pl.sonda[1] = SECA; correr(&y, y.t + 1000);
        y.pl.sonda[6] = CORTO; correr(&y, y.t + 7000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 1 && cuantos(&y, PEV_FALLA_SONDA, 7) == 1, "%d: la otra sonda no avisó", k);
        y.pl.sonda[1] = CORTO; correr(&y, y.t + 7000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 1 && y.p.falla_avisada[1], "%d: repetido o sin declarar", k);
        y.pl.sonda[1] = SECA; correr(&y, y.t + 54000);           /* 54 + 5 de declararse: 59 s sin falla */
        y.pl.sonda[1] = ABIERTA; correr(&y, y.t + 6000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 1, "%d: se re-armó antes de 60 s", k);
        y.pl.sonda[1] = SECA; correr(&y, y.t + 56000);           /* 61 s */
        y.pl.sonda[1] = ABIERTA; correr(&y, y.t + 6000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 2, "%d: no se re-armó: %d", k, cuantos(&y, PEV_FALLA_SONDA, 2));
        correr(&y, y.t + 130000);                               /* fija: no se repite aunque pasen más de 60 s */
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 2, "%d: falla fija repetida", k);
        /* vuelve antes de 60 s (callada) y se queda: avisa a los 60 s, una vez */
        y.pl.sonda[1] = SECA; correr(&y, y.t + 3000);
        y.pl.sonda[6] = SECA; y.pl.sonda[1] = ABIERTA; correr(&y, y.t + 10000);
        int rojo = 0; for (int i = 0; i < 400; i++) { paso(&y); rojo += y.s.led_rojo; }
        OK(y.p.av_sonda[1].callada && rojo > 0, "%d: LED apagado con la sonda en falla y el aviso callado (%d)", k, rojo);
        correr(&y, y.t + 50000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 2, "%d: avisó antes de 60 s", k);
        correr(&y, y.t + 2000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 3, "%d: la falla que se quedó no avisó", k);
        correr(&y, y.t + 130000);
        OK(cuantos(&y, PEV_FALLA_SONDA, 2) == 3, "%d: repetida tras quedarse", k);
    }

    /* `visibilidad.lector` sigue a cada caída aunque el aviso falla_adc esté callado */
    static sim_t w; sim_iniciar(&w, &LIMPIO, 1.0);
    w.p.cfg.casa_cerrada = false;
    correr(&w, 3000);
    w.pl.ads_ok[2] = false; correr(&w, w.t + 3000);
    w.pl.ads_ok[2] = true; correr(&w, w.t + 20000);
    OK(w.p.vis_lector.estado == PVIS_OK, "el lector no volvió a ok");
    w.pl.ads_ok[2] = false; correr(&w, w.t + 3000);
    OK(w.p.av_adc[2].callada && cuantos(&w, PEV_FALLA_ADC, 2) == 1 && w.p.vis_lector.estado == PVIS_FALLA,
       "lector caído con el aviso callado: visibilidad %d", (int)w.p.vis_lector.estado);

    /* el evento dice la clase de la falla que hay: corto es corto y abierta es abierta */
    static sim_t v; sim_iniciar(&v, &LIMPIO, 1.0);
    v.p.cfg.casa_cerrada = false;
    correr(&v, 3000);
    v.pl.sonda[2] = CORTO; v.pl.sonda[4] = ABIERTA; correr(&v, v.t + 7000);
    int corto = -9, abierta = -9;
    for (int i = 0; i < v.n_log; i++) if (v.log[i].tipo == PEV_FALLA_SONDA) {
        if (v.log[i].a == 3) corto = v.log[i].b;
        if (v.log[i].a == 5) abierta = v.log[i].b;
    }
    OK(corto == SON_CORTO && abierta == SON_ABIERTA, "clase del evento: %d y %d", corto, abierta);
}

/* P07-2 (auditoría de P-07): el peor ciclo de eventos. Los 3 ADS caen a la vez con la casa cerrada y las 8
 * sondas activas (3 falla_adc + vref + 8 son + 8 falla_sonda + ciego + V24 + A11 = 23): ningún paso llena el tope
 * ni descarta un evento, y el contador de descartados queda en 0. */
static void peor_ciclo(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    OK(x.p.cfg.casa_cerrada, "la casa debe estar cerrada");
    for (int i = 0; i < 8; i++) OK(x.p.cfg.sonda_activa[i], "sonda %d inactiva", i + 1);
    correr(&x, 5000);
    for (int k = 0; k < 3; k++) x.pl.ads_ok[k] = false;
    int max_ev = 0, perdidos = 0;
    uint32_t hasta = x.t + 20000;
    while (x.t < hasta) {
        paso(&x);
        if (x.s.n_ev > max_ev) max_ev = x.s.n_ev;
        perdidos += x.s.n_ev_perdidos;
    }
    OK(PROT_MAX_EVENTOS >= 32, "PROT_MAX_EVENTOS = %d (mínimo 32, P07-2)", PROT_MAX_EVENTOS);
    OK(max_ev >= 20, "el caso no ejercitó el peor ciclo: máximo %d eventos en un paso", max_ev);
    OK(max_ev < PROT_MAX_EVENTOS, "peor ciclo: %d eventos con tope %d", max_ev, PROT_MAX_EVENTOS);
    OK(perdidos == 0, "eventos descartados: %d", perdidos);
    OK(cuantos(&x, PEV_FALLA_ADC, -1) == 3 && cuantos(&x, PEV_CIEGO, 1) == 1 && cuantos(&x, PEV_ESTADO, -1) >= 1,
       "faltan eventos del peor ciclo (falla_adc %d, ciego %d, estado %d)", cuantos(&x, PEV_FALLA_ADC, -1), cuantos(&x, PEV_CIEGO, 1), cuantos(&x, PEV_ESTADO, -1));
}

/* FR-SON-04 (FSD 0.7.1): referencia en falla 5 s → un falla_vref y LED de prioridad 2; con la
 * casa cerrada, V24; al volver, sin falla_vref repetidos */
static void falla_vref(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    x.pl.v_a3 = 2.5f;                                    /* fuera de 3,0–3,6 V */
    uint32_t t0 = x.t;
    correr(&x, t0 + 4500);
    OK(cuantos(&x, PEV_FALLA_VREF, 1) == 0 && !x.motor_movido_ms, "falla_vref antes de 5 s");
    correr(&x, t0 + 7000);
    uint32_t tf = cuando(&x, PEV_FALLA_VREF, 1, t0);
    OK(cuantos(&x, PEV_FALLA_VREF, 1) == 1 && tf - t0 >= 5000 && tf - t0 <= 5250, "falla_vref a los %u ms", tf - t0);
    OK(x.motor_movido_ms && x.motor_movido_ms - tf <= 500 && x.p.val.cerrada_por == VCP_SONDAS, "V24 por la referencia");
    x.pl.v_a3 = 3.3f; correr(&x, x.t + 2000);
    x.pl.v_a3 = 2.5f; correr(&x, x.t + 3000);           /* < 5 s: no hay otro evento */
    OK(cuantos(&x, PEV_FALLA_VREF, 1) == 1 && cuantos(&x, PEV_FALLA_VREF, 0) == 1, "eventos repetidos sin cambio");

    static sim_t o; sim_iniciar(&o, &LIMPIO, 1.0);
    o.p.cfg.casa_cerrada = false;
    correr(&o, 3000); o.pl.v_a3 = 2.5f; correr(&o, o.t + 8000);
    OK(cuantos(&o, PEV_FALLA_VREF, 1) == 1 && !o.motor_movido_ms && o.p.val.estado == VAL_ABIERTA, "casa ocupada: solo aviso");
    /* §8.2: prioridad 2 (rojo 1 Hz) con la válvula abierta y sin otra falla */
    bool rojo = false, verde = false;
    for (int i = 0; i < 200; i++) { paso(&o); rojo |= o.s.led_rojo; verde |= o.s.led_verde; }
    OK(rojo && !verde, "LED de prioridad 2 con la referencia en falla");
}

/* FR-SON-02/03: lazo 6 abierto 6 s → un falla_sonda sin mover la válvula; sonda 8 inactiva en corto → nada */
static void sondas(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.p.cfg.sonda_activa[7] = false;
    x.pl.sonda[7] = CORTO;
    correr(&x, 3000);
    x.pl.sonda[5] = ABIERTA;
    uint32_t t0 = x.t;
    correr(&x, t0 + 6000);
    uint32_t t = cuando(&x, PEV_FALLA_SONDA, 6, t0);
    OK(cuantos(&x, PEV_FALLA_SONDA, 6) == 1 && t - t0 >= 5000 && t - t0 <= 5250, "falla_sonda 6 a los %u ms (%d)", t - t0, cuantos(&x, PEV_FALLA_SONDA, 6));
    OK(cuantos(&x, PEV_FALLA_SONDA, 8) == 0 && cuantos(&x, PEV_SON, 8) == 0 && cuantos(&x, PEV_FUGA, -1) == 0, "eventos de la sonda inactiva");
    OK(!x.motor_movido_ms, "movimiento por una falla de sonda");
    x.pl.sonda[5] = SECA; correr(&x, x.t + 2000); x.pl.sonda[5] = ABIERTA; correr(&x, x.t + 4000);
    OK(cuantos(&x, PEV_FALLA_SONDA, 6) == 1, "falla de menos de 5 s avisada");
}

/* FR-BOM-03: 0,8 A con i_seco 1,0 y 3 psi (umbral 7) → CORTADA(seco) a los 10 ± 1 s; con 30 psi, nunca */
static void seco(void)
{
    for (int k = 0; k < 2; k++) {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
        x.p.cfg.i_seco_a = 1.0f;
        correr(&x, 3000);
        x.pl.i_a = 0.8f; x.pl.presion_psi = k ? 30.0f : 3.0f;
        uint32_t t0 = x.t, t_rele = 0;
        while (x.t < t0 + 15000) { paso(&x); if (x.s.rele && !t_rele) t_rele = x.t; }
        if (k == 0) OK(t_rele && t_rele - t0 >= 9000 && t_rele - t0 <= 12000 && x.p.bom.motivo == BMOT_SECO, "corte por seco a los %u ms", t_rele - t0);
        else OK(!t_rele, "corte con presión alta");
    }
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);           /* sin calibrar: nunca */
    y.pl.i_a = 0.8f; y.pl.presion_psi = 3.0f;
    correr(&y, 30000);
    OK(!y.s.rele, "corte sin i_seco_a");
}

/* FR-BOM-04: transductor en 80 % y flotador sin agua → relé ≤ 1 s */
static void flotador(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.pl.nivel_pct_real = 80;
    correr(&x, 3000);
    x.pl.flotador_agua = false;
    uint32_t t0 = x.t, t_rele = 0;
    while (x.t < t0 + 3000) { paso(&x); if (x.s.rele && !t_rele) t_rele = x.t; }
    OK(t_rele && t_rele - t0 <= 1000 && x.p.bom.motivo == BMOT_FLOTADOR, "relé a los %u ms", t_rele - t0);
    /* pulsación larga sin agua: rechazo (B08) con el patrón; con agua: B07 */
    x.pl.boton = true; correr(&x, x.t + 3200); x.pl.boton = false; correr(&x, x.t + 100);
    OK(cuantos(&x, PEV_RECHAZO, 2) == 1 && x.s.rele, "rechazo sin_agua");
    x.pl.flotador_agua = true; correr(&x, x.t + 500);
    x.pl.boton = true; correr(&x, x.t + 3200); x.pl.boton = false; correr(&x, x.t + 100);
    OK(!x.s.rele && x.p.bom.estado == BOM_PERMITIDA, "rearme con pulsación larga");
}

/* FR-ENE-04/05: crítica sin red → cierre con cerrada_por = bateria; red 5 min y 12,8 V → reapertura */
static void bateria(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    x.pl.vbat = 11.9f; x.pl.red = false;
    correr(&x, x.t + 6000);
    OK(x.p.val.estado == VAL_CERRADA && x.p.val.cerrada_por == VCP_BATERIA && cuantos(&x, PEV_BATERIA, ENE_CRITICA) == 1,
       "cierre por batería: %s, cerrada_por %d", val_nombre_estado(x.p.val.estado), x.p.val.cerrada_por);
    x.pl.vbat = 13.0f; x.pl.red = true;
    uint32_t t0 = x.t;
    correr(&x, t0 + 4 * 60 * 1000);
    OK(x.p.val.estado == VAL_CERRADA, "reapertura antes de 5 min");
    correr(&x, t0 + 6 * 60 * 1000);
    OK(x.p.val.estado == VAL_ABIERTA && x.p.val.cerrada_por == VCP_NINGUNO, "reapertura tras 5 min: %s", val_nombre_estado(x.p.val.estado));
}

/* 2-1 (propietario, 16-dic): con los finales perdidos (V15 → DESCONOCIDA), la batería crítica sin red
 * (o, aparte, las sondas ciegas) llega a los 10 s y NINGÚN otro evento ocurre: a los 90 s (3 × P3) de
 * la pérdida el nodo manda cerrar (V22/V24) aunque ningún final llegue, y no antes. La válvula cierra
 * de verdad (la planta sigue al motor) y, sin final, pasa a FALLA a P3 (V07), el lado seguro. */
static void caso_final_perdido(int causa)    /* 0 = batería crítica, 1 = sondas ciegas */
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.p.cfg.t_carrera_max_s = 30;
    correr(&x, 3000);
    x.pl.sin_finales = true;                                    /* se pierden los finales (la válvula sigue abierta) */
    const uint32_t t0 = x.t;
    correr(&x, x.t + 300);                                      /* antirrebote de los finales, 50 ms */
    OK(x.p.val.estado == VAL_DESCONOCIDA && cuantos(&x, PEV_MOVIMIENTO_MANUAL, -1) + cuantos(&x, PEV_VAL, 15) >= 1,
       "causa %d: V15 al perder los finales (%s)", causa, val_nombre_estado(x.p.val.estado));
    correr(&x, t0 + 10000);
    if (causa == 0) { x.pl.vbat = 11.9f; x.pl.red = false; }    /* a los 10 s: crítica sin red */
    else { x.pl.sonda[1] = ABIERTA; x.pl.sonda[6] = ABIERTA; }  /* a los 10 s: dos sondas en falla */
    correr(&x, t0 + 89000);
    OK(!x.motor_movido_ms && x.p.val.estado == VAL_DESCONOCIDA,
       "causa %d: antes de los 90 s la palanca se respeta (motor %u, %s)", causa, x.motor_movido_ms, val_nombre_estado(x.p.val.estado));
    correr(&x, t0 + 91000);
    OK(x.motor_movido_ms >= t0 + 90000 && x.motor_movido_ms <= t0 + 90500 && x.p.val.estado == VAL_CERRANDO,
       "causa %d: a los 90 s manda cerrar (motor a %u ms de la pérdida, %s)", causa, x.motor_movido_ms - t0,
       val_nombre_estado(x.p.val.estado));
    OK(x.p.val.cerrada_por == (causa == 0 ? VCP_BATERIA : VCP_SONDAS), "causa %d: cerrada_por %d", causa, x.p.val.cerrada_por);
    correr(&x, t0 + 96000);
    OK(x.pl.pos <= 0.0 && !x.ambos, "causa %d: la válvula cierra de verdad (pos %.2f, IN1+IN2 %d)", causa, x.pl.pos, x.ambos);
    correr(&x, t0 + 125000);                                    /* V07 a P3 y un único reintento por episodio (H-101) */
    OK(cuantos(&x, PEV_FALLA_VALVULA, -1) == 1 && x.p.val.estado == VAL_CERRANDO,
       "causa %d: sin final, V07 a P3 y reintento (%d avisos, %s)", causa, cuantos(&x, PEV_FALLA_VALVULA, -1),
       val_nombre_estado(x.p.val.estado));
    correr(&x, t0 + 250000);
    OK(cuantos(&x, PEV_FALLA_VALVULA, -1) == 2 && x.p.val.estado == VAL_FALLA && x.pl.pos <= 0.0,
       "causa %d: tras el reintento queda en FALLA, sin bucle (%d avisos, %s)", causa, cuantos(&x, PEV_FALLA_VALVULA, -1),
       val_nombre_estado(x.p.val.estado));
}

/* Las dos fichas de banco (testing/pruebas-fisicas/TC-VAL-B2.*.yaml) seguidas y sin reiniciar: el puente hace de final «abierta»
 * (pos = 1); primero batería y luego sondas: la referencia cae con la casa abierta y a los 10 s de perder el final se cierra la casa por software. */
static void final_perdido_seguidas(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.p.cfg.t_carrera_max_s = 30; x.p.cfg.casa_cerrada = false;
    x.pl.red = false; x.pl.sin_finales = true;
    correr(&x, 60000);
    OK(!x.motor_movido_ms && x.p.val.estado == VAL_DESCONOCIDA, "sin puente y con batería ok: quieta (%s)", val_nombre_estado(x.p.val.estado));
    x.pl.pos = 1.0; x.pl.sin_finales = false; correr(&x, x.t + 5000);
    OK(x.p.val.estado == VAL_ABIERTA, "con el puente: %s", val_nombre_estado(x.p.val.estado));
    x.pl.sin_finales = true; uint32_t t0 = x.t;
    correr(&x, t0 + 10000); x.pl.vbat = 11.5f;
    correr(&x, t0 + 260000);
    OK(x.motor_movido_ms >= t0 + 90000 && x.motor_movido_ms <= t0 + 90500 && x.p.val.cerrada_por == VCP_BATERIA
       && x.p.val.estado == VAL_FALLA && cuantos(&x, PEV_FALLA_VALVULA, -1) == 2, "batería: motor a %u ms, %s, %d avisos",
       x.motor_movido_ms - t0, val_nombre_estado(x.p.val.estado), cuantos(&x, PEV_FALLA_VALVULA, -1));
    x.pl.vbat = 0.0f; correr(&x, x.t + 60000);                  /* entre las dos mediciones los canales quedan en 0 V */
    x.pl.pos = 1.0; x.pl.sin_finales = false; correr(&x, x.t + 5000);
    OK(x.p.val.estado == VAL_ABIERTA, "el puente otra vez, desde FALLA: %s", val_nombre_estado(x.p.val.estado));
    x.pl.vbat = 12.8f; correr(&x, x.t + 60000);
    x.pl.v_a3 = 0.0f; x.pl.vref_real = 0.0f;                    /* sale el cable de A3: sin referencia y sin divisor */
    correr(&x, x.t + 60000);
    OK(x.p.val.estado == VAL_ABIERTA && !cuantos(&x, PEV_FUGA, -1), "con la casa abierta no cierra ni ve fuga (%s)", val_nombre_estado(x.p.val.estado));
    x.motor_movido_ms = 0; x.pl.sin_finales = true; t0 = x.t;
    correr(&x, t0 + 10000); x.p.cfg.casa_cerrada = true;
    correr(&x, t0 + 260000);
    OK(x.motor_movido_ms >= t0 + 90000 && x.motor_movido_ms <= t0 + 90500 && x.p.val.cerrada_por == VCP_SONDAS
       && x.p.val.estado == VAL_FALLA && cuantos(&x, PEV_FALLA_VALVULA, -1) == 4, "sondas: motor a %u ms, %s, %d avisos",
       x.motor_movido_ms - t0, val_nombre_estado(x.p.val.estado), cuantos(&x, PEV_FALLA_VALVULA, -1));
}
static void final_perdido(void) { caso_final_perdido(0); caso_final_perdido(1); final_perdido_seguidas(); }

/* FR-LOC-03 + V10: válvula cerrada por fuga ya seca; pulsación larga de 3,5 s abre, una de 2,5 s no */
static void boton(void)
{
    static sim_t x;
    prot_persistente_t nvs = { true, VCP_FUGA, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    sim_iniciar(&x, &nvs, 0.0);
    correr(&x, 2000);
    x.pl.boton = true; correr(&x, x.t + 2500); x.pl.boton = false; correr(&x, x.t + 1000);
    OK(x.p.val.estado == VAL_CERRADA && !x.motor_movido_ms, "acción con 2,5 s");
    x.pl.boton = true; correr(&x, x.t + 3500); x.pl.boton = false; correr(&x, x.t + 5000);
    OK(x.p.val.estado == VAL_ABIERTA && !x.p.val.bloqueo_fuga && x.n_persistir >= 1, "3,5 s: %s", val_nombre_estado(x.p.val.estado));
}

/* FR-LOC-06: pulsación de 11 s → PEV_PORTAL al soltar, sin acción de la pulsación larga; con la
 * válvula en CERRANDO se ignora. A11: al arrancar y en cada cambio */
static void portal(void)
{
    static sim_t x;
    prot_persistente_t nvs = { true, VCP_FUGA, BOM_CORTADA, BMOT_SECO, 2, false, 0 };
    sim_iniciar(&x, &nvs, 0.0);
    correr(&x, 2000);
    OK(cuantos(&x, PEV_ESTADO, -1) == 1 && x.log[0].tipo != PEV_PORTAL, "A11 al arrancar: %d", cuantos(&x, PEV_ESTADO, -1));
    uint32_t t = cuando(&x, PEV_ESTADO, VCP_FUGA, 0);
    OK(t != UINT32_MAX, "A11 al arrancar con cerrada_por=fuga");
    x.pl.boton = true; correr(&x, x.t + 9000);
    OK(cuantos(&x, PEV_PORTAL, -1) == 0, "portal antes de soltar");
    correr(&x, x.t + 2000); x.pl.boton = false; correr(&x, x.t + 500);
    OK(cuantos(&x, PEV_PORTAL, -1) == 1, "portal al soltar 11 s: %d", cuantos(&x, PEV_PORTAL, -1));
    OK(x.p.val.estado == VAL_CERRADA && x.p.bom.estado == BOM_CORTADA && !x.motor_movido_ms, "acción de la pulsación larga con 11 s");
    /* válvula en CERRANDO: ignorada */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
    y.pl.carrera_ms = 20000;                                   /* carrera larga: la pulsación cabe dentro */
    correr(&y, 2000);
    y.pl.sonda[0] = MOJADA; correr(&y, y.t + 1600);
    OK(y.p.val.estado == VAL_CERRANDO, "precondición: CERRANDO (%s)", val_nombre_estado(y.p.val.estado));
    int a11 = cuantos(&y, PEV_ESTADO, -1);
    OK(a11 >= 2, "A11 al cambiar cerrada_por y bloqueo: %d", a11);
    y.pl.boton = true; uint32_t t0 = y.t;
    correr(&y, t0 + 11000);
    y.pl.boton = false;
    OK(y.p.val.estado == VAL_CERRANDO, "precondición: sigue CERRANDO al soltar");
    correr(&y, y.t + 300);
    OK(cuantos(&y, PEV_PORTAL, -1) == 0, "portal con la válvula en CERRANDO");
}

/* FR-ORD-01: cada orden responde con su fila o con un rechazo con motivo; FR-ORD-04; FR-EJE-04 */
static void ordenes(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 2000);
    prot_salida_t r = ordenar(&x, PORD_CERRAR);                 /* V05; FR-ORD-04: fuga_remota es una orden más */
    OK(r.hay_resp && !r.resp_bomba && r.resp_fila == 5 && !r.resp_rechazo && x.p.val.cerrada_por == VCP_ORDEN && !x.p.val.bloqueo_fuga,
       "cerrar: fila %d, rechazo %s", r.resp_fila, r.resp_rechazo ? r.resp_rechazo : "-");
    r = ordenar(&x, PORD_ABRIR);                                 /* V19: en marcha */
    OK(r.resp_fila == 19 && r.resp_rechazo && !strcmp(r.resp_rechazo, "ocupado"), "abrir en CERRANDO: %s", r.resp_rechazo ? r.resp_rechazo : "-");
    correr(&x, x.t + 4000);
    x.pl.sonda[1] = MOJADA; correr(&x, x.t + 1600);
    r = ordenar(&x, PORD_ABRIR);                                 /* V09 */
    OK(r.resp_fila == 9 && r.resp_rechazo && !strcmp(r.resp_rechazo, "fuga_activa") && x.p.val.estado == VAL_CERRADA, "abrir con fuga: %s", r.resp_rechazo ? r.resp_rechazo : "-");
    x.pl.sonda[1] = SECA; correr(&x, x.t + 1000);
    r = ordenar(&x, PORD_CERRAR);                                /* CERRADA × cerrar: ignorada */
    OK(r.hay_resp && r.resp_fila == 0 && !r.resp_rechazo, "cerrar en CERRADA: fila %d", r.resp_fila);
    r = ordenar(&x, PORD_ABRIR);                                 /* V08 */
    OK(r.resp_fila == 8 && !r.resp_rechazo, "abrir seca: fila %d", r.resp_fila);
    /* bomba */
    r = ordenar(&x, PORD_CORTAR);
    OK(r.resp_bomba && r.resp_fila == 4 && x.p.bom.estado == BOM_CORTADA, "cortar: fila %d", r.resp_fila);
    x.pl.flotador_agua = false; correr(&x, x.t + 500);
    r = ordenar(&x, PORD_PERMITIR);
    OK(r.resp_rechazo && !strcmp(r.resp_rechazo, "sin_agua"), "permitir sin agua: %s", r.resp_rechazo ? r.resp_rechazo : "-");
    x.pl.flotador_agua = true; correr(&x, x.t + 500);
    x.pl.nivel_pct_real = 5; correr(&x, x.t + 1000);
    r = ordenar(&x, PORD_REARMAR);
    OK(r.resp_rechazo && !strcmp(r.resp_rechazo, "nivel_bajo"), "rearmar con nivel bajo: %s", r.resp_rechazo ? r.resp_rechazo : "-");
    /* BLOQUEADA → rearmar rechaza con bloqueada */
    static sim_t y;
    prot_persistente_t nvs = { false, VCP_NINGUNO, BOM_BLOQUEADA, BMOT_NINGUNO, 3, false, 0 };
    sim_iniciar(&y, &nvs, 1.0); correr(&y, 2000);
    r = ordenar(&y, PORD_REARMAR);
    OK(r.resp_fila == 14 && r.resp_rechazo && !strcmp(r.resp_rechazo, "bloqueada") && y.p.bom.estado == BOM_BLOQUEADA, "rearmar en BLOQUEADA");
    /* FR-EJE-04: posponer una vez por ciclo; la segunda se rechaza con estado */
    y.pl.hora_valida = true; y.pl.ahora_s = 1800000000u; correr(&y, y.t + 300);
    uint32_t t_pos = (uint32_t)((y.base_ms + y.t) / 1000);
    r = ordenar(&y, PORD_POSPONER);
    OK(!r.resp_rechazo && y.p.ultimo_mov_s == t_pos, "posponer: rechazo %s, cuenta %u", r.resp_rechazo ? r.resp_rechazo : "-", (unsigned)y.p.ultimo_mov_s);
    r = ordenar(&y, PORD_POSPONER);
    OK(r.resp_rechazo && !strcmp(r.resp_rechazo, "estado"), "segundo posponer: %s", r.resp_rechazo ? r.resp_rechazo : "-");
    /* ejercicio por orden: V13 con las mismas guardas */
    r = ordenar(&y, PORD_EJERCICIO);
    OK(r.resp_fila == 13 && y.p.val.estado == VAL_CERRANDO && y.p.val.cerrada_por == VCP_EJERCICIO, "ejercicio por orden: fila %d", r.resp_fila);
    correr(&y, y.t + 8000);
    OK(!y.p.pospuesto, "el ejercicio completado no reinicia el posponer");
    /* sin orden, ninguna respuesta */
    paso(&y);
    OK(!y.s.hay_resp, "respuesta sin orden");
}

/* ---- FR-SEC-A1 (host): fuzzing de valvula/set, bomba/set y config/set ---- */
static uint32_t semilla = 12345u;
static uint32_t azar(void) { semilla = semilla * 1103515245u + 12345u; return semilla >> 8; }

/* Un mensaje: a veces válido, a veces mutado o basura (mismo análisis que el firmware) */
static void mensaje(char *b, size_t cap)
{
    static const char *const V[] = {
        "{\"accion\":\"abrir\"}", "{\"accion\":\"cerrar\",\"motivo\":\"fuga_remota\"}", "{\"accion\":\"ejercicio\"}",
        "{\"accion\":\"posponer_ejercicio\"}", "{\"accion\":\"permitir\"}", "{\"accion\":\"rearmar\"}", "{\"accion\":\"cortar\"}",
        "{\"param\":\"casa_cerrada\",\"v\":false}", "{\"param\":\"t_seco_s\",\"v\":60}", "{\"param\":\"p_min_psi\",\"v\":3}",
        "{\"param\":\"intentos_max\",\"v\":5}", "{\"param\":\"nivel_critico_pct\",\"v\":5}", "{\"param\":\"sonda_activa[1]\",\"v\":false}",
        "{\"param\":\"i_seco_a\",\"v\":0}", "{\"param\":\"t_rearme_min\",\"v\":2}", "{\"param\":\"t_seco_s\",\"v\":99999}",
    };
    snprintf(b, cap, "%s", V[azar() % (sizeof V / sizeof V[0])]);
    size_t n = strlen(b);
    int muta = azar() % 2 ? 0 : 1 + (int)(azar() % 3);   /* la mitad tal cual; la otra, 1–3 bytes mutados */
    for (int k = 0; k < muta && n; k++) b[azar() % n] = (char)(azar() % 128);
    if (azar() % 10 == 0) { n = azar() % (cap - 1); for (size_t k = 0; k < n; k++) b[k] = (char)(azar() % 256); b[n] = 0; }
}

static void cfg_en_prot(const cfg_t *c, prot_config_t *pc)     /* el mismo reparto que la tarea */
{
    pc->t_carrera_max_s = (uint32_t)c->v[CFG_T_CARRERA_MAX_S]; pc->ejercicio_dias = (int)c->v[CFG_EJERCICIO_DIAS];
    pc->ejercicio_hora = (int)c->v[CFG_EJERCICIO_HORA]; pc->casa_cerrada = c->v[CFG_CASA_CERRADA] != 0;
    pc->zumbador_activo = c->v[CFG_ZUMBADOR_ACTIVO] != 0; pc->zumbador_min = (uint32_t)c->v[CFG_ZUMBADOR_MIN];
    pc->nivel_critico_pct = (int)c->v[CFG_NIVEL_CRITICO_PCT]; pc->nivel_rearme_pct = (int)c->v[CFG_NIVEL_REARME_PCT];
    pc->t_rearme_s = (uint32_t)c->v[CFG_T_REARME_MIN] * 60u; pc->intentos_max = (int)c->v[CFG_INTENTOS_MAX];
    pc->p_min_psi = (float)c->v[CFG_P_MIN_PSI]; pc->t_seco_s = (uint32_t)c->v[CFG_T_SECO_S];
    pc->ciclado_max = (int)c->v[CFG_CICLADO_MAX]; pc->ciclado_ventana_s = (uint32_t)c->v[CFG_CICLADO_VENTANA_MIN] * 60u;
    pc->nivel_flotador_pct = (int)c->v[CFG_NIVEL_FLOTADOR_PCT];
}

/* Aplica un mensaje como lo haría el publicador; devuelve la orden para el paso (o NINGUNA) */
static int n_ordenes, n_config, n_basura;
static int aplicar_mensaje(sim_t *x, cfg_t *cfg, const char *b)
{
    int r = PORD_NINGUNA;
    bool cfg_ok = false;
    static const int PV[] = { PORD_CERRAR, PORD_ABRIR, PORD_EJERCICIO, PORD_POSPONER };
    static const int PB[] = { PORD_CORTAR, PORD_PERMITIR, PORD_REARMAR };
    size_t n = strlen(b);
    /* cada mensaje va a su tópico (y 1 de cada 10 a otro cualquiera) */
    int topico = strstr(b, "param") ? 2 : (strstr(b, "abrir") || strstr(b, "cerrar") || strstr(b, "ejercicio")) ? 0 : 1;
    if (azar() % 10 == 0) topico = (int)(azar() % 3);
    switch (topico) {
    case 0: { ord_valvula_t a; ord_motivo_t m; if (ord_valvula(b, n, &a, &m) == ORD_OK) r = PV[a]; break; }
    case 1: { ord_bomba_t a; if (ord_bomba(b, n, &a) == ORD_OK) r = PB[a]; break; }
    default: {
        char param[ORD_TXT]; ord_campo_t v; cfg_id_t id; double antes;
        if (ord_config(b, n, param, &v) == ORD_OK &&
            cfg_aplicar(cfg, param, v.tipo == ORDV_BOOL, v.b, v.num, &id, &antes) == CFG_OK) {
            prot_config_t pc = x->p.cfg;
            cfg_en_prot(cfg, &pc);
            prot_reconfigurar(&x->p, &pc);
            cfg_ok = true;
        }
    }
    }
    if (r != PORD_NINGUNA) n_ordenes++; else if (cfg_ok) n_config++; else n_basura++;
    return r;
}

static void fuzz(void)
{
    char b[128];
    /* 1: sonda 1 mojada y flotador sin agua; 10 000 mensajes → válvula CERRADA y permiso cortado siempre */
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    cfg_t cfg; cfg_fabrica(&cfg);
    correr(&x, 2000);
    x.pl.sonda[0] = MOJADA; x.pl.flotador_agua = false;
    correr(&x, x.t + 6000);
    OK(x.p.val.estado == VAL_CERRADA && x.s.rele, "precondición: CERRADA y cortada (%s)", val_nombre_estado(x.p.val.estado));
    int abierta = 0, permitida = 0, motor_abrir = 0;
    for (int k = 0; k < 10000; k++) {
        mensaje(b, sizeof b);
        x.orden = aplicar_mensaje(&x, &cfg, b);
        for (int j = 0; j < 5; j++) {
            paso(&x);
            abierta += x.p.val.estado == VAL_ABIERTA || x.p.val.estado == VAL_ABRIENDO;
            motor_abrir += x.s.in2;
            permitida += !x.s.rele;
        }
    }
    OK(!abierta && !motor_abrir && !permitida, "fuzzing 1: abierta %d, motor abriendo %d, relé permitido %d", abierta, motor_abrir, permitida);
    OK(cfg_valido(&cfg) && x.p.cfg.sonda_activa[0] && x.p.cfg.i_seco_a == 0.0f, "fuzzing 1: config fuera de rango o portal cambiado");
    /* 2: todo seco; fuzzing de config/set (incluidos los del portal) y después mojar la sonda 1 → cierra por fuga */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
    cfg_fabrica(&cfg);
    correr(&y, 2000);
    for (int k = 0; k < 5000; k++) { mensaje(b, sizeof b); y.orden = aplicar_mensaje(&y, &cfg, b); paso(&y); }
    y.orden = PORD_NINGUNA;
    for (int k = 0; k < 8; k++) OK(y.p.cfg.sonda_activa[k], "fuzzing 2: sonda %d desactivada", k + 1);
    if (y.p.val.estado != VAL_ABIERTA) { y.orden = PORD_ABRIR; correr(&y, y.t + 6000); }
    y.pl.sonda[0] = MOJADA;
    correr(&y, y.t + 8000);
    OK(y.p.val.estado == VAL_CERRADA && y.p.val.bloqueo_fuga, "fuzzing 2: sin cierre por fuga (%s)", val_nombre_estado(y.p.val.estado));
    /* 3: bomba en seco simulado y fuzzing de bomba/set y config/set → cada seco corta y BLOQUEADA no sale por orden */
    static sim_t z; sim_iniciar(&z, &LIMPIO, 1.0);
    cfg_fabrica(&cfg);
    z.p.cfg.i_seco_a = 1.0f;
    correr(&z, 2000);
    z.pl.i_a = 0.8f; z.pl.presion_psi = 1.5f;               /* seco mientras está permitida */
    int seco_sin_corte = 0, sale_bloqueada = 0;
    uint32_t permitida_desde = 0; bool en_perm = false;
    for (int k = 0; k < 20000; k++) {
        mensaje(b, sizeof b);
        bom_estado_t antes = z.p.bom.estado;
        z.orden = aplicar_mensaje(&z, &cfg, b);
        for (int j = 0; j < 20; j++) {
            paso(&z);
            bool perm = !z.s.rele;
            if (perm && !en_perm) permitida_desde = z.t;
            en_perm = perm;
            /* con seco continuo, permitida más de t_seco_s + 2 s seguidos = un seco sin corte */
            if (perm && z.t - permitida_desde > (z.p.cfg.t_seco_s + 2) * 1000u) seco_sin_corte++;
        }
        if (antes == BOM_BLOQUEADA && z.p.bom.estado != BOM_BLOQUEADA) sale_bloqueada++;   /* solo la pulsación saca */
    }
    OK(!seco_sin_corte && !sale_bloqueada, "fuzzing 3: seco sin corte %d, sale de BLOQUEADA %d", seco_sin_corte, sale_bloqueada);
    OK(z.p.bom.estado == BOM_BLOQUEADA, "fuzzing 3: con seco continuo debería acabar BLOQUEADA (%d)", z.p.bom.estado);
    printf("fuzz: %d órdenes válidas, %d config/set aplicados, %d rechazados; %u ms simulados\n",
           n_ordenes, n_config, n_basura, x.t + y.t + z.t);
    OK(n_ordenes > 4000 && n_config > 3000, "fuzzing con pocas órdenes válidas");
}

/* FR-EJE-01 + FR-EJE-03: el ejercicio a la hora 3 con los días cumplidos; una fuga a mitad de
 * cierre termina CERRADA con bloqueo */
static void ejercicio(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.pl.hora_valida = true; x.pl.hora_local = 2; x.pl.ahora_s = 1800000000u;
    correr(&x, 2000);
    uint32_t dias = (uint32_t)x.p.cfg.ejercicio_dias;                  /* 35 de fábrica (P41) */
    OK(dias == 35, "ejercicio_dias de fábrica: %u", dias);
    dormir(&x, dias * 86400 - 3600); x.pl.hora_local = 3;          /* una hora antes de cumplirse: todavía no */
    correr(&x, x.t + 1000);
    OK(x.p.val.estado == VAL_ABIERTA, "ejercicio antes de ejercicio_dias");
    dormir(&x, 3600);
    correr(&x, x.t + 1000);
    OK(x.p.val.estado == VAL_CERRANDO && x.p.val.cerrada_por == VCP_EJERCICIO, "V13: %s", val_nombre_estado(x.p.val.estado));
    correr(&x, x.t + 8000);
    OK(x.p.val.estado == VAL_ABIERTA && cuantos(&x, PEV_VAL, 14) == 1 && cuantos(&x, PEV_VAL, 12) == 1, "ejercicio completo: %s", val_nombre_estado(x.p.val.estado));
    /* otro ejercicio ejercicio_dias después, con una fuga a mitad del cierre */
    dormir(&x, dias * 86400);
    correr(&x, x.t + 1500);
    x.pl.sonda[0] = MOJADA;
    correr(&x, x.t + 8000);
    OK(x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga && x.p.val.cerrada_por == VCP_FUGA, "fuga durante el ejercicio: %s, bloqueo %d",
       val_nombre_estado(x.p.val.estado), x.p.val.bloqueo_fuga);
}

/* FR-BOM-10: nivel 50 % y flotador sin agua → B02 enseguida; flotador_falla a los 10 min; PERMITIDA por B05
 * a los 10 min + t_rearme_min (FSD 0.8.7, Q-04);
 * transductor en falla → CORTADA(flotador) otra vez. Con nivel 20 % (< 30 %), nunca falla. */
static void flotador_falla(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    x.pl.flotador_agua = false;
    uint32_t t0 = x.t;
    correr(&x, t0 + 1000);
    OK(x.s.rele && x.p.bom.motivo == BMOT_FLOTADOR, "B02 al empezar");
    correr(&x, t0 + 590000);
    OK(x.s.rele && cuantos(&x, PEV_FLOTADOR_FALLA, 1) == 0, "flotador_falla antes de 10 min");
    correr(&x, t0 + 602000);
    uint32_t t = cuando(&x, PEV_FLOTADOR_FALLA, 1, t0);
    OK(t != UINT32_MAX && t - t0 >= 600000 && t - t0 <= 601000, "flotador_falla a los %u ms", t - t0);
    OK(x.s.rele && x.p.bom.estado == BOM_CORTADA, "PERMITIDA al declarar la falla (B05 cuenta desde ahí)");
    correr(&x, t0 + 1190000);
    OK(x.s.rele, "PERMITIDA antes de 10 min + t_rearme_min");
    correr(&x, t0 + 1212000);
    OK(!x.s.rele && x.p.bom.estado == BOM_PERMITIDA && cuantos(&x, PEV_BOM, 5) == 1, "PERMITIDA por B05 a los 10 min + t_rearme_min");
    correr(&x, t0 + 1900000);                                             /* más de 10 min tras el rearme (P20) */
    OK(cuantos(&x, PEV_FLOTADOR_FALLA, 1) == 1 && !x.s.rele, "un solo aviso y sigue permitida");
    x.pl.i_a = 0.8f; x.pl.presion_psi = 3.0f; x.p.cfg.i_seco_a = 1.0f;   /* la detección de seco sigue protegiendo */
    correr(&x, x.t + 13000);
    OK(x.s.rele && x.p.bom.motivo == BMOT_SECO, "seco con el flotador en falla: motivo %d", x.p.bom.motivo);
    x.pl.i_a = 0; x.pl.presion_psi = 45.0f;
    x.pl.boton = true; correr(&x, x.t + 3200); x.pl.boton = false; correr(&x, x.t + 200);   /* B07 con el flotador en falla */
    OK(!x.s.rele, "rearmar con el flotador en falla");
    x.pl.transductor_ok = false;                                          /* sin transductor: B02 otra vez */
    uint32_t t1 = x.t, t_rele = 0;
    while (x.t < t1 + 3000) { paso(&x); if (x.s.rele && !t_rele) t_rele = x.t; }
    OK(t_rele && t_rele - t1 <= 1000 && x.p.bom.motivo == BMOT_FLOTADOR && !x.p.flotador_falla && cuantos(&x, PEV_FLOTADOR_FALLA, 0) == 1,
       "transductor en falla: relé a los %u ms, motivo %d", t_rele - t1, x.p.bom.motivo);
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
    y.pl.nivel_pct_real = 20;
    correr(&y, 3000);
    y.pl.flotador_agua = false;
    correr(&y, 20 * 60 * 1000);
    OK(cuantos(&y, PEV_FLOTADOR_FALLA, -1) == 0 && y.s.rele, "flotador_falla con nivel 20 %%");
}

/* FR-BOM-11 (P39), nivel_flotador_pct = 20 de fábrica: flotador «con agua» y nivel 5 % → flotador_pegado
 * a los 10 min, una vez, sin tocar el permiso; termina con el flotador «sin agua». Con el nivel en 15 %
 * (entre 20 − 10 y 20: la cisterna llenándose) nunca; con el transductor en falla, nunca. */
static void flotador_pegado(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    x.pl.nivel_pct_real = 5;                                              /* < 10 %: B03 corta, como siempre */
    uint32_t t0 = x.t;
    correr(&x, t0 + 2000);
    bool rele = x.s.rele; bom_motivo_t motivo = x.p.bom.motivo;
    correr(&x, t0 + 595000);
    OK(cuantos(&x, PEV_FLOTADOR_PEGADO, -1) == 0, "flotador_pegado antes de 10 min");
    correr(&x, t0 + 605000);
    uint32_t t = cuando(&x, PEV_FLOTADOR_PEGADO, 1, t0);
    OK(t != UINT32_MAX && t - t0 >= 600000 && t - t0 <= 602000, "flotador_pegado a los %u ms", t - t0);
    OK(x.s.rele == rele && x.p.bom.motivo == motivo, "el aviso no cambia el permiso (relé %d motivo %d)", x.s.rele, x.p.bom.motivo);
    correr(&x, t0 + 1900000);
    OK(cuantos(&x, PEV_FLOTADOR_PEGADO, 1) == 1, "un solo aviso: %d", cuantos(&x, PEV_FLOTADOR_PEGADO, 1));
    x.pl.flotador_agua = false;
    correr(&x, x.t + 1000);
    OK(cuantos(&x, PEV_FLOTADOR_PEGADO, 0) == 1 && !x.p.flotador_pegado, "termina con el flotador sin agua");
    /* nivel 15 %: entre el umbral (10) y el punto de conmutación (20), «agua» es correcto */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
    y.pl.nivel_pct_real = 15;
    correr(&y, 25 * 60 * 1000);
    OK(cuantos(&y, PEV_FLOTADOR_PEGADO, -1) == 0, "flotador_pegado con nivel 15 %%");
    /* nivel 5 % y el transductor en falla a los 5 min: nunca */
    static sim_t z; sim_iniciar(&z, &LIMPIO, 1.0);
    z.pl.nivel_pct_real = 5;
    correr(&z, 5 * 60 * 1000);
    z.pl.transductor_ok = false;
    correr(&z, 25 * 60 * 1000);
    OK(cuantos(&z, PEV_FLOTADOR_PEGADO, -1) == 0, "flotador_pegado con el transductor en falla");
    /* un episodio nuevo cuenta 10 min desde cero: se corta a los 8 min y vuelve */
    static sim_t w; sim_iniciar(&w, &LIMPIO, 1.0);
    w.pl.nivel_pct_real = 5;
    correr(&w, 8 * 60 * 1000);
    w.pl.flotador_agua = false; correr(&w, w.t + 1000); w.pl.flotador_agua = true;
    uint32_t t2 = w.t;
    correr(&w, t2 + 590000);
    OK(cuantos(&w, PEV_FLOTADOR_PEGADO, -1) == 0, "el episodio anterior no suma");
    correr(&w, t2 + 605000);
    OK(cuantos(&w, PEV_FLOTADOR_PEGADO, 1) == 1, "el episodio nuevo avisa a los 10 min");
    /* termina al llegar a nivel_flotador_pct (20 %); el episodio siguiente cuenta desde cero */
    w.pl.nivel_pct_real = 21; correr(&w, w.t + 2000);
    OK(cuantos(&w, PEV_FLOTADOR_PEGADO, 0) == 1 && !w.p.flotador_pegado, "termina con el nivel en 21 %%");
    w.pl.nivel_pct_real = 5; uint32_t t3 = w.t;
    correr(&w, t3 + 590000);
    OK(cuantos(&w, PEV_FLOTADOR_PEGADO, 1) == 1, "el episodio siguiente no avisa antes de 10 min");
    correr(&w, t3 + 605000);
    OK(cuantos(&w, PEV_FLOTADOR_PEGADO, 1) == 2, "el episodio siguiente avisa a los 10 min");
    /* justo encima del umbral (10,2 %): nunca */
    static sim_t u; sim_iniciar(&u, &LIMPIO, 1.0);
    u.pl.nivel_pct_real = 10.2f;
    correr(&u, 25 * 60 * 1000);
    OK(cuantos(&u, PEV_FLOTADOR_PEGADO, -1) == 0, "flotador_pegado con nivel 10,2 %%");
    /* una subida a 12 % (debajo de 20) a los 5 min no reinicia la cuenta */
    static sim_t v; sim_iniciar(&v, &LIMPIO, 1.0);
    v.pl.nivel_pct_real = 5;
    correr(&v, 5 * 60 * 1000);
    v.pl.nivel_pct_real = 12; correr(&v, v.t + 2000); v.pl.nivel_pct_real = 5;
    correr(&v, 10 * 60 * 1000 + 5000);
    OK(cuantos(&v, PEV_FLOTADOR_PEGADO, 1) == 1, "la subida a 12 %% no reinicia la cuenta");
    /* FR-BOM-10 activa (flotador pegado abajo con 50 %) y la cisterna baja a 5 %: es el flotador
     * sustituido, no el leído; no hay flotador_pegado */
    static sim_t q; sim_iniciar(&q, &LIMPIO, 1.0);
    correr(&q, 3000);
    q.pl.flotador_agua = false;
    correr(&q, q.t + 605000);
    OK(q.p.flotador_falla, "FR-BOM-10 declarada");
    q.pl.nivel_pct_real = 5;
    correr(&q, q.t + 20 * 60 * 1000);
    OK(cuantos(&q, PEV_FLOTADOR_PEGADO, -1) == 0, "flotador_pegado con el flotador sustituido de FR-BOM-10");
}

/* FR-NIV-02 (P40): la validez cambia tras 3 lecturas seguidas (cada 250 ms) en el otro sentido */
static void lecturas(sim_t *x, int n) { correr(x, x->t + 250u * (uint32_t)n); }   /* x->t múltiplo de 250 */
static void nivel_filtro(void)
{
    {                                                                   /* arranque: no válido hasta la 3.ª lectura */
        /* las lecturas cuentan desde el fin del antirrebote del arranque: t1 = la 1.ª que se usa */
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
        while (x.p.niv_seguidas == 0 && x.t < 2000) paso(&x);
        uint32_t t1 = x.t - 10;
        correr(&x, t1 + 260);
        OK(!x.p.nivel_valido && !x.p.niv_conocido, "válido con 2 lecturas al arrancar");
        correr(&x, t1 + 510);
        OK(x.p.nivel_valido && x.p.niv_conocido, "no válido a la 3.ª lectura al arrancar");
        static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0);
        y.pl.transductor_ok = false;
        while (y.p.niv_seguidas == 0 && y.t < 2000) paso(&y);
        t1 = y.t - 10;
        correr(&y, t1 + 260);
        OK(!y.p.niv_conocido, "falla conocida con 2 lecturas al arrancar");
        correr(&y, t1 + 510);
        OK(!y.p.nivel_valido && y.p.niv_conocido, "arranque con el transductor en falla: falla conocida a la 3.ª");
    }
    for (int ads = 0; ads < 2; ads++) {                                 /* 0: corriente fuera de rango; 1: 0x4A sin responder */
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
        correr(&x, 3000);
        OK(x.p.nivel_valido && x.p.nivel_pct > 49 && x.p.nivel_pct < 51, "[%d] válido al arrancar", ads);
        for (int n = 1; n <= 2; n++) {
            if (ads) x.pl.ads_ok[2] = false; else x.pl.transductor_ok = false;
            lecturas(&x, n);
            OK(x.p.nivel_valido && x.p.nivel_pct > 49 && x.p.nivel_pct < 51, "[%d] %d lecturas malas cambian el nivel (%.1f)", ads, n, x.p.nivel_pct);
            x.pl.ads_ok[2] = true; x.pl.transductor_ok = true;
            lecturas(&x, 1);
        }
        if (ads) x.pl.ads_ok[2] = false; else x.pl.transductor_ok = false;
        lecturas(&x, 2);
        OK(x.p.nivel_valido, "[%d] falla antes de la 3.ª", ads);
        lecturas(&x, 1);
        OK(!x.p.nivel_valido, "[%d] falla a la 3.ª lectura", ads);
        x.pl.ads_ok[2] = true; x.pl.transductor_ok = true; x.pl.nivel_pct_real = 30;
        for (int n = 1; n <= 2; n++) {
            lecturas(&x, n);
            OK(!x.p.nivel_valido, "[%d] %d lecturas buenas lo validan", ads, n);
            if (ads) x.pl.ads_ok[2] = false; else x.pl.transductor_ok = false;
            lecturas(&x, 1);
            x.pl.ads_ok[2] = true; x.pl.transductor_ok = true;
        }
        lecturas(&x, 2);
        OK(!x.p.nivel_valido, "[%d] válido antes de la 3.ª buena", ads);
        lecturas(&x, 1);
        OK(x.p.nivel_valido && x.p.nivel_pct > 29 && x.p.nivel_pct < 31, "[%d] válido a la 3.ª buena con el nivel nuevo (%.1f)", ads, x.p.nivel_pct);
    }
}

/* Referencia de los lazos (FSD 0.6.0): con 3,0 V reales, un lazo en 0,42 es seca si se mide A3;
 * con A3 inválida se usa 3,3 V y se avisa (son: vref nominal) */
static void vref(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    x.pl.vref_real = 3.0f; x.pl.v_a3 = 3.0f;
    for (int i = 0; i < 8; i++) x.pl.sonda[i] = LIMITE;
    correr(&x, 5000);
    OK(cuantos(&x, PEV_FUGA, -1) == 0 && x.p.clase[0] == SON_SECA && cuantos(&x, PEV_VREF, -1) == 0, "con A3: clase %d", x.p.clase[0]);
    x.pl.v_a3 = 0.0f;                                   /* A3 sin cablear */
    correr(&x, x.t + 2000);
    OK(cuantos(&x, PEV_VREF, 1) == 1 && x.p.vref == ES_VREF_SONDAS_V, "aviso de referencia nominal");
    x.pl.v_a3 = 3.0f; correr(&x, x.t + 1000);
    OK(cuantos(&x, PEV_VREF, 0) == 1 && x.p.vref == 3.0f, "vuelve la medida");
}

/* S1-04: NVS corrupta → valores conservadores, nunca bloqueo_fuga 0 ni PERMITIDA nuevos */
static void sanear(void)
{
    prot_persistente_t p = { true, (val_cerrada_por_t)77, (bom_estado_t)9, (bom_motivo_t)200, 99, false, 0 };
    OK(prot_persistente_sanear(&p), "debía sanear");
    OK(p.bloqueo_fuga && p.cerrada_por == VCP_FUGA, "cerrada_por con bloqueo");
    OK(p.bomba == BOM_CORTADA && p.motivo == BMOT_ORDEN, "bomba conservadora");
    OK(p.n_cortes == BOM_MAX_CORTES, "n_cortes acotado");
    prot_persistente_t q = { false, (val_cerrada_por_t)6, BOM_PERMITIDA, (bom_motivo_t)5, -3, false, 0 };
    OK(prot_persistente_sanear(&q), "debía sanear q");
    OK(!q.bloqueo_fuga && q.cerrada_por == VCP_NINGUNO && q.bomba == BOM_PERMITIDA && q.motivo == BMOT_NINGUNO && q.n_cortes == 0, "q");
    prot_persistente_t r = { true, VCP_FUGA, BOM_BLOQUEADA, BMOT_SECO, 3, true, 0 }, r0 = r;
    OK(!prot_persistente_sanear(&r) && !memcmp(&r, &r0, sizeof r), "válido sin cambios");
}

/* FR-ORD-05/06 (S1-01): 6 h de órdenes válidas cada 100 ms → ≤ 62 escrituras de NVS por hora;
 * sin el límite, la misma secuencia pasa de 1000 (comprueba que la prueba detecta el desgaste) */
static void desgaste(void)
{
    static const char *const SEQ[] = { "config", "abrir", "cerrar", "ejercicio", "permitir", "cortar", "rearmar" };
    for (int con_limite = 1; con_limite >= 0; con_limite--) {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
        cfg_t cfg; cfg_fabrica(&cfg);
        ord_limite_t l; ord_limite_iniciar(&l);
        correr(&x, 2000);
        int base = x.n_persistir, cfgw = 0, w0 = 0, max_hora = 0, k = 0;
        uint32_t h0 = x.t, fin = x.t + 6u * 3600u * 1000u;
        while (x.t < fin) {
            if (x.t % 100 == 0) {
                const char *m = SEQ[k++ % 7];
                ord_clase_t c; int o = PORD_NINGUNA;
                if (!strcmp(m, "config")) c = ORDL_LIMITADA;
                else if (!strcmp(m, "abrir")) { c = ord_clase_valvula(OV_ABRIR); o = PORD_ABRIR; }
                else if (!strcmp(m, "cerrar")) { c = ord_clase_valvula(OV_CERRAR); o = PORD_CERRAR; }
                else if (!strcmp(m, "ejercicio")) { c = ord_clase_valvula(OV_EJERCICIO); o = PORD_EJERCICIO; }
                else if (!strcmp(m, "permitir")) { c = ord_clase_bomba(OB_PERMITIR); o = PORD_PERMITIR; }
                else if (!strcmp(m, "cortar")) { c = ord_clase_bomba(OB_CORTAR); o = PORD_CORTAR; }
                else { c = ord_clase_bomba(OB_REARMAR); o = PORD_REARMAR; }
                if (!con_limite || ord_limite_admitir(&l, c, x.t / 1000)) {
                    if (o == PORD_NINGUNA) {
                        cfg_id_t id; double antes;
                        bool v = cfg.v[CFG_ZUMBADOR_ACTIVO] == 0;
                        if (cfg_aplicar(&cfg, "zumbador_activo", true, v, 0, &id, &antes) == CFG_OK) cfgw++;
                    } else x.orden = o;
                }
            }
            paso(&x);
            if (x.t - h0 >= 3600000u) {
                int w = x.n_persistir - base + cfgw;
                if (w - w0 > max_hora) max_hora = w - w0;
                w0 = w; h0 = x.t;
            }
        }
        int total = x.n_persistir - base + cfgw;
        printf("desgaste %s límite: %d escrituras en 6 h, máximo %d en una hora\n", con_limite ? "con" : "sin", total, max_hora);
        if (con_limite) OK(max_hora <= 62, "más de 62 escrituras en una hora: %d", max_hora);
        else OK(total > 1000, "sin límite debería desgastar (%d)", total);
    }
}

/* FR-PER-04: NVS fallida al arrancar → CORTADA y falla_nvs; una escritura fallida avisa una vez */
static void nvs_falla(void)
{
    prot_persistente_t p = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    OK(prot_arranque_nvs(&p, PNVS_OK) == NULL && p.bomba == BOM_PERMITIDA, "ok: sin cambio");
    const char *m = prot_arranque_nvs(&p, PNVS_BORRADA);
    OK(m && !strcmp(m, "borrada") && p.bomba == BOM_CORTADA && p.motivo == BMOT_ORDEN, "borrada");
    prot_persistente_t q = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    m = prot_arranque_nvs(&q, PNVS_INIT);
    OK(m && !strcmp(m, "init") && q.bomba == BOM_CORTADA, "init");
    prot_persistente_t r = { true, VCP_FUGA, BOM_BLOQUEADA, BMOT_SECO, 3, false, 0 };
    prot_arranque_nvs(&r, PNVS_INIT);
    OK(r.bloqueo_fuga && r.bomba == BOM_CORTADA, "init no quita el bloqueo leído");
    /* con la bomba CORTADA tras la falla, el núcleo arranca con el relé cortado y vigila la fuga */
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    prot_config_t c = x.p.cfg;
    prot_iniciar(&x.p, &c, &q, 0);
    correr(&x, 2000);
    OK(x.s.rele, "relé cortado tras la falla");
    if (x.p.val.estado != VAL_ABIERTA) { x.orden = PORD_ABRIR; correr(&x, x.t + 9000); }
    x.pl.sonda[0] = MOJADA;
    correr(&x, x.t + 8000);
    OK(x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga, "fuga vigilada tras la falla (%s)", val_nombre_estado(x.p.val.estado));
    bool ya = false;
    OK(prot_nvs_escritura_fallida(&ya) && !prot_nvs_escritura_fallida(&ya), "escritura: un solo aviso");
}

/* FR-LOC-07: la NVS en falla da el patrón de prioridad 2 hasta el reinicio; la fuga sigue por encima */
static void aviso_nvs(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    correr(&x, 3000);
    OK(x.p.prio_anterior != 2 && !x.s.led_rojo, "sin falla: patrón normal (prioridad %d)", x.p.prio_anterior);
    x.pl.nvs_falla = true;                                  /* escritura fallida a los 3 s */
    correr(&x, x.t + 1000);
    OK(x.p.prio_anterior == 2, "escritura fallida: prioridad 2 (%d)", x.p.prio_anterior);
    int r = 0, v = 0; for (int i = 0; i < 400; i++) { paso(&x); r += x.s.led_rojo; v += x.s.led_verde; }
    OK(r > 100 && r < 300 && v == 0, "LED rojo 1 Hz (%d de 400 pasos, verde %d)", r, v);
    correr(&x, x.t + 60000);
    OK(x.p.prio_anterior == 2, "el aviso no se apaga sin reinicio");
    x.pl.sonda[0] = MOJADA;
    correr(&x, x.t + 8000);
    OK(x.p.prio_anterior == 1, "la fuga sigue por encima (%d)", x.p.prio_anterior);
    /* arranque con la NVS borrada: CORTADA (prioridad 3) pero el aviso de prioridad 2 manda */
    prot_persistente_t q = { false, VCP_NINGUNO, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
    OK(prot_arranque_nvs(&q, PNVS_BORRADA) != NULL, "borrada");
    static sim_t y; sim_iniciar(&y, &q, 1.0);
    y.pl.nvs_falla = true;
    correr(&y, 3000);
    OK(y.p.prio_anterior == 2 && y.s.rele, "borrada: prioridad 2 con el relé cortado (%d)", y.p.prio_anterior);
}

/* Requisitos que el plan no citaba (trazabilidad, 2026-12-02):
 * FR-BOM-09 — mover la válvula no cambia el permiso de la bomba (permitida ni cortada);
 * FR-EJE-02 — el ejercicio mide t_cierre_ms y t_apertura_ms (carrera de 3 s de la planta);
 * FR-VAL-04 — final que no llega en t_carrera_max_s: motor cortado y FALLA (V07);
 * FR-VAL-08 — tras una reapertura, una fuga nueva vuelve a cerrar (V04);
 * FR-VAL-09 — la pulsación larga tiene las mismas guardas que la orden abrir (V10/V11). */
static void trazas(void)
{
    prot_salida_t r;
    /* FR-BOM-09 */
    for (int b = 0; b < 2; b++) {
        static sim_t x;
        prot_persistente_t nvs = { false, VCP_NINGUNO, b ? BOM_CORTADA : BOM_PERMITIDA, b ? BMOT_SECO : BMOT_NINGUNO, 0, false, 0 };
        sim_iniciar(&x, &nvs, 1.0); correr(&x, 2000);
        bom_estado_t antes = x.p.bom.estado; bool rele = x.s.rele;
        ordenar(&x, PORD_CERRAR); correr(&x, x.t + 5000);
        OK(x.p.val.estado == VAL_CERRADA, "FR-BOM-09 [%d]: no cerró (%s)", b, val_nombre_estado(x.p.val.estado));
        OK(x.p.bom.estado == antes && x.s.rele == rele, "FR-BOM-09 [%d]: cerrar cambió la bomba %d -> %d", b, antes, x.p.bom.estado);
        ordenar(&x, PORD_ABRIR); correr(&x, x.t + 5000);
        OK(x.p.val.estado == VAL_ABIERTA, "FR-BOM-09 [%d]: no abrió (%s)", b, val_nombre_estado(x.p.val.estado));
        OK(x.p.bom.estado == antes && x.s.rele == rele, "FR-BOM-09 [%d]: abrir cambió la bomba %d -> %d", b, antes, x.p.bom.estado);
    }
    /* FR-EJE-02 */
    {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0); correr(&x, 2000);
        OK(x.p.t_cierre_ms < 0 && x.p.t_apertura_ms < 0, "FR-EJE-02: tiempos antes del ejercicio");
        r = ordenar(&x, PORD_EJERCICIO);
        OK(r.resp_fila == 13, "FR-EJE-02: ejercicio fila %d", r.resp_fila);
        correr(&x, x.t + 10000);
        OK(x.p.val.estado == VAL_ABIERTA, "FR-EJE-02: tras el ejercicio %s", val_nombre_estado(x.p.val.estado));
        OK(x.p.t_cierre_ms >= 2900 && x.p.t_cierre_ms <= 3200, "FR-EJE-02: t_cierre_ms %d (3000)", (int)x.p.t_cierre_ms);
        OK(x.p.t_apertura_ms >= 2900 && x.p.t_apertura_ms <= 3200, "FR-EJE-02: t_apertura_ms %d (3000)", (int)x.p.t_apertura_ms);
    }
    /* FR-VAL-04 */
    {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
        x.pl.carrera_ms = 1e9;                                   /* atascada: el final no llega */
        correr(&x, 2000);
        uint32_t t0 = x.t;
        ordenar(&x, PORD_CERRAR);
        uint32_t t_falla = 0, t_parado = 0;
        while (x.t < t0 + 40000) {
            paso(&x);
            if (!t_falla && x.p.val.estado == VAL_FALLA) t_falla = x.t;
            if (t_falla && !t_parado && !x.s.in1 && !x.s.in2) t_parado = x.t;
        }
        OK(t_falla && t_falla - t0 >= 29000 && t_falla - t0 <= 31000, "FR-VAL-04: FALLA a %u ms (30 s)", t_falla ? t_falla - t0 : 0);
        OK(t_parado && t_parado - t_falla <= 100, "FR-VAL-04: motor sin cortar al pasar a FALLA");
    }
    /* FR-VAL-08 */
    {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0); correr(&x, 2000);
        x.pl.sonda[0] = MOJADA; correr(&x, x.t + 6000);
        OK(x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga, "FR-VAL-08: primera fuga sin cierre");
        x.pl.sonda[0] = SECA; correr(&x, x.t + 3000);
        ordenar(&x, PORD_ABRIR); correr(&x, x.t + 5000);
        OK(x.p.val.estado == VAL_ABIERTA, "FR-VAL-08: reapertura %s", val_nombre_estado(x.p.val.estado));
        x.pl.sonda[4] = MOJADA; correr(&x, x.t + 6000);
        OK(x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga && x.p.val.cerrada_por == VCP_FUGA,
           "FR-VAL-08: la fuga nueva no cerró (%s)", val_nombre_estado(x.p.val.estado));
    }
    /* FR-VAL-09 */
    {
        prot_persistente_t nvs = { true, VCP_FUGA, BOM_PERMITIDA, BMOT_NINGUNO, 0, false, 0 };
        static sim_t x, y;
        sim_iniciar(&x, &nvs, 0.0); x.pl.sonda[0] = MOJADA; correr(&x, 3000);
        sim_iniciar(&y, &nvs, 0.0); y.pl.sonda[0] = MOJADA; correr(&y, 3000);
        r = ordenar(&x, PORD_ABRIR); correr(&x, x.t + 1000);
        y.pl.boton = true; correr(&y, y.t + 3500); y.pl.boton = false; correr(&y, y.t + 1000);
        OK(r.resp_rechazo && !strcmp(r.resp_rechazo, "fuga_activa") && x.p.val.estado == VAL_CERRADA,
           "FR-VAL-09: abrir remoto con fuga activa: %s", r.resp_rechazo ? r.resp_rechazo : "-");
        OK(cuantos(&y, PEV_RECHAZO, 1) == 1 && y.p.val.estado == VAL_CERRADA && !y.motor_movido_ms,
           "FR-VAL-09: pulsación larga con fuga activa no rechazada como la orden");
        x.pl.sonda[0] = SECA; y.pl.sonda[0] = SECA; correr(&x, x.t + 3000); correr(&y, y.t + 3000);
        ordenar(&x, PORD_ABRIR); correr(&x, x.t + 5000);
        y.pl.boton = true; correr(&y, y.t + 3500); y.pl.boton = false; correr(&y, y.t + 5000);
        OK(x.p.val.estado == VAL_ABIERTA && y.p.val.estado == VAL_ABIERTA, "FR-VAL-09: seca, orden %s y pulsación %s",
           val_nombre_estado(x.p.val.estado), val_nombre_estado(y.p.val.estado));
    }
}

/* ---- G6 (FSD 0.8.20): el ejercicio con el reloj monótono (FR-TIME-A5, P35) ---- */
static void eje_base(sim_t *x)
{
    sim_iniciar(x, &LIMPIO, 1.0);
    x->p.cfg.ejercicio_dias = 7;
    x->pl.hora_valida = true; x->pl.hora_local = 2; x->pl.ahora_s = 1800000000u;
    correr(x, 2000);
}

/* TC-TIME-A8, parte del ejercicio: un salto atrás tras el ejercicio no lo repite; uno adelante sin los días
 * cumplidos en el monótono no lo dispara; si el salto se salta toda la hora 3, queda para el día siguiente. */
static void eje_saltos(void)
{
    static sim_t x;
    eje_base(&x);
    dormir(&x, 7 * 86400); x.pl.hora_local = 3;
    correr(&x, x.t + 10000);
    OK(cuantos(&x, PEV_VAL, 14) == 1 && x.p.val.estado == VAL_ABIERTA, "ejercicio a los 7 días: %d", cuantos(&x, PEV_VAL, 14));
    x.pl.ahora_s -= 3600; x.pl.hora_local = 3;          /* salto atrás dentro de la hora 3 */
    correr(&x, x.t + 20000);
    x.pl.ahora_s -= 86400;                              /* y otro de un día entero */
    correr(&x, x.t + 20000);
    OK(cuantos(&x, PEV_VAL, 14) == 1, "salto atrás: el ejercicio se repite (%d)", cuantos(&x, PEV_VAL, 14));

    eje_base(&x);
    dormir(&x, 6 * 86400);
    x.pl.ahora_s += 2 * 86400; x.pl.hora_local = 3;     /* la hora salta 2 días adelante: 8 días de pared, 6 de monótono */
    correr(&x, x.t + 20000);
    OK(cuantos(&x, PEV_VAL, 14) == 0 && x.p.val.estado == VAL_ABIERTA, "salto adelante: se adelanta el ejercicio");

    eje_base(&x);
    dormir(&x, 7 * 86400 - 3600);                       /* día 7, hora 2 */
    x.pl.ahora_s += 7200; x.pl.hora_local = 4;          /* salto de 2 h: se salta la hora 3 */
    correr(&x, x.t + 20000);
    OK(cuantos(&x, PEV_VAL, 14) == 0, "hora 3 saltada: ejercicio a otra hora");
    dormir(&x, 86400 - 7200); x.pl.hora_local = 3;      /* la hora 3 del día siguiente */
    correr(&x, x.t + 10000);
    OK(cuantos(&x, PEV_VAL, 14) == 1, "hora 3 del día siguiente: %d ejercicios", cuantos(&x, PEV_VAL, 14));
}

/* TC-TIME-A11: ejercicio_dias = 7; reinicio el día 5 → nada antes de 7 días del arranque nuevo, a la hora 3. */
static void eje_reinicio(void)
{
    static sim_t x;
    eje_base(&x);
    dormir(&x, 5 * 86400);
    uint32_t pared = x.pl.ahora_s;
    eje_base(&x);                                       /* reinicio: el monótono vuelve a 0 */
    x.pl.ahora_s = pared;
    for (int d = 1; d <= 6; d++) {                      /* la hora 3 de los días 1–6 tras el arranque */
        dormir(&x, 86400); x.pl.hora_local = 3;
        correr(&x, x.t + 5000);
        x.pl.hora_local = 2;
    }
    OK(cuantos(&x, PEV_VAL, 14) == 0, "ejercicio antes de 7 días del arranque nuevo");
    dormir(&x, 86400); x.pl.hora_local = 3;
    correr(&x, x.t + 10000);
    OK(cuantos(&x, PEV_VAL, 14) == 1 && x.p.val.estado == VAL_ABIERTA, "a los 7 días del arranque nuevo: %d",
       cuantos(&x, PEV_VAL, 14));
}

/* A-22: `visibilidad`. Corre hasta `hasta` y devuelve el primer instante en que vis_vref llega a `est` (UINT32_MAX si no) */
static uint32_t vis_hasta(sim_t *x, prot_vis_estado_t est, uint32_t hasta)
{
    uint32_t t = UINT32_MAX;
    while (x->t < hasta) { paso(x); if (x->p.vis_vref.estado == est && t == UINT32_MAX) t = x->t; }
    return t;
}
#define VREF(x) ((x).p.vis_vref.estado)
#define LECTOR(x) ((x).p.vis_lector.estado)

static void visibilidad(void)
{
    /* (a) arranque sano: sin_dato hasta 15 s de lecturas buenas, luego ok y nada más */
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0);
    uint32_t t = vis_hasta(&x, PVIS_FALLA, 14900);
    OK(t == UINT32_MAX && VREF(x) == PVIS_SIN_DATO && LECTOR(x) == PVIS_SIN_DATO, "arranque: %d %d", VREF(x), LECTOR(x));
    correr(&x, 15500);
    OK(VREF(x) == PVIS_OK && LECTOR(x) == PVIS_OK, "ok tras 15 s: %d %d", VREF(x), LECTOR(x));

    /* (b) falla a los 5 s, como el evento; el fin, a los 15 s seguidos, aunque g_ciego termine con la primera lectura buena */
    correr(&x, 20000);
    x.pl.v_a3 = 2.5f;
    uint32_t t0 = x.t;
    t = vis_hasta(&x, PVIS_FALLA, t0 + 10000);
    OK(t - t0 >= 5000 && t - t0 <= 5300 && t - cuando(&x, PEV_FALLA_VREF, 1, t0) <= 10, "falla a los %u ms", t - t0);
    OK(LECTOR(x) == PVIS_OK, "el lector responde aunque la referencia falle");
    x.pl.v_a3 = 3.3f; t0 = x.t;
    correr(&x, t0 + 1000);
    OK(!x.p.vref_falla && !prot_g_ciego(&x.p) && VREF(x) == PVIS_FALLA, "el nodo ya ve; lo publicado espera");
    t = vis_hasta(&x, PVIS_OK, t0 + 40000);
    OK(t - t0 >= 15000 && t - t0 <= 15300 && VREF(x) == PVIS_OK, "ok a los %u ms", t - t0);

    /* (c) un corte de menos de 5 s con todo bien no es falla, y no quita el ok */
    x.pl.v_a3 = 2.5f; correr(&x, x.t + 4000); x.pl.v_a3 = 3.3f;
    t = vis_hasta(&x, PVIS_FALLA, x.t + 3000);
    OK(t == UINT32_MAX && VREF(x) == PVIS_OK, "corte de 4 s");
    for (int i = 0; i < 30; i++) {                      /* 2 s mala y 2 s buena, desde ok */
        x.pl.v_a3 = i % 2 ? 3.3f : 2.5f;
        t = vis_hasta(&x, PVIS_FALLA, x.t + 2000);
        OK(t == UINT32_MAX && VREF(x) == PVIS_OK, "cable flojo desde ok (%d)", i);
    }

    /* (d) cable flojo tras una falla: ningún ok mientras no haya 15 s seguidos (2 s sí y 2 s no; una mala cada 14 s) */
    x.pl.v_a3 = 2.5f; correr(&x, x.t + 6000);
    for (int i = 0; i < 30; i++) {
        x.pl.v_a3 = i % 2 ? 2.5f : 3.3f;
        OK(vis_hasta(&x, PVIS_OK, x.t + 2000) == UINT32_MAX, "ok con el cable flojo (%d)", i);
    }
    for (int i = 0; i < 5; i++) {
        x.pl.v_a3 = 3.3f; OK(vis_hasta(&x, PVIS_OK, x.t + 14000) == UINT32_MAX, "ok con una lectura mala cada 14 s (%d)", i);
        x.pl.v_a3 = 2.5f; OK(vis_hasta(&x, PVIS_OK, x.t + (i ? 250 : 2000)) == UINT32_MAX, "ok durante una lectura mala (%d)", i);
    }
    x.pl.v_a3 = 3.3f; t0 = x.t;
    t = vis_hasta(&x, PVIS_OK, t0 + 20000);
    OK(t - t0 >= 15000 && t - t0 <= 15300, "arreglado el cable, ok a los %u ms", t - t0);

    /* (e) reinicio con la falla: sin_dato → falla. Reinicio con la referencia ya buena: sin_dato → ok, nunca falla */
    static sim_t f; sim_iniciar(&f, &LIMPIO, 1.0);
    f.pl.v_a3 = 0.0f;
    correr(&f, 4900); OK(VREF(f) == PVIS_SIN_DATO, "antes de 5 s no se sabe");
    correr(&f, 5500); OK(VREF(f) == PVIS_FALLA && LECTOR(f) == PVIS_SIN_DATO, "arranque con la falla: %d %d", VREF(f), LECTOR(f));

    /* (f) cae el convertidor 0x4A: el lector ya, la referencia a los 5 s; vuelven a los 15 s. Con otro, nada */
    static sim_t a; sim_iniciar(&a, &LIMPIO, 1.0);
    correr(&a, 16000);
    a.pl.ads_ok[0] = false; correr(&a, a.t + 6000);
    OK(LECTOR(a) == PVIS_OK && VREF(a) == PVIS_OK, "el 0x48 no es el lector");
    a.pl.ads_ok[0] = true; a.pl.ads_ok[2] = false; correr(&a, a.t + 300);
    OK(LECTOR(a) == PVIS_FALLA && VREF(a) == PVIS_OK, "lector en falla con falla_adc");
    correr(&a, a.t + 5000); OK(VREF(a) == PVIS_FALLA, "la referencia, a los 5 s");
    for (int i = 0; i < 6; i++) {                       /* responde una vez de cada varias */
        a.pl.ads_ok[2] = true; correr(&a, a.t + 250); a.pl.ads_ok[2] = false; correr(&a, a.t + 5000);
        OK(LECTOR(a) == PVIS_FALLA, "lector intermitente (%d)", i);
    }
    a.pl.ads_ok[2] = true; correr(&a, a.t + 14000);
    OK(LECTOR(a) == PVIS_FALLA && VREF(a) == PVIS_FALLA, "todavía no hay 15 s");
    correr(&a, a.t + 1500); OK(LECTOR(a) == PVIS_OK && VREF(a) == PVIS_OK, "vuelven los dos");

    /* (g) lecturas que se demoran: 2 s sin ellas no reinician la cuenta; más de 5 s, sí */
    static sim_t l; sim_iniciar(&l, &LIMPIO, 1.0);
    correr(&l, 8000); l.pl.sin_medidas = true; correr(&l, 10000); l.pl.sin_medidas = false;
    correr(&l, 15500); OK(VREF(l) == PVIS_OK, "un hueco corto no reinicia la cuenta");
    static sim_t h; sim_iniciar(&h, &LIMPIO, 1.0);
    correr(&h, 5000); h.pl.sin_medidas = true; correr(&h, 25000); h.pl.sin_medidas = false;
    t = vis_hasta(&h, PVIS_OK, 45000);                  /* P54: el hueco es falla y la terminan 3 entregas */
    OK(t >= 40500 && t <= 40800, "20 s sin lecturas no cuentan como buenas: ok a los %u ms", t);

    /* lo mismo desde falla y al borde de los 5 s: 2 y 4,5 s no reinician la cuenta; 6 y 20 s, sí (P54) */
    static const uint32_t HUECO[] = { 2000, 4500, 6000, 20000 };
    for (int i = 0; i < 4; i++) {
        static sim_t g; sim_iniciar(&g, &LIMPIO, 1.0);
        g.pl.v_a3 = 2.5f; correr(&g, 7000); OK(VREF(g) == PVIS_FALLA, "hueco: parte de falla");
        g.pl.v_a3 = 3.3f; t0 = g.t;
        correr(&g, t0 + 8000); g.pl.sin_medidas = true; correr(&g, g.t + HUECO[i]); g.pl.sin_medidas = false;
        uint32_t base = HUECO[i] > 5000 ? g.t : t0;
        t = vis_hasta(&g, PVIS_OK, base + 25000);
        uint32_t vuelve = HUECO[i] > 5000 ? 500 : 0;    /* P54: 3 entregas para volver */
        OK(t - base >= 15000 + vuelve && t - base <= 15300 + vuelve, "hueco de %u ms: ok a los %u", HUECO[i], t - base);
        g.pl.sin_medidas = true;
        OK(vis_hasta(&g, PVIS_FALLA, g.t + 4500) == UINT32_MAX && LECTOR(g) == PVIS_OK, "un hueco corto no es una falla");
        g.pl.sin_medidas = false;
        OK(vis_hasta(&g, PVIS_FALLA, g.t + 3000) == UINT32_MAX && VREF(g) == PVIS_OK, "ni al volver");
    }

    /* (h) casa abierta: el fin también se ve, y la válvula no se mueve */
    static sim_t o; sim_iniciar(&o, &LIMPIO, 1.0);
    o.p.cfg.casa_cerrada = false;
    o.pl.v_a3 = 2.5f; correr(&o, 8000); OK(VREF(o) == PVIS_FALLA, "falla con la casa abierta");
    o.pl.v_a3 = 3.3f; correr(&o, 24000); OK(VREF(o) == PVIS_OK && !o.motor_movido_ms, "fin con la casa abierta");
    /* P49: el 0x4A pierde 2 de cada 3 lecturas o 1 cada 14 s: `ok` no cambia, pero tras una falla no vuelve hasta 15 s completas */
    o.pl.rep2 = 3; correr(&o, o.t + 30000); OK(VREF(o) == PVIS_OK && LECTOR(o) == PVIS_OK, "las repetidas no son una falla");
    o.pl.ads_ok[2] = false; correr(&o, o.t + 6000); o.pl.ads_ok[2] = true;
    correr(&o, o.t + 60000); OK(VREF(o) == PVIS_FALLA && LECTOR(o) == PVIS_FALLA, "ok con lecturas repetidas: %d %d", VREF(o), LECTOR(o));
    for (int i = 0; i < 4; i++) { o.pl.rep2 = 0; correr(&o, o.t + 14000); o.pl.rep2 = 1000000; correr(&o, o.t + 250); }
    OK(VREF(o) == PVIS_FALLA && LECTOR(o) == PVIS_FALLA, "ok con una perdida cada 14 s: %d %d", VREF(o), LECTOR(o));
    o.pl.rep2 = 0; correr(&o, o.t + 15500); OK(VREF(o) == PVIS_OK && LECTOR(o) == PVIS_OK, "15 s completas");

    /* (i) el reloj de ms se desborda a mitad de la cuenta */
    static sim_t w; sim_iniciar(&w, &LIMPIO, 1.0);
    w.base_ms = 0x100000000ull - 7000;
    correr(&w, 14900); OK(VREF(w) == PVIS_SIN_DATO, "desborde: ok antes de tiempo");
    correr(&w, 15500); OK(VREF(w) == PVIS_OK, "desborde: %d", VREF(w));
    for (uint32_t d = 1000; d <= 24000; d += 1000) {    /* falla y vuelta con el desborde en cada segundo */
        static sim_t z; sim_iniciar(&z, &LIMPIO, 1.0);
        z.base_ms = 0x100000000ull - 16000 - d;
        correr(&z, 16000); OK(VREF(z) == PVIS_OK, "desborde a %u: antes de la falla", d);
        z.pl.v_a3 = 2.5f; t = vis_hasta(&z, PVIS_FALLA, 22000);
        OK(t >= 21000 && t <= 21300, "desborde a %u: falla en %u", d, t);
        z.pl.v_a3 = 3.3f; t = vis_hasta(&z, PVIS_OK, 40000);
        OK(t >= 37000 && t <= 37300, "desborde a %u: ok en %u", d, t);
    }
}

/* ---- A-38 · corte por consumo (§6.8) sobre la planta ---- */
static void con_corte(sim_t *x)                            /* casa cerrada, factor 5 gal/cm, modo recibido */
{
    prot_config_t c = x->p.cfg; c.cisterna_gal_por_cm = 5; prot_reconfigurar(&x->p, &c);
    x->modo = true;
}
static void casa(sim_t *x, bool cerrada) { prot_config_t c = x->p.cfg; c.casa_cerrada = cerrada; prot_reconfigurar(&x->p, &c); x->modo = true; }
static void pasar(sim_t *x, uint32_t ms) { correr(x, x->t + ms); }
static uint32_t gastar(sim_t *x, int gal) { uint32_t t = x->t; x->gal = gal; paso(x); pasar(x, 2000); return t; }
static void pulsar(sim_t *x) { x->pl.boton = true; pasar(x, 3500); x->pl.boton = false; pasar(x, 500); }
static const char *pedir(sim_t *x, int o) { prot_salida_t s = ordenar(x, o); return s.hay_resp ? s.resp_rechazo : "sin respuesta"; }
#define DICE(r, m) ((r) && !strcmp((r), (m)))
/* Reinicio con lo que quedó en la NVS, por las mismas funciones que usa la tarea */
static void reiniciar(sim_t *x)
{
    prot_persistente_t p = prot_persistente(&x->p);
    prot_consumo_nvs_t c; prot_remoto_nvs_t r;
    prot_a_nvs(&p, &c, &r);
    OK(p.cerrada_por <= VCP_SONDAS && p.motivo <= BMOT_ORDEN, "AGU-MF-76: valor que un firmware anterior no conoce");
    prot_persistente_t q = p; q.consumo = (cor_marcas_t){ 0 };
    OK(!prot_persistente_sanear(&q), "lo guardado no es sano");
    prot_de_nvs(&q, &c, true, &r, true);
    prot_config_t cfg = x->p.cfg; double pos = x->pl.pos; planta_t pl = x->pl;
    sim_iniciar(x, &q, pos); x->pl = pl; x->pl.pos = pos;
    prot_iniciar(&x->p, &cfg, &q, 0);
}

/* V33–V35 y B17/B18 desde cada estado; el evento sale una vez, la marca se guarda antes de mover y nada reabre */
static void consumo_corte(void)
{
    enum { E_ABIERTA, E_DESCONOCIDA, E_ABRIENDO, E_CERRANDO, E_CERRADA, E_FALLA, E_EJERCICIO, E_BATERIA, E_FUGA, N_E };
    enum { B_PERMITIDA, B_ORDEN, B_NIVEL, B_BLOQUEADA, N_B };
    for (int ev = 0; ev < N_E; ev++) for (int bo = 0; bo < N_B; bo++) {
        static sim_t x; sim_iniciar(&x, &LIMPIO, ev == E_CERRADA || ev == E_ABRIENDO ? 0.0 : 1.0); con_corte(&x);
        correr(&x, 5000);
        if (bo == B_ORDEN) pedir(&x, PORD_CORTAR);
        if (bo == B_NIVEL) { x.pl.nivel_pct_real = 5; pasar(&x, 1500); }
        if (bo == B_BLOQUEADA) { x.p.bom.estado = BOM_BLOQUEADA; x.p.bom.motivo = BMOT_NINGUNO; }
        if (ev == E_DESCONOCIDA) { x.pl.pos = 0.5; pasar(&x, 500); }
        if (ev == E_ABRIENDO) { ordenar(&x, PORD_ABRIR); pasar(&x, 500); }
        if (ev == E_CERRANDO) { ordenar(&x, PORD_CERRAR); pasar(&x, 500); }
        if (ev == E_FALLA) { x.pl.carrera_ms = 1e9; ordenar(&x, PORD_CERRAR); pasar(&x, 32000); x.pl.carrera_ms = 3000; OK(x.p.val.estado == VAL_FALLA, "no llegó a FALLA"); }
        if (ev == E_EJERCICIO) { ordenar(&x, PORD_EJERCICIO); pasar(&x, 500); }
        if (ev == E_BATERIA) { x.pl.red = false; x.pl.vbat = 11.0f; pasar(&x, 6000); OK(x.p.val.cerrada_por == VCP_BATERIA, "no cerró por batería"); }
        if (ev == E_FUGA) { x.pl.sonda[2] = MOJADA; pasar(&x, 6000); x.pl.sonda[2] = SECA; pasar(&x, 2000); }
        bom_estado_t b0 = x.p.bom.estado; bom_motivo_t m0 = x.p.bom.motivo;
        val_estado_t v0 = x.p.val.estado;
        uint32_t t0 = x.t; bool antes = false;
        x.gal = 51; for (int k = 0; k < 200 && !x.p.corte.bloqueo; k++) paso(&x);
        antes = x.s.persistir_antes;
        OK(x.p.corte.bloqueo && x.t - t0 <= 1500 && antes, "%d/%d: marca en %u ms, guardada antes %d", ev, bo, x.t - t0, antes);
        OK(x.s.in1 || v0 == VAL_CERRADA, "%d/%d: el motor no arranca en el mismo paso", ev, bo);
        pasar(&x, 5000);
        OK(x.p.val.estado == VAL_CERRADA && x.pl.pos <= 0 && x.p.val.cerrada_por == (ev == E_FUGA ? VCP_FUGA : VCP_CONSUMO), "%d/%d: %s por %d", ev, bo, val_nombre_estado(x.p.val.estado), x.p.val.cerrada_por);
        OK(b0 == BOM_PERMITIDA ? x.p.bom.estado == BOM_CORTADA && x.p.bom.motivo == BMOT_CONSUMO : x.p.bom.estado == b0 && x.p.bom.motivo == m0, "%d/%d: bomba", ev, bo);
        OK(x.s.rele && x.p.val.bloqueo_fuga == (ev == E_FUGA), "%d/%d: relé o bloqueo_fuga", ev, bo);
        /* nada reabre: luz y batería de vuelta, nivel y flotador, más gasto, ejercicio, casa abierta, reinicio */
        x.pl.red = true; x.pl.vbat = 13.4f; x.pl.nivel_pct_real = 60; x.gal = 60;
        const char *ab = pedir(&x, PORD_ABRIR), *pe = pedir(&x, PORD_PERMITIR), *re = pedir(&x, PORD_REARMAR);
        if (ev != E_BATERIA) OK(DICE(ab, "consumo"), "%d/%d: abrir → %s", ev, bo, ab ? ab : "ok");
        OK(DICE(pe, "consumo") && DICE(re, "consumo"), "%d/%d: permitir → %s, rearmar → %s", ev, bo, pe ? pe : "ok", re ? re : "ok");
        pedir(&x, PORD_EJERCICIO);
        x.pl.flotador_agua = false; pasar(&x, 1000); x.pl.flotador_agua = true;
        pasar(&x, 400000); dormir(&x, 700); pasar(&x, 2000); dormir(&x, 700); casa(&x, false); pasar(&x, 5000); casa(&x, true); pasar(&x, 5000);
        x.pl.hora_valida = true; x.pl.hora_local = 3; dormir(&x, 40 * 86400u); pasar(&x, 5000);
        OK(x.p.val.estado == VAL_CERRADA && x.p.bom.estado != BOM_PERMITIDA && x.p.corte.bloqueo && cuantos(&x, PEV_CONSUMO, 1) == 1 && cuantos(&x, PEV_CONSUMO, 0) == 0,
           "%d/%d: reabre o repite: %s, bomba %d, cortes %d", ev, bo, val_nombre_estado(x.p.val.estado), x.p.bom.estado, cuantos(&x, PEV_CONSUMO, 1));
        reiniciar(&x); pasar(&x, 8000);
        OK(x.p.corte.bloqueo && x.p.val.estado == VAL_CERRADA && x.p.bom.estado != BOM_PERMITIDA && x.s.rele && !x.motor_movido_ms, "%d/%d: el reinicio cambió algo", ev, bo);
        OK(x.p.val.cerrada_por == (ev == E_FUGA ? VCP_FUGA : VCP_CONSUMO) && (b0 != BOM_PERMITIDA || x.p.bom.motivo == BMOT_CONSUMO), "%d/%d: causas tras el reinicio", ev, bo);
        OK(!x.ambos, "IN1 e IN2 a la vez");
    }
    /* la palanca abre después del corte: no se vuelve a cerrar y la bomba sigue cortada; una fuga sí cierra */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000); gastar(&y, 51); pasar(&y, 5000);
    y.pl.pos = 1.0; pasar(&y, 2000); gastar(&y, 80); pasar(&y, 5000);
    OK(y.p.val.estado == VAL_ABIERTA && y.p.bom.motivo == BMOT_CONSUMO && cuantos(&y, PEV_CONSUMO, 1) == 1, "palanca tras el corte: %s", val_nombre_estado(y.p.val.estado));
    y.pl.sonda[0] = MOJADA; pasar(&y, 6000);
    OK(y.p.val.estado == VAL_CERRADA && y.p.val.cerrada_por == VCP_FUGA && y.p.corte.bloqueo, "fuga tras la palanca");
    /* V22 desde FALLA con la marca, rearme a distancia y vuelve la luz: V23 no abre sola */
    sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000); y.pl.carrera_ms = 1e9; gastar(&y, 51); pasar(&y, 32000);
    OK(y.p.val.estado == VAL_FALLA, "motor trabado"); y.pl.carrera_ms = 3000; y.pl.red = false; y.pl.vbat = 11.0f; pasar(&y, 8000);
    OK(y.p.val.estado == VAL_CERRADA, "V22 desde FALLA"); y.pl.red = true; y.pl.vbat = 13.4f; pasar(&y, 1000);
    OK(!pedir(&y, PORD_REARMAR_CONSUMO), "rearme"); pasar(&y, 400000);
    OK(y.p.val.estado == VAL_CERRADA && y.p.bom.estado == BOM_CORTADA, "tras el rearme a distancia abre sola: %s", val_nombre_estado(y.p.val.estado));
    /* sin cumplir las condiciones solo avisa y no mueve nada */
    for (int k = 0; k < 3; k++) {
        sim_iniciar(&y, &LIMPIO, 1.0); if (k != 0) con_corte(&y);
        if (k == 0) { prot_config_t c = y.p.cfg; c.cisterna_gal_por_cm = 5; prot_reconfigurar(&y.p, &c); }     /* sin_modo */
        if (k == 1) { prot_config_t c = y.p.cfg; c.cisterna_gal_por_cm = 0; prot_reconfigurar(&y.p, &c); }     /* sin_factor */
        if (k == 2) casa(&y, false);
        correr(&y, 5000); gastar(&y, 200); pasar(&y, 5000);
        OK(y.p.val.estado == VAL_ABIERTA && y.p.bom.estado == BOM_PERMITIDA && !y.motor_movido_ms && cuantos(&y, PEV_CONSUMO, 0) == 1 && !cuantos(&y, PEV_CONSUMO, 1), "solo_aviso %d", k);
    }
    /* un periodo permitido no corta; false y true en el mismo paso ponen la cuenta en cero */
    sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000); y.permitido = true; gastar(&y, 200); y.permitido = false; pasar(&y, 5000);
    OK(!y.p.corte.bloqueo, "corta dentro del periodo permitido");
    gastar(&y, 40); y.cerro = true; gastar(&y, 40); OK(!y.p.corte.bloqueo, "casa_cerro no puso la cuenta en cero"); gastar(&y, 11); OK(y.p.corte.bloqueo, "y no volvió a contar");
}

static void consumo_rearme(void)
{
    /* pulsación larga: 0 todo bien; 1 sonda mojada; 2 ciego; 3 batería; 4 sin agua; 5 palanca abierta y sonda mojada */
    for (int k = 0; k < 6; k++) {
        static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0); con_corte(&x); correr(&x, 5000); gastar(&x, 51); pasar(&x, 5000);
        if (k == 5) { x.pl.pos = 1.0; pasar(&x, 500); }
        if (k == 1 || k == 5) { x.pl.sonda[0] = MOJADA; if (k == 5) pasar(&x, 500); else pasar(&x, 3000); }
        if (k == 2) { x.pl.sonda[0] = x.pl.sonda[1] = ABIERTA; pasar(&x, 7000); }
        if (k == 3) { x.pl.red = false; x.pl.vbat = 11.0f; pasar(&x, 3000); }
        if (k == 4) { x.pl.flotador_agua = false; pasar(&x, 1000); }
        uint32_t t0 = x.t; int rec = cuantos(&x, PEV_RECHAZO, -1);
        pulsar(&x); pasar(&x, 5000);
        bool pasa = k == 0 || k == 4;
        OK(x.p.corte.bloqueo == !pasa, "pulsación %d: marca %d", k, x.p.corte.bloqueo);
        OK(x.p.val.estado == (pasa ? VAL_ABIERTA : VAL_CERRADA), "pulsación %d: %s", k, val_nombre_estado(x.p.val.estado));
        OK((x.p.bom.estado == BOM_PERMITIDA) == (k == 0), "pulsación %d: bomba %d", k, x.p.bom.estado);
        OK((cuantos(&x, PEV_RECHAZO, -1) > rec) == (k != 0), "pulsación %d: patrón de rechazo", k);
        if (pasa) {
            OK(cor_estado(&x.p.corte) == COR_REARME_EN_PERSONA && cuando(&x, PEV_REARME_CONSUMO, 1, t0) != UINT32_MAX, "24 h de solo aviso");
            gastar(&x, 60); OK(!x.p.corte.bloqueo && cuantos(&x, PEV_CONSUMO, 0) == 1 && x.p.val.estado == VAL_ABIERTA, "dentro de las 24 h corta");
            /* y las demás protecciones siguen igual dentro de esas 24 h */
            for (int q = 0; q < 4; q++) {
                static sim_t z; z = x; z.pl.flotador_agua = true; pasar(&z, 1000);
                if (q == 0) z.pl.sonda[3] = MOJADA;
                if (q == 1) z.pl.sonda[0] = z.pl.sonda[1] = ABIERTA;
                if (q == 2) { z.pl.red = false; z.pl.vbat = 11.0f; }
                if (q == 3) { z.pl.flotador_agua = false; }
                pasar(&z, 12000);
                OK(q == 3 ? z.p.bom.estado != BOM_PERMITIDA : z.p.val.estado == VAL_CERRADA, "24 h, protección %d", q);
            }
        }
    }
    /* a distancia: sin marca, con marca, sin poder guardarlo, y otra vez antes de 24 h */
    static sim_t y; sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000);
    const char *r = pedir(&y, PORD_REARMAR_CONSUMO); OK(DICE(r, "estado") && y.s.resp_medidor && !y.s.resp_bomba, "sin marca: %s", r ? r : "ok");
    gastar(&y, 51); pasar(&y, 5000);
    y.no_guarda = true; r = pedir(&y, PORD_REARMAR_CONSUMO); OK(DICE(r, "ocupado") && y.p.corte.bloqueo, "NVS que no guarda: %s", r ? r : "ok"); y.no_guarda = false;
    y.motor_movido_ms = 0; int cam = cuantos(&y, PEV_BOM, -1);
    r = pedir(&y, PORD_REARMAR_CONSUMO); pasar(&y, 5000);
    OK(!r && !y.p.corte.bloqueo && !y.motor_movido_ms && y.p.val.estado == VAL_CERRADA && y.p.bom.estado == BOM_CORTADA && cuantos(&y, PEV_BOM, -1) == cam, "a distancia movió algo");
    r = pedir(&y, PORD_PERMITIR); OK(!r && y.p.bom.estado == BOM_CORTADA, "permitir no saca de CORTADA(consumo)");
    OK(!pedir(&y, PORD_ABRIR) && !pedir(&y, PORD_REARMAR), "después valen abrir y rearmar"); pasar(&y, 5000);
    OK(y.p.val.estado == VAL_ABIERTA && y.p.bom.estado == BOM_PERMITIDA && cor_estado(&y.p.corte) == COR_ACTIVO, "tras abrir y rearmar");
    gastar(&y, 51); pasar(&y, 5000); OK(y.p.corte.solo_persona, "segundo corte en 24 h");
    r = pedir(&y, PORD_REARMAR_CONSUMO); OK(DICE(r, "consumo"), "segundo rearme: %s", r ? r : "ok");
    reiniciar(&y); pasar(&y, 3000); dormir(&y, 30 * 3600u); pasar(&y, 1000);
    r = pedir(&y, PORD_REARMAR_CONSUMO); OK(DICE(r, "consumo"), "tras reinicio y 30 h: %s", r ? r : "ok");
    pulsar(&y); pasar(&y, 5000); OK(!y.p.corte.bloqueo && !y.p.corte.solo_persona && y.p.val.estado == VAL_ABIERTA, "en persona siempre");
    /* no toca bloqueo_fuga, ni da por seca una sonda, ni saca de BLOQUEADA */
    sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000); y.pl.sonda[0] = MOJADA; pasar(&y, 5000); y.p.bom.estado = BOM_BLOQUEADA; y.p.bom.motivo = BMOT_NINGUNO;
    gastar(&y, 51); OK(!pedir(&y, PORD_REARMAR_CONSUMO) && y.p.val.bloqueo_fuga && prot_sonda_mojada(&y.p) && y.p.bom.estado == BOM_BLOQUEADA, "a distancia tocó otra protección");
    r = pedir(&y, PORD_ABRIR); OK(DICE(r, "fuga_activa"), "abrir con sonda mojada: %s", r ? r : "ok");
    r = pedir(&y, PORD_REARMAR); OK(DICE(r, "bloqueada"), "rearmar bloqueada: %s", r ? r : "ok");
}

/* Lo guardado: cada campo dañado, y la marca con la bomba en PERMITIDA (un firmware anterior la rearmó) */
static void consumo_nvs(void)
{
    const prot_persistente_t base = { false, VCP_ORDEN, BOM_CORTADA, BMOT_ORDEN, 0, false, 0, { 0 }, false };
    prot_persistente_t p = base;
    prot_de_nvs(&p, NULL, true, NULL, true);
    OK(!p.consumo.bloqueo && !p.consumo.modo_recibido && !p.remoto_dudoso && p.cerrada_por == VCP_ORDEN && p.motivo == BMOT_ORDEN, "nodo que se actualiza: sin marcas");
    const prot_consumo_nvs_t c0 = { 1, 1, 3, 1 }; const prot_remoto_nvs_t r0 = { 1, 0, 0 };
    p = base; prot_de_nvs(&p, &c0, true, &r0, true);
    OK(p.consumo.bloqueo && p.consumo.modo_recibido && !p.consumo.solo_persona && !p.consumo.remoto && !p.remoto_dudoso && p.cerrada_por == VCP_CONSUMO && p.motivo == BMOT_CONSUMO, "lectura buena");
    for (int k = 0; k < 7; k++) {
        prot_consumo_nvs_t c = c0; prot_remoto_nvs_t r = r0; bool co = true, ro = true;
        if (k == 0) c.ver = 7;
        if (k == 1) c.bloqueo = 9;
        if (k == 2) c.cruce = 200;
        if (k == 3) c.modo = 3;
        if (k == 4) co = false;
        if (k == 5) r.ver = 0;
        if (k == 6) ro = false;
        p = base; prot_de_nvs(&p, &c, co, &r, ro);
        static sim_t x; sim_iniciar(&x, &p, 0.0); con_corte(&x); correr(&x, 3000);
        OK(x.p.corte.bloqueo && x.p.corte.solo_persona && (k >= 5) == p.consumo.modo_recibido, "daño %d", k);
        const char *m = pedir(&x, PORD_REARMAR_CONSUMO); OK(DICE(m, "consumo"), "daño %d: rearme %s", k, m ? m : "ok");
        pulsar(&x); pasar(&x, 5000); OK(!x.p.corte.bloqueo && x.p.val.estado == VAL_ABIERTA && x.p.bom.estado == BOM_PERMITIDA, "daño %d: sin salida en persona", k);
    }
    p = base; prot_de_nvs(&p, &c0, true, NULL, true); OK(p.remoto_dudoso, "falta la clave del rearme");
    for (int b = 0; b <= BOM_BLOQUEADA; b++) for (int m = 0; m <= BMOT_ORDEN; m++) for (int cp = 0; cp <= VCP_SONDAS; cp++) {
        p = (prot_persistente_t){ false, cp, b, m, 0, false, 0, { 0 }, false }; prot_de_nvs(&p, &c0, true, &r0, true);
        OK((int)p.bomba == b && (p.cerrada_por == VCP_CONSUMO) == (cp == VCP_ORDEN) && (p.motivo == BMOT_CONSUMO) == (b == BOM_CORTADA && m == BMOT_ORDEN), "cruce %d %d %d", b, m, cp);
    }
    static sim_t y; p = base; p.bomba = BOM_PERMITIDA; p.motivo = BMOT_NINGUNO; p.cerrada_por = VCP_NINGUNO; prot_de_nvs(&p, &c0, true, &r0, true);
    sim_iniciar(&y, &p, 1.0); paso(&y); OK(y.s.rele, "relé suelto en el primer paso"); con_corte(&y); correr(&y, 5000);
    OK(y.p.bom.estado == BOM_CORTADA && y.p.bom.motivo == BMOT_CONSUMO && y.p.val.estado == VAL_ABIERTA && !y.motor_movido_ms, "marca con la bomba PERMITIDA");
    /* reinicio a mitad del cierre: lo termina (V31), con la causa de antes */
    sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000); gastar(&y, 51); OK(y.p.val.estado == VAL_CERRANDO, "a mitad"); reiniciar(&y); pasar(&y, 6000);
    OK(y.p.val.estado == VAL_CERRADA && y.p.val.cerrada_por == VCP_CONSUMO && y.p.corte.bloqueo, "V31 tras el corte: %s", val_nombre_estado(y.p.val.estado));
    /* se corta la luz después de FR-PER-01 y antes de la marca: cerrada y cortada */
    sim_iniciar(&y, &LIMPIO, 1.0); con_corte(&y); correr(&y, 5000); gastar(&y, 51);
    p = prot_persistente(&y.p); prot_consumo_nvs_t c; prot_remoto_nvs_t r; prot_a_nvs(&p, &c, &r); p.consumo = (cor_marcas_t){ 0 };
    sim_iniciar(&y, &p, 0.5); correr(&y, 8000); OK(y.p.val.estado == VAL_CERRADA && y.p.bom.estado == BOM_CORTADA, "escritura a medias");
}

/* Lo que sale hacia la tarea: datos del evento, código de los rechazos y cuándo se guarda cada marca */
static void consumo_salida(void)
{
    static sim_t x; sim_iniciar(&x, &LIMPIO, 1.0); correr(&x, 5000);
    int n = x.n_persistir; con_corte(&x); paso(&x); OK(x.n_persistir == n + 1 && !x.s.persistir_antes, "modo_casa_recibido no se guarda");
    prot_config_t c = x.p.cfg; c.corte_ventana_s = 90 * 60; prot_reconfigurar(&x.p, &c);
    x.gal = 51.3; pasar(&x, 6000);
    const prot_evento_t *e = NULL; for (int i = 0; i < x.n_log; i++) if (x.log[i].tipo == PEV_CONSUMO) e = &x.log[i];
    OK(e && e->a == 1 && e->b == 513 && e->c == 90 && e->d == 0, "evento por el medidor: %d %d %d %d", e ? e->a : -1, e ? e->b : -1, e ? e->c : -1, e ? e->d : -1);
    n = x.n_persistir; OK(!pedir(&x, PORD_REARMAR_CONSUMO), "rearme");
    OK(cuantos(&x, PEV_REARME_CONSUMO, 0) == 1 && x.n_persistir == n + 1 && !x.s.persistir_antes, "evento del rearme a distancia o sin guardar");
    /* pasadas 24 h el rearme a distancia vuelve a valer: ese cambio también se guarda */
    n = x.n_persistir; dormir(&x, 24 * 3600u + 60); pasar(&x, 2000); OK(!cor_marcas(&x.p.corte).remoto && x.n_persistir == n + 1, "fin de las 24 h sin guardar: remoto %d, %d", cor_marcas(&x.p.corte).remoto, x.n_persistir - n);
    /* `solo_en_persona` cambia sin que cambie `bloqueo`: también se guarda */
    gastar(&x, 60); pasar(&x, 5000); n = x.n_persistir; x.p.corte.solo_persona = !x.p.corte.solo_persona; paso(&x); OK(x.n_persistir == n + 1, "solo_en_persona sin guardar");
    /* patrón de rechazo de la pulsación con la marca que no se puede borrar (ciego): lo dice con el código de su causa */
    static sim_t w; sim_iniciar(&w, &LIMPIO, 1.0); con_corte(&w); correr(&w, 5000); gastar(&w, 51); pasar(&w, 5000);
    w.pl.sonda[0] = w.pl.sonda[1] = ABIERTA; pasar(&w, 7000); pulsar(&w);
    OK(w.p.corte.bloqueo && cuantos(&w, PEV_RECHAZO, 3) == 1 && cuantos(&w, PEV_RECHAZO, 7) == 1, "patrón con la marca puesta: %d y %d", cuantos(&w, PEV_RECHAZO, 3), cuantos(&w, PEV_RECHAZO, 7));
    /* por el nivel: mismo gasto sin pulsos, 60 % → 50 % son 20 cm × 5 gal/cm */
    sim_iniciar(&x, &LIMPIO, 1.0); x.pl.nivel_pct_real = 60; con_corte(&x); correr(&x, 120000);
    for (int k = 0; k < 40 && !x.p.corte.bloqueo; k++) { x.pl.nivel_pct_real -= 0.5f; pasar(&x, 60000); }
    e = NULL; for (int i = 0; i < x.n_log; i++) if (x.log[i].tipo == PEV_CONSUMO) e = &x.log[i];
    OK(e && e->a == 1 && e->d == 1 && e->b > 500 && e->b < 800 && e->c == 120, "evento por el nivel: %d %d %d %d", e ? e->a : -1, e ? e->b : -1, e ? e->c : -1, e ? e->d : -1);
    /* antes de tener medidas (sin arrancar) la pulsación no borra la marca */
    prot_persistente_t p = LIMPIO; p.consumo.bloqueo = true; p.bomba = BOM_CORTADA; p.motivo = BMOT_CONSUMO; p.cerrada_por = VCP_CONSUMO;
    sim_iniciar(&w, &p, 0.0); w.pl.sin_medidas = true; w.pl.boton = true;
    while (w.t < 9000 && !w.p.arrancado) { if (w.t == 3500) w.pl.boton = false; paso(&w); OK(w.p.arrancado || w.p.corte.bloqueo, "borra la marca sin haber arrancado, en %u", w.t); }
}

/* FR-MED-20: los mensajes de §6.8, uno por paso y mezclados, no cambian ni retrasan ninguna otra protección */
static void consumo_red(void)
{
    for (int st = 0; st < 5; st++) for (int marca = 0; marca < 2; marca++) for (int est = 0; est < 3; est++) {
        static sim_t s[2];
        for (int m = 0; m < 2; m++) {
            sim_t *x = &s[m]; sim_iniciar(x, &LIMPIO, est == 1 ? 0.0 : 1.0); con_corte(x); correr(x, 5000);
            if (marca) { gastar(x, 51); pasar(x, 5000); if (est == 0) { x->pl.pos = 1.0; pasar(x, 1000); } }
            if (est == 2 && !marca) { ordenar(x, PORD_CERRAR); pasar(x, 300); }
            uint32_t t0 = x->t;
            x->pl.i_a = st == 1 ? 3.0f : 0.0f;
            if (st == 1) { prot_config_t c = x->p.cfg; c.i_seco_a = 5; prot_reconfigurar(&x->p, &c); x->pl.presion_psi = 0; }
            if (st == 0) x->pl.sonda[4] = MOJADA;
            if (st == 2) x->pl.flotador_agua = false;
            if (st == 3) x->pl.nivel_pct_real = 5;
            if (st == 4) x->pl.boton = true;
            while (x->t < t0 + 20000) {
                if (st == 4 && x->t >= t0 + 3500) x->pl.boton = false;
                if (m) {
                    uint32_t k = x->t / 10;
                    prot_config_t c = x->p.cfg; c.corte_gal = 20 + k % 900; c.corte_ventana_s = 1800 + k % 7200; c.cisterna_gal_por_cm = k % 5; prot_reconfigurar(&x->p, &c);
                    x->modo = k % 2; x->cerro = k % 7 == 0; x->permitido = k % 3 == 0;
                    if (!marca) x->orden = PORD_REARMAR_CONSUMO;         /* con la marca puesta, rearmarla sí cambia algo: su caso es otro */
                }
                paso(x);
            }
        }
        int a = 0, b = 0;                                        /* mismas transiciones en el mismo momento */
        for (;;) {
#define ES(e) ((e).tipo == PEV_VAL || (e).tipo == PEV_BOM || (e).tipo == PEV_FUGA || (e).tipo == PEV_RECHAZO)
            while (a < s[0].n_log && !ES(s[0].log[a])) a++;
            while (b < s[1].n_log && !ES(s[1].log[b])) b++;
            if (a >= s[0].n_log || b >= s[1].n_log) break;
            OK(!memcmp(&s[0].log[a], &s[1].log[b], sizeof s[0].log[a]) && s[0].t_log[a] == s[1].t_log[b], "estímulo %d marca %d estado %d: difiere en %u", st, marca, est, s[0].t_log[a]);
            a++; b++;
        }
        OK(a >= s[0].n_log && b >= s[1].n_log && s[0].n_log > 0 && s[0].p.val.estado == s[1].p.val.estado && s[0].p.bom.estado == s[1].p.bom.estado, "estímulo %d marca %d estado %d: otro final", st, marca, est);
        if (st == 0) OK(s[1].p.val.estado == VAL_CERRADA && s[1].p.val.bloqueo_fuga, "la fuga no cerró");
    }
}

/* TC-PER-A6 (V37, B20): los bloqueos guardados no se pudieron leer. Bomba cortada, la válvula se queda como está y nada abre
 * hasta la pulsación larga; lo que cierra, cierra igual */
static void sin_leer(sim_t *x, const prot_persistente_t *n, double pos) { prot_persistente_t p = *n; p.dudoso = true; sim_iniciar(x, &p, pos); }
static void estado_dudoso(void)
{
    static sim_t x;
    for (int k = 0; k < 3; k++) {                              /* abierta, cerrada y a medio recorrido: quieta, 10 min */
        const double pos = k == 0 ? 1.0 : k == 1 ? 0.0 : 0.5;
        sin_leer(&x, &LIMPIO, pos); paso(&x); OK(x.s.rele, "relé suelto en el primer paso");
        correr(&x, 600000);
        OK(!x.motor_movido_ms && x.pl.pos == pos && x.s.rele && x.p.bom.estado == BOM_CORTADA && x.p.bom.motivo == BMOT_ORDEN && x.p.dudoso, "posición %d: motor %u ms", k, x.motor_movido_ms);
        OK(!x.p.val.bloqueo_fuga && x.p.val.estado == (k == 0 ? VAL_ABIERTA : k == 1 ? VAL_CERRADA : VAL_DESCONOCIDA), "posición %d: %s", k, val_nombre_estado(x.p.val.estado));
        const char *m;
        if (k) { m = pedir(&x, PORD_ABRIR); OK(DICE(m, "estado"), "abrir en %d: %s", k, m ? m : "ok"); }
        m = pedir(&x, PORD_EJERCICIO); (void)m;
        m = pedir(&x, PORD_PERMITIR); OK(DICE(m, "estado"), "permitir en %d: %s", k, m ? m : "ok");
        m = pedir(&x, PORD_REARMAR); OK(DICE(m, "estado"), "rearmar en %d: %s", k, m ? m : "ok");
        pasar(&x, 10000); OK(!x.motor_movido_ms && x.pl.pos == pos && x.s.rele, "una orden a distancia movió algo en %d", k);
        m = pedir(&x, PORD_CERRAR); pasar(&x, 6000); OK(x.pl.pos <= 0 && x.p.val.estado == VAL_CERRADA, "cerrar en %d: %s", k, m ? m : "ok");
        x.motor_movido_ms = 0; int n = x.n_persistir;
        pulsar(&x); pasar(&x, 6000);                           /* en persona: queda confirmado, abre y permite la bomba */
        OK(!x.p.dudoso && cuantos(&x, PEV_CONFIRMADO, -1) == 1 && x.n_persistir > n && x.pl.pos >= 1 && !x.s.rele, "en persona en %d: pos %.1f", k, x.pl.pos);
    }
    sin_leer(&x, &LIMPIO, 1.0); correr(&x, 5000); pulsar(&x); pasar(&x, 5000);   /* abierta: solo la bomba */
    OK(!x.p.dudoso && !x.motor_movido_ms && !x.s.rele, "en persona con la válvula abierta");
    sin_leer(&x, &LIMPIO, 0.5); correr(&x, 5000); pulsar(&x); pasar(&x, 5000);   /* a medias: V28 no la mueve, pero queda confirmado */
    OK(!x.p.dudoso && !x.motor_movido_ms && x.pl.pos == 0.5, "en persona a medio recorrido");
    /* pulsación corta y la de volver al portal (≥ 10 s) no confirman */
    sin_leer(&x, &LIMPIO, 0.0); correr(&x, 5000); x.pl.boton = true; pasar(&x, 1000); x.pl.boton = false; pasar(&x, 1000); OK(x.p.dudoso, "una pulsación corta confirma");
    x.pl.boton = true; pasar(&x, 11000); x.pl.boton = false; pasar(&x, 1000); OK(x.p.dudoso && !x.motor_movido_ms, "la de 10 s confirma");
    /* con agua, sin poder ver las sondas o con la batería crítica, la pulsación tampoco */
    for (int k = 0; k < 4; k++) {
        sin_leer(&x, &LIMPIO, 0.0); correr(&x, 5000); casa(&x, k == 1 || k == 3);
        if (k == 0) x.pl.sonda[4] = MOJADA;
        if (k == 1) x.pl.sonda[0] = x.pl.sonda[1] = ABIERTA;
        if (k == 2) { x.pl.red = false; x.pl.vbat = 11.5f; }
        if (k == 3) x.pl.v_a3 = 0;
        pasar(&x, 120000); pulsar(&x); pasar(&x, 5000);
        OK(cuantos(&x, PEV_RECHAZO, 6) == 1, "guarda %d: el botón no da el patrón de rechazo", k);
        OK(x.p.dudoso && x.pl.pos <= 0 && x.s.rele, "guarda %d: dudoso %d, pos %.1f", k, x.p.dudoso, x.pl.pos);
    }
    /* recién arrancado, antes de haber leído las sondas, no se puede confirmar ni abrir (P53) */
    sin_leer(&x, &LIMPIO, 0.0); x.pl.ads_ok[0] = false; correr(&x, 1000); pulsar(&x); pasar(&x, 5000);
    OK(x.p.dudoso && x.pl.pos <= 0, "confirmado sin haber leído las sondas 1 a 4");
    sin_leer(&x, &LIMPIO, 0.0); casa(&x, false); x.pl.ads_ok[0] = false; correr(&x, 60000); pulsar(&x); pasar(&x, 5000);
    OK(x.p.dudoso && x.pl.pos <= 0, "casa abierta: confirmado sin haber leído las sondas 1 a 4");
    /* confirmado y sin que cambie nada más: también se guarda */
    sin_leer(&x, &LIMPIO, 1.0); x.pl.flotador_agua = false; correr(&x, 60000); int n0 = x.n_persistir; pulsar(&x);
    OK(!x.p.dudoso && x.s.rele && x.n_persistir > n0, "la confirmación no se guarda");
    /* lo que cierra, cierra igual: agua, batería, ciego y corte por consumo */
    for (int k = 0; k < 4; k++) for (int medio = 0; medio < 2; medio++) {
        sin_leer(&x, &LIMPIO, medio ? 0.5 : 1.0); con_corte(&x); correr(&x, 5000);
        if (k == 0) x.pl.sonda[2] = MOJADA;
        if (k == 1) { x.pl.red = false; x.pl.vbat = 11.5f; }
        if (k == 2) x.pl.sonda[0] = x.pl.sonda[1] = ABIERTA;
        if (k == 3) gastar(&x, 60);
        pasar(&x, k == 0 || k == 3 ? 10000 : 300000);
        OK(x.pl.pos <= 0 && x.p.val.estado == VAL_CERRADA && x.p.val.bloqueo_fuga == (k == 0) && x.p.dudoso, "cierre %d, medio %d: pos %.1f", k, medio, x.pl.pos);
        if (k == 1) { x.pl.red = true; x.pl.vbat = 13.5f; x.motor_movido_ms = 0; pasar(&x, 1800000); OK(!x.motor_movido_ms && x.pl.pos <= 0 && x.s.rele, "V23 abre sola con los bloqueos sin leer"); }
        if (k == 3) { const char *m = pedir(&x, PORD_REARMAR_CONSUMO); OK(DICE(m, "estado") && x.p.corte.bloqueo, "rearme del consumo a distancia: %s", m ? m : "ok");
                      pulsar(&x); pasar(&x, 6000); OK(!x.p.dudoso && !x.p.corte.bloqueo && x.pl.pos >= 1 && !x.s.rele, "en persona, con el corte puesto"); }
    }
    /* cerrada por batería y sin leer: al volver la luz tampoco; la bomba bloqueada no pierde su bloqueo */
    prot_persistente_t b = LIMPIO; b.cerrada_por = VCP_BATERIA; sin_leer(&x, &b, 0.0); correr(&x, 1800000); OK(!x.motor_movido_ms, "V23 al arrancar");
    b = LIMPIO; b.bomba = BOM_BLOQUEADA; sin_leer(&x, &b, 1.0); correr(&x, 5000); OK(x.p.bom.estado == BOM_BLOQUEADA && x.s.rele, "la bomba bloqueada");
    /* ejercicio pendiente en DESCONOCIDA o ABIERTA: 60 días y nada se mueve */
    sin_leer(&x, &LIMPIO, 1.0); x.pl.hora_valida = true; x.pl.hora_local = 10; correr(&x, 5000);
    for (int d = 0; d < 60; d++) { dormir(&x, 86400); pasar(&x, 3000); }
    OK(!x.motor_movido_ms && x.p.dudoso, "el ejercicio mueve la válvula");
    /* V31: un cierre ya mandado que un reinicio cortó se termina; sin él, quieta */
    b = LIMPIO; b.cierre = 1; sin_leer(&x, &b, 0.5); correr(&x, 8000); OK(x.pl.pos <= 0 && x.p.val.estado == VAL_CERRADA && x.p.dudoso && x.s.rele, "V31 sin leer los bloqueos: %.1f", x.pl.pos);
}

int main(int argc, char **argv)
{
    const char *c = argc > 1 ? argv[1] : "";
    g_saltos = argc > 2 && !strcmp(argv[2], "saltos");
    if (!strcmp(c, "arranque")) arranque();
    else if (!strcmp(c, "fuga")) fuga();
    else if (!strcmp(c, "arranque_mojado")) arranque_mojado();
    else if (!strcmp(c, "restaurar")) restaurar();
    else if (!strcmp(c, "ads")) ads_caido();
    else if (!strcmp(c, "sondas")) sondas();
    else if (!strcmp(c, "seco")) seco();
    else if (!strcmp(c, "flotador")) flotador();
    else if (!strcmp(c, "bateria")) bateria();
    else if (!strcmp(c, "boton")) boton();
    else if (!strcmp(c, "final_perdido")) final_perdido();
    else if (!strcmp(c, "ejercicio")) ejercicio();
    else if (!strcmp(c, "flotador_falla")) flotador_falla();
    else if (!strcmp(c, "flotador_pegado")) flotador_pegado();
    else if (!strcmp(c, "nivel_filtro")) nivel_filtro();
    else if (!strcmp(c, "vref")) vref();
    else if (!strcmp(c, "ciego")) ciego();
    else if (!strcmp(c, "falla_vref")) falla_vref();
    else if (!strcmp(c, "visibilidad")) visibilidad();
    else if (!strcmp(c, "ciego_evento")) ciego_evento();
    else if (!strcmp(c, "ciego_rearme")) ciego_rearme();
    else if (!strcmp(c, "aviso_rearme")) aviso_rearme();
    else if (!strcmp(c, "peor_ciclo")) peor_ciclo();
    else if (!strcmp(c, "rearme_reinicio")) rearme_reinicio();
    else if (!strcmp(c, "portal")) portal();
    else if (!strcmp(c, "ordenes")) ordenes();
    else if (!strcmp(c, "fuzz")) fuzz();
    else if (!strcmp(c, "sanear")) sanear();
    else if (!strcmp(c, "desgaste")) desgaste();
    else if (!strcmp(c, "nvs_falla")) nvs_falla();
    else if (!strcmp(c, "aviso_nvs")) aviso_nvs();
    else if (!strcmp(c, "trazas")) trazas();
    else if (!strcmp(c, "eje_saltos")) eje_saltos();
    else if (!strcmp(c, "eje_reinicio")) eje_reinicio();
    else if (!strcmp(c, "lector_caido")) lector_caido();
    else if (!strcmp(c, "sin_medidas")) sin_medidas();
    else if (!strcmp(c, "cierre_a_medias")) cierre_a_medias();
    else if (!strcmp(c, "consumo_corte")) consumo_corte();
    else if (!strcmp(c, "consumo_rearme")) consumo_rearme();
    else if (!strcmp(c, "consumo_nvs")) consumo_nvs();
    else if (!strcmp(c, "consumo_red")) consumo_red();
    else if (!strcmp(c, "consumo_salida")) consumo_salida();
    else if (!strcmp(c, "estado_dudoso")) estado_dudoso();
    else { printf("caso desconocido: %s\n", c); return 2; }
    printf("%s: %d fallos\n", c, fallos);
    return fallos != 0;
}
