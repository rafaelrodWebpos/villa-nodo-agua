/* L1 configuracion — §16 y §19. Núcleo puro. */
#include "configuracion.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

const cfg_param_t CFG_PARAMS[CFG_N] = {
    [CFG_T_CARRERA_MAX_S]     = { "t_carrera_max_s",     CFG_ENTERO,  30,  5,   120 },
    [CFG_EJERCICIO_DIAS]      = { "ejercicio_dias",      CFG_ENTERO,  35,  7,   90 },   /* P41 */
    [CFG_EJERCICIO_HORA]      = { "ejercicio_hora",      CFG_ENTERO,  3,   0,   23 },
    [CFG_CASA_CERRADA]        = { "casa_cerrada",        CFG_BOOL,    1,   0,   1 },
    [CFG_ZUMBADOR_ACTIVO]     = { "zumbador_activo",     CFG_BOOL,    1,   0,   1 },
    [CFG_ZUMBADOR_MIN]        = { "zumbador_min",        CFG_ENTERO,  5,   1,   30 },
    [CFG_NIVEL_CRITICO_PCT]   = { "nivel_critico_pct",   CFG_ENTERO,  10,  5,   30 },
    [CFG_NIVEL_REARME_PCT]    = { "nivel_rearme_pct",    CFG_ENTERO,  30,  15,  90 },   /* y ≥ crítico + 10 */
    [CFG_T_REARME_MIN]        = { "t_rearme_min",        CFG_ENTERO,  10,  2,   120 },
    [CFG_INTENTOS_MAX]        = { "intentos_max",        CFG_ENTERO,  3,   1,   5 },
    [CFG_P_MIN_PSI]           = { "p_min_psi",           CFG_DECIMAL, 7,   3,   75 },
    [CFG_T_SECO_S]            = { "t_seco_s",            CFG_ENTERO,  10,  3,   60 },
    [CFG_CICLADO_MAX]         = { "ciclado_max",         CFG_ENTERO,  6,   3,   30 },
    [CFG_CICLADO_VENTANA_MIN] = { "ciclado_ventana_min", CFG_ENTERO,  60,  10,  240 },
    [CFG_GALONES_POR_PULSO]   = { "galones_por_pulso",   CFG_DECIMAL, 1.0, 0.1, 100 },
    [CFG_CONSUMO_ALERTA_GAL]  = { "consumo_alerta_gal",  CFG_ENTERO,  5,   1,   250 },    /* P-07 fase 2: antes 5,3 gal, 1,3–264 gal (equivalente del valor viejo) */
    [CFG_CONSUMO_VENTANA_MIN] = { "consumo_ventana_min", CFG_ENTERO,  60,  10,  1440 },
    [CFG_CONSUMO_MARGEN_MIN]  = { "consumo_margen_min",  CFG_ENTERO,  120, 0,   720 },
    [CFG_CONSUMO_DIARIO_GAL]  = { "consumo_diario_gal",  CFG_ENTERO,  13,  3,   500 },    /* P-07 fase 2: antes 13,2 gal, 2,6–528 gal (equivalente del valor viejo) */
    [CFG_NIVEL_FLOTADOR_PCT]  = { "nivel_flotador_pct",  CFG_ENTERO,  20,  15,  90 },   /* P39 */
    [CFG_CONSUMO_CORTE_GAL]   = { "consumo_corte_gal",   CFG_ENTERO,  50,  20,  1000 },   /* P58, y > consumo_alerta_gal */
    [CFG_CONSUMO_CORTE_VENTANA_MIN] = { "consumo_corte_ventana_min", CFG_ENTERO, 120, 30, 1440 },
    [CFG_CISTERNA_GAL_POR_CM] = { "cisterna_gal_por_cm", CFG_DECIMAL, 0,   0,   500 },    /* 0: sin medir, el corte solo avisa */
};

void cfg_fabrica(cfg_t *c)
{
    for (int i = 0; i < CFG_N; i++) c->v[i] = CFG_PARAMS[i].fabrica;
}

bool cfg_es_del_portal(const char *n)
{
    static const char *const P[] = { "rango_transductor_cm", "altura_util_cm", "i_marcha_a", "i_seco_a",
                                     "wifi_ssid", "wifi_pass", "mqtt_host", "mqtt_port", "mqtt_user", "mqtt_pass",
                                     "zona", "sitio" };
    if (!strncmp(n, "sonda_activa", 12)) return true;                  /* FR-CFG-A3, con o sin [n] */
    for (size_t i = 0; i < sizeof P / sizeof P[0]; i++) if (!strcmp(n, P[i])) return true;
    return false;
}

static bool en_rango(const cfg_t *c, int i, double x)
{
    const cfg_param_t *p = &CFG_PARAMS[i];
    if (x < p->min || x > p->max) return false;
    if (i == CFG_NIVEL_REARME_PCT && x < c->v[CFG_NIVEL_CRITICO_PCT] + 10) return false;
    if (i == CFG_CONSUMO_CORTE_GAL && x <= c->v[CFG_CONSUMO_ALERTA_GAL]) return false;     /* FR-MED-19 */
    if (i == CFG_CONSUMO_ALERTA_GAL && c->v[CFG_CONSUMO_CORTE_GAL] <= x) return false;
    if (i == CFG_NIVEL_CRITICO_PCT && c->v[CFG_NIVEL_REARME_PCT] < x + 10) return false;
    return true;
}

cfg_res_t cfg_aplicar(cfg_t *c, const char *nombre, bool es_bool, bool b, double num, cfg_id_t *id, double *antes)
{
    if (cfg_es_del_portal(nombre)) return CFG_PORTAL;
    int i = 0;
    while (i < CFG_N && strcmp(nombre, CFG_PARAMS[i].nombre)) i++;
    if (i == CFG_N) return CFG_DESCONOCIDO;
    const cfg_param_t *p = &CFG_PARAMS[i];
    double x;
    if (p->tipo == CFG_BOOL) { if (!es_bool) return CFG_TIPO; x = b ? 1 : 0; }
    else {
        if (es_bool || !isfinite(num)) return CFG_TIPO;
        if (p->tipo == CFG_ENTERO && num != floor(num)) return CFG_TIPO;
        x = num;
    }
    if (!en_rango(c, i, x)) return CFG_RANGO;
    *id = (cfg_id_t)i;
    *antes = c->v[i];
    c->v[i] = x;
    return CFG_OK;
}

int cfg_json(char *buf, size_t cap, const cfg_t *c)
{
    size_t n = 0;
    for (int i = 0; i < CFG_N; i++) {
        const cfg_param_t *p = &CFG_PARAMS[i];
        int k;
        const char *sep = i ? "," : "{";
        if (p->tipo == CFG_BOOL) k = snprintf(buf + n, cap - n, "%s\"%s\":%s", sep, p->nombre, c->v[i] ? "true" : "false");
        else if (p->tipo == CFG_ENTERO) k = snprintf(buf + n, cap - n, "%s\"%s\":%.0f", sep, p->nombre, c->v[i]);
        else k = snprintf(buf + n, cap - n, "%s\"%s\":%g", sep, p->nombre, c->v[i]);
        if (k < 0 || (size_t)k >= cap - n) { if (cap) buf[0] = 0; return -1; }
        n += (size_t)k;
    }
    if (n + 2 > cap) { if (cap) buf[0] = 0; return -1; }
    buf[n++] = '}'; buf[n] = 0;
    return (int)n;
}

void cfg_migrar_v1(cfg_t *c)
{
    c->v[CFG_P_MIN_PSI] = round(c->v[CFG_P_MIN_PSI] * 14.5038 * 2.0) / 2.0;
}

/* Rangos de la versión 2 (unidad anterior a P-07, no galones), solo para validar lo guardado antes de convertirlo */
#define V2_ALERTA_MIN 5
#define V2_ALERTA_MAX 1000
#define V2_DIARIO_MIN 10
#define V2_DIARIO_MAX 2000
#define L_POR_GAL 3.78541

static bool convertir_l(double *v, double lmin, double lmax, int gmin, int gmax)
{
    if (!isfinite(*v) || *v < lmin || *v > lmax) return false;
    double g = round(*v / L_POR_GAL);
    if (g < gmin) g = gmin;
    if (g > gmax) g = gmax;
    *v = g;
    return true;
}

bool cfg_migrar_v2(cfg_t *c)
{
    return convertir_l(&c->v[CFG_CONSUMO_ALERTA_GAL], V2_ALERTA_MIN, V2_ALERTA_MAX,
                       (int)CFG_PARAMS[CFG_CONSUMO_ALERTA_GAL].min, (int)CFG_PARAMS[CFG_CONSUMO_ALERTA_GAL].max)
        && convertir_l(&c->v[CFG_CONSUMO_DIARIO_GAL], V2_DIARIO_MIN, V2_DIARIO_MAX,
                       (int)CFG_PARAMS[CFG_CONSUMO_DIARIO_GAL].min, (int)CFG_PARAMS[CFG_CONSUMO_DIARIO_GAL].max);
}

bool cfg_valido(const cfg_t *c)
{
    for (int i = 0; i < CFG_N; i++) if (!isfinite(c->v[i]) || !en_rango(c, i, c->v[i])) return false;
    return true;
}

bool cfg_cargar(cfg_t *c, int ver, int n, const double *v)
{
    cfg_t t;
    cfg_fabrica(&t);
    if (!v || n < CFG_N_MIN || n > CFG_N || ver < 1 || ver > 3) return false;
    for (int i = 0; i < n; i++) t.v[i] = v[i];
    if (ver == 1) cfg_migrar_v1(&t);                 /* versión 1: p_min en bar */
    if (ver <= 2 && !cfg_migrar_v2(&t)) return false;   /* versiones 1 y 2: consumos en la unidad anterior (P-07 fase 2) */
    if ((n <= CFG_CONSUMO_CORTE_GAL || ver <= 2) && t.v[CFG_CONSUMO_ALERTA_GAL] >= t.v[CFG_CONSUMO_CORTE_GAL])
        t.v[CFG_CONSUMO_CORTE_GAL] = t.v[CFG_CONSUMO_ALERTA_GAL] + 1;
    if (!cfg_valido(&t)) return false;
    *c = t;
    return true;
}
