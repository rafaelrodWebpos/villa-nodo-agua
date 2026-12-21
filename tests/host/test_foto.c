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
    printf("foto: %d fallos\n", fallos);
    return fallos != 0;
}
