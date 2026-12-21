/* A-22 · main/publicador_tarea.c de verdad sobre un MQTT falso: cuándo sale `visibilidad` y en qué orden.
 * La tarea es un bucle sin fin: cada vTaskDelay es un paso de 100 ms y el último vuelve con longjmp. */
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include "../../main/publicador_tarea.c"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { char t[64], d[200]; int qos, retain; uint32_t ms; } msg_t;
static msg_t g_m[400];
static int g_n, g_pasos;
static uint32_t g_ms;
static bool g_op;
static prot_foto_t g_foto;
static cev_t g_ev[4];
static int g_nev;
static jmp_buf g_salir;

int64_t esp_timer_get_time(void) { return (int64_t)g_ms * 1000; }
int esp_mqtt_client_publish(esp_mqtt_client_handle_t c, const char *t, const char *d, int n, int qos, int retain)
{
    (void)c; (void)n;
    if (g_n == 400) { fallos++; printf("FALLO: demasiados mensajes\n"); return -1; }
    msg_t *m = &g_m[g_n++];
    snprintf(m->t, sizeof m->t, "%s", t); snprintf(m->d, sizeof m->d, "%s", d);
    m->qos = qos; m->retain = retain; m->ms = g_ms;
    return 1;
}
int esp_mqtt_client_subscribe(esp_mqtt_client_handle_t c, const char *t, int qos) { (void)c; (void)t; (void)qos; return 1; }
void vTaskDelay(TickType_t t) { if (g_pasos-- == 0) longjmp(g_salir, 1); g_ms += t * 1000u / configTICK_RATE_HZ; }
void xTaskCreate(void (*f)(void *), const char *n, int p, void *a, int pr, void *h) { (void)f; (void)n; (void)p; (void)a; (void)pr; (void)h; }
void proteccion_foto(prot_foto_t *f) { *f = g_foto; }
bool proteccion_evento(cev_t *ev, uint32_t e) { (void)e; if (!g_nev) return false; *ev = g_ev[0]; memmove(g_ev, g_ev + 1, sizeof g_ev[0] * (size_t)--g_nev); return true; }
bool proteccion_respuesta(prot_resp_t *r, uint32_t e) { (void)r; (void)e; return false; }
bool proteccion_orden(int o) { (void)o; return true; }
void medidor_lectura(med_lectura_t *l) { memset(l, 0, sizeof *l); }
med_resultado_t medidor_permitir(int m, int *h) { (void)m; (void)h; return MED_EVENTO; }
void config_actual(cfg_t *c) { cfg_fabrica(c); }
bool config_guardar_y_aplicar(const cfg_t *c) { (void)c; return true; }
bool nodo_sondas_pendiente(bool i[8]) { (void)i; return false; }
void nodo_sondas_hecho(void) {}

static esp_mqtt_client_handle_t cliente(void) { return NULL; }
static bool operativo(void) { return g_op; }

static void pasos(int n) { g_pasos = n; if (!setjmp(g_salir)) tarea(NULL); }
static int buscar(int desde, const char *suf)               /* índice del primer mensaje de ese tópico, o -1 */
{
    char t[64]; snprintf(t, sizeof t, "s/z/n/%s", suf);
    for (int i = desde; i < g_n; i++) if (!strcmp(g_m[i].t, t)) return i;
    return -1;
}
static int cuantos(int desde, const char *suf) { int n = 0; for (int i = buscar(desde, suf); i >= 0; i = buscar(i + 1, suf)) n++; return n; }
static void evento(const char *tipo) { cev_t e = { .tipo = tipo }; g_ev[g_nev++] = e; }

int main(void)
{
    const publicador_ganchos_t g = { cliente, operativo, NULL };
    publicador_iniciar(&g, "s/z/n");
    pasos(20);
    OK(g_n == 0, "sin red no sale nada (%d)", g_n);

    /* La falla empezó sin red: al entrar en OPERATIVO sale el estado vigente y después el evento de la cola */
    g_foto.vis_vref = PVIS_FALLA; g_foto.vis_lector = PVIS_OK; g_foto.ciego = true;
    evento("falla_vref"); pasos(1);
    g_op = true; publicador_entrar_operativo(); pasos(1);
    int v = buscar(0, "visibilidad"), e = buscar(0, "evento");
    OK(v >= 0 && cuantos(0, "visibilidad") == 1, "visibilidad al entrar: %d", cuantos(0, "visibilidad"));
    OK(v >= 0 && !strcmp(g_m[v].d, "{\"vref\":\"falla\",\"lector\":\"ok\",\"ciego\":true}") && g_m[v].qos == 1 && g_m[v].retain, "payload, QoS y retain");
    OK(e > v && strstr(g_m[e].d, "falla_vref"), "el evento de la cola, después del estado (%d, %d)", v, e);

    /* Sin cambios: ninguna repetición, ni con las medidas de cada 60 s */
    int m = g_n; pasos(700);
    OK(cuantos(m, "visibilidad") == 0 && cuantos(m, "nivel") >= 1, "repetida sin cambio: %d", cuantos(m, "visibilidad"));

    /* Cada campo por separado sale una vez, en ≤ 1 s (FR-PUB-01), y no arrastra a los otros tópicos */
    for (int k = 0; k < 3; k++) {
        m = g_n; uint32_t t = g_ms;
        if (k == 0) g_foto.ciego = false;
        if (k == 1) g_foto.vis_vref = PVIS_OK;
        if (k == 2) g_foto.vis_lector = PVIS_FALLA;
        pasos(10);
        v = buscar(m, "visibilidad");
        OK(v >= 0 && cuantos(m, "visibilidad") == 1 && g_m[v].ms - t <= 1000, "cambio %d: %d veces", k, cuantos(m, "visibilidad"));
        OK(cuantos(m, "valvula/state") == 0 && cuantos(m, "evento") == 0, "el cambio %d no es un evento ni toca la válvula", k);
    }

    /* Un cambio con la red caída no se pierde: sale al volver */
    g_op = false; g_foto.vis_lector = PVIS_OK; m = g_n; pasos(50);
    OK(g_n == m, "publicó sin red");
    g_op = true; publicador_entrar_operativo(); pasos(1);
    v = buscar(m, "visibilidad");
    OK(v >= 0 && !strcmp(g_m[v].d, "{\"vref\":\"ok\",\"lector\":\"ok\",\"ciego\":false}"), "al volver la red: %s", v < 0 ? "nada" : g_m[v].d);

    /* Reconexión sin cambios y nodo recién arrancado: también sale (FR-PUB-02) */
    g_foto.vis_vref = g_foto.vis_lector = PVIS_SIN_DATO; pasos(5);
    m = g_n; publicador_entrar_operativo(); pasos(1);
    v = buscar(m, "visibilidad");
    OK(v >= 0 && strstr(g_m[v].d, "\"vref\":\"sin_dato\",\"lector\":\"sin_dato\""), "republicación al reconectar");
    printf("publicador_tarea: %d fallos\n", fallos);
    return fallos != 0;
}
