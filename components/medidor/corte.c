/* L2 medidor — corte por consumo anormal (A-38, FSD §6.8). Núcleo puro. */
#include "corte.h"
#include <math.h>
#include <string.h>

#define SIN_CM INT16_MIN
#define NO_HAY UINT32_MAX
#define EPS_GAL 1e-3                    /* la suma de pulsos de 0,1 gal no es exacta: 50,00001 no es «más de 50» */

const char *cor_nombre_estado(cor_estado_t e)
{
    static const char *const N[] = { "sin_modo", "casa_abierta", "sin_factor", "rearme_en_persona", "activo" };
    return (unsigned)e <= COR_ACTIVO ? N[e] : "?";
}

static uint32_t largo_tramo(const corte_t *c)
{
    uint32_t d = c->cfg.ventana_s / COR_TRAMOS;
    return d ? d : 1u;
}

/* Todo tramo entra por aquí: con la lista llena, los dos más viejos se juntan */
static void nuevo_tramo(corte_t *c, uint32_t t_s)
{
    if (c->n == COR_CAP) {
        c->tr[1].gal += c->tr[0].gal;
        memmove(&c->tr[0], &c->tr[1], (size_t)(c->n - 1) * sizeof c->tr[0]);
        c->n--;
    }
    c->tr[c->n++] = (cor_tramo_t){ .t_s = t_s, .cm = c->cm, .hay_cm = c->hay_cm };
}

/* La cuenta empieza de cero en t_s */
static void a_cero(corte_t *c, uint32_t t_s)
{
    c->n = 0;
    nuevo_tramo(c, t_s);
    c->episodio = false;
    c->ya = c->cambio = true;
}

static void fin_gracia(corte_t *c)
{
    if (c->gracia) c->reloj_ya = true;                   /* si no se guarda, un reinicio las daría otra vez */
    c->gracia = false;
}

void cor_iniciar(corte_t *c, const cor_cfg_t *cfg, const cor_marcas_t *m, bool remoto_dudoso, uint32_t t_s)
{
    memset(c, 0, sizeof *c);
    c->cfg = *cfg;
    c->bloqueo = m->bloqueo;
    c->solo_persona = m->bloqueo && (m->solo_persona || remoto_dudoso);
    c->modo_recibido = m->modo_recibido;
    c->hay_remoto = m->remoto;          /* no se sabe cuánto hace: cuenta como hecho ahora (el plazo solo se alarga) */
    c->remoto_s = c->valido_s = t_s;
    nuevo_tramo(c, t_s);
}

cor_marcas_t cor_marcas(const corte_t *c)
{
    return (cor_marcas_t){ c->bloqueo, c->solo_persona, c->hay_remoto, c->modo_recibido };
}

void cor_config(corte_t *c, const cor_cfg_t *cfg, bool cerro, uint32_t t_s)
{
    cerro |= cfg->casa_cerrada && !c->cfg.casa_cerrada;
    bool factor = cfg->gal_por_cm > 0 && !(c->cfg.gal_por_cm > 0);
    c->cfg = *cfg;
    if (cerro) fin_gracia(c);           /* alguien cerró la casa de nuevo */
    if (cerro || factor) a_cero(c, t_s);
}

cor_estado_t cor_estado(const corte_t *c)
{
    return !c->modo_recibido ? COR_SIN_MODO : !c->cfg.casa_cerrada ? COR_CASA_ABIERTA
         : !(c->cfg.gal_por_cm > 0) ? COR_SIN_FACTOR : c->gracia ? COR_REARME_EN_PERSONA : COR_ACTIVO;
}

static float mediana(const float *v, int n)
{
    float o[COR_MEDIANA_S];
    for (int i = 0; i < n; i++) {                        /* inserción: n = 60, una vez por segundo */
        int k = i;
        for (; k > 0 && o[k - 1] > v[i]; k--) o[k] = o[k - 1];
        o[k] = v[i];
    }
    return (o[(n - 1) / 2] + o[n / 2]) / 2.0f;
}

/* Una lectura del nivel por segundo */
static void nivel(corte_t *c, uint32_t t_s, bool valido, float cm)
{
    if (!valido) return;
    if (t_s - c->valido_s > COR_HUECO_S) {               /* vuelve tras un hueco largo: lo de antes no vale */
        c->hueco = true;
        c->hueco_fin_s = t_s;
        c->n_muestra = c->i_muestra = 0;
        c->hay_cm = false;
        c->cambio = true;
    }
    c->valido_s = t_s;
    c->muestra[c->i_muestra] = cm;
    c->i_muestra = (c->i_muestra + 1) % COR_MEDIANA_S;
    if (c->n_muestra < COR_MEDIANA_S && ++c->n_muestra < COR_MEDIANA_S) return;
    c->cm = mediana(c->muestra, COR_MEDIANA_S);
    if (!c->hay_cm) {                                    /* la primera mediana vale para los tramos que la esperaban */
        c->hay_cm = true;
        for (int i = 0; i < c->n; i++)
            if (!c->tr[i].hay_cm && t_s - c->tr[i].t_s <= COR_HUECO_S) { c->tr[i].cm = c->cm; c->tr[i].hay_cm = true; }
        c->cambio = true;
    }
    if (fabsf(c->cm - c->cm_guardado) >= COR_GUARDAR_CM) c->cambio = true;
}

/* ¿Sirve el nivel para toda la ventana? */
static bool nivel_sirve(const corte_t *c, uint32_t t_s)
{
    const cor_tramo_t *a = &c->tr[0];
    return c->hay_cm && a->hay_cm && t_s - c->valido_s <= COR_HUECO_S &&
           (!c->hueco || (int32_t)(a->t_s - c->hueco_fin_s) > 0);
}

cor_accion_t cor_paso(corte_t *c, const cor_entrada_t *e)
{
    cor_accion_t a = { .ventana_min = (int)(c->cfg.ventana_s / 60u) };
    const uint32_t t = e->t_s;
    /* El periodo permitido no cuenta: al acabar se empieza de cero (el pulso de este paso ya es de fuera). También al
     * empezar y cada 60 s dentro, porque un reinicio lo borra (FR-MED-16) y lo guardado no puede ser de antes */
    if (e->permitido ? !c->en_permiso || t - c->tr[0].t_s >= COR_GUARDAR_S : c->en_permiso) a_cero(c, t);
    c->en_permiso = e->permitido;
    if (!e->permitido && t - c->tr[c->n - 1].t_s >= largo_tramo(c)) nuevo_tramo(c, t);   /* antes de sumar: tras un arranque el último es viejo */
    if (e->gal > 0 && !e->permitido) {
        c->tr[c->n - 1].gal += (float)e->gal;
        c->cambio = true;
    }
    if (c->inicio && t == c->ult_s) return a;            /* lo demás, una vez por segundo */
    c->inicio = true;
    c->ult_s = t;
    if (c->hay_remoto && t - c->remoto_s >= COR_DIA_S) c->hay_remoto = false;
    if (c->gracia && (int32_t)(t - c->gracia_fin_s) >= 0) { fin_gracia(c); a_cero(c, t); }
    nivel(c, t, e->nivel_valido, e->nivel_cm);
    if (e->permitido) return a;
    int viejos = 0;
    while (viejos < c->n - 1 && t - c->tr[viejos].t_s > c->cfg.ventana_s) viejos++;
    if (viejos) {
        c->n -= viejos;
        memmove(&c->tr[0], &c->tr[viejos], (size_t)c->n * sizeof c->tr[0]);
    }

    double gal = 0.0, limite = c->cfg.corte_gal;         /* FR-MED-12 */
    for (int i = 0; i < c->n; i++) gal += c->tr[i].gal;
    if (c->cfg.gal_por_cm > 0 && nivel_sirve(c, t)) {
        double dif = (double)c->cm - (double)c->tr[0].cm;
        gal -= dif * c->cfg.gal_por_cm;                  /* también los cambios pequeños: sin zona muerta no hay salto en 2 cm */
        limite += COR_ERROR_CM * c->cfg.gal_por_cm;
        a.por_nivel = fabs(dif) > COR_ERROR_CM;          /* solo dice la `fuente` del aviso */
    }
    a.gal = gal;
    if (!(gal > limite + EPS_GAL)) { c->episodio = false; return a; }
    if (c->bloqueo) return a;
    if (cor_estado(c) == COR_ACTIVO) {                   /* FR-MED-11 */
        a.cortar = c->bloqueo = true;
        c->solo_persona = c->hay_remoto;                 /* FR-MED-15: a menos de 24 h del último rearme a distancia */
        return a;
    }
    if (c->episodio) return a;                           /* FR-MED-13 */
    c->episodio = true;
    if (c->avisado && t - c->aviso_s < COR_DIA_S) return a;
    c->avisado = a.solo_aviso = c->ya = true;            /* se guarda ya: un reinicio no lo repite */
    c->aviso_s = t;
    return a;
}

bool cor_rearmar_persona(corte_t *c, uint32_t t_s)
{
    if (!c->bloqueo) return false;
    c->bloqueo = c->solo_persona = false;
    if (c->cfg.casa_cerrada) { c->gracia = c->reloj_ya = true; c->gracia_fin_s = t_s + COR_DIA_S; }
    a_cero(c, t_s);
    return true;
}

cor_rearme_t cor_remoto_puede(const corte_t *c)
{
    return !c->bloqueo ? CREA_ESTADO : c->solo_persona ? CREA_CONSUMO : CREA_OK;
}

cor_rearme_t cor_rearmar_remoto(corte_t *c, uint32_t t_s)
{
    cor_rearme_t r = cor_remoto_puede(c);
    if (r != CREA_OK) return r;
    c->bloqueo = false;
    c->hay_remoto = true;
    c->remoto_s = t_s;
    a_cero(c, t_s);
    return CREA_OK;
}

/* ---- NVS ---- */
bool cor_toca_ventana(const corte_t *c, uint32_t t_s)
{
    if (c->fallo && t_s - c->fallo_s < COR_GUARDAR_S) return false;
    return c->ya || (c->cambio && (!c->hay_guardada || t_s - c->guardada_s >= COR_GUARDAR_S));
}

/* El reloj corre mientras la ventana guardada pueda contar todavía, y durante las 24 h de la gracia */
bool cor_toca_reloj(const corte_t *c, uint32_t t_s)
{
    if (c->fallo && t_s - c->fallo_s < COR_GUARDAR_S) return false;
    if (c->reloj_ya) return true;
    if (c->hay_reloj && t_s - c->reloj_s < COR_GUARDAR_S) return false;
    return c->gracia || c->reloj_vivo;
}

static uint32_t menor(uint32_t a, uint32_t b) { return a < b ? a : b; }
static int16_t a_dcm(bool hay, float cm) { return hay ? (int16_t)lroundf(cm * 10.0f) : SIN_CM; }

size_t cor_exportar(const corte_t *c, uint32_t t_s, cor_ventana_nvs_t *v)
{
    memset(v, 0, sizeof *v);
    v->ver = COR_VER;
    v->n = (uint8_t)c->n;
    v->sec = (uint16_t)(c->sec + 1u);
    v->hueco_edad_s = c->hueco ? menor(t_s - c->hueco_fin_s, NO_HAY - 1u) : NO_HAY;
    v->aviso_edad_s = c->avisado ? menor(t_s - c->aviso_s, NO_HAY - 1u) : NO_HAY;
    v->episodio = c->episodio;
    v->dcm = a_dcm(c->hay_cm, c->cm);
    for (int i = 0; i < c->n; i++)
        v->tr[i] = (cor_tramo_nvs_t){ (uint16_t)menor((t_s - c->tr[i].t_s) / 2u, UINT16_MAX), a_dcm(c->tr[i].hay_cm, c->tr[i].cm), c->tr[i].gal };
    return COR_VENTANA_TAM(c->n);
}

void cor_guardada(corte_t *c, uint32_t t_s, bool ok)
{
    c->fallo = !ok;
    if (!ok) { c->fallo_s = t_s; return; }
    c->sec++;
    c->ya = c->cambio = false;
    c->cm_guardado = c->cm;
    c->guardada_s = t_s;                                 /* `reloj_s` no: con caudal seguido no se guardaría lo que falta de las 24 h */
    c->hay_guardada = c->hay_reloj = c->reloj_vivo = true;   /* recién escrita, el tiempo pasado es 0 */
}

cor_reloj_nvs_t cor_exportar_reloj(const corte_t *c, uint32_t t_s)
{
    return (cor_reloj_nvs_t){ COR_VER, c->sec, c->hay_guardada ? t_s - c->guardada_s : 0u, c->gracia ? c->gracia_fin_s - t_s : 0u };
}

void cor_reloj_guardado(corte_t *c, uint32_t t_s, bool ok)
{
    c->fallo = !ok;
    if (!ok) { c->fallo_s = t_s; return; }
    c->reloj_ya = false;
    c->hay_reloj = true;
    c->reloj_s = t_s;
    if (t_s - c->guardada_s > COR_DIA_S) c->reloj_vivo = false;   /* ninguna ventana es más larga: lo guardado ya no cuenta */
}

static bool ventana_sana(const cor_ventana_nvs_t *v, size_t tam)
{
    if (!v || tam < COR_VENTANA_TAM(0) || v->ver != COR_VER || v->n < 1 || v->n > COR_CAP || tam != COR_VENTANA_TAM(v->n)) return false;
    for (int i = 0; i < v->n; i++) {
        if (!(v->tr[i].gal >= 0.0f) || !(v->tr[i].gal < 1e6f)) return false;
        if (i && v->tr[i].edad_2s > v->tr[i - 1].edad_2s) return false;
    }
    return true;
}

void cor_restaurar(corte_t *c, const cor_ventana_nvs_t *v, size_t tam, const cor_reloj_nvs_t *r, uint32_t t_s)
{
    bool reloj = r && r->ver == COR_VER;
    if (reloj && r->gracia_s > 0 && r->gracia_s <= COR_DIA_S) { c->gracia = true; c->gracia_fin_s = t_s + r->gracia_s; }
    if (!ventana_sana(v, tam)) return;
    c->sec = v->sec;
    uint32_t pasado = reloj && r->sec == v->sec ? menor(r->pasado_s, 2u * COR_DIA_S) : 0u;
    c->n = v->n;
    for (int i = 0; i < c->n; i++)
        c->tr[i] = (cor_tramo_t){ t_s - 2u * v->tr[i].edad_2s - pasado, v->tr[i].gal, (float)v->tr[i].dcm / 10.0f, v->tr[i].dcm != SIN_CM };
    c->hay_cm = v->dcm != SIN_CM;                        /* mientras vuelven las 60 lecturas vale la última mediana */
    c->cm = c->hay_cm ? (float)v->dcm / 10.0f : 0.0f;
    if (v->hueco_edad_s < COR_DIA_S) { c->hueco = true; c->hueco_fin_s = t_s - v->hueco_edad_s - pasado; }
    if (v->aviso_edad_s < COR_DIA_S) { c->avisado = true; c->aviso_s = t_s - v->aviso_edad_s - pasado; }
    c->episodio = v->episodio != 0;
    c->cambio = true;                                    /* con las edades al día, y el reloj desde cero */
}
