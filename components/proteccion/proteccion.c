/* L2 proteccion — FSD §5–§9 y §12 sobre los núcleos probados. Núcleo puro. */
#include "proteccion.h"
#include <string.h>

void prot_config_fabrica(prot_config_t *c)
{
    *c = (prot_config_t){
        .t_carrera_max_s = 30, .ejercicio_dias = 35, .ejercicio_hora = 3,   /* P41 */
        .nivel_critico_pct = 10, .nivel_rearme_pct = 30, .intentos_max = 3, .t_rearme_s = 10 * 60,
        .nivel_flotador_pct = 20,                                      /* P39 */
        .rango_transductor_cm = 500, .altura_util_cm = 200,
        .i_marcha_a = 0.5f, .i_seco_a = 0.0f, .p_min_psi = 7.0f, .t_seco_s = 10,
        .ciclado_max = 6, .ciclado_ventana_s = 60 * 60,
        .zumbador_activo = true, .zumbador_min = 5, .casa_cerrada = true,
        .corte_gal = 50, .corte_ventana_s = 120 * 60, .cisterna_gal_por_cm = 0,   /* P58 */
    };
    for (int i = 0; i < PROT_N_SONDAS; i++) c->sonda_activa[i] = true;
}

static cor_cfg_t cor_de(const prot_config_t *c)
{
    return (cor_cfg_t){ c->casa_cerrada, c->corte_gal, c->corte_ventana_s, c->cisterna_gal_por_cm };
}

void prot_iniciar(prot_t *p, const prot_config_t *cfg, const prot_persistente_t *nvs, uint32_t t_s)
{
    memset(p, 0, sizeof *p);
    p->cfg = *cfg;
    val_iniciar(&p->val, nvs->bloqueo_fuga, nvs->cerrada_por, cfg->t_carrera_max_s);
    bom_iniciar(&p->bom, cfg->intentos_max, cfg->nivel_critico_pct);
    p->val.cierre = nvs->cierre;
    p->bom.estado = nvs->bomba;
    p->bom.motivo = nvs->bomba == BOM_CORTADA ? nvs->motivo : BMOT_NINGUNO;
    const cor_cfg_t cc = cor_de(cfg);
    cor_iniciar(&p->corte, &cc, &nvs->consumo, nvs->remoto_dudoso, t_s);
    if (p->corte.bloqueo && p->bom.estado == BOM_PERMITIDA) { p->bom.estado = BOM_CORTADA; p->bom.motivo = BMOT_CONSUMO; }
    p->dudoso = nvs->dudoso;
    if (p->dudoso && p->bom.estado == BOM_PERMITIDA) { p->bom.estado = BOM_CORTADA; p->bom.motivo = BMOT_ORDEN; }
    /* Los instantes de antes del reinicio no se conocen en este reloj: se cuentan como
     * ocurridos ahora, que es lo más conservador (siguen contando 24 h más). */
    for (int i = 0; i < nvs->n_cortes && i < BOM_MAX_CORTES; i++) p->bom.cortes[p->bom.n_cortes++] = t_s;
    p->t_s = t_s;
    p->ultimo_mov_s = t_s;              /* FR-TIME-A5 (P35): sin movimiento, la cuenta empieza en el arranque */
    if (nvs->rearme_reciente) { p->bom.hay_rearme = true; p->bom.rearme_t = t_s; }   /* FR-PER-02 (Q-06) */
    for (int i = 0; i < PROT_N_SONDAS; i++) {
        p->clase[i] = -2;               /* sin lectura todavía */
        if (nvs->bloqueo_fuga || nvs->dudoso) p->retenida[i] = PRET_ARRANQUE;     /* P53: la fuga sigue sin resolver y aún no se sabe cuál fue */
    }
    for (int k = 0; k < ES_N_ADS; k++) p->ads_ok[k] = true;
    p->motor = ES_MOTOR_PARADO;
    p->t_cierre_ms = p->t_apertura_ms = -1;
    p->guardado = prot_persistente(p);
}

void prot_reconfigurar(prot_t *p, const prot_config_t *c)
{
    p->cfg = *c;
    p->val.t_carrera_max_ms = c->t_carrera_max_s * 1000u;
    p->bom.intentos_max = c->intentos_max;
    p->bom.nivel_critico_pct = c->nivel_critico_pct;
    const cor_cfg_t cc = cor_de(c);
    cor_config(&p->corte, &cc, false, p->t_s);
}

bool prot_persistente_sanear(prot_persistente_t *p)
{
    bool cambio = false;
    if ((unsigned)p->cerrada_por > (unsigned)VCP_SONDAS) {
        p->cerrada_por = p->bloqueo_fuga ? VCP_FUGA : VCP_NINGUNO; cambio = true;
    }
    if (p->cierre > VAL_CIERRE_REINTENTOS + 1) { p->cierre = 1; cambio = true; }   /* corrupto: cerrar es el lado seguro */
    if ((unsigned)p->bomba > (unsigned)BOM_BLOQUEADA) {
        p->bomba = BOM_CORTADA; p->motivo = BMOT_ORDEN; cambio = true;
    }
    if ((unsigned)p->motivo > (unsigned)BMOT_ORDEN) {
        p->motivo = p->bomba == BOM_PERMITIDA ? BMOT_NINGUNO : BMOT_ORDEN; cambio = true;
    }
    if (p->n_cortes < 0 || p->n_cortes > BOM_MAX_CORTES) {
        p->n_cortes = p->n_cortes < 0 ? 0 : BOM_MAX_CORTES; cambio = true;
    }
    return cambio;
}

#define CONSUMO_VER 1
void prot_a_nvs(prot_persistente_t *p, prot_consumo_nvs_t *c, prot_remoto_nvs_t *r)
{
    const bool vc = p->cerrada_por == VCP_CONSUMO, bc = p->motivo == BMOT_CONSUMO;
    *c = (prot_consumo_nvs_t){ CONSUMO_VER, p->consumo.bloqueo, (uint8_t)(vc | bc << 1), p->consumo.modo_recibido };
    *r = (prot_remoto_nvs_t){ CONSUMO_VER, p->consumo.solo_persona, p->consumo.remoto };
    if (vc) p->cerrada_por = VCP_ORDEN;
    if (bc) p->motivo = BMOT_ORDEN;
}

void prot_de_nvs(prot_persistente_t *p, const prot_consumo_nvs_t *c, bool c_ok, const prot_remoto_nvs_t *r, bool r_ok)
{
    p->consumo = (cor_marcas_t){ 0 };
    p->remoto_dudoso = false;
    if (!c) return;
    c_ok = c_ok && c->ver == CONSUMO_VER && c->bloqueo <= 1 && c->cruce <= 3 && c->modo <= 1;
    r_ok = r && r_ok && r->ver == CONSUMO_VER && r->solo_persona <= 1 && r->remoto <= 1;
    p->consumo.bloqueo = !c_ok || c->bloqueo;
    p->consumo.modo_recibido = c_ok && c->modo;
    p->consumo.solo_persona = r_ok && r->solo_persona;
    p->consumo.remoto = !r_ok || r->remoto;
    p->remoto_dudoso = !r_ok || !c_ok;
    if (c_ok && (c->cruce & 1) && p->cerrada_por == VCP_ORDEN) p->cerrada_por = VCP_CONSUMO;
    if (c_ok && (c->cruce & 2) && p->bomba == BOM_CORTADA && p->motivo == BMOT_ORDEN) p->motivo = BMOT_CONSUMO;
}

const char *prot_arranque_nvs(prot_persistente_t *p, prot_nvs_t e)
{
    if (e == PNVS_OK) return p->dudoso ? "ilegible" : NULL;      /* la bomba la corta prot_iniciar */
    p->bomba = BOM_CORTADA;
    p->motivo = BMOT_ORDEN;
    return e == PNVS_BORRADA ? "borrada" : "init";
}

bool prot_nvs_escritura_fallida(bool *ya)
{
    if (*ya) return false;
    *ya = true;
    return true;
}

prot_persistente_t prot_persistente(const prot_t *p)
{
    return (prot_persistente_t){ p->val.bloqueo_fuga, p->val.cerrada_por, p->bom.estado,
                                 p->bom.estado == BOM_CORTADA ? p->bom.motivo : BMOT_NINGUNO, p->bom.n_cortes,
                                 bom_rearme_reciente(&p->bom, p->t_s), p->val.cierre, cor_marcas(&p->corte), false, p->dudoso };
}

bool prot_sonda_mojada(const prot_t *p)
{
    for (int i = 0; i < PROT_N_SONDAS; i++) if (p->cfg.sonda_activa[i] && (p->mojada[i] || p->retenida[i])) return true;
    return false;
}

bool prot_ota_ocupado(const prot_t *p)
{
    return p->val.estado == VAL_CERRANDO || p->val.estado == VAL_ABRIENDO || prot_sonda_mojada(p);
}

bool prot_g_bateria(const prot_t *p) { return p->bateria_conocida && ene_cierre(p->bateria, p->red_presente); }

bool prot_g_ciego(const prot_t *p)
{
    if (!p->cfg.casa_cerrada) return false;
    if (p->vref_falla) return true;
    int n = 0;
    for (int i = 0; i < PROT_N_SONDAS; i++) if (p->cfg.sonda_activa[i] && p->falla_avisada[i]) n++;
    return n >= PROT_CIEGO_MIN_SONDAS;
}

static void emitir(prot_salida_t *s, prot_ev_tipo_t t, int a, int b, int c, int d)
{
    if (s->n_ev < PROT_MAX_EVENTOS) s->ev[s->n_ev++] = (prot_evento_t){ t, a, b, c, d };
    else s->n_ev_perdidos++;
}

static void rechazo(prot_t *p, uint32_t t_ms) { p->rechazo_hasta_ms = t_ms + 2000u; }

static val_accion_t aplicar_val(prot_t *p, const prot_entrada_t *e, val_evento_t ev, prot_salida_t *s)
{
    val_estado_t desde = p->val.estado;
    val_entrada_t ve = { ev, p->finales, !prot_sonda_mojada(p), e->t_ms, prot_g_ciego(p), prot_g_bateria(p), p->corte.bloqueo, p->dudoso };
    val_accion_t a = val_evento(&p->val, &ve);
    if (a.fila == 0) return a;
    emitir(s, PEV_VAL, a.fila, desde, p->val.estado, ev);
    if (a.motor == VMOT_CERRAR) p->motor = ES_MOTOR_CERRAR;
    else if (a.motor == VMOT_ABRIR) p->motor = ES_MOTOR_ABRIR;
    else if (a.motor == VMOT_PARAR) p->motor = ES_MOTOR_PARADO;
    if (a.evento == VPUB_FALLA_VALVULA) emitir(s, PEV_FALLA_VALVULA, 0, 0, 0, 0);
    if (a.evento == VPUB_MOVIMIENTO_MANUAL) emitir(s, PEV_MOVIMIENTO_MANUAL, 0, 0, 0, 0);
    if (a.patron_rechazo) {
        rechazo(p, e->t_ms);
        emitir(s, PEV_RECHAZO, a.rechazo == VRECH_SONDAS_EN_FALLA ? 3 : a.rechazo == VRECH_BATERIA_CRITICA ? 5
                               : a.rechazo == VRECH_ESTADO ? 6 : a.rechazo == VRECH_CONSUMO ? 7 : 1, 0, 0, 0);
    }
    if (a.fila == 6 || a.fila == 12) p->ultimo_mov_s = e->t_s;          /* movimiento completo (FR-TIME-A5) */
    if (a.fila == 14 || a.fila == 30) p->pospuesto = false;             /* ejercicio completado (FR-EJE-04) */
    if (a.fila == 6) p->t_cierre_ms = (int32_t)a.t_carrera_ms;          /* valvula/state */
    if (a.fila == 12) p->t_apertura_ms = (int32_t)a.t_carrera_ms;
    return a;
}

static bom_accion_t aplicar_bom(prot_t *p, const prot_entrada_t *e, bom_evento_t ev, prot_salida_t *s)
{
    bom_estado_t desde = p->bom.estado;
    bom_entrada_t be = { ev, p->flotador_agua, p->nivel_valido, p->nivel_pct, e->t_s, p->corte.bloqueo, p->dudoso };
    bom_accion_t a = bom_evento(&p->bom, &be);
    if (a.fila == 0) return a;
    emitir(s, PEV_BOM, a.fila, desde, p->bom.estado, ev);
    if (a.evento_bloqueada) emitir(s, PEV_BOMBA_BLOQUEADA, 0, 0, 0, 0);
    if (a.rechazo != BRECH_NINGUNO && ev == BEV_PULSACION) {     /* patrón de rechazo (§8): B08, B16, B19, B20 */
        rechazo(p, e->t_ms);
        emitir(s, PEV_RECHAZO, a.rechazo == BRECH_NIVEL_BAJO ? 4 : a.rechazo == BRECH_CONSUMO ? 7 : a.rechazo == BRECH_ESTADO ? 6 : 2, 0, 0, 0);
    }
    return a;
}

/* P59: ¿sale el evento de esta falla en este ciclo? La primera, al instante. Si vuelve antes de 60 s seguidos sin falla se calla,
 * salvo que esa vez se quede 60 s seguidos. Solo decide el aviso: nadie más lee este estado. */
static bool avisar(prot_aviso_t *a, bool falla, uint32_t t_ms)
{
    if (!falla) {
        a->activa = false;
        if (a->dicha && t_ms - a->vista_ms >= PROT_AVISO_REARME_MS) a->dicha = false;
        return false;
    }
    bool sale = false;
    if (!a->activa) {
        a->activa = true;
        a->desde_ms = t_ms;
        a->callada = a->dicha;
        sale = !a->dicha;
    } else if (a->callada && t_ms - a->desde_ms >= PROT_AVISO_REARME_MS) {
        a->callada = false;
        sale = true;
    }
    a->dicha = true;
    a->vista_ms = t_ms;
    return sale;
}

static bool clase_falla(int c) { return c == -1 || c == SON_ABIERTA || c == SON_CORTO || c == SON_INDETERMINADA; }

/* A-22: una lectura para `visibilidad`. `falla`: declarada con la regla de su evento; `bien`: esta lectura es buena */
static void vis_lectura(prot_vis_t *v, bool falla, bool bien, uint32_t t_ms)
{
    if (!bien) v->contando = false;
    else if (!v->contando || t_ms - v->ultima_ms > PROT_VIS_HUECO_MS) { v->contando = true; v->desde_ms = t_ms; }
    v->ultima_ms = t_ms;
    if (falla) v->estado = PVIS_FALLA;
    else if (v->contando && t_ms - v->desde_ms >= PROT_VIS_OK_MS) v->estado = PVIS_OK;
}

static void medidas(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    for (int k = 0; k < ES_N_ADS; k++) {                      /* FR-IO-06 */
        if (avisar(&p->av_adc[k], !e->ads_ok[k], e->t_ms)) emitir(s, PEV_FALLA_ADC, k, 0, 0, 0);
        p->ads_ok[k] = e->ads_ok[k];
    }
    /* Referencia de los lazos: A3 del 0x4A o la nominal (FSD 0.6.0) */
    bool nominal;
    p->vref = es_vref(p->ads_ok[2], e->v_ref, &nominal);
    if (nominal != p->vref_nominal) {
        emitir(s, PEV_VREF, nominal, 0, 0, 0);
        p->vref_nominal_desde_ms = e->t_ms;
    }
    p->vref_nominal = nominal;
    /* FR-SON-04: la referencia en falla 5 s seguidos es el evento falla_vref (una vez por episodio, P59) */
    if (nominal && !p->vref_falla && e->t_ms - p->vref_nominal_desde_ms >= PROT_FALLA_VREF_MS) {
        p->vref_falla = true;
    } else if (!nominal && p->vref_falla) {
        p->vref_falla = false;
        emitir(s, PEV_FALLA_VREF, 0, 0, 0, 0);
    }
    if (avisar(&p->av_vref, p->vref_falla, e->t_ms)) emitir(s, PEV_FALLA_VREF, 1, 0, 0, 0);
    bool nueva = p->ads_ok[2] && !e->ads_repetida[2];         /* P49: una lectura perdida no es buena: la cuenta empieza de nuevo */
    vis_lectura(&p->vis_vref, p->vref_falla, !nominal && nueva, e->t_ms);
    vis_lectura(&p->vis_lector, !p->ads_ok[2], nueva, e->t_ms);   /* 0x4A: nivel, presión y referencia */
    /* Sondas: clase (FR-SON-01) y falla (FR-SON-02); las inactivas no cuentan (FR-SON-03) */
    for (int i = 0; i < PROT_N_SONDAS; i++) {
        if (!p->cfg.sonda_activa[i]) {
            p->mojada[i] = p->confirmada[i] = p->en_falla[i] = p->falla_avisada[i] = false;
            p->av_sonda[i] = (prot_aviso_t){ 0 };
            p->fug[i].seguidas = 0;
            p->fuga_dicha[i] = false;
            continue;                                          /* `sonda_activa` solo cambia al arrancar (portal) */
        }
        int c = p->ads_ok[i / 4] ? (int)son_clasificar(es_sonda_fraccion(e->v_sonda[i], p->vref)) : -1;
        if (c != p->clase[i]) emitir(s, PEV_SON, i + 1, c, 0, 0);
        p->clase[i] = c;
        /* P53: el ADS cae con la sonda mojada, o caído da una lectura mojada → no se abre hasta que vuelva y la lea seca */
        if (c != -1) {
            if (p->retenida[i] == PRET_ARRANQUE || c == SON_SECA) p->retenida[i] = PRET_NO;
        } else if (p->mojada[i] || (e->ads_fresca[i / 4] && son_clasificar(es_sonda_fraccion(e->v_sonda[i], p->vref)) == SON_MOJADA))
            p->retenida[i] = PRET_MOJADA;
        p->mojada[i] = c == SON_MOJADA;                         /* P13: con el cable en falla cuenta como no mojada */
        if (clase_falla(c)) {
            if (!p->en_falla[i]) { p->en_falla[i] = true; p->falla_desde_ms[i] = e->t_ms; }
            uint32_t umbral = c == -1 ? 0u : PROT_FALLA_SONDA_MS;   /* ADS caído: ya (FR-IO-06, ≤ 2 s) */
            if (e->t_ms - p->falla_desde_ms[i] >= umbral) p->falla_avisada[i] = true;   /* g_ciego y el LED la siguen sin retraso */
        } else {
            p->en_falla[i] = p->falla_avisada[i] = false;
        }
        if (avisar(&p->av_sonda[i], p->falla_avisada[i], e->t_ms)) emitir(s, PEV_FALLA_SONDA, i + 1, c, 0, 0);
    }
    for (int k = 0; k < 2; k++) {
        if (p->ads_ok[k] || e->ads_fresca[k]) p->buena_ms[k] = e->t_ms;
        else if (e->t_ms - p->buena_ms[k] >= PROT_FUGA_OLVIDO_MS) {
            for (int i = k * 4; i < k * 4 + 4; i++)
                if (p->fuga_dicha[i]) { p->fuga_dicha[i] = false; p->fug[i].seguidas = 0; }   /* la otra fuga también pide 4 muestras */
        }
    }
    for (int i = 0; i < PROT_N_SONDAS; i++) {                  /* FR-FUG-01 → V04/V17/V18/V20/V21 */
        if (!p->cfg.sonda_activa[i]) continue;
        bool conf = false, moja = p->mojada[i];
        /* P52: con el ADS caído, una lectura buena cuenta para la fuga; un ciclo sin lectura no suma ni borra la cuenta */
        if (!p->ads_ok[i / 4]) moja = son_clasificar(es_sonda_fraccion(e->v_sonda[i], p->vref)) == SON_MOJADA;
        if (p->ads_ok[i / 4] || e->ads_fresca[i / 4]) {
            conf = fug_muestra(&p->fug[i], moja);
            if (!moja) p->fuga_dicha[i] = false;
        }
        /* La misma fuga, otra vez confirmada porque el ADS va y viene, no repite el evento ni otro intento del motor (V20) */
        if (conf && !p->confirmada[i] && !(p->fuga_dicha[i] && p->val.bloqueo_fuga)) {
            emitir(s, PEV_FUGA, i + 1, 0, 0, 0);
            p->confirmada[i] = p->fuga_dicha[i] = true;
            aplicar_val(p, e, VEV_FUGA, s);
        }
        p->confirmada[i] = conf;
    }
    /* Nivel, presión y batería (FR-NIV-01/02, FR-PRE-01, FR-ENE-02) */
    bool ok = p->ads_ok[2];
    /* FR-NIV-02 (P40): la validez cambia tras 3 lecturas seguidas en el otro sentido; con 1 o 2
     * sueltas se conservan el nivel y la validez anteriores (regla 7.2 del propietario) */
    float cm, pct;
    bool v = ok && bom_nivel(es_nivel_ma(e->v_nivel), p->cfg.rango_transductor_cm, p->cfg.altura_util_cm, &cm, &pct);
    if (e->ads_repetida[2]) {                                  /* P49: repetida, no es otra lectura: no cuenta ni a favor ni en contra */
    } else if (!p->niv_conocido) {                             /* arranque: no válido hasta 3 iguales */
        if (p->niv_seguidas && v != p->niv_cand) p->niv_seguidas = 0;
        p->niv_cand = v;
        if (++p->niv_seguidas >= PROT_NIVEL_LECTURAS) { p->nivel_valido = v; p->niv_conocido = true; p->niv_seguidas = 0; }
    } else if (v == p->nivel_valido) p->niv_seguidas = 0;
    else if (++p->niv_seguidas >= PROT_NIVEL_LECTURAS) { p->nivel_valido = v; p->niv_seguidas = 0; }
    if (v && p->nivel_valido && p->niv_seguidas == 0) { p->nivel_cm = cm; p->nivel_pct = pct; }
    p->presion_valida = ok && bom_presion(es_presion_sensor_v(e->v_presion), &p->presion_psi);
    if (ok) {
        p->vbat = es_vbat_v(e->v_bat);
        ene_estado_t n = ene_clasificar(p->bateria_conocida ? p->bateria : ENE_OK, p->vbat);
        if (n != p->bateria || !p->bateria_conocida) {
            if (p->bateria_conocida || n != ENE_OK) emitir(s, PEV_BATERIA, n, 0, 0, 0);
            p->bateria = n;
            p->bateria_conocida = true;
        }
    }
    /* FR-BOM-10: flotador sin agua 10 min con el transductor válido y nivel suficiente → en falla */
    bool cond = p->nivel_valido && p->nivel_pct >= (float)p->cfg.nivel_rearme_pct && !p->flotador_real;
    if (p->flotador_falla && (p->flotador_real || !p->nivel_valido)) {
        p->flotador_falla = false;
        emitir(s, PEV_FLOTADOR_FALLA, 0, 0, 0, 0);
    }
    if (!cond) p->flot_en_curso = false;
    else if (!p->flot_en_curso) { p->flot_en_curso = true; p->flot_desde_s = e->t_s; }
    bool declarar = cond && !p->flotador_falla && e->t_s - p->flot_desde_s >= PROT_FLOTADOR_FALLA_S;
    if (declarar) { p->flotador_falla = true; emitir(s, PEV_FLOTADOR_FALLA, 1, 0, 0, 0); }
    p->flotador_agua = p->flotador_real || p->flotador_falla;
    /* FR-BOM-11 (P39): flotador «con agua» 10 min con el transductor válido muy por debajo de su
     * punto de conmutación → flotador pegado. Solo avisa: no toca el permiso.
     * Se usa el flotador leído (flotador_real), nunca el sustituido de FR-BOM-10. La cuenta empieza
     * por debajo de nivel_flotador_pct − 10 y sigue mientras el nivel no llegue a nivel_flotador_pct. */
    bool sigue = p->nivel_valido && p->flotador_real && p->nivel_pct < (float)p->cfg.nivel_flotador_pct;
    bool empieza = sigue && p->nivel_pct < (float)(p->cfg.nivel_flotador_pct - PROT_FLOTADOR_MARGEN_PCT);
    if (p->flotador_pegado && !sigue) {
        p->flotador_pegado = false;
        emitir(s, PEV_FLOTADOR_PEGADO, 0, 0, 0, 0);
    }
    bool peg = sigue && (p->peg_en_curso || empieza);
    if (!peg) p->peg_en_curso = false;
    else if (!p->peg_en_curso) { p->peg_en_curso = true; p->peg_desde_s = e->t_s; }
    if (peg && !p->flotador_pegado && e->t_s - p->peg_desde_s >= PROT_FLOTADOR_PEGADO_S) {
        p->flotador_pegado = true;
        emitir(s, PEV_FLOTADOR_PEGADO, 1, 0, 0, 0);
    }
    /* el plazo de B05 cuenta desde la declaración (FR-BOM-10, Q-04): antes el flotador estaba «sin agua» */
    aplicar_bom(p, e, BEV_NIVEL, s);                           /* B03 */
    if (rea_tick(&p->rearme, e->t_s, p->nivel_valido, p->nivel_pct, p->flotador_agua,
                 p->cfg.nivel_rearme_pct, p->cfg.t_rearme_s))
        aplicar_bom(p, e, BEV_REARME_CUMPLIDO, s);             /* B05/B06 */
    if (p->bateria_conocida && ene_cierre(p->bateria, p->red_presente)) aplicar_val(p, e, VEV_BATERIA_CIERRE, s);
    bool ciego = prot_g_ciego(p);
    p->ciego_activo = ciego;
    if (ciego) {                                                /* FR-SON-06: un evento por episodio, haya o no cierre */
        p->ciego_visto_ms = e->t_ms;
        if (!p->ciego_avisado) { p->ciego_avisado = true; emitir(s, PEV_CIEGO, 1, 0, 0, 0); }
    } else if (p->ciego_avisado && e->t_ms - p->ciego_visto_ms >= PROT_CIEGO_REARME_MS) {
        p->ciego_avisado = false;                               /* F12: un g_ciego que va y viene es un solo episodio */
        emitir(s, PEV_CIEGO, 0, 0, 0, 0);
    }
    if (ciego) aplicar_val(p, e, VEV_CIEGO, s);                 /* V24, FR-SON-05: de nivel */
    if (ok && ene_reapertura(&p->reap, e->t_s, p->red_presente, p->vbat)) aplicar_val(p, e, VEV_BATERIA_REAPERTURA, s);
    val_episodios(&p->val, prot_g_bateria(p), prot_g_ciego(p));  /* S-05 */
    if (p->val.estado == VAL_CERRADA && p->val.cerrada_por == VCP_EJERCICIO) {
        aplicar_val(p, e, VEV_FINALES, s);                     /* V14/V27/V29: final «cerrada» confirmado */
        aplicar_val(p, e, VEV_CICLO, s);                       /* V30, de nivel (Q-12) */
    }
    if (e->hora_valida) {                                      /* FR-EJE-01 */
        eje_entrada_t je = { true, e->hora_local, e->t_s, p->ultimo_mov_s, p->cfg.ejercicio_dias,
                             p->cfg.ejercicio_hora, !prot_sonda_mojada(p), p->val.bloqueo_fuga };
        if (eje_vencido(&je)) aplicar_val(p, e, VEV_EJERCICIO, s);
    }
}

static void corriente(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    p->i_rms = e->i_rms;
    float psi = p->presion_valida ? p->presion_psi : 1e9f;     /* sin presión válida no se declara seco */
    if (sec_muestra(&p->seco, e->t_ms, e->i_rms, psi, p->cfg.i_marcha_a, p->cfg.i_seco_a, p->cfg.p_min_psi, p->cfg.t_seco_s))
        aplicar_bom(p, e, BEV_SECO, s);                        /* B01 */
    bool m = e->i_rms >= p->cfg.i_marcha_a;                    /* P7: arranque = ≥ i_marcha 2 s tras ≥ 2 s por debajo */
    if (m != p->marcha_cand) { p->marcha_cand = m; p->marcha_cambio_ms = e->t_ms; }
    if (p->marcha_cand != p->marcha && e->t_ms - p->marcha_cambio_ms >= 2000u) {
        p->marcha = p->marcha_cand;
        int n;
        if (p->marcha && cic_arranque(&p->cic, e->t_s, p->cfg.ciclado_ventana_s, p->cfg.ciclado_max, &n))
            emitir(s, PEV_CICLADO, n, p->val.estado == VAL_ABIERTA, 0, 0);   /* FR-CIC-02 */
    }
}

static void salidas(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    es_puente(p->motor, &s->in1, &s->in2);
    s->rele = bom_rele(&p->bom);
    bool fuga = false, sonda_falla = false;
    for (int i = 0; i < PROT_N_SONDAS; i++) {
        fuga |= p->confirmada[i] || (p->fuga_dicha[i] && !p->ads_ok[i / 4]);   /* P52: la alarma no se corta ni empieza de nuevo entre lecturas */
        sonda_falla |= p->falla_avisada[i];
    }
    sonda_falla |= p->vref_falla;                               /* §8.2 prioridad 2 (FR-SON-04) */
    if (fuga && !p->fuga_activa) { p->fuga_desde_ms = e->t_ms; p->silenciado = false; }
    p->fuga_activa = fuga;
    loc_entrada_t le = { fuga, p->val.estado == VAL_FALLA, p->bom.estado == BOM_BLOQUEADA, sonda_falla,
                         p->bateria_conocida && p->bateria == ENE_CRITICA, p->val.estado == VAL_CERRADA,
                         p->bom.estado == BOM_CORTADA, !e->conectado, e->nvs_falla };
    loc_patron_t pt = loc_patron(&le);
    if (pt.prioridad == 2 && p->prio_anterior != 2) p->prio2_desde_ms = e->t_ms;
    p->prio_anterior = pt.prioridad;
    const uint32_t t = e->t_ms;
    s->led_verde = pt.led == LED_VERDE_FIJO || (pt.led == LED_VERDE_1HZ && es_onda_hz(t, 1000));
    s->led_rojo = pt.led == LED_ROJO_FIJO || (pt.led == LED_ROJO_1HZ && es_onda_hz(t, 1000)) ||
                  (pt.led == LED_ROJO_025HZ && es_onda_hz(t, 4000));
    bool z = false;
    if (pt.zumbador == ZUM_1HZ) z = !p->silenciado && t - p->fuga_desde_ms < p->cfg.zumbador_min * 60000u && es_onda_hz(t, 1000);
    else if (pt.zumbador == ZUM_3_PITIDOS_10MIN) z = es_onda_3_pitidos(t, p->prio2_desde_ms);
    int32_t queda = (int32_t)(p->rechazo_hasta_ms - t);
    if (queda > 0) {                                           /* pulsación larga rechazada: 2 s a 5 Hz y un pitido largo */
        s->led_verde = false;
        s->led_rojo = es_onda_hz(t, 200);
        z = queda > 1000;
    }
    s->zumbador = z && p->cfg.zumbador_activo;                 /* FR-LOC-05 */
}

static const char *val_rechazo_nombre(val_rechazo_t r)
{
    switch (r) {
    case VRECH_FUGA_ACTIVA: return "fuga_activa";
    case VRECH_OCUPADO: return "ocupado";
    case VRECH_SONDAS_EN_FALLA: return "sondas_en_falla";
    case VRECH_BATERIA_CRITICA: return "bateria_critica";
    case VRECH_ESTADO: return "estado";
    case VRECH_CONSUMO: return "consumo";
    default: return NULL;
    }
}

static const char *bom_rechazo_nombre(bom_rechazo_t r)
{
    return r == BRECH_SIN_AGUA ? "sin_agua" : r == BRECH_NIVEL_BAJO ? "nivel_bajo" : r == BRECH_BLOQUEADA ? "bloqueada" : r == BRECH_CONSUMO ? "consumo" :
           r == BRECH_ESTADO ? "estado" : NULL;
}

/* FR-ORD-01: aplica la orden del paso y deja la respuesta en la salida */
static void orden(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    s->hay_resp = true;
    if (e->orden == PORD_REARMAR_CONSUMO) {                              /* FR-MED-15: borra la marca y no mueve nada */
        s->resp_medidor = true;
        if (p->dudoso) { s->resp_rechazo = "estado"; return; }           /* a distancia no se quita ningún bloqueo */
        cor_rearme_t r = cor_remoto_puede(&p->corte);
        if (r == CREA_OK && e->rearme_guardado) { cor_rearmar_remoto(&p->corte, e->t_s); emitir(s, PEV_REARME_CONSUMO, 0, 0, 0, 0); }
        else s->resp_rechazo = r == CREA_ESTADO ? "estado" : r == CREA_CONSUMO ? "consumo" : "ocupado";
        return;
    }
    s->resp_bomba = e->orden >= PORD_CORTAR;
    if (e->orden == PORD_POSPONER) {                                    /* FR-EJE-04 (R-11) */
        if (p->pospuesto) { s->resp_fila = 0; s->resp_rechazo = "estado"; return; }
        p->pospuesto = true;
        p->ultimo_mov_s = e->t_s;                                       /* la cuenta vuelve a empezar (FR-TIME-A5) */
        s->resp_fila = 13;                                              /* ref. de la cuenta de V13 */
        return;
    }
    if (!s->resp_bomba) {
        static const val_evento_t EV[] = { [PORD_CERRAR] = VEV_CERRAR, [PORD_ABRIR] = VEV_ABRIR, [PORD_EJERCICIO] = VEV_EJERCICIO };
        val_accion_t a = aplicar_val(p, e, EV[e->orden], s);
        s->resp_fila = a.fila;
        s->resp_rechazo = val_rechazo_nombre(a.rechazo);
        return;
    }
    static const bom_evento_t EB[] = { [PORD_CORTAR] = BEV_CORTAR, [PORD_PERMITIR] = BEV_PERMITIR, [PORD_REARMAR] = BEV_REARMAR };
    bom_accion_t a = aplicar_bom(p, e, EB[e->orden], s);
    s->resp_fila = a.fila;
    s->resp_rechazo = bom_rechazo_nombre(a.rechazo);
}

/* P54, FR-IO-08: sin medidas nuevas PROT_SIN_MEDIDAS_MS, los tres ADS cuentan como caídos (lado seguro) hasta
 * PROT_MEDIDAS_VUELVEN entregas seguidas. El tiempo se suma por pasos, con tope: si se paró el nodo entero, no es
 * la tarea de medidas (de eso se encarga el watchdog). */
static void vigilar_medidas(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    uint32_t dt = e->t_ms - p->med_previo_ms;
    p->med_previo_ms = e->t_ms;
    if (e->hay_medidas) {
        p->med_falta_ms = 0;
        if (!p->sin_medidas || ++p->med_vueltas >= PROT_MEDIDAS_VUELVEN) {
            p->sin_medidas = false;
            medidas(p, e, s);
            return;
        }
    } else {
        if (p->med_falta_ms < PROT_SIN_MEDIDAS_MS) p->med_falta_ms += dt < PROT_PASO_TOPE_MS ? dt : PROT_PASO_TOPE_MS;
        if (p->med_falta_ms >= PROT_SIN_MEDIDAS_MS) {
            p->med_vueltas = 0;
            p->sin_medidas = true;
        }
        if (!p->sin_medidas) return;
    }
    prot_entrada_t f = *e;                                     /* lo que llegue fresco aún cuenta para la fuga (P52) y para P53 */
    for (int k = 0; k < ES_N_ADS; k++) {
        f.ads_ok[k] = f.ads_repetida[k] = false;
        f.ads_fresca[k] = e->hay_medidas && e->ads_fresca[k];
    }
    medidas(p, &f, s);
}

/* §6.8: después de las medidas, para que una fuga del mismo paso vaya antes (FR-MED-20) */
static void consumo(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    const cor_entrada_t ce = { e->t_s, e->consumo_gal, e->consumo_permitido, p->nivel_valido, p->nivel_cm };
    cor_accion_t a = cor_paso(&p->corte, &ce);
    if (!a.cortar && !a.solo_aviso) return;
    if (a.cortar) {                                             /* FR-MED-11: la marca ya está puesta */
        aplicar_val(p, e, VEV_CONSUMO, s);                      /* V33–V35 */
        aplicar_bom(p, e, BEV_CONSUMO, s);                      /* B17/B18 */
    }
    emitir(s, PEV_CONSUMO, a.cortar, (int)(a.gal * 10.0 + 0.5), a.ventana_min, a.por_nivel);
}

void prot_paso(prot_t *p, const prot_entrada_t *e, prot_salida_t *s)
{
    s->n_ev = 0;
    s->n_ev_perdidos = 0;
    s->persistir = false;
    s->persistir_antes = false;
    s->hay_resp = false; s->resp_bomba = s->resp_medidor = false; s->resp_fila = 0; s->resp_rechazo = NULL;
    p->t_s = e->t_s;
    if (e->modo_recibido) p->corte.modo_recibido = true;        /* FR-MED-17 */
    if (e->casa_cerro) { const cor_cfg_t cc = p->corte.cfg; cor_config(&p->corte, &cc, true, e->t_s); }
    /* Entradas digitales con antirrebote (FR-IO-05) */
    bool fa = es_antirrebote(&p->ar_abierta, e->t_ms, e->fin_abierta);
    bool fc = es_antirrebote(&p->ar_cerrada, e->t_ms, e->fin_cerrada);
    p->flotador_real = es_antirrebote(&p->ar_flotador, e->t_ms, e->flotador_agua);
    p->flotador_agua = p->flotador_real || p->flotador_falla;   /* FR-BOM-10 */
    p->red_presente = es_antirrebote(&p->ar_red, e->t_ms, e->red_presente);
    bool bt = es_antirrebote(&p->ar_boton, e->t_ms, e->boton);
    uint8_t f = (fa ? VFIN_ABIERTA : 0) | (fc ? VFIN_CERRADA : 0);
    if (!p->t0_fijado) { p->t0_fijado = true; p->t0_ms = e->t_ms; }
    if (!p->arrancado) {
        if (e->t_ms - p->t0_ms < ES_ANTIRREBOTE_MS) { salidas(p, e, s); return; }   /* motor parado; relé según NVS */
        p->finales = f;
        p->arrancado = true;
        aplicar_val(p, e, VEV_FINALES, s);                      /* V01–V03b, sin mover el motor (FR-VAL-06) */
    } else if (f != p->finales) {
        p->finales = f;
        aplicar_val(p, e, VEV_FINALES, s);                      /* V06/V12/V15 */
    }
    if (!p->flotador_agua) aplicar_bom(p, e, BEV_FLOTADOR_SIN_AGUA, s);   /* B02 (FR-BOM-04) */
    es_boton_ev_t b = es_boton(&p->boton, e->t_ms, bt);
    if (b == ES_BOTON_CORTA) p->silenciado = true;              /* FR-LOC-02 */
    if (b == ES_BOTON_PORTAL && p->arrancado &&                 /* FR-LOC-06: ignorada con el motor en marcha */
        p->val.estado != VAL_CERRANDO && p->val.estado != VAL_ABRIENDO)
        emitir(s, PEV_PORTAL, 0, 0, 0, 0);
    if (b == ES_BOTON_LARGA) {                                  /* FR-LOC-03: V10/V11 y B07/B08/B16 */
        if (p->arrancado && !prot_sonda_mojada(p) && !prot_g_ciego(p) && !prot_g_bateria(p)) {
            if (cor_rearmar_persona(&p->corte, e->t_s)) emitir(s, PEV_REARME_CONSUMO, 1, 0, 0, 0);     /* FR-MED-15 */
            if (p->dudoso) { p->dudoso = false; emitir(s, PEV_CONFIRMADO, 0, 0, 0, 0); }
        }
        aplicar_val(p, e, VEV_PULSACION_LARGA, s);
        aplicar_bom(p, e, BEV_PULSACION, s);
    }
    if (e->orden != PORD_NINGUNA && p->arrancado) orden(p, e, s);    /* FR-ORD-01 */
    vigilar_medidas(p, e, s);
    if (e->hay_corriente) corriente(p, e, s);
    consumo(p, e, s);
    aplicar_val(p, e, VEV_TICK, s);                             /* V07 */
    if (p->arrancado) {                                         /* A11: al arrancar y en cada cambio */
        int cp = p->val.cerrada_por, bl = p->val.bloqueo_fuga, n = bom_intentos_24h(&p->bom, e->t_s);
        if (!p->est_hecho || cp != p->est_cp || bl != p->est_bl || n != p->est_n) {
            p->est_hecho = true; p->est_cp = cp; p->est_bl = bl; p->est_n = n;
            emitir(s, PEV_ESTADO, cp, bl, n, 0);
        }
    }
    salidas(p, e, s);
    prot_persistente_t ahora = prot_persistente(p);             /* FR-PER-01: solo en los cambios */
    const prot_persistente_t *g = &p->guardado;
    if (ahora.bloqueo_fuga != g->bloqueo_fuga || ahora.cerrada_por != g->cerrada_por || ahora.bomba != g->bomba ||
        ahora.motivo != g->motivo || ahora.n_cortes != g->n_cortes || ahora.rearme_reciente != g->rearme_reciente || ahora.cierre != g->cierre || ahora.dudoso != g->dudoso ||
        ahora.consumo.bloqueo != g->consumo.bloqueo || ahora.consumo.solo_persona != g->consumo.solo_persona ||
        ahora.consumo.remoto != g->consumo.remoto || ahora.consumo.modo_recibido != g->consumo.modo_recibido) {
        s->persistir_antes = (ahora.cierre > 0 && ahora.cierre != g->cierre) ||   /* todo cierre nuevo o retomado */
                             (ahora.consumo.bloqueo && !g->consumo.bloqueo);      /* y la marca del corte (FR-MED-11) */
        p->guardado = ahora; s->persistir = true;
    }
}
