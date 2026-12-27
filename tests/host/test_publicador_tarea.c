/* A-22 · TC-PUB-A6 · main/publicador_tarea.c de verdad sobre un MQTT falso: cuándo sale `visibilidad` y en qué orden.
 * La tarea es un bucle sin fin: cada vTaskDelay es un paso de 100 ms y el último vuelve con longjmp. */
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include "../../main/publicador_tarea.c"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { char t[64], d[720]; int qos, retain; uint32_t ms; } msg_t;
static msg_t g_m[20000];
static int g_n, g_pasos;
static uint32_t g_ms;
static bool g_op;
static prot_foto_t g_foto;
static cev_t g_ev[4];
static int g_nev;
static jmp_buf g_salir;
/* El cliente y el broker (TC-PUB-A6): lo publicado queda en `cola` hasta confirmarse y viaja por `hilo` en orden. Con la
 * red frenada no llega nada y cada segundo se reenvía el más viejo sin confirmar, como hace esp-mqtt. */
static int g_cola[20000], g_ncola, g_hilo[40000], g_nhilo;
static bool g_freno, g_pierde_hilo;
static int g_rechaza;
static bool g_rechazo_en_cola;                               /* da error, pero el mensaje quedó en la cola */
static int g_goteo;                                          /* volvió el broker: lo viejo sale de uno en uno, uno por segundo */
static msg_t g_ret[40];                                      /* lo que el broker tiene retenido */
static int g_nret;
static void entregar(const msg_t *m)
{
    int i = 0;
    if (!m->retain) return;
    while (i < g_nret && strcmp(g_ret[i].t, m->t)) i++;
    if (i == g_nret) g_nret++;
    g_ret[i] = *m;
}
static void red_un_paso(void)
{
    if (g_freno) {
        if (g_ms % 1000 == 0 && g_ncola && g_nhilo < 40000) g_hilo[g_nhilo++] = g_cola[0];
        return;
    }
    for (int i = 0; i < g_nhilo && !g_pierde_hilo; i++) entregar(&g_m[g_hilo[i]]);
    if (g_goteo) {
        g_nhilo = 0;
        g_ncola = g_goteo;                                   /* lo nuevo ya se confirmó; quedan los viejos */
        if (g_ms % 1000 == 0) { entregar(&g_m[g_cola[0]]); memmove(g_cola, g_cola + 1, sizeof g_cola[0] * (size_t)--g_goteo); g_ncola = g_goteo; }
        return;
    }
    g_nhilo = g_ncola = 0;
}
int esp_mqtt_client_get_outbox_size(esp_mqtt_client_handle_t c) { (void)c; return g_ncola * 50; }

int64_t esp_timer_get_time(void) { return (int64_t)g_ms * 1000; }
int esp_mqtt_client_publish(esp_mqtt_client_handle_t c, const char *t, const char *d, int n, int qos, int retain)
{
    (void)c; (void)n;
    if (g_n == 20000) { fallos++; printf("FALLO: demasiados mensajes\n"); return -1; }
    msg_t *m = &g_m[g_n++];
    snprintf(m->t, sizeof m->t, "%s", t); snprintf(m->d, sizeof m->d, "%s", d);
    m->qos = qos; m->retain = retain; m->ms = g_ms;
    if (g_rechazo_en_cola && qos) { g_rechazo_en_cola = false; g_cola[g_ncola++] = g_hilo[g_nhilo++] = g_n - 1; return -1; }
    if (g_rechaza > 0 && qos) { g_rechaza--; m->t[0] = '!'; return -1; }     /* no llega ni cuenta */
    g_hilo[g_nhilo++] = g_n - 1;
    if (qos) g_cola[g_ncola++] = g_n - 1;
    return 1;
}
int esp_mqtt_client_subscribe(esp_mqtt_client_handle_t c, const char *t, int qos) { (void)c; (void)t; (void)qos; return 1; }
void vTaskDelay(TickType_t t) { if (g_pasos-- == 0) longjmp(g_salir, 1); g_ms += t * 1000u / configTICK_RATE_HZ; red_un_paso(); }
void xTaskCreate(void (*f)(void *), const char *n, int p, void *a, int pr, void *h) { (void)f; (void)n; (void)p; (void)a; (void)pr; (void)h; }
void proteccion_foto(prot_foto_t *f) { *f = g_foto; }
bool proteccion_evento(cev_t *ev, uint32_t e) { (void)e; if (!g_nev) return false; *ev = g_ev[0]; memmove(g_ev, g_ev + 1, sizeof g_ev[0] * (size_t)--g_nev); return true; }
static uint32_t g_ev_perdidos;
uint32_t proteccion_ev_perdidos(void) { return g_ev_perdidos; }
static prot_resp_t g_resp; static bool g_hay_resp; static int g_ordenes, g_ult_orden, g_modos;
bool proteccion_respuesta(prot_resp_t *r, uint32_t e) { (void)e; if (!g_hay_resp) return false; g_hay_resp = false; *r = g_resp; return true; }
bool proteccion_orden(int o) { g_ordenes++; g_ult_orden = o; return true; }
void config_modo_recibido(void) { g_modos++; g_foto.modo_recibido = true; }
void medidor_lectura(med_lectura_t *l) { memset(l, 0, sizeof *l); }
med_resultado_t medidor_permitir(int m, int *h) { (void)m; (void)h; return MED_EVENTO; }
static cfg_t g_cfg;
void config_actual(cfg_t *c) { *c = g_cfg; }
bool config_guardar_y_aplicar(const cfg_t *c) { g_cfg = *c; return true; }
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
static const char *retenido(const char *suf)
{
    char t[64]; snprintf(t, sizeof t, "s/z/n/%s", suf);
    for (int i = 0; i < g_nret; i++) if (!strcmp(g_ret[i].t, t)) return g_ret[i].d;
    return "";
}
#define VIS(v, l, c) "{\"vref\":\"" v "\",\"lector\":\"" l "\",\"ciego\":" c "}"
static void mandar(const char *t, const char *p)
{
    esp_mqtt_event_t d; memset(&d, 0, sizeof d);
    d.topic = (char *)t; d.topic_len = (int)strlen(t); d.data = (char *)p; d.data_len = d.total_data_len = (int)strlen(p);
    publicador_mensaje(&d);
}
static void config_set(const char *p) { mandar("s/z/n/config/set", p); }
static void evento(const char *tipo) { cev_t e = { .tipo = tipo }; g_ev[g_nev++] = e; }

int main(void)
{
    const publicador_ganchos_t g = { cliente, operativo, NULL };
    cfg_fabrica(&g_cfg);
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

    /* TC-PUB-A6 · FR-PUB-06. (a) y (c): con la red sana nada se repite, ni al entrar ni con dos tópicos a la vez */
    g_foto.vis_vref = g_foto.vis_lector = PVIS_OK; g_foto.bateria_conocida = true; g_foto.vbat = 13.2f; pasos(20);
    m = g_n; publicador_entrar_operativo(); pasos(100);
    OK(cuantos(m, "bateria") == 1 && cuantos(m, "visibilidad") == 1 && cuantos(m, "valvula/state") == 1, "al entrar: bateria %d", cuantos(m, "bateria"));
    m = g_n; pasos(650);
    OK(cuantos(m, "bateria") >= 1 && cuantos(m, "visibilidad") == 0, "FR-PUB-03: bateria %d", cuantos(m, "bateria"));
    m = g_n; g_foto.ciego = true; g_foto.red_presente = !g_foto.red_presente; pasos(100);
    OK(cuantos(m, "visibilidad") == 1 && cuantos(m, "red") == 1 && cuantos(m, "valvula/state") + cuantos(m, "flotador") + cuantos(m, "evento") == 0,
       "dos tópicos a la vez: visibilidad %d, red %d", cuantos(m, "visibilidad"), cuantos(m, "red"));
    /* (b) dos cambios con la red frenada: el primero se reenvía detrás del segundo y el broker queda con el viejo */
    for (int k = 0; k < 3; k++) {
        const int freno[] = { 30, 80, 250 };
        g_freno = true; m = g_n; g_foto.ciego = false; g_foto.vis_vref = PVIS_FALLA; g_foto.sonda[2] = SON_SECA; pasos(5);
        g_foto.vis_vref = PVIS_OK; g_foto.ciego = true; evento("ciego"); pasos(freno[k]);
        OK(cuantos(m, "visibilidad") == 2, "frenada: %d publicaciones, no se insiste", cuantos(m, "visibilidad"));
        g_freno = false; pasos(1);
        pasos(49);
        OK(!strcmp(retenido("visibilidad"), VIS("ok", "ok", "true")), "freno %d: retenido viejo %s", k, retenido("visibilidad"));
        pasos(100);
        OK(cuantos(m, "visibilidad") == 3, "freno %d: %d publicaciones, una sola repetición", k, cuantos(m, "visibilidad"));
        OK(cuantos(m, "fuga/3") == (k ? 0 : 1) && cuantos(m, "evento") == 1, "se repitió otra cosa: fuga/3 %d, evento %d", cuantos(m, "fuga/3"), cuantos(m, "evento"));
    }
    /* Un cambio durante la repetición: gana el vigente */
    g_freno = true; g_foto.ciego = false; pasos(5); g_foto.ciego = true; pasos(30);
    g_freno = false; pasos(2); g_freno = true; g_foto.ciego = false; pasos(25); g_freno = false; pasos(50);
    OK(!strcmp(retenido("visibilidad"), VIS("ok", "ok", "false")), "cambio en la repetición: %s", retenido("visibilidad"));
    /* (d) rechazada 1 y 20 veces; y que cambie mientras tanto */
    for (int k = 0; k < 3; k++) {
        const int veces[] = { 1, 20, 3 };
        g_rechaza = veces[k]; g_foto.ciego = !g_foto.ciego; pasos(2);
        if (k == 2) g_foto.vis_lector = PVIS_FALLA;
        pasos(5 * veces[k] + 15);
        OK(strstr(retenido("visibilidad"), g_foto.ciego ? "\"ciego\":true" : "\"ciego\":false") && g_rechaza == 0, "rechazo %d: %s, quedan %d", k, retenido("visibilidad"), g_rechaza);
        OK(k < 2 || strstr(retenido("visibilidad"), "\"lector\":\"falla\""), "cambio durante el rechazo: %s", retenido("visibilidad"));
        m = g_n; pasos(100);
        OK(cuantos(m, "visibilidad") == 0, "rechazo %d: sigue repitiendo", k);
    }
    /* (d) dio error pero quedó en la cola, y cambia antes del reintento: el viejo se reenvía detrás del nuevo */
    g_foto.ciego = false; g_foto.vis_lector = PVIS_FALLA; pasos(50);
    g_freno = g_rechazo_en_cola = true; g_foto.ciego = true; pasos(2);
    g_foto.ciego = false; pasos(30); g_freno = false; pasos(50);
    OK(!g_rechazo_en_cola && !strcmp(retenido("visibilidad"), VIS("ok", "falla", "false")), "error con el mensaje en la cola: %s", retenido("visibilidad"));
    /* (e) el cliente borra el mensaje sin confirmar y no llegó; si lo borrado no era un estado, no se repite nada */
    g_freno = g_pierde_hilo = true; g_foto.vis_lector = PVIS_OK; m = g_n; pasos(300);
    g_ncola = 0; publicador_descartado(); g_freno = false; pasos(1); g_pierde_hilo = false; pasos(20);
    OK(strstr(retenido("visibilidad"), "\"lector\":\"ok\"") && cuantos(m, "visibilidad") == 2, "descarte: %s, %d", retenido("visibilidad"), cuantos(m, "visibilidad"));
    m = g_n; publicador_descartado(); pasos(20);
    OK(cuantos(m, "bateria") == 1, "un descarte ajeno repitió la batería: %d", cuantos(m, "bateria"));
    g_foto.ciego = !g_foto.ciego; pasos(20);
    OK(cuantos(m, "visibilidad") == 1, "descarte ajeno: %d", cuantos(m, "visibilidad"));
    /* (f) la red cae con mensajes pendientes: con la cola borrada (Wi-Fi) manda FR-PUB-02; si se conserva, se repite */
    for (int k = 0; k < 2; k++) {
        g_freno = true; g_foto.ciego = false; pasos(5); g_foto.ciego = true; pasos(12);
        g_op = false; m = g_n; pasos(50); OK(g_n == m, "publicó sin red");
        if (!k) g_ncola = g_nhilo = 0;
        g_foto.ciego = false; g_op = true; publicador_entrar_operativo(); pasos(12); g_freno = false; pasos(50);
        OK(!strcmp(retenido("visibilidad"), VIS("ok", "ok", "false")) && cuantos(m, "visibilidad") == 1 + k, "caída %d: %s, %d", k, retenido("visibilidad"), cuantos(m, "visibilidad"));
    }
    /* (g) cae solo el broker con N mensajes pendientes: salen de uno en uno detrás de lo nuevo; ≤ 5 s desde que se confirma el último */
    for (int n = 2; n <= 20; n += 6) {
        pasos(50); g_freno = true;
        for (int i = 0; i < n; i++) { g_foto.ciego = !g_foto.ciego; pasos(1); }
        g_op = false; pasos(20);
        OK(g_ncola >= n, "pendientes: %d de %d", g_ncola, n);          /* con la batería, 2 por paso */
        g_foto.vis_vref = n % 4 ? PVIS_FALLA : PVIS_OK; g_nhilo = 0; g_goteo = g_ncola; g_freno = false; m = g_n;
        g_op = true; publicador_entrar_operativo();
        while (g_goteo) pasos(1);
        pasos(50);
        char q[80]; snprintf(q, sizeof q, "{\"vref\":\"%s\",\"lector\":\"ok\",\"ciego\":%s}", n % 4 ? "falla" : "ok", g_foto.ciego ? "true" : "false");
        OK(!strcmp(retenido("visibilidad"), q) && cuantos(m, "visibilidad") == 2, "broker caído con %d: %s, %d", n, retenido("visibilidad"), cuantos(m, "visibilidad"));
    }
    g_foto.vis_vref = PVIS_OK; pasos(20);
    /* (h) config/state: una vez al entrar y una por orden; dos órdenes con la red frenada dejan retenida la última */
    pasos(700); m = g_n; publicador_entrar_operativo(); pasos(50);
    OK(cuantos(m, "config/state") == 1 && strstr(retenido("config/state"), "\"casa_cerrada\":true"), "config al entrar: %d", cuantos(m, "config/state"));
    m = g_n; config_set("{\"param\":\"casa_cerrada\",\"v\":false}"); uint32_t t0 = g_ms; pasos(50);
    v = buscar(m, "config/state");
    OK(v >= 0 && cuantos(m, "config/state") == 1 && g_m[v].ms - t0 <= 1000 && cuantos(m, "evento") == 1, "config/set: %d, eventos %d", cuantos(m, "config/state"), cuantos(m, "evento"));
    pasos(700); g_freno = true; m = g_n;
    config_set("{\"param\":\"casa_cerrada\",\"v\":true}"); pasos(120); config_set("{\"param\":\"casa_cerrada\",\"v\":false}"); pasos(20);
    OK(cuantos(m, "config/state") == 2, "config frenada: %d", cuantos(m, "config/state"));
    g_freno = false; pasos(50);
    OK(strstr(retenido("config/state"), "\"casa_cerrada\":false"), "config/state viejo retenido");
    OK(cuantos(m, "config/state") == 3, "config: %d publicaciones", cuantos(m, "config/state"));
    /* U32-1: lo que no cupo en la cola del núcleo se suma a lo que perdió la del publicador */
    uint32_t antes = publicador_perdidos(); g_ev_perdidos = 3;
    OK(publicador_perdidos() == antes + 3, "perdidos: %u, antes %u", (unsigned)publicador_perdidos(), (unsigned)antes);
    /* A-38 · §6.8: las marcas en valvula/state, el estado del corte en config/state, corte_config y rearmar_consumo */
    pasos(20);
    m = g_n; g_foto.bloqueo_consumo = true; g_foto.cerrada_por = VCP_CONSUMO; g_foto.val_estado = VAL_CERRANDO; g_foto.bom_estado = BOM_CORTADA; g_foto.bom_motivo = BMOT_CONSUMO; t0 = g_ms; pasos(10);
    OK(strstr(retenido("valvula/state"), "\"bloqueo_fuga\":false,\"bloqueo_consumo\":true,\"solo_en_persona\":false,\"cerrada_por\":\"consumo\""), "%s", retenido("valvula/state"));
    OK(strstr(retenido("bomba/state"), "\"permiso\":\"cortada\",\"motivo\":\"consumo\""), "%s", retenido("bomba/state"));
    m = g_n; g_foto.solo_persona = true; pasos(10); OK(cuantos(m, "valvula/state") == 1 && strstr(retenido("valvula/state"), "\"solo_en_persona\":true"), "solo_en_persona");
    m = g_n; g_foto.bloqueo_consumo = false; pasos(10); OK(cuantos(m, "valvula/state") == 1 && cuantos(m, "config/state") == 0, "fin de la marca");
    static const char *const EC[] = { "sin_modo", "casa_abierta", "sin_factor", "rearme_en_persona", "activo" };
    for (int k = COR_ACTIVO; k >= COR_SIN_MODO; k--) {
        char q[80]; snprintf(q, sizeof q, ",\"corte_consumo\":\"%s\",\"modo_casa_recibido\":%s}", EC[k], k % 2 ? "true" : "false");
        m = g_n; g_foto.corte = k; g_foto.modo_recibido = k % 2; t0 = g_ms; pasos(10); v = buscar(m, "config/state");
        const char *r = retenido("config/state"); size_t lr = strlen(r), lq = strlen(q);
        OK(v >= 0 && g_m[v].ms - t0 <= 1000 && cuantos(m, "config/state") == 1 && lr > lq && !strcmp(r + lr - lq, q), "corte %d: %s", k, r);
    }
    m = g_n; g_foto.modo_recibido = !g_foto.modo_recibido; pasos(10); OK(cuantos(m, "config/state") == 1, "solo cambia modo_casa_recibido");
    for (int i = 0; i < CFG_N; i++) g_cfg.v[i] = CFG_PARAMS[i].tipo == CFG_BOOL ? 0 : CFG_PARAMS[i].max;   /* el config/state más largo cabe */
    g_cfg.v[CFG_GALONES_POR_PULSO] = 0.123456; g_cfg.v[CFG_CISTERNA_GAL_POR_CM] = 123.456; g_cfg.v[CFG_P_MIN_PSI] = 12.3456;
    m = g_n; g_foto.corte = COR_REARME_EN_PERSONA; pasos(10); OK(cuantos(m, "config/state") == 1 && strstr(retenido("config/state"), "\"corte_consumo\":\"rearme_en_persona\""), "el más largo no sale");
    cfg_fabrica(&g_cfg);
    static const struct { const char *p; const char *ev; } CC[] = {
        { "{\"param\":\"consumo_corte_gal\",\"v\":80}", "\"motivo\":\"consumo_corte_gal\",\"v\":80,\"antes\":50" },
        { "{\"param\":\"consumo_corte_gal\",\"v\":80}", NULL },
        { "{\"param\":\"consumo_corte_ventana_min\",\"v\":1440}", "\"motivo\":\"consumo_corte_ventana_min\",\"v\":1440,\"antes\":120" },
        { "{\"param\":\"cisterna_gal_por_cm\",\"v\":123.456}", "\"motivo\":\"cisterna_gal_por_cm\",\"v\":123.456,\"antes\":0" },
        { "{\"param\":\"cisterna_gal_por_cm\",\"v\":0}", "\"motivo\":\"cisterna_gal_por_cm\",\"v\":0,\"antes\":123.456" },
        { "{\"param\":\"galones_por_pulso\",\"v\":0.5}", "\"motivo\":\"galones_por_pulso\",\"v\":0.5,\"antes\":1" },
        { "{\"param\":\"consumo_alerta_gal\",\"v\":6}", NULL },
        { "{\"param\":\"consumo_corte_gal\",\"v\":0}", "orden_rechazada" },
        { "{\"param\":\"consumo_corte_gal\",\"v\":1001}", "orden_rechazada" },
        { "{\"param\":\"consumo_alerta_gal\",\"v\":80}", "orden_rechazada" },
    };
    for (size_t k = 0; k < sizeof CC / sizeof CC[0]; k++) {
        pasos(110); m = g_n; t0 = g_ms; config_set(CC[k].p); pasos(10); v = buscar(m, "evento");
        OK(CC[k].ev ? v >= 0 && cuantos(m, "evento") == 1 && strstr(g_m[v].d, CC[k].ev) && g_m[v].ms - t0 <= 1000 : v < 0, "corte_config %u: %s", (unsigned)k, v < 0 ? "nada" : g_m[v].d);
        if (CC[k].ev && CC[k].ev[0] == '"') OK(v >= 0 && strstr(g_m[v].d, "\"tipo\":\"corte_config\""), "tipo del evento %u", (unsigned)k);
    }
    /* FR-MED-17: el modo cuenta como recibido también con el mismo valor; no si se rechaza ni con otro parámetro */
    pasos(110); g_modos = 0; config_set("{\"param\":\"casa_cerrada\",\"v\":true}"); OK(g_modos == 1, "mismo valor");
    config_set("{\"param\":\"casa_cerrada\",\"v\":true}"); OK(g_modos == 1, "un config/set rechazado cuenta como modo recibido");
    pasos(110); config_set("{\"param\":\"t_seco_s\",\"v\":15}"); OK(g_modos == 1, "otro parámetro cuenta como modo");
    /* rearmar_consumo: llega como una orden, con el límite de FR-ORD-05, y su rechazo dice medidor/set */
    pasos(110); g_ordenes = 0; m = g_n; mandar("s/z/n/medidor/set", "{\"accion\":\"rearmar_consumo\"}"); pasos(5);
    OK(g_ordenes == 1 && g_ult_orden == PORD_REARMAR_CONSUMO && cuantos(m, "evento") == 0, "rearmar_consumo: %d órdenes", g_ordenes);
    mandar("s/z/n/medidor/set", "{\"accion\":\"rearmar_consumo\"}"); pasos(5); v = buscar(m, "evento");
    OK(g_ordenes == 1 && v >= 0 && strstr(g_m[v].d, "\"orden\":\"medidor/set\",\"motivo\":\"ocupado\""), "dos seguidas");
    m = g_n; g_resp = (prot_resp_t){ .medidor = true, .rechazo = "consumo" }; g_hay_resp = true; pasos(5); v = buscar(m, "evento");
    OK(v >= 0 && strstr(g_m[v].d, "\"orden\":\"medidor/set\",\"motivo\":\"consumo\""), "rechazo: %s", v < 0 ? "nada" : g_m[v].d);
    m = g_n; g_resp = (prot_resp_t){ .medidor = true }; g_hay_resp = true; pasos(5); OK(cuantos(m, "valvula/state") + cuantos(m, "bomba/state") + cuantos(m, "evento") == 0, "aceptada: publica de más");
    m = g_n; mandar("s/z/n/medidor/set", "{\"accion\":\"permitir_consumo\",\"min\":30}"); pasos(5); OK(cuantos(m, "evento") == 1 && g_ordenes == 1, "permitir_consumo cambió");
    printf("publicador_tarea: %d fallos\n", fallos);
    return fallos != 0;
}
