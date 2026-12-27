/* TC-CFG-A1 · FR-CFG-A1, FR-CFG-A2, FR-CFG-A3 (config/set), FR-CFG-A4 (host) */
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "configuracion.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void)
{
    cfg_t c; cfg_id_t id; double antes;
    cfg_fabrica(&c);
    OK(cfg_valido(&c), "los valores de fábrica no son válidos");
    OK(cfg_aplicar(&c, "t_seco_s", false, false, 15, &id, &antes) == CFG_OK && id == CFG_T_SECO_S && antes == 10 && c.v[CFG_T_SECO_S] == 15, "t_seco_s=15");
    cfg_t copia = c;
    OK(cfg_aplicar(&c, "t_seco_s", false, false, 0, &id, &antes) == CFG_RANGO, "t_seco_s=0");
    OK(cfg_aplicar(&c, "t_seco_s", false, false, 9999, &id, &antes) == CFG_RANGO, "t_seco_s=9999");
    OK(cfg_aplicar(&c, "xyz", false, false, 1, &id, &antes) == CFG_DESCONOCIDO, "xyz=1");
    OK(!memcmp(&c, &copia, sizeof c), "un rechazo cambió la configuración");
    /* FR-CFG-A3/A4: los del portal y los heredados se rechazan */
    const char *portal[] = { "sonda_activa[1]", "sonda_activa", "mqtt_host", "wifi_ssid", "i_marcha_a", "i_seco_a",
                             "rango_transductor_cm", "altura_util_cm" };
    for (size_t k = 0; k < sizeof portal / sizeof portal[0]; k++)
        OK(cfg_aplicar(&c, portal[k], false, false, 1, &id, &antes) == CFG_PORTAL, "%s aceptado", portal[k]);
    /* tipos */
    OK(cfg_aplicar(&c, "casa_cerrada", false, false, 0, &id, &antes) == CFG_TIPO, "casa_cerrada numérico");
    OK(cfg_aplicar(&c, "casa_cerrada", true, false, 0, &id, &antes) == CFG_OK && c.v[CFG_CASA_CERRADA] == 0 && antes == 1, "casa_cerrada=false");
    OK(cfg_aplicar(&c, "t_seco_s", false, false, 12.5, &id, &antes) == CFG_TIPO, "entero con decimales");
    OK(cfg_aplicar(&c, "t_seco_s", true, true, 0, &id, &antes) == CFG_TIPO, "entero con bool");
    OK(cfg_aplicar(&c, "p_min_psi", false, false, 10.5, &id, &antes) == CFG_OK && c.v[CFG_P_MIN_PSI] == 10.5, "p_min_psi=10,5");
    OK(cfg_aplicar(&c, "p_min_psi", false, false, 2.0, &id, &antes) == CFG_RANGO, "p_min_psi=2 (D17: no apaga el seco)");
    /* bloque de NVS de la versión 1 (p_min en bar) → psi, redondeado a 0,5 psi y dentro del rango */
    { cfg_t m; cfg_fabrica(&m); double casos[][2] = { {0.5, 7.5}, {0.2, 3.0}, {5, 72.5}, {1.5, 22.0} };
      for (int k = 0; k < 4; k++) { m.v[CFG_P_MIN_PSI] = casos[k][0]; cfg_migrar_v1(&m);
          OK(m.v[CFG_P_MIN_PSI] == casos[k][1] && cfg_valido(&m), "migración %.1f bar → %.1f psi", casos[k][0], m.v[CFG_P_MIN_PSI]); } }
    /* nivel_rearme_pct ≥ nivel_critico_pct + 10, en los dos sentidos */
    OK(cfg_aplicar(&c, "nivel_rearme_pct", false, false, 19, &id, &antes) == CFG_RANGO, "rearme 19 con crítico 10");
    OK(cfg_aplicar(&c, "nivel_rearme_pct", false, false, 20, &id, &antes) == CFG_OK, "rearme 20 con crítico 10");
    OK(cfg_aplicar(&c, "nivel_critico_pct", false, false, 11, &id, &antes) == CFG_RANGO, "crítico 11 con rearme 20");
    OK(cfg_aplicar(&c, "nivel_critico_pct", false, false, 10, &id, &antes) == CFG_OK, "crítico 10 con rearme 20");
    /* límites de cada parámetro */
    for (int i = 0; i < CFG_N; i++) {
        const cfg_param_t *p = &CFG_PARAMS[i];
        if (p->tipo == CFG_BOOL || i == CFG_NIVEL_CRITICO_PCT || i == CFG_NIVEL_REARME_PCT) continue;
        cfg_t d; cfg_fabrica(&d);
        if (i == CFG_CONSUMO_ALERTA_GAL) d.v[CFG_CONSUMO_CORTE_GAL] = 1000;
        OK(cfg_aplicar(&d, p->nombre, false, false, p->min, &id, &antes) == CFG_OK, "%s=min", p->nombre);
        OK(cfg_aplicar(&d, p->nombre, false, false, p->max, &id, &antes) == CFG_OK, "%s=max", p->nombre);
        double paso = p->tipo == CFG_ENTERO ? 1 : 0.01;
        OK(cfg_aplicar(&d, p->nombre, false, false, p->min - paso, &id, &antes) == CFG_RANGO, "%s<min", p->nombre);
        OK(cfg_aplicar(&d, p->nombre, false, false, p->max + paso, &id, &antes) == CFG_RANGO, "%s>max", p->nombre);
    }
    char b[700];
    cfg_fabrica(&c);
    OK(cfg_json(b, sizeof b, &c) > 0 && strstr(b, "{\"t_carrera_max_s\":30,") == b && strstr(b, "\"casa_cerrada\":true")
       && strstr(b, "\"p_min_psi\":7") && strstr(b, "\"consumo_diario_gal\":13,") && strstr(b, "\"nivel_flotador_pct\":20,")
       && strstr(b, "\"consumo_corte_gal\":50,\"consumo_corte_ventana_min\":120,\"cisterna_gal_por_cm\":0}"), "config/state: %s", b);
    OK(cfg_json(b, 40, &c) == -1 && !b[0], "config/state que no cabe");
    /* cfg_cargar (FSD 0.8.24): un blob de 19 valores (antes de nivel_flotador_pct) conserva los suyos */
    {
        cfg_t f, g; cfg_fabrica(&f);
        OK(f.v[CFG_EJERCICIO_DIAS] == 35 && f.v[CFG_NIVEL_FLOTADOR_PCT] == 20, "fábrica: ejercicio_dias 35, nivel_flotador_pct 20");
        double viejo[CFG_N_MIN];
        for (int i = 0; i < CFG_N_MIN; i++) viejo[i] = f.v[i];
        viejo[CFG_EJERCICIO_DIAS] = 30; viejo[CFG_CONSUMO_DIARIO_GAL] = 80;
        OK(cfg_cargar(&g, 3, CFG_N_MIN, viejo) && g.v[CFG_EJERCICIO_DIAS] == 30 && g.v[CFG_CONSUMO_DIARIO_GAL] == 80
           && g.v[CFG_NIVEL_FLOTADOR_PCT] == 20, "blob de 19 (versión 3): conserva sus valores y toma el nuevo de fábrica");
        viejo[CFG_P_MIN_PSI] = 0.5;                                          /* versión 1: bar */
        viejo[CFG_CONSUMO_ALERTA_GAL] = 20; viejo[CFG_CONSUMO_DIARIO_GAL] = 50;   /* en versión 1: unidad anterior */
        OK(cfg_cargar(&g, 1, CFG_N_MIN, viejo) && g.v[CFG_P_MIN_PSI] == 7.5, "versión 1: p_min en bar → %g psi", g.v[CFG_P_MIN_PSI]);
        g = f;
        OK(!cfg_cargar(&g, 2, CFG_N_MIN - 1, viejo) && g.v[CFG_EJERCICIO_DIAS] == 35, "blob demasiado corto: no sirve y no toca");
        OK(!cfg_cargar(&g, 2, CFG_N + 1, viejo) && !cfg_cargar(&g, 4, CFG_N_MIN, viejo) && !cfg_cargar(&g, 0, CFG_N_MIN, viejo) && !cfg_cargar(&g, 2, CFG_N, NULL),
           "blob más largo, versión desconocida o nulo: no sirve");
        double malo[CFG_N]; for (int i = 0; i < CFG_N; i++) malo[i] = f.v[i];
        malo[CFG_NIVEL_FLOTADOR_PCT] = 10;
        OK(!cfg_cargar(&g, 2, CFG_N, malo) && g.v[CFG_NIVEL_FLOTADOR_PCT] == 20, "nivel_flotador_pct 10 fuera de rango: no sirve");
        malo[CFG_NIVEL_FLOTADOR_PCT] = 40;
        OK(cfg_cargar(&g, 2, CFG_N, malo) && g.v[CFG_NIVEL_FLOTADOR_PCT] == 40, "blob completo de 20");
    }
    /* P-07 fase 2: consumos en la unidad anterior (versión 1 y 2) → galones; lo configurado no se pierde */
    {
        cfg_t f, g; cfg_fabrica(&f);
        double v[CFG_N]; for (int i = 0; i < CFG_N; i++) v[i] = f.v[i];
        v[CFG_CONSUMO_ALERTA_GAL] = 20; v[CFG_CONSUMO_DIARIO_GAL] = 50;                    /* fábrica vieja, en L */
        OK(cfg_cargar(&g, 2, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 5 && g.v[CFG_CONSUMO_DIARIO_GAL] == 13,
           "versión 2: 20 → %g gal, 50 → %g gal (unidad anterior → galones)", g.v[CFG_CONSUMO_ALERTA_GAL], g.v[CFG_CONSUMO_DIARIO_GAL]);
        v[CFG_P_MIN_PSI] = 0.5;                                              /* en versión 1, bar */
        OK(cfg_cargar(&g, 1, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 5 && g.v[CFG_CONSUMO_DIARIO_GAL] == 13, "versión 1: igual");
        v[CFG_P_MIN_PSI] = f.v[CFG_P_MIN_PSI];
        v[CFG_CONSUMO_ALERTA_GAL] = 80; v[CFG_CONSUMO_DIARIO_GAL] = 400;                   /* 80 → 21,1 gal; 400 → 105,7 gal */
        OK(cfg_cargar(&g, 2, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 21 && g.v[CFG_CONSUMO_DIARIO_GAL] == 106, "80 → 21 gal, 400 → 106 gal (unidad anterior → galones)");
        v[CFG_CONSUMO_ALERTA_GAL] = 5; v[CFG_CONSUMO_DIARIO_GAL] = 10;                     /* mínimos viejos: 1,3 y 2,6 gal */
        OK(cfg_cargar(&g, 2, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 1 && g.v[CFG_CONSUMO_DIARIO_GAL] == 3 && cfg_valido(&g), "mínimos viejos: dentro del rango nuevo");
        v[CFG_CONSUMO_ALERTA_GAL] = 1000; v[CFG_CONSUMO_DIARIO_GAL] = 2000;               /* máximos viejos: 264 y 528 gal */
        OK(cfg_cargar(&g, 2, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 250 && g.v[CFG_CONSUMO_DIARIO_GAL] == 500 && cfg_valido(&g), "máximos viejos: recortados al rango nuevo");
        v[CFG_CONSUMO_ALERTA_GAL] = 4;                                                     /* fuera del rango viejo: NVS corrupta */
        g = f; OK(!cfg_cargar(&g, 2, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 5, "versión 2 con alerta 4 (fuera del rango viejo): no sirve");
        v[CFG_CONSUMO_ALERTA_GAL] = 20; v[CFG_CONSUMO_DIARIO_GAL] = NAN;
        OK(!cfg_cargar(&g, 2, CFG_N, v), "versión 2 con NaN: no sirve");
        v[CFG_CONSUMO_DIARIO_GAL] = 5000;
        v[CFG_P_MIN_PSI] = 0.5;                                              /* bar: la versión 1 sería válida salvo por el diario */
        OK(!cfg_cargar(&g, 1, CFG_N, v), "versión 1 con diario 5000 (unidad anterior): no sirve");
        v[CFG_P_MIN_PSI] = f.v[CFG_P_MIN_PSI];
        v[CFG_CONSUMO_DIARIO_GAL] = 600;                                                   /* en versión 3 (gal) 600 > 500 */
        OK(!cfg_cargar(&g, 3, CFG_N, v), "versión 3 con diario 600 gal: fuera de rango, no sirve");
        v[CFG_CONSUMO_ALERTA_GAL] = 20; v[CFG_CONSUMO_DIARIO_GAL] = 50;                    /* versión 3: tal cual, sin convertir */
        OK(cfg_cargar(&g, 3, CFG_N, v) && g.v[CFG_CONSUMO_ALERTA_GAL] == 20 && g.v[CFG_CONSUMO_DIARIO_GAL] == 50, "versión 3: se guarda tal cual (no se convierte dos veces)");
        OK(cfg_aplicar(&g, "consumo_alerta_l", false, false, 20, &(cfg_id_t){0}, &(double){0}) == CFG_DESCONOCIDO, "el nombre viejo consumo_alerta_l ya no existe");
    }
    /* P58, FR-MED-19: consumo_corte_gal > consumo_alerta_gal en los dos sentidos, y sin 0 */
    {
        cfg_t g; cfg_fabrica(&g);
        OK(g.v[CFG_CONSUMO_CORTE_GAL] == 50 && g.v[CFG_CONSUMO_CORTE_VENTANA_MIN] == 120 && g.v[CFG_CISTERNA_GAL_POR_CM] == 0, "fábrica del corte");
        OK(cfg_aplicar(&g, "consumo_corte_gal", false, false, 0, &id, &antes) == CFG_RANGO, "corte 0");
        OK(cfg_aplicar(&g, "consumo_alerta_gal", false, false, 50, &id, &antes) == CFG_RANGO, "aviso 50 con corte 50");
        OK(cfg_aplicar(&g, "consumo_alerta_gal", false, false, 49, &id, &antes) == CFG_OK, "aviso 49 con corte 50");
        OK(cfg_aplicar(&g, "consumo_corte_gal", false, false, 49, &id, &antes) == CFG_RANGO, "corte 49 con aviso 49");
        OK(cfg_aplicar(&g, "consumo_corte_gal", false, false, 50, &id, &antes) == CFG_OK && antes == 50, "corte 50 con aviso 49");
        OK(cfg_aplicar(&g, "cisterna_gal_por_cm", false, false, 0, &id, &antes) == CFG_OK, "factor 0: se acepta");
        /* un nodo de antes (20 valores) conserva los suyos, también con el aviso por encima del corte de fábrica */
        static const int AV[][2] = { { 5, 50 }, { 49, 50 }, { 50, 51 }, { 250, 251 } };
        cfg_t f; cfg_fabrica(&f); double v[CFG_N]; for (int i = 0; i < CFG_N; i++) v[i] = f.v[i];
        v[CFG_EJERCICIO_DIAS] = 60;
        for (size_t k = 0; k < 4; k++) for (int n = CFG_N_MIN; n <= CFG_CONSUMO_CORTE_GAL; n++) {
            v[CFG_CONSUMO_ALERTA_GAL] = AV[k][0];
            OK(cfg_cargar(&g, 3, n, v) && g.v[CFG_EJERCICIO_DIAS] == 60 && g.v[CFG_CONSUMO_ALERTA_GAL] == AV[k][0]
               && g.v[CFG_CONSUMO_CORTE_GAL] == AV[k][1], "blob de %d con aviso %d: corte %g", n, AV[k][0], g.v[CFG_CONSUMO_CORTE_GAL]);
        }
        OK(!cfg_cargar(&g, 3, CFG_N, v), "blob completo con el corte por debajo del aviso: dañado");
    }
    c.v[CFG_T_SECO_S] = 0;
    OK(!cfg_valido(&c), "NVS fuera de rango aceptada");
    printf("configuracion: %d fallos\n", fallos);
    return fallos != 0;
}
