/* Publicador de §13. Sin E/S propia: lee la foto y las colas de la tarea de protección. */
#include "publicador_tarea.h"
#include <stdio.h>
#include <string.h>
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "es_ticks.h"
#include "cola_eventos.h"
#include "configuracion.h"
#include "fugas.h"
#include "medidor.h"
#include "ordenes.h"
#include "proteccion.h"
#include "proteccion_tarea.h"
#include "publicador.h"

static const char *TAG = "nodo";
#define PASO_MS      100u      /* FR-PUB-01: cambios en ≤ 1 s */
#define MEDIDAS_MS   60000u    /* FR-PUB-03 */
#define TOP 160

static publicador_ganchos_t s_g;
static char s_base[TOP];
static cola_ev_t s_cola;                       /* FR-PUB-04 */
static ord_limite_t s_lim;                     /* FR-ORD-05/06 (S1-01, S1-02) */
static uint32_t seg_ahora(void) { return (uint32_t)(esp_timer_get_time() / 1000000); }
static SemaphoreHandle_t s_mux;
static volatile bool s_entrar;                 /* T11 pidió FR-PUB-02 + cola */
static volatile bool s_forzar_val, s_forzar_bom;   /* orden ignorada: responder con su state (FR-ORD-01) */
static const char *s_accion_val = "", *s_accion_bom = "";
static prot_foto_t s_pub;                      /* lo último publicado */
static bool s_hay_pub;
/* FR-PUB-06: tópicos de estado, un bit cada uno. Solo los toca la tarea; s_descarte lo pone la del cliente MQTT */
enum { T_VAL, T_BOM, T_SONDA, T_FLOT = T_SONDA + 8, T_RED, T_BAT, T_VIS, T_CONF, N_T };
#define REINTENTO_MS 500u      /* publicación no aceptada: dentro del 1 s de FR-PUB-01 */
static uint32_t s_sin_conf;                    /* publicados desde la última vez que no quedaba nada pendiente */
static uint32_t s_repetir;                     /* publicados con otro suyo sin confirmar: el viejo puede llegar después */
static uint32_t s_rechazados, s_t_rechazo;     /* no aceptados: se reintentan */
static volatile bool s_forzar_conf;            /* config/set aceptado: lo pone la tarea del cliente MQTT */
static volatile bool s_descarte;               /* el cliente borró un mensaje sin confirmar */

static const char *NOMBRE_VAL[] = { "arranque", "desconocida", "abierta", "cerrada", "cerrando", "abriendo", "falla" };
static const char *NOMBRE_CP[] = { "ninguno", "fuga", "orden", "bateria", "ejercicio", "sondas", "consumo" };
static const char *NOMBRE_PERMISO[] = { "permitida", "cortada", "bloqueada" };
static const char *NOMBRE_MOTIVO[] = { NULL, "seco", "nivel", "flotador", "orden", "consumo" };
static const char *NOMBRE_BAT[] = { "ok", "baja", "critica" };
static const char *NOMBRE_VIS[] = { "sin_dato", "ok", "falla" };

static void topico(char t[TOP + 32], const char *suf)
{
    size_t n = strlen(s_base);                       /* s_base < TOP; los sufijos de §13.1 son cortos */
    memcpy(t, s_base, n);
    t[n] = '/';
    snprintf(t + n + 1, 31, "%s", suf);
}

static bool publicar(const char *suf, const char *json, int qos, bool retain)
{
    char t[TOP + 32];
    topico(t, suf);
    return esp_mqtt_client_publish(s_g.cliente(), t, json, 0, qos, retain) >= 0;
}

/* Un tópico de estado. Aunque se rechace puede haber quedado en la cola del cliente: cuenta como sin confirmar */
static void publicar_estado(int i, const char *suf, const char *json)
{
    const uint32_t b = 1u << i;
    if (s_sin_conf & b) s_repetir |= b;
    s_sin_conf |= b;
    if (publicar(suf, json, 1, true)) { s_rechazados &= ~b; return; }
    if (!s_rechazados) ESP_LOGW(TAG, "mqtt: %s no aceptado, se reintenta", suf);
    s_rechazados |= b;
    s_t_rechazo = (uint32_t)(esp_timer_get_time() / 1000);
}

/* FR-PUB-06: los tópicos que hay que volver a publicar en este paso. Con la cola del cliente vacía, todo reenvío viejo
 * ya salió por la misma conexión, y lo que se publique ahora llega después. El tamaño se lee antes que s_descarte: el
 * cliente borra y avisa con su candado tomado. */
static uint32_t por_repetir(void)
{
    uint32_t r = 0;
    if (s_sin_conf) {
        bool vacia = esp_mqtt_client_get_outbox_size(s_g.cliente()) == 0;
        if (s_descarte) { s_descarte = false; s_repetir |= s_sin_conf; }
        if (vacia) { r = s_repetir; s_sin_conf = s_repetir = 0; }
    } else s_descarte = false;
    if (s_rechazados && (uint32_t)(esp_timer_get_time() / 1000) - s_t_rechazo >= REINTENTO_MS) r |= s_rechazados;
    return r;
}

void publicador_descartado(void) { s_descarte = true; }

static pub_ts_t ts(void) { pub_ts_t t = { false, 0 }; t.valido = s_g.hora && s_g.hora(&t.t); return t; }

static void pub_valvula(const prot_foto_t *f)
{
    char j[256];
    if (pub_valvula_json(j, sizeof j, NOMBRE_VAL[f->val_estado], f->bloqueo_fuga, f->bloqueo_consumo, f->solo_persona, NOMBRE_CP[f->cerrada_por],
                         f->t_cierre_ms, f->t_apertura_ms, ts()) > 0) publicar_estado(T_VAL, "valvula/state", j);
}

static void pub_bomba(const prot_foto_t *f)
{
    char j[160];
    if (pub_bomba_json(j, sizeof j, NOMBRE_PERMISO[f->bom_estado], NOMBRE_MOTIVO[f->bom_motivo], f->intentos,
                       f->calibrada, ts()) > 0) publicar_estado(T_BOM, "bomba/state", j);
}

static const char *nombre_sonda(int c)
{
    return c == -3 ? "inactiva" : c == -2 ? NULL : c == -1 ? "indeterminada" : son_nombre((son_clase_t)c);
}

static void pub_sonda(const prot_foto_t *f, int i)
{
    const char *n = nombre_sonda(f->sonda[i]);
    char j[80], suf[8] = "fuga/0";
    if (!n) return;                                                  /* todavía sin lectura */
    suf[5] = (char)('1' + i);
    if (pub_estado_json(j, sizeof j, n, ts()) > 0) publicar_estado(T_SONDA + i, suf, j);
}

static void pub_digital(int i, const char *suf, const char *estado)
{
    char j[80];
    if (pub_estado_json(j, sizeof j, estado, ts()) > 0) publicar_estado(i, suf, j);
}

static void pub_bateria(const prot_foto_t *f)
{
    char j[100];
    if (f->bateria_conocida && pub_bateria_json(j, sizeof j, f->vbat, NOMBRE_BAT[f->bateria], ts()) > 0)
        publicar_estado(T_BAT, "bateria", j);
}

static void pub_visibilidad(const prot_foto_t *f)         /* A-22: el fin de falla_vref se ve aquí, no en un evento */
{
    char j[100];
    if (pub_visibilidad_json(j, sizeof j, NOMBRE_VIS[f->vis_vref], NOMBRE_VIS[f->vis_lector], f->ciego, ts()) > 0)
        publicar_estado(T_VIS, "visibilidad", j);
}

static void pub_medidas(const prot_foto_t *f, bool bateria)   /* FR-PUB-03; al entrar, la batería ya salió con los estados */
{
    char j[160];
    pub_ts_t t = ts();
    if (pub_medida_json(j, sizeof j, f->nivel_cm, "cm", true, f->nivel_pct, true, f->nivel_valido, t) > 0) publicar("nivel", j, 0, true);
    if (pub_medida_json(j, sizeof j, f->presion_psi, "psi", false, 0, true, f->presion_valida, t) > 0) publicar("presion", j, 0, true);
    if (pub_medida_json(j, sizeof j, f->i_rms, "A", false, 0, false, false, t) > 0) publicar("corriente_bomba", j, 0, true);
    if (bateria) pub_bateria(f);
    med_lectura_t ml;                                    /* FR-MED-04 */
    medidor_lectura(&ml);
    ml.ts_valido = t.valido; ml.ts = t.t;
    if (med_json(j, sizeof j, &ml) > 0) publicar("medidor", j, 0, true);
}

static void pub_config(const prot_foto_t *f)     /* config/state completo, retain (§13.1), con lo de §6.8 */
{
    cfg_t c;
    config_actual(&c);
    char j[960];
    int n = cfg_json(j, sizeof j, &c);
    if (n <= 0) return;
    int m = snprintf(j + n - 1, sizeof j - (size_t)n + 1, ",\"corte_consumo\":\"%s\",\"modo_casa_recibido\":%s}",
                     cor_nombre_estado((cor_estado_t)f->corte), f->modo_recibido ? "true" : "false");
    if (m > 0 && (size_t)m < sizeof j - (size_t)n + 1) publicar_estado(T_CONF, "config/state", j);
}

static void pub_uno(const prot_foto_t *f, int i)
{
    if (i == T_VAL) pub_valvula(f);
    else if (i == T_BOM) pub_bomba(f);
    else if (i < T_FLOT) pub_sonda(f, i - T_SONDA);
    else if (i == T_FLOT) pub_digital(T_FLOT, "flotador", f->flotador_agua ? "agua" : "sin_agua");
    else if (i == T_RED) pub_digital(T_RED, "red", f->red_presente ? "presente" : "ausente");
    else if (i == T_BAT) pub_bateria(f);
    else if (i == T_VIS) pub_visibilidad(f);
    else pub_config(f);
}

/* FR-PUB-01: los tópicos que cambiaron desde lo último publicado */
static uint32_t cambios(const prot_foto_t *f, const prot_foto_t *a)
{
    uint32_t m = 0;
    if (s_forzar_val || f->val_estado != a->val_estado || f->bloqueo_fuga != a->bloqueo_fuga ||
        f->bloqueo_consumo != a->bloqueo_consumo || f->solo_persona != a->solo_persona ||
        f->cerrada_por != a->cerrada_por || f->t_cierre_ms != a->t_cierre_ms || f->t_apertura_ms != a->t_apertura_ms) m |= 1u << T_VAL;
    if (s_forzar_bom || f->bom_estado != a->bom_estado || f->bom_motivo != a->bom_motivo ||
        f->intentos != a->intentos || f->calibrada != a->calibrada) m |= 1u << T_BOM;
    for (int i = 0; i < 8; i++) if (f->sonda[i] != a->sonda[i]) m |= 1u << (T_SONDA + i);
    if (f->flotador_agua != a->flotador_agua) m |= 1u << T_FLOT;
    if (f->red_presente != a->red_presente) m |= 1u << T_RED;
    if (f->bateria_conocida && (f->bateria != a->bateria || !a->bateria_conocida)) m |= 1u << T_BAT;
    if (f->vis_vref != a->vis_vref || f->vis_lector != a->vis_lector || f->ciego != a->ciego) m |= 1u << T_VIS;
    if (f->corte != a->corte || f->modo_recibido != a->modo_recibido) m |= 1u << T_CONF;   /* §6.8: sin config/set, p. ej. al acabar las 24 h */
    return m;
}

/* FR-PUB-01/06: lo que cambió y lo que toca repetir, cada tópico una vez (todo con `todo`, FR-PUB-02) */
static void pub_estados(const prot_foto_t *f, bool todo)
{
    uint32_t m = por_repetir();
    m |= todo || !s_hay_pub ? (1u << N_T) - 1u : cambios(f, &s_pub);
    s_forzar_val = s_forzar_bom = false;
    if (s_forzar_conf) { s_forzar_conf = false; m |= 1u << T_CONF; }   /* se borra antes de leer la configuración */
    for (int i = 0; i < N_T; i++) if (m & 1u << i) pub_uno(f, i);
    s_pub = *f;
    s_hay_pub = true;
}

static void pub_evento(const cev_t *ev)
{
    char j[CEV_EXTRA_LEN + 96];
    if (cev_json(j, sizeof j, ev, (uint32_t)(esp_timer_get_time() / 1000)) > 0) publicar("evento", j, 1, false);
}

static void rechazo(const char *orden, const char *accion, const char *motivo)
{
    ESP_LOGI(TAG, "ord: %s %s -> rechazado:%s", orden, accion, motivo);                      /* A6 */
    ESP_LOGW(TAG, "eve: orden_rechazada %s %s", orden, motivo);                             /* A9 */
    cev_t ev = { .tipo = "orden_rechazada", .t_ms = (uint32_t)(esp_timer_get_time() / 1000) };
    ev.ts_valido = s_g.hora && s_g.hora(&ev.ts);
    snprintf(ev.extra, sizeof ev.extra, "\"orden\":\"%s\",\"motivo\":\"%s\"", orden, motivo);
    pub_evento(&ev);
}

/* config/set (§16): FR-CFG-A1…A5 */
static void orden_config(const char *p, size_t n)
{
    char param[ORD_TXT]; ord_campo_t v;
    ord_res_t r = ord_config(p, n, param, &v);
    if (r != ORD_OK) { rechazo("config/set", "?", ord_motivo(r)); return; }
    cfg_t c; cfg_id_t id; double antes;
    config_actual(&c);
    cfg_res_t cr = cfg_aplicar(&c, param, v.tipo == ORDV_BOOL, v.b, v.num, &id, &antes);
    if (cr != CFG_OK) { rechazo("config/set", param, "payload"); return; }        /* FR-CFG-A2/A3/A4 */
    if (!ord_limite_admitir(&s_lim, ORDL_LIMITADA, seg_ahora())) { rechazo("config/set", param, "ocupado"); return; }   /* FR-ORD-05 */
    if (!config_guardar_y_aplicar(&c)) { rechazo("config/set", param, "payload"); return; }
    ESP_LOGI(TAG, "ord: config/set %s -> ok", param);                                     /* A6 */
    s_forzar_conf = true;                                         /* FR-PUB-06: lo publica la tarea, en ≤ 100 ms */
    if (id == CFG_CASA_CERRADA) config_modo_recibido();                                   /* FR-MED-17: también con el mismo valor */
    if (id == CFG_CASA_CERRADA && c.v[id] != antes) {                                     /* FR-CFG-A5 */
        cev_t ev = { .tipo = "casa_cerrada", .t_ms = (uint32_t)(esp_timer_get_time() / 1000) };
        ev.ts_valido = s_g.hora && s_g.hora(&ev.ts);
        snprintf(ev.extra, sizeof ev.extra, "\"v\":%s,\"antes\":%s", c.v[id] ? "true" : "false", antes ? "true" : "false");
        ESP_LOGW(TAG, "eve: casa_cerrada v=%d antes=%d", c.v[id] != 0, antes != 0);      /* A9 */
        pub_evento(&ev);
    }
    if ((id == CFG_CONSUMO_CORTE_GAL || id == CFG_CONSUMO_CORTE_VENTANA_MIN || id == CFG_CISTERNA_GAL_POR_CM ||
         id == CFG_GALONES_POR_PULSO) && c.v[id] != antes) {                              /* FR-MED-19 */
        cev_t ev = { .tipo = "corte_config", .t_ms = (uint32_t)(esp_timer_get_time() / 1000) };
        ev.ts_valido = s_g.hora && s_g.hora(&ev.ts);
        snprintf(ev.extra, sizeof ev.extra, "\"motivo\":\"%s\",\"v\":%.6g,\"antes\":%.6g", param, c.v[id], antes);
        ESP_LOGW(TAG, "eve: corte_config %s v=%.6g antes=%.6g", param, c.v[id], antes);   /* A9 */
        pub_evento(&ev);
    }
}

static void tarea(void *arg)
{
    (void)arg;
    uint32_t ultima_med = 0;
    for (;;) {
        vTaskDelay(ES_TICKS(PASO_MS));
        bool op = s_g.operativo();
        prot_foto_t f;
        proteccion_foto(&f);
        if (op && s_entrar) {                                        /* T11: FR-PUB-02 y luego la cola */
            s_entrar = false;
            pub_estados(&f, true);
            pub_medidas(&f, false);
            bool inactivas[8];                                       /* FR-CFG-A3: una vez tras guardar el portal */
            if (nodo_sondas_pendiente(inactivas)) {
                cev_t ev = { .tipo = "sondas_config", .t_ms = (uint32_t)(esp_timer_get_time() / 1000) };
                ev.ts_valido = s_g.hora && s_g.hora(&ev.ts);
                size_t k = (size_t)snprintf(ev.extra, sizeof ev.extra, "\"inactivas\":[");
                for (int i = 0; i < 8; i++)
                    if (inactivas[i]) k += (size_t)snprintf(ev.extra + k, sizeof ev.extra - k, "%s%d", ev.extra[k - 1] == '[' ? "" : ",", i + 1);
                snprintf(ev.extra + k, sizeof ev.extra - k, "]");
                ESP_LOGW(TAG, "eve: sondas_config %s", ev.extra);                            /* A9 */
                pub_evento(&ev);
                nodo_sondas_hecho();
            }
            ultima_med = (uint32_t)(esp_timer_get_time() / 1000);
            xSemaphoreTake(s_mux, portMAX_DELAY);
            cev_t ev;
            while (cev_sacar(&s_cola, &ev)) pub_evento(&ev);
            xSemaphoreGive(s_mux);
        } else if (op) {
            pub_estados(&f, false);
            uint32_t ahora = (uint32_t)(esp_timer_get_time() / 1000);
            if (ahora - ultima_med >= MEDIDAS_MS) { ultima_med = ahora; pub_medidas(&f, true); }
        }
        cev_t ev;                                                    /* FR-PUB-04 */
        while (proteccion_evento(&ev, 0)) {
            if (op && !s_entrar) { pub_evento(&ev); continue; }
            xSemaphoreTake(s_mux, portMAX_DELAY);
            cev_poner(&s_cola, &ev);                                 /* los no críticos se descartan */
            xSemaphoreGive(s_mux);
        }
        prot_resp_t r;                                               /* FR-ORD-01 */
        while (proteccion_respuesta(&r, 0)) {
            const char *orden = r.medidor ? "medidor/set" : r.bomba ? "bomba/set" : "valvula/set";
            const char *acc = r.medidor ? "rearmar_consumo" : r.bomba ? s_accion_bom : s_accion_val;
            if (r.rechazo) { if (op) rechazo(orden, acc, r.rechazo); continue; }
            ESP_LOGI(TAG, "ord: %s %s -> ok", orden, acc);                                   /* A6 */
            if (r.fila == 0 && !r.medidor) { if (r.bomba) s_forzar_bom = true; else s_forzar_val = true; }
        }
    }
}

static bool es(const esp_mqtt_event_t *d, const char *suf)
{
    char t[TOP + 32];
    topico(t, suf);
    size_t n = strlen(t);
    return d->topic_len == (int)n && !memcmp(d->topic, t, n);
}

void publicador_mensaje(const esp_mqtt_event_t *d)
{
    const char *orden = es(d, "valvula/set") ? "valvula/set" : es(d, "bomba/set") ? "bomba/set"
                      : es(d, "medidor/set") ? "medidor/set" : es(d, "config/set") ? "config/set" : NULL;
    if (!orden || d->current_data_offset != 0) return;              /* el resto de un mensaje troceado */
    if (d->retain) { ESP_LOGI(TAG, "ord: %s ignorada (retain)", orden); return; }   /* FR-ORD-03 */
    bool troceado = d->total_data_len > d->data_len;
    size_t n = troceado ? ORD_MAX_BYTES + 1 : (size_t)d->data_len;
    if (orden[0] == 'c') { orden_config(d->data, n); return; }
    if (orden[0] == 'm') {                                          /* FR-MED-06/10 */
        int min = 0;
        med_orden_t r = troceado ? MORD_PAYLOAD : med_orden(d->data, n, &min);
        if (r == MORD_REARMAR) {                                    /* FR-MED-15; con el límite de FR-ORD-05 */
            if (!ord_limite_admitir(&s_lim, ORDL_LIMITADA, seg_ahora()) || !proteccion_orden(PORD_REARMAR_CONSUMO)) rechazo(orden, "rearmar_consumo", "ocupado");
            return;
        }
        if (r != MORD_OK) { rechazo(orden, "permitir_consumo", med_orden_motivo(r)); return; }
        int hasta = 0;
        med_resultado_t m = medidor_permitir(min, &hasta);
        ESP_LOGI(TAG, "ord: medidor/set permitir_consumo -> ok");                             /* A6 */
        if (m == MED_EVENTO) {
            cev_t ev = { .tipo = "consumo_permitido", .t_ms = (uint32_t)(esp_timer_get_time() / 1000) };
            ev.ts_valido = s_g.hora && s_g.hora(&ev.ts);
            snprintf(ev.extra, sizeof ev.extra, "\"hasta_min\":%d", hasta);
            ESP_LOGW(TAG, "eve: consumo_permitido hasta_min=%d", hasta);                       /* A9 */
            pub_evento(&ev);
        }
        return;
    }
    static const char *const AV[] = { "cerrar", "abrir", "ejercicio", "posponer_ejercicio" };
    static const char *const AB[] = { "cortar", "permitir", "rearmar" };
    static const int PV[] = { PORD_CERRAR, PORD_ABRIR, PORD_EJERCICIO, PORD_POSPONER };
    static const int PB[] = { PORD_CORTAR, PORD_PERMITIR, PORD_REARMAR };
    ord_res_t r; int pord; ord_clase_t clase = ORDL_LIBRE;
    if (orden[0] == 'v') {
        ord_valvula_t a; ord_motivo_t m;
        r = troceado ? ORD_PAYLOAD : ord_valvula(d->data, n, &a, &m);
        if (r == ORD_OK) { s_accion_val = AV[a]; pord = PV[a]; clase = ord_clase_valvula(a); }
    } else {
        ord_bomba_t a;
        r = troceado ? ORD_PAYLOAD : ord_bomba(d->data, n, &a);
        if (r == ORD_OK) { s_accion_bom = AB[a]; pord = PB[a]; clase = ord_clase_bomba(a); }
    }
    if (r != ORD_OK) { rechazo(orden, "?", ord_motivo(r)); return; }   /* FR-ORD-02 */
    if (!ord_limite_admitir(&s_lim, clase, seg_ahora())) {           /* FR-ORD-05/06 */
        rechazo(orden, orden[0] == 'v' ? s_accion_val : s_accion_bom, "ocupado");
        return;
    }
    if (!proteccion_orden(pord)) rechazo(orden, orden[0] == 'v' ? s_accion_val : s_accion_bom, "ocupado");
}

void publicador_entrar_operativo(void)
{
    char t[TOP + 32];
    const char *subs[] = { "valvula/set", "bomba/set", "medidor/set", "config/set" };
    for (int i = 0; i < 4; i++) { topico(t, subs[i]); esp_mqtt_client_subscribe(s_g.cliente(), t, 1); }
    s_entrar = true;
}

uint32_t publicador_perdidos(void)
{
    if (!s_mux) return proteccion_ev_perdidos();
    xSemaphoreTake(s_mux, portMAX_DELAY);
    uint32_t n = s_cola.perdidos + proteccion_ev_perdidos();
    xSemaphoreGive(s_mux);
    return n;
}

void publicador_iniciar(const publicador_ganchos_t *g, const char *base)
{
    s_g = *g;
    snprintf(s_base, sizeof s_base, "%s", base);
    s_mux = xSemaphoreCreateMutex();
    cev_iniciar(&s_cola);
    ord_limite_iniciar(&s_lim);
    xTaskCreate(tarea, "publicador", 6144, NULL, 4, NULL);
}
