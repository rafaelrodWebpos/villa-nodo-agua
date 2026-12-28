/* L2 valvula — V01–V37 (FSD §5.3). Núcleo puro. */
#include "valvula.h"

void val_iniciar(val_t *v, bool bloqueo_fuga, val_cerrada_por_t cerrada_por, uint32_t t_carrera_max_s)
{
    *v = (val_t){ .estado = VAL_ARRANQUE, .bloqueo_fuga = bloqueo_fuga, .cerrada_por = cerrada_por,
                  .t_carrera_max_ms = t_carrera_max_s * 1000u };
}

static val_accion_t mover(val_t *v, const val_entrada_t *e, int fila, val_estado_t hacia)
{
    v->estado = hacia;
    v->cierre = hacia == VAL_CERRANDO ? 1 : 0;
    v->t_inicio_ms = e->t_ms;
    v->palanca = false;            /* el nodo mueve el motor: la posición ya no es de la palanca */
    v->epi_bat = v->epi_ciego = false;
    return (val_accion_t){ .fila = fila, .motor = hacia == VAL_CERRANDO ? VMOT_CERRAR : VMOT_ABRIR };
}

static val_accion_t llegar(val_t *v, const val_entrada_t *e, int fila, val_estado_t hacia)
{
    v->estado = hacia;
    v->cierre = 0;
    return (val_accion_t){ .fila = fila, .motor = VMOT_PARAR, .t_carrera_ms = e->t_ms - v->t_inicio_ms };
}

/* V08/V10: abrir con g_seco limpia las marcas */
static val_accion_t abrir(val_t *v, const val_entrada_t *e, int fila)
{
    v->bloqueo_fuga = false;
    v->cerrada_por = VCP_NINGUNO;
    return mover(v, e, fila, VAL_ABRIENDO);
}

static val_estado_t segun_finales(uint8_t f)
{
    return f == VFIN_ABIERTA ? VAL_ABIERTA : f == VFIN_CERRADA ? VAL_CERRADA
         : f == (VFIN_ABIERTA | VFIN_CERRADA) ? VAL_FALLA : VAL_DESCONOCIDA;
}

/* V15: un final cambia sin orden. Al llegar a CERRADA, cerrada_por = ninguno (S-01): ni V23 ni
 * V30 reabren y solo una orden abre; un final tardío tras V07 cuenta igual (U-03) */
static val_accion_t manual(val_t *v, const val_entrada_t *e, uint8_t f)
{
    v->t_manual_ms = e->t_ms;
    v->estado = segun_finales(f);
    v->palanca = true;
    v->cierre = 0;
    v->epi_bat = v->epi_ciego = false;
    if (v->estado == VAL_CERRADA) v->cerrada_por = VCP_NINGUNO;
    return (val_accion_t){ .fila = 15,
                           .evento = v->estado == VAL_FALLA ? VPUB_FALLA_VALVULA : VPUB_MOVIMIENTO_MANUAL };
}

/* Final perdido (decisión del propietario, 2-1, 16-dic): la palanca solo frena a V22/V24 mientras es
 * creíble. Si tras V15 la válvula sigue en DESCONOCIDA (ningún final activo: un borne de 12 V suelto,
 * un hilo cortado) pasado 3 × P3 (regla 7.1: la palanca a medio camino no se queda así), ya no es
 * palanca: V22/V24 vuelven a cerrar. Con un final activo (ABIERTA, CERRADA, FALLA) sigue valiendo. */
static bool palanca_vigente(const val_t *v, const val_entrada_t *e)
{
    if (!v->palanca) return false;
    if (v->estado != VAL_DESCONOCIDA) return true;
    return (uint32_t)(e->t_ms - v->t_manual_ms) < 3u * v->t_carrera_max_ms;
}

/* V22 con `bloqueo_consumo`: si quedara `bateria`, al borrar la marca a distancia V23 abriría sola (FR-MED-14/15) */
static val_cerrada_por_t por_bateria(const val_entrada_t *e) { return e->g_consumo ? VCP_CONSUMO : VCP_BATERIA; }

void val_episodios(val_t *v, bool g_bateria, bool g_ciego)
{
    if (!g_bateria) v->epi_bat = false;
    if (!g_ciego) v->epi_ciego = false;
}

static val_accion_t rechazar(int fila, val_rechazo_t r, bool patron)
{
    return (val_accion_t){ .fila = fila, .rechazo = r, .patron_rechazo = patron };
}

/* V13, V14, V23, V30: el nodo no abre ni empieza un ejercicio por su cuenta */
static bool retenida(const val_entrada_t *e) { return e->g_consumo || e->g_dudoso; }

/* V25, V26, V37, V36, V08/V10 y V09/V11 desde CERRADA (orden `abrir` o pulsación larga) */
static val_accion_t abrir_cerrada(val_t *v, const val_entrada_t *e, bool pulsacion)
{
    if (!e->g_seco) return pulsacion ? rechazar(11, VRECH_NINGUNO, true) : rechazar(9, VRECH_FUGA_ACTIVA, false);
    if (e->g_ciego) return rechazar(25, VRECH_SONDAS_EN_FALLA, pulsacion);
    if (e->g_bateria) return rechazar(26, VRECH_BATERIA_CRITICA, pulsacion);
    if (e->g_dudoso) return rechazar(37, VRECH_ESTADO, pulsacion);
    if (e->g_consumo) return rechazar(36, VRECH_CONSUMO, pulsacion);
    return abrir(v, e, pulsacion ? 10 : 8);
}

val_accion_t val_evento(val_t *v, const val_entrada_t *e)
{
    const val_accion_t ignorar = { .fila = 0 };
    const uint8_t f = e->finales & (VFIN_ABIERTA | VFIN_CERRADA);
    switch (v->estado) {
    case VAL_ARRANQUE:
        if (e->evento != VEV_FINALES) return ignorar;
        /* V31: un reinicio cortó un cierre ([40], decisión del 22-dic): se termina. Con el final
         * «cerrada» ya llegó; con los dos finales no se sabe dónde está (V03b). */
        if (v->cierre != 0 && (f == 0 || f == VFIN_ABIERTA)) {
            const uint8_t n = v->cierre;
            if (n > VAL_CIERRE_REINTENTOS) {                            /* V32: se deja de insistir */
                v->cierre = 0;
                v->estado = VAL_FALLA;
                return (val_accion_t){ .fila = 32, .publicar_estado = true, .evento = VPUB_FALLA_VALVULA };
            }
            val_accion_t a = mover(v, e, 31, VAL_CERRANDO);
            v->cierre = (uint8_t)(n + 1);
            return a;
        }
        v->cierre = 0;
        if (f == VFIN_ABIERTA) { v->estado = VAL_ABIERTA; return (val_accion_t){ .fila = 1 }; }
        if (f == VFIN_CERRADA) { v->estado = VAL_CERRADA; return (val_accion_t){ .fila = 2 }; }
        if (f == (VFIN_ABIERTA | VFIN_CERRADA)) {                       /* V03b */
            v->estado = VAL_FALLA;
            return (val_accion_t){ .fila = 3, .publicar_estado = true, .evento = VPUB_FALLA_VALVULA };
        }
        v->estado = VAL_DESCONOCIDA;
        return (val_accion_t){ .fila = 3, .publicar_estado = true };

    case VAL_DESCONOCIDA:
        if (e->evento == VEV_FUGA) {
            v->bloqueo_fuga = true; v->cerrada_por = VCP_FUGA;
            return mover(v, e, 4, VAL_CERRANDO);
        }
        if (e->evento == VEV_CERRAR) { v->cerrada_por = VCP_ORDEN; return mover(v, e, 5, VAL_CERRANDO); }
        if (e->evento == VEV_CONSUMO) { v->cerrada_por = VCP_CONSUMO; return mover(v, e, 33, VAL_CERRANDO); }
        if (e->evento == VEV_BATERIA_CIERRE && !palanca_vigente(v, e)) { v->cerrada_por = por_bateria(e); return mover(v, e, 22, VAL_CERRANDO); }
        if (e->evento == VEV_CIEGO && !palanca_vigente(v, e)) { v->cerrada_por = VCP_SONDAS; return mover(v, e, 24, VAL_CERRANDO); }
        if (e->evento == VEV_ABRIR || e->evento == VEV_PULSACION_LARGA)     /* V28 */
            return rechazar(28, VRECH_ESTADO, e->evento == VEV_PULSACION_LARGA);
        if (e->evento == VEV_FINALES && f != 0) return manual(v, e, f);        /* V15 */
        return ignorar;

    case VAL_ABIERTA:
        switch (e->evento) {
        case VEV_FUGA:
            v->bloqueo_fuga = true; v->cerrada_por = VCP_FUGA;
            return mover(v, e, 4, VAL_CERRANDO);
        case VEV_CERRAR:
            v->cerrada_por = VCP_ORDEN;
            return mover(v, e, 5, VAL_CERRANDO);
        case VEV_CONSUMO:                                               /* V33: también si la abrió la palanca */
            v->cerrada_por = VCP_CONSUMO;
            return mover(v, e, 33, VAL_CERRANDO);
        case VEV_EJERCICIO:                                             /* V13: no con g_ciego (FSD 0.8.4) */
            if (retenida(e) || !e->g_seco || v->bloqueo_fuga || e->g_ciego) return ignorar;
            v->cerrada_por = VCP_EJERCICIO;
            return mover(v, e, 13, VAL_CERRANDO);
        case VEV_BATERIA_CIERRE:                                        /* V22: no tras la palanca (U-02) */
            if (v->palanca) return ignorar;
            v->cerrada_por = por_bateria(e);
            return mover(v, e, 22, VAL_CERRANDO);
        case VEV_CIEGO:                                                 /* V24: bloqueo_fuga sin cambio */
            if (v->palanca) return ignorar;                             /* abierta a mano (P12) */
            v->cerrada_por = VCP_SONDAS;
            return mover(v, e, 24, VAL_CERRANDO);
        case VEV_FINALES:
            if (f == VFIN_ABIERTA) return ignorar;                      /* sin cambio */
            return manual(v, e, f);
        default:
            return ignorar;
        }

    case VAL_CERRADA:
        switch (e->evento) {
        case VEV_ABRIR:
            return abrir_cerrada(v, e, false);
        case VEV_PULSACION_LARGA:
            return abrir_cerrada(v, e, true);
        case VEV_FUGA:
            v->bloqueo_fuga = true; v->cerrada_por = VCP_FUGA;
            return (val_accion_t){ .fila = 17 };
        case VEV_CONSUMO:                                               /* V34 */
            if (v->cerrada_por != VCP_FUGA) v->cerrada_por = VCP_CONSUMO;
            return (val_accion_t){ .fila = 34 };
        case VEV_BATERIA_REAPERTURA:
            if (retenida(e) || v->cerrada_por != VCP_BATERIA || v->bloqueo_fuga || !e->g_seco || e->g_ciego) return ignorar;
            v->cerrada_por = VCP_NINGUNO;
            return mover(v, e, 23, VAL_ABRIENDO);
        case VEV_FINALES:
            if (f == VFIN_CERRADA) {                                    /* final «cerrada» confirmado */
                if (v->cerrada_por != VCP_EJERCICIO) return ignorar;
                if (e->g_ciego) { v->cerrada_por = VCP_SONDAS; return (val_accion_t){ .fila = 29 }; }    /* V29 */
                if (e->g_bateria) { v->cerrada_por = VCP_BATERIA; return (val_accion_t){ .fila = 27 }; } /* V27 */
                if (!e->g_seco || retenida(e)) return ignorar;          /* sigue CERRADA; V30 la reevalúa */
                v->cerrada_por = VCP_NINGUNO;                           /* V14: sale abierta */
                return mover(v, e, 14, VAL_ABRIENDO);
            }
            return manual(v, e, f);
        case VEV_CICLO:                                                 /* V30, de nivel (Q-12) */
            if (v->cerrada_por != VCP_EJERCICIO || f != VFIN_CERRADA) return ignorar;
            if (e->g_ciego) { v->cerrada_por = VCP_SONDAS; return (val_accion_t){ .fila = 30 }; }
            if (e->g_bateria) { v->cerrada_por = VCP_BATERIA; return (val_accion_t){ .fila = 30 }; }
            if (!e->g_seco || retenida(e)) return ignorar;
            v->cerrada_por = VCP_NINGUNO;
            return mover(v, e, 30, VAL_ABRIENDO);
        default:
            return ignorar;
        }

    case VAL_CERRANDO:
    case VAL_ABRIENDO: {
        const bool cerrando = v->estado == VAL_CERRANDO;
        switch (e->evento) {
        case VEV_FINALES:
            if (cerrando && (f & VFIN_CERRADA)) return llegar(v, e, 6, VAL_CERRADA);
            if (!cerrando && (f & VFIN_ABIERTA)) return llegar(v, e, 12, VAL_ABIERTA);
            return ignorar;
        case VEV_TICK:
            if (e->t_ms - v->t_inicio_ms <= v->t_carrera_max_ms) return ignorar;
            v->estado = VAL_FALLA;
            v->cierre = 0;
            return (val_accion_t){ .fila = 7, .motor = VMOT_PARAR, .evento = VPUB_FALLA_VALVULA };
        case VEV_FUGA:
            v->bloqueo_fuga = true; v->cerrada_por = VCP_FUGA;
            if (cerrando) return (val_accion_t){ .fila = 21 };          /* V21: sigue cerrando */
            return mover(v, e, 18, VAL_CERRANDO);
        case VEV_CONSUMO:
            if (!cerrando) { v->cerrada_por = VCP_CONSUMO; return mover(v, e, 33, VAL_CERRANDO); }
            if (v->cerrada_por != VCP_FUGA) v->cerrada_por = VCP_CONSUMO;
            return (val_accion_t){ .fila = 34 };                        /* V34: sigue cerrando */
        case VEV_CERRAR:
        case VEV_ABRIR:
            return (val_accion_t){ .fila = 19, .rechazo = VRECH_OCUPADO };
        default:
            return ignorar;
        }
    }

    case VAL_FALLA:
        switch (e->evento) {
        case VEV_CERRAR:
            v->cerrada_por = VCP_ORDEN;
            return mover(v, e, 16, VAL_CERRANDO);
        case VEV_ABRIR:                                                 /* V16: no con g_ciego (FSD 0.8.4) */
            if (e->g_seco && e->g_ciego) return (val_accion_t){ .fila = 16, .rechazo = VRECH_SONDAS_EN_FALLA };
            if (e->g_seco && e->g_bateria) return ignorar;              /* guarda de V08 sin cumplir: par no listado */
            if (e->g_seco && e->g_dudoso) return rechazar(37, VRECH_ESTADO, false);
            if (e->g_seco && e->g_consumo) return rechazar(36, VRECH_CONSUMO, false);
            if (e->g_seco) return abrir(v, e, 16);
            return (val_accion_t){ .fila = 16, .rechazo = VRECH_FUGA_ACTIVA };
        case VEV_PULSACION_LARGA:
            if (e->g_seco && e->g_ciego)
                return (val_accion_t){ .fila = 16, .rechazo = VRECH_SONDAS_EN_FALLA, .patron_rechazo = true };
            if (e->g_seco && e->g_bateria) return ignorar;              /* guarda de V10 sin cumplir */
            if (e->g_seco && e->g_dudoso) return rechazar(37, VRECH_ESTADO, true);
            if (e->g_seco && e->g_consumo) return rechazar(36, VRECH_CONSUMO, true);
            if (e->g_seco) return abrir(v, e, 16);
            return (val_accion_t){ .fila = 16, .patron_rechazo = true };
        case VEV_FUGA:
            v->bloqueo_fuga = true; v->cerrada_por = VCP_FUGA;
            return mover(v, e, 20, VAL_CERRANDO);
        case VEV_CONSUMO:                                               /* V35: un solo intento, porque el evento es único */
            if (v->cerrada_por != VCP_FUGA) v->cerrada_por = VCP_CONSUMO;
            return mover(v, e, 35, VAL_CERRANDO);
        /* V22 y V24 desde FALLA: un reintento por episodio de cada causa. mover() borra las dos marcas;
         * aquí se conserva la de la otra causa, o con batería crítica y sondas ciegas a la vez los dos
         * reintentos se alternarían sin fin (motor 30 s sí, 0,24 s no; banco 13-dic, H-101) */
        case VEV_BATERIA_CIERRE:
            if (v->palanca || v->epi_bat) return ignorar;
            v->cerrada_por = por_bateria(e);
            { bool otra = v->epi_ciego; val_accion_t a = mover(v, e, 22, VAL_CERRANDO);
              v->epi_bat = true; v->epi_ciego = otra; return a; }
        case VEV_CIEGO:
            if (v->palanca || v->epi_ciego) return ignorar;
            v->cerrada_por = VCP_SONDAS;
            { bool otra = v->epi_bat; val_accion_t a = mover(v, e, 24, VAL_CERRANDO);
              v->epi_ciego = true; v->epi_bat = otra; return a; }
        case VEV_FINALES:                                               /* V15 desde FALLA (U-03) */
            if (f == (VFIN_ABIERTA | VFIN_CERRADA)) return ignorar;
            return manual(v, e, f);
        default:
            return ignorar;
        }

    default:
        return ignorar;
    }
}

const char *val_nombre_estado(val_estado_t s)
{
    static const char *const N[] = { "ARRANQUE", "DESCONOCIDA", "ABIERTA", "CERRADA", "CERRANDO", "ABRIENDO", "FALLA" };
    return s < VAL_N_ESTADOS ? N[s] : "?";
}

const char *val_nombre_evento(val_evento_t e)
{
    static const char *const N[] = { "finales", "fuga", "cerrar", "abrir", "pulsacion_larga", "ejercicio", "tick",
                                       "bateria_cierre", "bateria_reapertura", "ciego", "ciclo", "consumo" };
    return e < VEV_N_EVENTOS ? N[e] : "?";
}

bool eje_vencido(const eje_entrada_t *e)
{
    if (!e->hora_valida || !e->g_seco || e->bloqueo_fuga) return false;
    if (e->hora_local != e->ejercicio_hora || e->ejercicio_dias <= 0) return false;
    if (e->mono_s < e->ultimo_mov_s) return false;
    return e->mono_s - e->ultimo_mov_s >= (uint32_t)e->ejercicio_dias * 86400u;
}
