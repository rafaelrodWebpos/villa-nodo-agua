/* A-22 · TC-PUB-A5 · FR-IO-07: el enlace entre el núcleo y el publicador, `foto()` de main/proteccion_tarea.c de verdad.
 * Solo se corren foto() y proteccion_foto(); el resto del archivo se compila y su hardware queda sin resolver a propósito. */
#include "../../main/proteccion_tarea.c"

int64_t esp_timer_get_time(void) { return 0; }

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

int main(void)
{
    static prot_t p;
    prot_foto_t f;
    static const prot_vis_estado_t E[] = { PVIS_SIN_DATO, PVIS_OK, PVIS_FALLA };
    for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) for (int c = 0; c < 2; c++) {
        p.vis_vref.estado = E[i]; p.vis_lector.estado = E[j]; p.ciego_activo = c;
        foto(&p);
        proteccion_foto(&f);
        OK(f.vis_vref == (int)E[i] && f.vis_lector == (int)E[j] && f.ciego == (bool)c, "foto(%d, %d, %d) = %d, %d, %d", i, j, c, f.vis_vref, f.vis_lector, f.ciego);
    }
    /* P52: cada marca de cada convertidor llega a la protección, por separado: dejar_medidas() y tomar_medidas() */
    uint32_t seq = 0;
    for (int b = 0; b < 1 << (3 * ES_N_ADS); b++) {
        es_ads_t a[ES_N_ADS] = { 0 };
        prot_entrada_t e = { 0 };
        for (int k = 0; k < ES_N_ADS; k++) {
            a[k].ok = b >> k & 1; a[k].fresca = b >> (3 + k) & 1; a[k].fallos = b >> (6 + k) & 1;
            for (int c = 0; c < ES_ADS_CANALES; c++) a[k].v[c] = (float)(10 * k + c + 1);
        }
        dejar_medidas(a, true);
        tomar_medidas(&e, &seq);
        for (int k = 0; k < ES_N_ADS; k++)
            OK(e.hay_medidas && e.ads_ok[k] == a[k].ok && e.ads_fresca[k] == a[k].fresca && e.ads_repetida[k] == es_ads_repetida(&a[k]), "marcas %d del ADS %d", b, k);
        for (int i = 0; i < 8; i++) OK(e.v_sonda[i] == (float)(10 * (i / 4) + i % 4 + 1), "sonda %d", i + 1);
        OK(e.v_nivel == 21.0f && e.v_presion == 22.0f && e.v_bat == 23.0f && e.v_ref == 24.0f, "nivel, presión, batería y referencia");
        prot_entrada_t otra = { 0 };
        tomar_medidas(&otra, &seq);
        dejar_medidas(a, false);
        tomar_medidas(&otra, &seq);
        OK(!otra.hay_medidas, "una medida ya tomada, o sin listar, cuenta otra vez");
    }
    printf("foto: %d fallos\n", fallos);
    return fallos != 0;
}
