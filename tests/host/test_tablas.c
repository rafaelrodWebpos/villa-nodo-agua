/* Tablas normativas y núcleos de §5, §6 y §8 en host:
 *   val  · TC-VAL-A1 · V01–V30 (tabla parametrizada + completitud de §5.3; la fuga siempre gana; FSD 0.8.10)
 *   eje  · TC-EJE-A1 · FR-EJE-01 (reloj simulado) y la secuencia V13 → V06 → V14 → V12
 *   bom  · TC-BOM-A1 · B01–B16 (tabla parametrizada + completitud), FR-BOM-05 y FR-BOM-07 (parte host)
 *   bat  · TC-ENE-A2 · FR-ENE-04/05 (condiciones de cierre y de reapertura, parte host)
 *   seco · TC-BOM-A2 · FR-BOM-03 (series de corriente y presión)
 *   loc  · TC-LOC-A1 · FR-LOC-04, FR-LOC-07 (todas las combinaciones de §8.2)
 *   son  · TC-SON-A1 · FR-SON-01 (bandas de P4 y sus bordes, FSD 0.4.1)
 * Uso: test_tablas <caso> */
#include <stdio.h>
#include <string.h>
#include "bomba.h"
#include "energia.h"
#include "fugas.h"
#include "interfaz.h"
#include "valvula.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

/* ======================= Válvula ======================= */
enum { A = VFIN_ABIERTA, C = VFIN_CERRADA, AC = VFIN_ABIERTA | VFIN_CERRADA, N0 = 0 };
#define T_MAX_S 30
typedef struct {
    int fila;
    val_estado_t desde; bool bloq0; val_cerrada_por_t cp0;
    val_evento_t ev; uint8_t fin; bool seco; uint32_t t;
    val_estado_t hacia; val_motor_t motor; val_rechazo_t rech; val_publicar_t pub; bool patron;
    bool bloq; val_cerrada_por_t cp;
} vcaso_t;

static const vcaso_t VC[] = {
    /* fila desde          bloq0  cp0            evento              fin  seco  t        hacia          motor         rechazo            publicar                patrón bloq   cp */
    { 1, VAL_ARRANQUE,    false, VCP_NINGUNO,   VEV_FINALES,         A,  true, 0,       VAL_ABIERTA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, false, VCP_NINGUNO },
    { 2, VAL_ARRANQUE,    true,  VCP_FUGA,      VEV_FINALES,         C,  true, 0,       VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, true,  VCP_FUGA },
    { 3, VAL_ARRANQUE,    false, VCP_NINGUNO,   VEV_FINALES,         N0, true, 0,       VAL_DESCONOCIDA,VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, false, VCP_NINGUNO },
    { 3, VAL_ARRANQUE,    false, VCP_NINGUNO,   VEV_FINALES,         AC, true, 0,       VAL_FALLA,      VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_FALLA_VALVULA, false, false, VCP_NINGUNO },  /* V03b */
    { 4, VAL_ABIERTA,     false, VCP_NINGUNO,   VEV_FUGA,            A,  false,0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, true,  VCP_FUGA },
    { 4, VAL_DESCONOCIDA, false, VCP_NINGUNO,   VEV_FUGA,            N0, false,0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, true,  VCP_FUGA },
    { 5, VAL_ABIERTA,     false, VCP_NINGUNO,   VEV_CERRAR,          A,  true, 0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_ORDEN },
    { 5, VAL_DESCONOCIDA, false, VCP_NINGUNO,   VEV_CERRAR,          N0, true, 0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_ORDEN },
    { 6, VAL_CERRANDO,    false, VCP_ORDEN,     VEV_FINALES,         C,  true, 4000,    VAL_CERRADA,    VMOT_PARAR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_ORDEN },
    { 7, VAL_CERRANDO,    false, VCP_ORDEN,     VEV_TICK,            N0, true, 30001,   VAL_FALLA,      VMOT_PARAR,   VRECH_NINGUNO,    VPUB_FALLA_VALVULA, false, false, VCP_ORDEN },
    { 7, VAL_ABRIENDO,    false, VCP_NINGUNO,   VEV_TICK,            N0, true, 30001,   VAL_FALLA,      VMOT_PARAR,   VRECH_NINGUNO,    VPUB_FALLA_VALVULA, false, false, VCP_NINGUNO },
    { 8, VAL_CERRADA,     true,  VCP_FUGA,      VEV_ABRIR,           C,  true, 0,       VAL_ABRIENDO,   VMOT_ABRIR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    { 9, VAL_CERRADA,     true,  VCP_FUGA,      VEV_ABRIR,           C,  false,0,       VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_FUGA_ACTIVA, VPUB_NINGUNO, false, true, VCP_FUGA },
    {10, VAL_CERRADA,     true,  VCP_FUGA,      VEV_PULSACION_LARGA, C,  true, 0,       VAL_ABRIENDO,   VMOT_ABRIR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    {11, VAL_CERRADA,     true,  VCP_FUGA,      VEV_PULSACION_LARGA, C,  false,0,       VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, true,  true,  VCP_FUGA },
    {12, VAL_ABRIENDO,    false, VCP_NINGUNO,   VEV_FINALES,         A,  true, 5000,    VAL_ABIERTA,    VMOT_PARAR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    {13, VAL_ABIERTA,     false, VCP_NINGUNO,   VEV_EJERCICIO,       A,  true, 0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_EJERCICIO },
    {14, VAL_CERRADA,     false, VCP_EJERCICIO, VEV_FINALES,         C,  true, 0,       VAL_ABRIENDO,   VMOT_ABRIR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    {15, VAL_ABIERTA,     false, VCP_NINGUNO,   VEV_FINALES,         C,  true, 0,       VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_MOVIMIENTO_MANUAL, false, false, VCP_NINGUNO },
    {15, VAL_CERRADA,     false, VCP_ORDEN,     VEV_FINALES,         A,  true, 0,       VAL_ABIERTA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_MOVIMIENTO_MANUAL, false, false, VCP_ORDEN },
    {15, VAL_ABIERTA,     false, VCP_NINGUNO,   VEV_FINALES,         N0, true, 0,       VAL_DESCONOCIDA,VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_MOVIMIENTO_MANUAL, false, false, VCP_NINGUNO },
    {15, VAL_CERRADA,     false, VCP_ORDEN,     VEV_FINALES,         AC, true, 0,       VAL_FALLA,      VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_FALLA_VALVULA, false, false, VCP_ORDEN },
    {16, VAL_FALLA,       false, VCP_NINGUNO,   VEV_CERRAR,          N0, true, 0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_ORDEN },
    {16, VAL_FALLA,       true,  VCP_FUGA,      VEV_ABRIR,           N0, true, 0,       VAL_ABRIENDO,   VMOT_ABRIR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    {16, VAL_FALLA,       true,  VCP_FUGA,      VEV_ABRIR,           N0, false,0,       VAL_FALLA,      VMOT_SIN_CAMBIO, VRECH_FUGA_ACTIVA, VPUB_NINGUNO, false, true, VCP_FUGA },
    {16, VAL_FALLA,       false, VCP_NINGUNO,   VEV_PULSACION_LARGA, N0, true, 0,       VAL_ABRIENDO,   VMOT_ABRIR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    {16, VAL_FALLA,       false, VCP_NINGUNO,   VEV_PULSACION_LARGA, N0, false,0,       VAL_FALLA,      VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, true,  false, VCP_NINGUNO },
    {17, VAL_CERRADA,     false, VCP_ORDEN,     VEV_FUGA,            C,  false,0,       VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, true,  VCP_FUGA },
    {18, VAL_ABRIENDO,    false, VCP_NINGUNO,   VEV_FUGA,            N0, false,0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, true,  VCP_FUGA },
    {19, VAL_CERRANDO,    false, VCP_ORDEN,     VEV_ABRIR,           N0, true, 0,       VAL_CERRANDO,   VMOT_SIN_CAMBIO, VRECH_OCUPADO, VPUB_NINGUNO, false, false, VCP_ORDEN },
    {19, VAL_ABRIENDO,    false, VCP_NINGUNO,   VEV_CERRAR,          N0, true, 0,       VAL_ABRIENDO,   VMOT_SIN_CAMBIO, VRECH_OCUPADO, VPUB_NINGUNO, false, false, VCP_NINGUNO },
    {20, VAL_FALLA,       false, VCP_ORDEN,     VEV_FUGA,            N0, false,0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, true,  VCP_FUGA },
    {21, VAL_CERRANDO,    false, VCP_EJERCICIO, VEV_FUGA,            N0, false,0,       VAL_CERRANDO,   VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, true,  VCP_FUGA },
    {22, VAL_ABIERTA,     false, VCP_NINGUNO,   VEV_BATERIA_CIERRE,  A,  true, 0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_BATERIA },
    {22, VAL_DESCONOCIDA, false, VCP_NINGUNO,   VEV_BATERIA_CIERRE,  N0, true, 0,       VAL_CERRANDO,   VMOT_CERRAR,  VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_BATERIA },
    {23, VAL_CERRADA,     false, VCP_BATERIA,   VEV_BATERIA_REAPERTURA, C, true, 0,     VAL_ABRIENDO,   VMOT_ABRIR,   VRECH_NINGUNO,    VPUB_NINGUNO, false, false, VCP_NINGUNO },
    { 0, VAL_CERRADA,     true,  VCP_BATERIA,   VEV_BATERIA_REAPERTURA, C, true, 0,     VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, true,  VCP_BATERIA },  /* con bloqueo */
    { 0, VAL_CERRADA,     false, VCP_BATERIA,   VEV_BATERIA_REAPERTURA, C, false,0,     VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, false, VCP_BATERIA },  /* sin g_seco */
    { 0, VAL_CERRADA,     false, VCP_ORDEN,     VEV_BATERIA_REAPERTURA, C, true, 0,     VAL_CERRADA,    VMOT_SIN_CAMBIO, VRECH_NINGUNO, VPUB_NINGUNO, false, false, VCP_ORDEN },    /* no la cerró la batería */
};

/* Filas que la tabla de §5.3 admite para cada (estado × evento); 0 = no listado */
static bool val_admitida(val_estado_t s, val_evento_t e, int fila)
{
    static const int M[VAL_N_ESTADOS][VEV_N_EVENTOS][6] = {
        /*              finales        fuga  cerrar abrir         larga          ejercicio tick bat_cierre bat_reap ciego ciclo consumo */
        [VAL_ARRANQUE]    = {{1,2,3,31,32},{0},  {0},  {0},          {0},           {0},  {0},  {0},  {0},  {0},  {0}, {0}},
        [VAL_DESCONOCIDA] = {{15},        {4},  {5},  {28},         {28},          {0},  {0},  {22}, {0},  {24}, {0}, {33}},
        [VAL_ABIERTA]     = {{15},        {4},  {5},  {0},          {0},           {13}, {0},  {22}, {0},  {24}, {0}, {33}},
        [VAL_CERRADA]     = {{14,15,27,29},{17},{0},  {8,9,25,26,36}, {10,11,25,26,36}, {0},  {0},  {0},  {23}, {0},  {30}, {34}},
        [VAL_CERRANDO]    = {{6},         {21}, {19}, {19},         {0},           {0},  {7},  {0},  {0},  {0},  {0}, {34}},
        [VAL_ABRIENDO]    = {{12},        {18}, {19}, {19},         {0},           {0},  {7},  {0},  {0},  {0},  {0}, {33}},
        [VAL_FALLA]       = {{15},        {20}, {16}, {16,36},      {16,36},          {0},  {0},  {22}, {0},  {24}, {0}, {35}},
    };
    for (int i = 0; i < 6; i++) if (M[s][e][i] == fila && fila) return true;
    return false;
}

static void val(void)
{
    for (size_t i = 0; i < sizeof VC / sizeof VC[0]; i++) {
        const vcaso_t *k = &VC[i];
        val_t v;
        val_iniciar(&v, k->bloq0, k->cp0, T_MAX_S);
        v.estado = k->desde;
        v.t_inicio_ms = 0;
        val_entrada_t e = { k->ev, k->fin, k->seco, k->t, false, false };
        val_accion_t a = val_evento(&v, &e);
        OK(a.fila == k->fila && v.estado == k->hacia && a.motor == k->motor && a.rechazo == k->rech &&
           a.evento == k->pub && a.patron_rechazo == k->patron && v.bloqueo_fuga == k->bloq && v.cerrada_por == k->cp,
           "V%02d (%s × %s): fila %d, hacia %s, motor %d, rechazo %d, publica %d, patrón %d, bloqueo %d, cerrada_por %d",
           k->fila, val_nombre_estado(k->desde), val_nombre_evento(k->ev), a.fila, val_nombre_estado(v.estado),
           a.motor, a.rechazo, a.evento, a.patron_rechazo, v.bloqueo_fuga, v.cerrada_por);
    }
    /* V24/V25 y la guarda de V23 (FSD 0.7.1, FR-SON-05): g_ciego */
    {
        val_t v; val_entrada_t e;
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
        e = (val_entrada_t){ VEV_CIEGO, A, true, 0, true, false };
        val_accion_t a = val_evento(&v, &e);
        OK(a.fila == 24 && v.estado == VAL_CERRANDO && a.motor == VMOT_CERRAR && v.cerrada_por == VCP_SONDAS && !v.bloqueo_fuga,
           "V24 desde ABIERTA");
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_DESCONOCIDA;
        e = (val_entrada_t){ VEV_CIEGO, N0, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 24 && v.cerrada_por == VCP_SONDAS && !v.bloqueo_fuga, "V24 desde DESCONOCIDA");
        val_iniciar(&v, true, VCP_FUGA, T_MAX_S); v.estado = VAL_ABIERTA;   /* bloqueo_fuga sin cambio */
        e = (val_entrada_t){ VEV_CIEGO, A, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 24 && v.bloqueo_fuga, "V24 no toca bloqueo_fuga");
        for (int st = 0; st < VAL_N_ESTADOS; st++) {
            if (st == VAL_ABIERTA || st == VAL_DESCONOCIDA || st == VAL_FALLA) continue;   /* FALLA: Q-08 */
            val_iniciar(&v, false, VCP_ORDEN, T_MAX_S); v.estado = (val_estado_t)st;
            e = (val_entrada_t){ VEV_CIEGO, C, true, 0, true, false };
            OK(val_evento(&v, &e).fila == 0, "V24 solo desde ABIERTA, DESCONOCIDA y FALLA (%s)", val_nombre_estado(st));
        }
        /* V25: con g_seco y g_ciego, ni la orden ni la pulsación abren */
        val_iniciar(&v, false, VCP_SONDAS, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_ABRIR, C, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 25 && a.rechazo == VRECH_SONDAS_EN_FALLA && v.estado == VAL_CERRADA && a.motor == VMOT_SIN_CAMBIO
           && !a.patron_rechazo, "V25 orden abrir");
        e = (val_entrada_t){ VEV_PULSACION_LARGA, C, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 25 && a.patron_rechazo && v.estado == VAL_CERRADA, "V25 pulsación larga");
        e = (val_entrada_t){ VEV_ABRIR, C, false, 0, true, false };                 /* sin g_seco gana V09 */
        a = val_evento(&v, &e);
        OK(a.fila == 9 && a.rechazo == VRECH_FUGA_ACTIVA, "con fuga y ciego: V09");
        e = (val_entrada_t){ VEV_ABRIR, C, true, 0, false, false };                 /* sin g_ciego: V08 */
        a = val_evento(&v, &e);
        OK(a.fila == 8 && v.estado == VAL_ABRIENDO && v.cerrada_por == VCP_NINGUNO, "sin ciego: V08");
        /* FSD 0.8.4 (propietario, 2026-11-23): V13, V14 y V16 no reabren ni mueven con g_ciego;
         * el propietario siempre puede reabrir a mano: con la palanca (V24 no vuelve a cerrar,
         * P12) o desde HA con confirmación (casa_cerrada=false → sin g_ciego → V08) */
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_FALLA;
        e = (val_entrada_t){ VEV_ABRIR, 0, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 16 && a.rechazo == VRECH_SONDAS_EN_FALLA && v.estado == VAL_FALLA, "V16 abrir con g_ciego: rechazo");
        e.evento = VEV_PULSACION_LARGA; a = val_evento(&v, &e);
        OK(a.fila == 16 && a.patron_rechazo && v.estado == VAL_FALLA, "V16 pulsación con g_ciego: rechazo");
        e.evento = VEV_CERRAR; a = val_evento(&v, &e);
        OK(a.fila == 16 && v.estado == VAL_CERRANDO, "V16 cerrar con g_ciego: sí");
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_FINALES, C, true, 0, true, false };
        OK(val_evento(&v, &e).fila == 29 && v.estado == VAL_CERRADA && v.cerrada_por == VCP_SONDAS, "V14 con g_ciego: no reabre (V29)");
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
        e = (val_entrada_t){ VEV_EJERCICIO, VFIN_ABIERTA, true, 0, true, false };
        OK(val_evento(&v, &e).fila == 0 && v.estado == VAL_ABIERTA, "V13 con g_ciego: no empieza el ejercicio");
        /* palanca: CERRADA (por sondas) → abierta a mano con g_ciego; V24 ya no cierra */
        val_iniciar(&v, false, VCP_SONDAS, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_FINALES, VFIN_ABIERTA, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 15 && v.estado == VAL_ABIERTA && a.evento == VPUB_MOVIMIENTO_MANUAL, "palanca: V15 a ABIERTA");
        e = (val_entrada_t){ VEV_CIEGO, VFIN_ABIERTA, true, 100, true, false };
        for (int k = 0; k < 5; k++) { a = val_evento(&v, &e); OK(a.fila == 0 && a.motor == VMOT_SIN_CAMBIO, "palanca: V24 no vuelve a cerrar"); }
        e = (val_entrada_t){ VEV_FUGA, VFIN_ABIERTA, false, 200, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 4 && v.estado == VAL_CERRANDO && v.bloqueo_fuga, "palanca: la fuga siempre gana (V04)");
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
        e = (val_entrada_t){ VEV_FINALES, 0, true, 0, true, false };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_DESCONOCIDA, "palanca a medio camino: V15");
        e = (val_entrada_t){ VEV_CIEGO, 0, true, 100, true, false };
        OK(val_evento(&v, &e).fila == 0, "palanca en DESCONOCIDA: V24 no actúa");
        /* 2-1 (propietario, 16-dic): un final perdido no es palanca. Pasada la gracia (3 × P3 = 90 s) con
         * DESCONOCIDA y ningún final, V24 vuelve a cerrar; antes, la palanca a medio camino se respeta */
        e = (val_entrada_t){ VEV_CIEGO, 0, true, 89999, true, false };
        OK(val_evento(&v, &e).fila == 0 && v.estado == VAL_DESCONOCIDA, "final perdido: dentro de la gracia V24 no actúa");
        e = (val_entrada_t){ VEV_CIEGO, 0, true, 90000, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 24 && a.motor == VMOT_CERRAR && v.estado == VAL_CERRANDO && v.cerrada_por == VCP_SONDAS,
           "final perdido: pasada la gracia V24 cierra (desde ABIERTA)");
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
        e = (val_entrada_t){ VEV_FINALES, 0, true, 5000, false, true };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_DESCONOCIDA, "final perdido con batería crítica: V15");
        e = (val_entrada_t){ VEV_BATERIA_CIERRE, 0, true, 94999, false, true };
        OK(val_evento(&v, &e).fila == 0, "final perdido: V22 dentro de la gracia no actúa");
        e.t_ms = 95000; a = val_evento(&v, &e);
        OK(a.fila == 22 && a.motor == VMOT_CERRAR && v.cerrada_por == VCP_BATERIA, "final perdido: pasada la gracia V22 cierra");
        /* desde CERRADA, el final «cerrada» se pierde: no hay nada que cerrar, pero sigue DESCONOCIDA y V24 cierra */
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_FINALES, 0, true, 1000, true, false };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_DESCONOCIDA, "CERRADA: final perdido, V15");
        e = (val_entrada_t){ VEV_CIEGO, 0, true, 91000, true, false };
        OK(val_evento(&v, &e).fila == 24, "CERRADA con final perdido: V24 pasada la gracia");
        /* con un final activo la palanca sigue valiendo, por mucho que pase el tiempo (U-02, U-03) */
        val_iniciar(&v, false, VCP_SONDAS, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_FINALES, VFIN_ABIERTA, true, 1000, true, false };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_ABIERTA, "palanca a ABIERTA");
        e = (val_entrada_t){ VEV_CIEGO, VFIN_ABIERTA, true, 3600000, true, false };
        OK(val_evento(&v, &e).fila == 0, "palanca en ABIERTA, horas después: V24 no actúa");
        /* el final reaparece durante la gracia: vuelve a contar como palanca (nuevo V15) */
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
        e = (val_entrada_t){ VEV_FINALES, 0, true, 0, true, false }; val_evento(&v, &e);
        e = (val_entrada_t){ VEV_FINALES, VFIN_CERRADA, true, 80000, true, false };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_CERRADA, "palanca llega a CERRADA dentro de la gracia");
        /* después de que el nodo mueva el motor, V24 vuelve a valer */
        val_iniciar(&v, false, VCP_SONDAS, T_MAX_S); v.estado = VAL_ABIERTA; v.palanca = true;
        e = (val_entrada_t){ VEV_CERRAR, VFIN_ABIERTA, true, 0, true, false }; val_evento(&v, &e);
        OK(!v.palanca, "una orden que mueve el motor borra la marca de la palanca");
        /* HA con confirmación: casa_cerrada=false → sin g_ciego → V08 */
        val_iniciar(&v, false, VCP_SONDAS, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_ABRIR, C, true, 0, false, false };
        OK(val_evento(&v, &e).fila == 8 && v.estado == VAL_ABRIENDO, "HA con casa_cerrada=false: V08 reabre");
        /* V23 no reabre con g_ciego */
        val_iniciar(&v, false, VCP_BATERIA, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_BATERIA_REAPERTURA, C, true, 0, true, false };
        OK(val_evento(&v, &e).fila == 0 && v.estado == VAL_CERRADA, "V23 con g_ciego: no reabre");
    }
    /* FSD 0.8.5–0.8.10: V26–V30, V15 en DESCONOCIDA/FALLA, V22/V24 desde FALLA, U-02, U-03 */
    {
        val_t v; val_entrada_t e; val_accion_t a;
        val_iniciar(&v, false, VCP_BATERIA, T_MAX_S); v.estado = VAL_CERRADA;          /* V26 */
        e = (val_entrada_t){ VEV_ABRIR, C, true, 0, false, true };
        a = val_evento(&v, &e);
        OK(a.fila == 26 && a.rechazo == VRECH_BATERIA_CRITICA && !a.patron_rechazo && v.estado == VAL_CERRADA, "V26 orden");
        e.evento = VEV_PULSACION_LARGA; a = val_evento(&v, &e);
        OK(a.fila == 26 && a.rechazo == VRECH_BATERIA_CRITICA && a.patron_rechazo, "V26 pulsación");
        e.g_ciego = true; a = val_evento(&v, &e);
        OK(a.fila == 25, "con g_ciego y g_bateria gana V25 (V%02d)", a.fila);
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRADA;        /* V27 */
        e = (val_entrada_t){ VEV_FINALES, C, true, 0, false, true };
        a = val_evento(&v, &e);
        OK(a.fila == 27 && v.estado == VAL_CERRADA && v.cerrada_por == VCP_BATERIA && a.motor == VMOT_SIN_CAMBIO, "V27");
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRADA;        /* V29 */
        e = (val_entrada_t){ VEV_FINALES, C, true, 0, true, true };
        a = val_evento(&v, &e);
        OK(a.fila == 29 && v.cerrada_por == VCP_SONDAS && a.motor == VMOT_SIN_CAMBIO, "V29");
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRADA;        /* V30 (Q-12) */
        e = (val_entrada_t){ VEV_FINALES, C, false, 0, false, false };
        OK(val_evento(&v, &e).fila == 0 && v.cerrada_por == VCP_EJERCICIO, "V14 sin g_seco no debe actuar");
        e.evento = VEV_CICLO; OK(val_evento(&v, &e).fila == 0, "V30 sin g_seco no debe actuar");
        e.g_seco = true; a = val_evento(&v, &e);
        OK(a.fila == 30 && v.estado == VAL_ABRIENDO && v.cerrada_por == VCP_NINGUNO && a.motor == VMOT_ABRIR, "V30 reabre al secarse");
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_CICLO, C, true, 0, false, true };
        a = val_evento(&v, &e);
        OK(a.fila == 30 && v.estado == VAL_CERRADA && v.cerrada_por == VCP_BATERIA, "V30 con g_bateria");
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_CICLO, C, true, 0, true, false };
        a = val_evento(&v, &e);
        OK(a.fila == 30 && v.estado == VAL_CERRADA && v.cerrada_por == VCP_SONDAS, "V30 con g_ciego");
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_DESCONOCIDA;      /* V28 */
        e = (val_entrada_t){ VEV_ABRIR, N0, true, 0, false, false };
        a = val_evento(&v, &e);
        OK(a.fila == 28 && a.rechazo == VRECH_ESTADO && !a.patron_rechazo && v.estado == VAL_DESCONOCIDA, "V28 orden");
        e.evento = VEV_PULSACION_LARGA; a = val_evento(&v, &e);
        OK(a.fila == 28 && a.patron_rechazo, "V28 pulsación");
        /* S-01 / U-03: ejercicio en FALLA (V07), final «cerrada» tardío → V15, cerrada_por ninguno, nada reabre */
        val_iniciar(&v, false, VCP_EJERCICIO, T_MAX_S); v.estado = VAL_CERRANDO; v.t_inicio_ms = 0;
        e = (val_entrada_t){ VEV_TICK, N0, true, 30001, false, false };
        OK(val_evento(&v, &e).fila == 7 && v.estado == VAL_FALLA, "V07");
        e = (val_entrada_t){ VEV_FINALES, C, true, 31000, false, false };
        a = val_evento(&v, &e);
        OK(a.fila == 15 && v.estado == VAL_CERRADA && v.cerrada_por == VCP_NINGUNO && a.evento == VPUB_MOVIMIENTO_MANUAL,
           "final tardío tras V07: fila %d, cerrada_por %d", a.fila, v.cerrada_por);
        for (int k = 0; k < 60; k++) {
            e = (val_entrada_t){ VEV_CICLO, C, true, 32000u + 1000u * (uint32_t)k, false, false };
            OK(val_evento(&v, &e).motor == VMOT_SIN_CAMBIO, "V30 abre tras la palanca");
            e.evento = VEV_FINALES; OK(val_evento(&v, &e).motor == VMOT_SIN_CAMBIO, "V14 abre tras la palanca");
        }
        /* V23 tras la palanca */
        val_iniciar(&v, false, VCP_BATERIA, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_FINALES, A, true, 0, false, false }; val_evento(&v, &e);
        e.finales = C; val_evento(&v, &e);
        e = (val_entrada_t){ VEV_BATERIA_REAPERTURA, C, true, 100, false, false };
        OK(v.cerrada_por == VCP_NINGUNO && val_evento(&v, &e).fila == 0 && v.estado == VAL_CERRADA, "V23 reabre tras la palanca");
        /* U-02: batería crítica sin red; palanca a «abierta» → V22 no cierra */
        val_iniciar(&v, false, VCP_BATERIA, T_MAX_S); v.estado = VAL_CERRADA;
        e = (val_entrada_t){ VEV_FINALES, A, true, 0, false, true };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_ABIERTA, "palanca a abierta con batería crítica");
        e.evento = VEV_BATERIA_CIERRE;
        for (int k = 0; k < 5; k++) OK(val_evento(&v, &e).fila == 0 && v.estado == VAL_ABIERTA, "V22 cierra tras la palanca");
        /* V22 desde FALLA: un reintento por episodio; otro en un episodio nuevo */
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_FALLA;
        e = (val_entrada_t){ VEV_BATERIA_CIERRE, N0, true, 0, false, true };
        a = val_evento(&v, &e);
        OK(a.fila == 22 && v.estado == VAL_CERRANDO && v.cerrada_por == VCP_BATERIA, "V22 desde FALLA");
        e = (val_entrada_t){ VEV_TICK, N0, true, 30001, false, true }; val_evento(&v, &e);
        e = (val_entrada_t){ VEV_BATERIA_CIERRE, N0, true, 30100, false, true };
        OK(v.estado == VAL_FALLA && val_evento(&v, &e).fila == 0, "segundo reintento en el mismo episodio");
        val_episodios(&v, false, false);
        OK(val_evento(&v, &e).fila == 22, "sin reintento en un episodio nuevo");
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_FALLA;            /* V24 desde FALLA */
        e = (val_entrada_t){ VEV_CIEGO, N0, true, 0, true, false };
        OK(val_evento(&v, &e).fila == 24 && v.cerrada_por == VCP_SONDAS, "V24 desde FALLA");
        e = (val_entrada_t){ VEV_TICK, N0, true, 30001, true, false }; val_evento(&v, &e);
        e = (val_entrada_t){ VEV_CIEGO, N0, true, 30100, true, false };
        OK(val_evento(&v, &e).fila == 0, "V24: segundo reintento en el mismo episodio");
        /* V22 + V24 a la vez (banco 13-dic): batería crítica y sondas ciegas, válvula que no llega al
         * final. Un reintento de cada causa y luego quieta en FALLA; antes se alternaban sin fin */
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_FALLA;
        {
            int reintentos = 0; uint32_t t = 0;
            for (int k = 0; k < 10; k++) {
                val_evento_t ev = (k % 2) ? VEV_CIEGO : VEV_BATERIA_CIERRE;
                e = (val_entrada_t){ ev, N0, true, t, true, true };
                a = val_evento(&v, &e);
                if (a.fila == 22 || a.fila == 24) reintentos++;
                OK(a.motor != VMOT_CERRAR || reintentos <= 2, "V22/V24 alternos: motor otra vez (vuelta %d)", k);
                t += T_MAX_S * 1000u + 1u;
                e = (val_entrada_t){ VEV_TICK, N0, true, t, true, true }; val_evento(&v, &e);
                t += 240u;
            }
            OK(reintentos == 2 && v.estado == VAL_FALLA, "V22/V24 alternos: %d reintentos (se esperan 2), estado %d", reintentos, v.estado);
            val_episodios(&v, false, true);                                         /* termina el de batería */
            e = (val_entrada_t){ VEV_BATERIA_CIERRE, N0, true, t, true, true };
            OK(val_evento(&v, &e).fila == 22, "V22: episodio nuevo de batería con sondas aún ciegas");
            e = (val_entrada_t){ VEV_TICK, N0, true, t + T_MAX_S * 1000u + 1u, true, true }; val_evento(&v, &e);
            e = (val_entrada_t){ VEV_CIEGO, N0, true, t + T_MAX_S * 1000u + 300u, true, true };
            OK(val_evento(&v, &e).fila == 0, "V24: el episodio de sondas sigue y no reintenta otra vez");
        }
        val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_FALLA;            /* V16 con g_bateria */
        e = (val_entrada_t){ VEV_ABRIR, N0, true, 0, false, true };
        OK(val_evento(&v, &e).fila == 0 && v.estado == VAL_FALLA, "V16 abre con g_bateria");
        val_iniciar(&v, false, VCP_ORDEN, T_MAX_S); v.estado = VAL_DESCONOCIDA;        /* V15 desde DESCONOCIDA */
        e = (val_entrada_t){ VEV_FINALES, C, true, 0, false, false };
        OK(val_evento(&v, &e).fila == 15 && v.estado == VAL_CERRADA && v.cerrada_por == VCP_NINGUNO, "V15 desde DESCONOCIDA");
    }
    /* tiempo de carrera medido y límite exacto de P3 */
    val_t v; val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_CERRANDO; v.t_inicio_ms = 1000;
    val_entrada_t t = { VEV_TICK, 0, true, 31000, false, false };
    OK(val_evento(&v, &t).fila == 0 && v.estado == VAL_CERRANDO, "FALLA con exactamente P3 (no superado)");
    val_entrada_t f = { VEV_FINALES, C, true, 4200, false, false };
    OK(val_evento(&v, &f).t_carrera_ms == 3200, "tiempo de carrera de V06");
    /* completitud: cada (estado × evento × finales × g_seco) da una fila admitida o se ignora sin efecto */
    int pares = 0, ignorados = 0;
    for (int s = 0; s < VAL_N_ESTADOS; s++) for (int ev = 0; ev < VEV_N_EVENTOS; ev++)
    for (int fin = 0; fin < 4; fin++) for (int seco = 0; seco < 2; seco++) for (int cp = 0; cp <= VCP_CONSUMO; cp++)
    for (int bl = 0; bl < 2; bl++) for (int ci = 0; ci < 2; ci++) for (int pa = 0; pa < 2; pa++)
    for (int bt = 0; bt < 2; bt++) for (int ep = 0; ep < 2; ep++) for (int co = 0; co < 2; co++) {
        val_iniciar(&v, bl, (val_cerrada_por_t)cp, T_MAX_S);
        v.estado = (val_estado_t)s; v.t_inicio_ms = 0; v.palanca = pa; v.epi_bat = v.epi_ciego = ep;
        val_t antes = v;
        val_entrada_t e = { (val_evento_t)ev, (uint8_t)fin, seco, ev == VEV_TICK ? 30001u : 100u, ci, bt, co };
        val_accion_t a = val_evento(&v, &e);
        pares++;
        if (a.fila == 0) {
            ignorados++;
            OK(!memcmp(&antes, &v, sizeof v) && a.motor == VMOT_SIN_CAMBIO && a.rechazo == VRECH_NINGUNO &&
               a.evento == VPUB_NINGUNO && !a.patron_rechazo,
               "par ignorado con efecto: %s × %s fin=%d seco=%d", val_nombre_estado(s), val_nombre_evento(ev), fin, seco);
        } else {
            OK(val_admitida(s, ev, a.fila), "transición no listada: %s × %s → V%02d", val_nombre_estado(s), val_nombre_evento(ev), a.fila);
        }
        /* G-07: con g_bateria ninguna orden, pulsación ni ejercicio abre */
        /* (V23 queda fuera: su evento exige red presente 5 min, imposible con g_bateria) */
        if (bt && ev != VEV_BATERIA_REAPERTURA && a.motor == VMOT_ABRIR) OK(false, "abre con g_bateria: %s × %s → V%02d", val_nombre_estado(s), val_nombre_evento(ev), a.fila);
        /* FR-VAL-10 (U-02): tras la palanca, ni la batería ni g_ciego mueven el motor */
        if (pa && (ev == VEV_BATERIA_CIERRE || ev == VEV_CIEGO)) OK(a.motor == VMOT_SIN_CAMBIO, "mueve tras la palanca: %s × %s", val_nombre_estado(s), val_nombre_evento(ev));
        /* P58, g_consumo: ninguna fila abre ni empieza un ejercicio, y las que cierran son las mismas que sin la marca */
        val_t w = antes; val_entrada_t e0 = e; e0.g_consumo = false;
        val_accion_t a0 = val_evento(&w, &e0);
        if (co) {
            OK(a.motor != VMOT_ABRIR && a.fila != 13, "con g_consumo mueve: %s × %s → V%02d", val_nombre_estado(s), val_nombre_evento(ev), a.fila);
            if (a0.motor == VMOT_CERRAR && a0.fila != 13) OK(a.motor == VMOT_CERRAR && a.fila == a0.fila && v.bloqueo_fuga == w.bloqueo_fuga,
                "g_consumo quita un cierre: %s × %s → V%02d", val_nombre_estado(s), val_nombre_evento(ev), a.fila);
            if (v.cerrada_por == VCP_BATERIA) OK(cp == VCP_BATERIA || a.fila == 27 || a.fila == 30, "V22 deja bateria con la marca: V23 abriría sola");
        }
        /* V37, g_dudoso: ninguna fila abre ni empieza un ejercicio, y todo lo demás (cierres, finales, marcas) sale idéntico */
        val_t d = antes; val_entrada_t ed = e; ed.g_dudoso = true;
        val_accion_t ad = val_evento(&d, &ed);
        OK(ad.motor != VMOT_ABRIR && ad.fila != 13, "con g_dudoso mueve: %s × %s → V%02d", val_nombre_estado(s), val_nombre_evento(ev), ad.fila);
        if (ad.fila == 37) OK(ad.rechazo == VRECH_ESTADO && ad.motor == VMOT_SIN_CAMBIO && ad.patron_rechazo == (ev == VEV_PULSACION_LARGA) && seco && !ci && !bt && !memcmp(&antes, &d, sizeof d),
            "V37 fuera de sitio: %s × %s", val_nombre_estado(s), val_nombre_evento(ev));
        if (!co && a.motor != VMOT_ABRIR && a.fila != 13 && ad.fila != 37 && a.fila != 14 && a.fila != 23 && a.fila != 30)
            OK(!memcmp(&a, &ad, sizeof a) && !memcmp(&v, &d, sizeof v), "g_dudoso cambia otra cosa: %s × %s → V%02d y V%02d", val_nombre_estado(s), val_nombre_evento(ev), a.fila, ad.fila);
        if ((s == VAL_CERRADA || s == VAL_FALLA) && (ev == VEV_ABRIR || ev == VEV_PULSACION_LARGA) && seco && !ci && !bt)
            OK(ad.fila == 37, "abrir con g_dudoso: %s → V%02d", val_nombre_estado(s), ad.fila);
        /* V33–V35: el corte siempre acaba cerrando o cerrada, sin tocar bloqueo_fuga; no borra «fuga» salvo desde V33 */
        if (ev == VEV_CONSUMO && s != VAL_ARRANQUE) {
            OK((v.estado == VAL_CERRANDO || v.estado == VAL_CERRADA) && v.bloqueo_fuga == antes.bloqueo_fuga && a.rechazo == VRECH_NINGUNO, "corte desde %s", val_nombre_estado(s));
            OK(v.cerrada_por == (cp == VCP_FUGA && a.fila != 33 ? VCP_FUGA : VCP_CONSUMO), "corte desde %s con cp %d: %d", val_nombre_estado(s), cp, v.cerrada_por);
            OK((a.motor == VMOT_CERRAR) == (s != VAL_CERRADA && s != VAL_CERRANDO), "motor del corte desde %s", val_nombre_estado(s));
        }
        if (a.fila == 36) OK(a.rechazo == VRECH_CONSUMO && a.patron_rechazo == (ev == VEV_PULSACION_LARGA) && seco && !ci && !bt && !memcmp(&antes, &v, sizeof v),
            "V36 fuera de sitio: %s × %s", val_nombre_estado(s), val_nombre_evento(ev));
        if (co && (s == VAL_CERRADA || s == VAL_FALLA) && ev == VEV_ABRIR && seco && !ci && !bt) OK(a.fila == 36, "abrir con la marca: V%02d", a.fila);
        /* S-01: V15 a CERRADA deja cerrada_por = ninguno */
        if (a.fila == 15 && v.estado == VAL_CERRADA) OK(v.cerrada_por == VCP_NINGUNO, "V15 a CERRADA con cerrada_por %d", v.cerrada_por);
    }
    printf("val: %zu filas, %d combinaciones (%d ignoradas)\n", sizeof VC / sizeof VC[0], pares, ignorados);

    /* La fuga siempre gana: desde cualquier estado salvo ARRANQUE (imposible por construcción),
     * con cualquier marca y cualquier g_seco, una fuga confirmada y después el final «cerrada»
     * dejan la válvula CERRADA con bloqueo_fuga = 1 y cerrada_por = fuga; ninguna orden ni
     * evento posterior sin g_seco la reabre. */
    for (int s = VAL_DESCONOCIDA; s < VAL_N_ESTADOS; s++) for (int cp = 0; cp <= VCP_EJERCICIO; cp++) for (int bl = 0; bl < 2; bl++) {
        val_iniciar(&v, bl, (val_cerrada_por_t)cp, T_MAX_S);
        v.estado = (val_estado_t)s; v.t_inicio_ms = 0;
        val_entrada_t fu = { VEV_FUGA, s == VAL_CERRADA ? C : s == VAL_ABIERTA ? A : N0, false, 100, false, false };
        val_evento(&v, &fu);
        val_entrada_t ce = { VEV_FINALES, C, false, 2000, false, false };
        if (v.estado != VAL_CERRADA) val_evento(&v, &ce);
        val_evento(&v, &ce);                                  /* confirmación (V14 no debe reabrir) */
        for (int ev = 0; ev < VEV_N_EVENTOS; ev++) {          /* nada sin g_seco la reabre */
            val_entrada_t x = { (val_evento_t)ev, C, false, 2500, false, false };
            if (ev != VEV_FINALES && ev != VEV_TICK && ev != VEV_FUGA) val_evento(&v, &x);   /* sin otra fuga */
        }
        OK(v.estado == VAL_CERRADA && v.bloqueo_fuga && v.cerrada_por == VCP_FUGA,
           "fuga desde %s (cp %d, bloqueo %d): termina %s, bloqueo %d, cerrada_por %d",
           val_nombre_estado(s), cp, bl, val_nombre_estado(v.estado), v.bloqueo_fuga, v.cerrada_por);
    }
}

/* ======================= Ejercicio ======================= */
static void eje(void)
{
    const uint32_t D = 86400, T0 = 1800000000u;     /* T0 es una hora UTC cualquiera */
    eje_entrada_t b = { true, 3, T0 + 30 * D, T0, 30, 3, true, false };
    OK(eje_vencido(&b), "no dispara con todo cumplido");
    eje_entrada_t e = b; e.hora_local = 4;          OK(!eje_vencido(&e), "dispara fuera de ejercicio_hora");
    e = b; e.mono_s = T0 + 30 * D - 1;             OK(!eje_vencido(&e), "dispara 1 s antes de cumplir los días");
    e = b; e.hora_valida = false;                   OK(!eje_vencido(&e), "dispara sin hora válida");
    e = b; e.bloqueo_fuga = true;                   OK(!eje_vencido(&e), "dispara con bloqueo_fuga");
    e = b; e.g_seco = false;                        OK(!eje_vencido(&e), "dispara con sonda mojada");
    int horas = 0;                                  /* reloj simulado: 40 días hora a hora */
    for (uint32_t t = T0; t < T0 + 40 * D; t += 3600) {
        e = b; e.mono_s = t; e.hora_local = (int)((t / 3600) % 24);
        horas += eje_vencido(&e);
    }
    OK(horas == 10, "días 30–39 a la hora 3: %d disparos (esperado 10 sin mover la válvula)", horas);
    /* secuencia V13 → V06 → V14 → V12 con tiempos de carrera */
    val_t v; val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
    int filas[4]; uint32_t tc[4];
    val_entrada_t s[4] = { { VEV_EJERCICIO, A, true, 1000, false, false }, { VEV_FINALES, C, true, 4000, false, false },
                           { VEV_FINALES, C, true, 4100, false, false }, { VEV_FINALES, A, true, 7300, false, false } };
    for (int i = 0; i < 4; i++) { val_accion_t a = val_evento(&v, &s[i]); filas[i] = a.fila; tc[i] = a.t_carrera_ms; }
    OK(filas[0] == 13 && filas[1] == 6 && filas[2] == 14 && filas[3] == 12 && v.estado == VAL_ABIERTA &&
       v.cerrada_por == VCP_NINGUNO && tc[1] == 3000 && tc[3] == 3200,
       "ejercicio: filas %d %d %d %d, cierre %u ms, apertura %u ms", filas[0], filas[1], filas[2], filas[3], tc[1], tc[3]);
}

/* ======================= Bomba ======================= */
typedef struct {
    int fila; bom_estado_t desde; bom_motivo_t m0; int cortes0;
    bom_evento_t ev; bool agua; bool nv; float pct;
    bom_estado_t hacia; bom_motivo_t m; bom_rechazo_t rech; bool bloq_ev; int intentos;
} bcaso_t;
static const bcaso_t BC[] = {
    {17, BOM_PERMITIDA, BMOT_NINGUNO,  2, BEV_CONSUMO,            true,  true,  50, BOM_CORTADA,   BMOT_CONSUMO,  BRECH_NINGUNO, false, 2 },
    {18, BOM_CORTADA,   BMOT_SECO,     1, BEV_CONSUMO,            true,  true,  50, BOM_CORTADA,   BMOT_SECO,     BRECH_NINGUNO, false, 1 },
    {18, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_CONSUMO,            true,  true,  50, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 3 },
    { 0, BOM_CORTADA,   BMOT_CONSUMO,  0, BEV_REARME_CUMPLIDO,    true,  true,  50, BOM_CORTADA,   BMOT_CONSUMO,  BRECH_NINGUNO, false, 0 },
    { 0, BOM_CORTADA,   BMOT_CONSUMO,  0, BEV_PERMITIR,           true,  true,  50, BOM_CORTADA,   BMOT_CONSUMO,  BRECH_NINGUNO, false, 0 },
    {12, BOM_CORTADA,   BMOT_CONSUMO,  3, BEV_REARMAR,            true,  true,  50, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 3 },
    { 7, BOM_CORTADA,   BMOT_CONSUMO,  2, BEV_PULSACION,          true,  true,  50, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    /* fila desde          m0            cortes evento                  agua   nv     pct   hacia          motivo        rechazo          ev     intentos */
    { 1, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_SECO,               true,  true,  50, BOM_CORTADA,   BMOT_SECO,     BRECH_NINGUNO, false, 1 },
    { 2, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_FLOTADOR_SIN_AGUA,  false, true,  80, BOM_CORTADA,   BMOT_FLOTADOR, BRECH_NINGUNO, false, 0 },
    { 3, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_NIVEL,              true,  true,   9, BOM_CORTADA,   BMOT_NIVEL,    BRECH_NINGUNO, false, 0 },
    { 0, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_NIVEL,              true,  false,  9, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },  /* transductor en falla: sin B03 */
    { 0, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_NIVEL,              true,  true,  10, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },  /* = crítico: no es < */
    { 4, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_CORTAR,             true,  true,  50, BOM_CORTADA,   BMOT_ORDEN,    BRECH_NINGUNO, false, 0 },
    { 5, BOM_CORTADA,   BMOT_SECO,     2, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 2 },
    { 5, BOM_CORTADA,   BMOT_NIVEL,    0, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 5, BOM_CORTADA,   BMOT_FLOTADOR, 0, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 6, BOM_CORTADA,   BMOT_SECO,     3, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_NINGUNO, true,  3 },
    { 0, BOM_CORTADA,   BMOT_ORDEN,    0, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_CORTADA,   BMOT_ORDEN,    BRECH_NINGUNO, false, 0 },
    { 7, BOM_CORTADA,   BMOT_ORDEN,    1, BEV_PULSACION,          true,  false,  0, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 7, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_PULSACION,          true,  true,  50, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 8, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_PULSACION,          false, true,  50, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_SIN_AGUA, false, 3 },
    { 8, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_REARMAR,            false, true,  50, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_SIN_AGUA, false, 3 },
    { 8, BOM_CORTADA,   BMOT_SECO,     1, BEV_REARMAR,            false, true,  50, BOM_CORTADA,   BMOT_SECO,     BRECH_SIN_AGUA, false, 1 },
    {12, BOM_CORTADA,   BMOT_SECO,     2, BEV_REARMAR,            true,  true,  50, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 2 },  /* intentos sin cambio */
    {12, BOM_CORTADA,   BMOT_NIVEL,    3, BEV_REARMAR,            true,  false,  0, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 3 },  /* transductor en falla */
    {12, BOM_CORTADA,   BMOT_ORDEN,    0, BEV_REARMAR,            true,  true,  10, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    {13, BOM_CORTADA,   BMOT_SECO,     3, BEV_REARMAR,            true,  true,  50, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_NINGUNO, true,  3 },
    {14, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_REARMAR,            true,  true,  50, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_BLOQUEADA, false, 3 },
    {14, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_REARMAR,            true,  true,   5, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_BLOQUEADA, false, 3 },  /* B14 gana a B16 */
    {16, BOM_CORTADA,   BMOT_NIVEL,    0, BEV_REARMAR,            true,  true,   5, BOM_CORTADA,   BMOT_NIVEL,    BRECH_NIVEL_BAJO, false, 0 },
    {16, BOM_CORTADA,   BMOT_SECO,     3, BEV_REARMAR,            true,  true,   5, BOM_CORTADA,   BMOT_SECO,     BRECH_NIVEL_BAJO, false, 3 },  /* B16 gana a B13 */
    {16, BOM_BLOQUEADA, BMOT_NINGUNO,  3, BEV_PULSACION,          true,  true,   5, BOM_BLOQUEADA, BMOT_NINGUNO,  BRECH_NIVEL_BAJO, false, 3 },  /* B16 gana a B07 */
    {16, BOM_CORTADA,   BMOT_ORDEN,    1, BEV_PULSACION,          true,  true,   9, BOM_CORTADA,   BMOT_ORDEN,    BRECH_NIVEL_BAJO, false, 1 },
    { 0, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_PULSACION,          true,  true,  50, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 0, BOM_PERMITIDA, BMOT_NINGUNO,  0, BEV_REARMAR,            true,  true,  50, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 5, BOM_CORTADA,   BMOT_NIVEL,    3, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 3 },  /* nivel: sin límite de intentos */
    { 5, BOM_CORTADA,   BMOT_FLOTADOR, 3, BEV_REARME_CUMPLIDO,    true,  true,  35, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 3 },
    { 9, BOM_CORTADA,   BMOT_ORDEN,    0, BEV_PERMITIR,           true,  true,  10, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },
    { 9, BOM_CORTADA,   BMOT_ORDEN,    0, BEV_PERMITIR,           true,  false,  0, BOM_PERMITIDA, BMOT_NINGUNO,  BRECH_NINGUNO, false, 0 },  /* transductor en falla */
    {10, BOM_CORTADA,   BMOT_ORDEN,    0, BEV_PERMITIR,           false, true,  50, BOM_CORTADA,   BMOT_ORDEN,    BRECH_SIN_AGUA, false, 0 },  /* FR-BOM-08 */
    {11, BOM_CORTADA,   BMOT_ORDEN,    0, BEV_PERMITIR,           true,  true,   9, BOM_CORTADA,   BMOT_ORDEN,    BRECH_NIVEL_BAJO, false, 0 },
    { 0, BOM_CORTADA,   BMOT_SECO,     0, BEV_PERMITIR,           true,  true,  50, BOM_CORTADA,   BMOT_SECO,     BRECH_NINGUNO, false, 0 },
};

static bool bom_admitida(bom_estado_t s, bom_motivo_t m, bom_evento_t e, int fila)
{
    if (e == BEV_CONSUMO) return fila == (s == BOM_PERMITIDA ? 17 : 18);
    if (s == BOM_PERMITIDA && e == BEV_SECO && fila == 1) return true;
    if (s == BOM_PERMITIDA && e != BEV_SECO) return (e == BEV_FLOTADOR_SIN_AGUA && fila == 2) ||
                                   (e == BEV_NIVEL && fila == 3) || (e == BEV_CORTAR && fila == 4);
    if (s == BOM_PERMITIDA && e == BEV_SECO) return fila == 15;
    if (e == BEV_PULSACION) return fila == 7 || fila == 8 || fila == 16;
    if (e == BEV_REARMAR) return fila == 8 || fila == 16 || (s == BOM_BLOQUEADA ? fila == 14 : fila == 12 || (fila == 13 && m == BMOT_SECO));
    if (s == BOM_CORTADA && e == BEV_REARME_CUMPLIDO && m != BMOT_ORDEN && m != BMOT_CONSUMO) return fila == 5 || (fila == 6 && m == BMOT_SECO);
    if (s == BOM_CORTADA && m == BMOT_ORDEN && e == BEV_PERMITIR) return fila == 9 || fila == 10 || fila == 11;
    return false;
}

static void bom(void)
{
    const uint32_t T = 100000;
    for (size_t i = 0; i < sizeof BC / sizeof BC[0]; i++) {
        const bcaso_t *k = &BC[i];
        bom_t b; bom_iniciar(&b, 3, 10);
        b.estado = k->desde; b.motivo = k->m0;
        for (int j = 0; j < k->cortes0; j++) b.cortes[b.n_cortes++] = T - 3600 * (j + 1);
        bom_entrada_t e = { k->ev, k->agua, k->nv, k->pct, T };
        bom_accion_t a = bom_evento(&b, &e);
        OK(a.fila == k->fila && b.estado == k->hacia && b.motivo == k->m && a.rechazo == k->rech &&
           a.evento_bloqueada == k->bloq_ev && bom_intentos_24h(&b, T) == k->intentos && bom_rele(&b) == (k->hacia != BOM_PERMITIDA),
           "caso %zu (B%02d): fila %d, estado %d, motivo %d, rechazo %d, bloqueada %d, intentos %d",
           i, k->fila, a.fila, b.estado, b.motivo, a.rechazo, a.evento_bloqueada, bom_intentos_24h(&b, T));
    }
    /* completitud */
    int pares = 0;
    for (int s = 0; s <= BOM_BLOQUEADA; s++) for (int m = 0; m <= BMOT_CONSUMO; m++) for (int ev = 0; ev < BEV_N_EVENTOS; ev++)
    for (int agua = 0; agua < 2; agua++) for (int nv = 0; nv < 2; nv++) for (int pct = 0; pct <= 100; pct += 5)
    for (int c = 0; c <= 3; c++) {
        if ((s == BOM_CORTADA) != (m != BMOT_NINGUNO)) continue;     /* motivo solo en CORTADA */
        bom_t b; bom_iniciar(&b, 3, 10); b.estado = (bom_estado_t)s; b.motivo = (bom_motivo_t)m;
        for (int j = 0; j < c; j++) b.cortes[b.n_cortes++] = T - 60 * (j + 1);
        bom_t antes = b;
        bom_entrada_t e = { (bom_evento_t)ev, agua, nv, (float)pct, T };
        bom_accion_t a = bom_evento(&b, &e);
        pares++;
        if (a.fila == 0) OK(!memcmp(&antes, &b, sizeof b) && a.rechazo == BRECH_NINGUNO && !a.evento_bloqueada,
                            "par ignorado con efecto: estado %d motivo %d evento %d", s, m, ev);
        else OK(bom_admitida(s, m, ev, a.fila), "transición no listada: estado %d motivo %d evento %d → B%02d", s, m, ev, a.fila);
        /* B19: con la marca no se sale de CORTADA ni de BLOQUEADA, y una orden o la pulsación dicen por qué */
        if (s != BOM_PERMITIDA) {
            bom_t q = antes; bom_entrada_t eq = e; eq.g_consumo = true;
            bom_accion_t aq = bom_evento(&q, &eq);
            bool pide = ev == BEV_REARMAR || ev == BEV_PERMITIR || ev == BEV_PULSACION;
            OK(!memcmp(&antes, &q, sizeof q) && !aq.evento_bloqueada && aq.rechazo == (pide ? BRECH_CONSUMO : BRECH_NINGUNO) &&
               aq.fila == (ev == BEV_CONSUMO ? 18 : pide || ev == BEV_REARME_CUMPLIDO ? 19 : 0), "B19: estado %d motivo %d evento %d → B%02d", s, m, ev, aq.fila);
        } else {                                                     /* PERMITIDA: B01–B04 y B15 cortan igual */
            bom_t q = antes; bom_entrada_t eq = e; eq.g_consumo = true;
            bom_accion_t aq = bom_evento(&q, &eq);
            OK(aq.fila == a.fila && !memcmp(&q, &b, sizeof q), "la marca cambia un corte: evento %d", ev);
        }
        /* B20: igual con g_dudoso, que gana a B19 */
        for (int gc = 0; gc < 2; gc++) {
            bom_t q = antes; bom_entrada_t eq = e; eq.g_dudoso = true; eq.g_consumo = gc;
            bom_accion_t aq = bom_evento(&q, &eq);
            bool pide = ev == BEV_REARMAR || ev == BEV_PERMITIR || ev == BEV_PULSACION;
            if (s == BOM_PERMITIDA) OK(aq.fila == a.fila && !memcmp(&q, &b, sizeof q), "g_dudoso cambia un corte: evento %d", ev);
            else OK(!memcmp(&antes, &q, sizeof q) && !aq.evento_bloqueada && aq.rechazo == (pide ? BRECH_ESTADO : BRECH_NINGUNO) &&
                    aq.fila == (ev == BEV_CONSUMO ? 18 : pide || ev == BEV_REARME_CUMPLIDO ? 20 : 0), "B20: estado %d motivo %d evento %d → B%02d", s, m, ev, aq.fila);
        }
        /* FR-BOM-08: nunca PERMITIDA con el flotador sin agua por una orden */
        if (!agua && (ev == BEV_REARMAR || ev == BEV_PERMITIR || ev == BEV_PULSACION)) OK(b.estado != BOM_PERMITIDA || s == BOM_PERMITIDA, "orden a PERMITIDA sin agua");
        /* R-01: ni orden ni pulsación a PERMITIDA con nivel crítico y transductor válido */
        if (nv && pct < 10 && ev != BEV_REARME_CUMPLIDO) OK(b.estado != BOM_PERMITIDA || s == BOM_PERMITIDA, "a PERMITIDA con nivel bajo (evento %d)", ev);
        /* G-04: el `rearmar` remoto nunca saca de BLOQUEADA ni pone los intentos a cero */
        if (ev == BEV_REARMAR) OK((s != BOM_BLOQUEADA || b.estado == BOM_BLOQUEADA) && bom_intentos_24h(&b, T) == c, "rearmar: estado %d, intentos %d", b.estado, bom_intentos_24h(&b, T));
    }
    printf("bom: %zu filas, %d combinaciones\n", sizeof BC / sizeof BC[0], pares);

    /* solo los cortes por seco cuentan como intentos */
    {
        bom_t b2; bom_iniciar(&b2, 3, 10);
        const bom_evento_t cortes[] = { BEV_FLOTADOR_SIN_AGUA, BEV_NIVEL, BEV_CORTAR };
        for (int k = 0; k < 3; k++) {
            bom_entrada_t c1 = { cortes[k], false, true, 5, (uint32_t)(1000 + k) };
            bom_evento(&b2, &c1);
            bom_entrada_t r1 = { k == 2 ? BEV_REARMAR : BEV_REARME_CUMPLIDO, true, true, 50, (uint32_t)(2000 + k) };
            bom_evento(&b2, &r1);
        }
        OK(bom_intentos_24h(&b2, 3000) == 0, "cortes por nivel, flotador u orden cuentan como intentos");
    }
    /* FR-BOM-05 (host): 35 %, flotador con agua 10 min → rearme a los 600 s; una interrupción del flotador a los 5 min reinicia */
    rea_t r = {0}; int a_los = -1;
    for (uint32_t t = 0; t <= 700 && a_los < 0; t++) if (rea_tick(&r, t, true, 35, true, 30, 600)) a_los = (int)t;
    OK(a_los == 600, "rearme a los %d s (esperado 600)", a_los);
    memset(&r, 0, sizeof r); a_los = -1;
    for (uint32_t t = 0; t <= 1000 && a_los < 0; t++) if (rea_tick(&r, t, true, 35, t != 300, 30, 600)) a_los = (int)t;
    OK(a_los == 901, "con interrupción a los 300 s: rearme a los %d s (esperado 901)", a_los);
    memset(&r, 0, sizeof r); int n = 0;
    for (uint32_t t = 0; t <= 1300; t++) n += rea_tick(&r, t, false, 35, true, 30, 600);   /* FR-BOM-06 */
    OK(n == 0, "rearme con el transductor en falla");

    /* FR-BOM-07 (host): 3 cortes por seco en 24 h simuladas → BLOQUEADA; solo rearmar la saca */
    bom_t b; bom_iniciar(&b, 3, 10);
    int bloqueada = 0;
    for (int k = 0; k < 3; k++) {
        bom_entrada_t s = { BEV_SECO, true, true, 50, (uint32_t)(1000 + k * 7200) };
        bom_evento(&b, &s);
        bom_entrada_t re = { BEV_REARME_CUMPLIDO, true, true, 50, (uint32_t)(1000 + k * 7200 + 600) };
        bloqueada += bom_evento(&b, &re).evento_bloqueada;
    }
    OK(b.estado == BOM_BLOQUEADA && bloqueada == 1, "3 cortes en 24 h: estado %d, avisos %d", b.estado, bloqueada);
    bom_entrada_t re = { BEV_REARME_CUMPLIDO, true, true, 50, 100000 };
    OK(bom_evento(&b, &re).fila == 0 && b.estado == BOM_BLOQUEADA, "rearme automático desde BLOQUEADA");
    bom_entrada_t rr = { BEV_REARMAR, true, true, 50, 100001 };
    OK(bom_evento(&b, &rr).fila == 14 && b.estado == BOM_BLOQUEADA, "rearmar remoto saca de BLOQUEADA (B14)");
    bom_entrada_t rm = { BEV_PULSACION, true, true, 50, 100001 };
    OK(bom_evento(&b, &rm).fila == 7 && b.estado == BOM_PERMITIDA && bom_intentos_24h(&b, 100001) == 0, "la pulsación no saca de BLOQUEADA");
    /* los cortes de hace más de 24 h no cuentan */
    bom_iniciar(&b, 3, 10);
    for (int k = 0; k < 3; k++) {
        bom_entrada_t s = { BEV_SECO, true, true, 50, (uint32_t)(k * 50000) };
        bom_evento(&b, &s);
        bom_entrada_t r2 = { BEV_REARME_CUMPLIDO, true, true, 50, (uint32_t)(k * 50000 + 600) };
        bom_evento(&b, &r2);
    }
    OK(b.estado == BOM_PERMITIDA, "3 cortes en más de 24 h bloquean (estado %d)", b.estado);

    /* B15 (P20): seco a 10 min o menos de un rearme (B05, B07, B12) → BLOQUEADA; a más, B01 */
    const bom_evento_t rearmes[] = { BEV_REARME_CUMPLIDO, BEV_PULSACION, BEV_REARMAR };
    for (int k = 0; k < 3; k++) for (int d = 0; d < 2; d++) {
        bom_iniciar(&b, 3, 10);
        bom_entrada_t c1 = { BEV_SECO, true, true, 50, 1000 };
        bom_evento(&b, &c1);
        bom_entrada_t r1 = { rearmes[k], true, true, 50, 2000 };
        bom_evento(&b, &r1);
        bom_entrada_t s2 = { BEV_SECO, true, true, 50, d ? 2000 + BOM_P20_S + 1 : 2000 + BOM_P20_S };
        bom_accion_t a2 = bom_evento(&b, &s2);
        int esperada = d ? 1 : 15;
        OK(a2.fila == esperada && (d || (b.estado == BOM_BLOQUEADA && a2.evento_bloqueada)),
           "P20: rearme %d, seco a %u s: B%02d (esperada B%02d)", k, (unsigned)(s2.t_s - 2000), a2.fila, esperada);
    }
    /* FR-BOM-07: `rearmar` remoto repetido con más de 10 min entre ellos → BLOQUEADA por B13 */
    bom_iniciar(&b, 3, 10);
    int fila_final = 0;
    for (int k = 0; k < 5 && b.estado != BOM_BLOQUEADA; k++) {
        bom_entrada_t sk = { BEV_SECO, true, true, 50, (uint32_t)(1000 + k * 1000) };
        bom_evento(&b, &sk);
        bom_entrada_t rk = { BEV_REARMAR, true, true, 50, (uint32_t)(1000 + k * 1000 + 300) };
        fila_final = bom_evento(&b, &rk).fila;
    }
    OK(b.estado == BOM_BLOQUEADA && fila_final == 13 && bom_intentos_24h(&b, 6000) == 3, "rearmar repetido: estado %d, fila B%02d", b.estado, fila_final);
}

/* FR-BOM-03: corriente 0,8 A (i_seco 1,0), presión 3 psi (umbral 7 psi) → seco a los > 10 s; nunca con presión alta, sin calibrar o 1 s de menos */
static void seco(void)
{
    sec_t s = {0}; int a_los = -1;
    for (uint32_t t = 0; t <= 12000 && a_los < 0; t += 100) if (sec_muestra(&s, t, 0.8f, 3.0f, 0.5f, 1.0f, 7.0f, 10)) a_los = (int)t;
    OK(a_los == 10100, "seco a los %d ms (esperado el primer instante > 10 s)", a_los);
    memset(&s, 0, sizeof s); int n = 0;
    for (uint32_t t = 0; t <= 10000; t += 100) n += sec_muestra(&s, t, 0.8f, 3.0f, 0.5f, 1.0f, 7.0f, 10);
    OK(n == 0, "seco con exactamente t_seco_s (1 s de menos que > 10 s ya da 9,x)");
    memset(&s, 0, sizeof s); n = 0;
    for (uint32_t t = 0; t <= 30000; t += 100) n += sec_muestra(&s, t, 0.8f, 30.0f, 0.5f, 1.0f, 7.0f, 10);
    OK(n == 0, "seco con presión alta");
    memset(&s, 0, sizeof s); n = 0;
    for (uint32_t t = 0; t <= 30000; t += 100) n += sec_muestra(&s, t, 0.8f, 3.0f, 0.5f, 0.0f, 7.0f, 10);
    OK(n == 0, "seco con i_seco_a sin configurar");
    memset(&s, 0, sizeof s); n = 0;
    for (uint32_t t = 0; t <= 30000; t += 100) n += sec_muestra(&s, t, 1.2f, 3.0f, 0.5f, 1.0f, 7.0f, 10);
    OK(n == 0, "seco con corriente normal (≥ i_seco)");
    memset(&s, 0, sizeof s); n = 0;
    for (uint32_t t = 0; t <= 30000; t += 100) n += sec_muestra(&s, t, 0.3f, 3.0f, 0.5f, 1.0f, 7.0f, 10);
    OK(n == 0, "seco con la bomba parada (< i_marcha)");
    memset(&s, 0, sizeof s); n = 0;                 /* una muestra con presión alta a los 6 s reinicia la cuenta */
    for (uint32_t t = 0; t <= 15000; t += 100) n += sec_muestra(&s, t, 0.8f, t == 6000 ? 30.0f : 3.0f, 0.5f, 1.0f, 7.0f, 10);
    OK(n == 0, "la cuenta no se reinicia con una interrupción");
}

/* FR-LOC-04 y FR-LOC-07: las 512 combinaciones de condiciones (la NVS en falla es prioridad 2) */
static void loc(void)
{
    for (int m = 0; m < 512; m++) {
        loc_entrada_t e = { m & 1, m & 2, m & 4, m & 8, m & 16, m & 32, m & 64, m & 128, m & 256 };
        int esp = (m & 1) ? 1 : (m & 286) ? 2 : (m & 96) ? 3 : (m & 128) ? 4 : 5;
        static const loc_led_t LED[] = { 0, LED_ROJO_FIJO, LED_ROJO_1HZ, LED_ROJO_025HZ, LED_VERDE_1HZ, LED_VERDE_FIJO };
        static const loc_zumbador_t ZUM[] = { 0, ZUM_1HZ, ZUM_3_PITIDOS_10MIN, ZUM_NINGUNO, ZUM_NINGUNO, ZUM_NINGUNO };
        loc_patron_t p = loc_patron(&e);
        OK(p.prioridad == esp && p.led == LED[esp] && p.zumbador == ZUM[esp], "combinación 0x%03x: prioridad %d (esperado %d)", m, p.prioridad, esp);
    }
}

/* FR-SON-01: cada banda y sus bordes (cada banda incluye su borde superior) */
static void son(void)
{
    const struct { float x; son_clase_t c; } K[] = {
        {0.00f, SON_CORTO}, {0.05f, SON_CORTO}, {0.0501f, SON_MOJADA}, {0.20f, SON_MOJADA}, {0.40f, SON_MOJADA},
        {0.4001f, SON_SECA}, {0.50f, SON_SECA}, {0.60f, SON_SECA}, {0.6001f, SON_INDETERMINADA}, {0.75f, SON_INDETERMINADA},
        {0.90f, SON_INDETERMINADA}, {0.9001f, SON_ABIERTA}, {1.00f, SON_ABIERTA},
    };
    for (size_t i = 0; i < sizeof K / sizeof K[0]; i++)
        OK(son_clasificar(K[i].x) == K[i].c, "%.4f → %s (esperado %s)", K[i].x, son_nombre(son_clasificar(K[i].x)), son_nombre(K[i].c));
}

/* FR-ENE-04/05 (host): condición de cierre y de reapertura (P16) */
static void bat(void)
{
    OK(ene_cierre(ENE_CRITICA, false) && !ene_cierre(ENE_CRITICA, true) && !ene_cierre(ENE_BAJA, false) && !ene_cierre(ENE_OK, false),
       "cierre solo con crítica y red ausente");
    ene_reap_t r = {0}; int desde = -1;
    for (uint32_t t = 0; t <= 400 && desde < 0; t++) if (ene_reapertura(&r, t, true, 12.8f)) desde = (int)t;
    OK(desde == 300, "reapertura a los %d s con 12,8 V y red (esperado 300)", desde);
    memset(&r, 0, sizeof r); int n = 0;
    for (uint32_t t = 0; t <= 900; t++) n += ene_reapertura(&r, t, true, 12.79f);
    OK(n == 0, "reapertura con 12,79 V");
    memset(&r, 0, sizeof r); desde = -1;
    for (uint32_t t = 0; t <= 900 && desde < 0; t++) if (ene_reapertura(&r, t, t != 200, 13.0f)) desde = (int)t;
    OK(desde == 501, "con un corte de red a los 200 s: reapertura a los %d s (esperado 501)", desde);
    /* secuencia completa en la válvula: V22 → V06 → V23 → V12 */
    val_t v; val_iniciar(&v, false, VCP_NINGUNO, T_MAX_S); v.estado = VAL_ABIERTA;
    val_entrada_t s[4] = { { VEV_BATERIA_CIERRE, A, true, 0, false, false }, { VEV_FINALES, C, true, 3000, false, false },
                           { VEV_BATERIA_REAPERTURA, C, true, 400000, false, false }, { VEV_FINALES, A, true, 403000, false, false } };
    int f[4]; for (int i = 0; i < 4; i++) f[i] = val_evento(&v, &s[i]).fila;
    OK(f[0] == 22 && f[1] == 6 && f[2] == 23 && f[3] == 12 && v.estado == VAL_ABIERTA && v.cerrada_por == VCP_NINGUNO,
       "batería: filas %d %d %d %d", f[0], f[1], f[2], f[3]);
}

int main(int argc, char **argv)
{
    const char *c = argc > 1 ? argv[1] : "";
    if (!strcmp(c, "val")) val();
    else if (!strcmp(c, "eje")) eje();
    else if (!strcmp(c, "bom")) bom();
    else if (!strcmp(c, "seco")) seco();
    else if (!strcmp(c, "loc")) loc();
    else if (!strcmp(c, "son")) son();
    else if (!strcmp(c, "bat")) bat();
    else { printf("caso desconocido: %s\n", c); return 2; }
    printf("%s: %d fallos\n", c, fallos);
    return fallos != 0;
}
