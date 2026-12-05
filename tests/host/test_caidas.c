/* TC-CAI-A1 · FR-CAI-A1…A4 (FSD 0.8.20, G2): núcleo de caídas con reloj monótono simulado,
 * recorrido por la tabla real de §6.3 (con_transicion), y el `status` serializado. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "conectividad.h"
#include "conectividad_caidas.h"
#include "publicador.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static con_estado_t est;
static caidas_t cai;

/* Aplica (est, ev) con la tabla de §6.3 y lo pasa al núcleo, como main.c */
static void ev(con_evento_t e, int64_t t_s)
{
    con_transicion_t t = con_transicion(est, e, (con_guardas_t){.config_valida = true});
    OK(t.fila != NULL, "sin fila para %s en %s", con_nombre_evento(e), con_nombre_estado(est));
    caidas_transicion(&cai, est, t.siguiente, e, t_s * 1000);
    est = t.siguiente;
}

/* Las filas de OTA (T17, T19, T22) aún no están en la tabla: se pasan a mano */
static void fila(con_estado_t a, con_evento_t e, int64_t t_s)
{
    caidas_transicion(&cai, est, a, e, t_s * 1000);
    est = a;
}

static void secuencia(void)
{
    est = CON_ARRANQUE;
    caidas_iniciar(&cai);
    ev(CON_EV_FIN_ARRANQUE, 0);                          /* T01 */
    ev(CON_EV_WIFI_DOWN, 1); ev(CON_EV_WIFI_DOWN, 2);    /* T09 ×2 */
    ev(CON_EV_WIFI_UP, 3);                               /* T08 */
    ev(CON_EV_WIFI_DOWN, 4);                             /* T14 */
    ev(CON_EV_WIFI_UP, 5);                               /* T08 */
    OK(!cai.hay_ultima, "ultima_caida antes de la primera");
    ev(CON_EV_MQTT_UP, 10);                              /* T11: primera OPERATIVO */
    OK(cai.red == 0 && cai.broker == 0 && !cai.hay_ultima, "antes de la primera OPERATIVO: %u %u", cai.red, cai.broker);
    ev(CON_EV_WIFI_DOWN, 100);                           /* T16 */
    OK(cai.red == 1 && cai.broker == 0, "T16: %u %u", cai.red, cai.broker);
    ev(CON_EV_WIFI_DOWN, 110); ev(CON_EV_WIFI_DOWN, 120); ev(CON_EV_WIFI_DOWN, 130);   /* T09 ×3 */
    ev(CON_EV_WIFI_UP, 140);                             /* T08 */
    ev(CON_EV_WIFI_DOWN, 150);                           /* T14 dentro de la caída */
    ev(CON_EV_WIFI_DOWN, 160);                           /* reasociación de FR-CON-A2 (wifi_down en CONECTANDO_WIFI) */
    ev(CON_EV_WIFI_UP, 170);                             /* T08 */
    OK(cai.red == 1, "T14/reasociación sumaron: %u", cai.red);
    ev(CON_EV_MQTT_UP, 190);                             /* T11 */
    OK(cai.hay_ultima && cai.ult_tipo == CAI_RED && cai.ult_inicio_uptime_s == 100 && cai.ult_duracion_s == 90,
       "red: %d %u %u", cai.ult_tipo, cai.ult_inicio_uptime_s, cai.ult_duracion_s);
    ev(CON_EV_MQTT_DOWN, 300);                           /* T15 */
    ev(CON_EV_MQTT_DOWN, 310); ev(CON_EV_MQTT_DOWN, 320); /* T12 ×2 */
    ev(CON_EV_MQTT_UP, 345);                             /* T11 */
    OK(cai.ult_tipo == CAI_BROKER && cai.ult_inicio_uptime_s == 300 && cai.ult_duracion_s == 45,
       "broker: %d %u %u", cai.ult_tipo, cai.ult_inicio_uptime_s, cai.ult_duracion_s);
    int64_t ini = 0;
    OK(caidas_inicio(&cai, true, 1800000000, 345, 1700000000, &ini) && ini == 1799999955, "inicio %lld", (long long)ini);
    OK(!caidas_inicio(&cai, false, 1800000000, 345, 1700000000, &ini), "inicio sin hora");
    OK(!caidas_inicio(&cai, true, 1700000010, 345, 1700000000, &ini), "inicio antes del build");
    fila(CON_OTA_DESCARGA, CON_N_EVENTOS, 395);          /* T17 (evento de OTA: no es caída) */
    OK(cai.red == 1 && cai.broker == 1 && !cai.abierta, "T17 sumó");
    fila(CON_CONECTANDO_BROKER, CON_EV_MQTT_DOWN, 400);  /* T22 por mqtt_down */
    fila(CON_OPERATIVO, CON_EV_MQTT_UP, 410);            /* T11 */
    OK(cai.ult_tipo == CAI_BROKER && cai.ult_inicio_uptime_s == 400 && cai.ult_duracion_s == 10, "T22");
    fila(CON_OTA_DESCARGA, CON_N_EVENTOS, 500);          /* T17 */
    fila(CON_ARRANQUE, CON_N_EVENTOS, 510);              /* T19: el reinicio no es caída */
    OK(cai.red == 1 && cai.broker == 2, "final: red %u broker %u", cai.red, cai.broker);
}

static void tope_y_arranque(void)
{
    est = CON_OPERATIVO;
    caidas_iniciar(&cai);
    cai.red = UINT32_MAX;
    ev(CON_EV_WIFI_DOWN, 20);
    OK(cai.red == UINT32_MAX, "tope: %u", cai.red);
    caidas_iniciar(&cai);                                /* arranque nuevo */
    OK(cai.red == 0 && cai.broker == 0 && !cai.hay_ultima && !cai.abierta, "arranque");
    /* Una caída cuenta en un solo contador; duración truncada */
    est = CON_OPERATIVO;
    caidas_transicion(&cai, CON_OPERATIVO, CON_CONECTANDO_BROKER, CON_EV_MQTT_DOWN, 1000);
    caidas_transicion(&cai, CON_CONECTANDO_BROKER, CON_CONECTANDO_WIFI, CON_EV_WIFI_DOWN, 1500);   /* T14 dentro */
    caidas_transicion(&cai, CON_CONECTANDO_BROKER, CON_OPERATIVO, CON_EV_MQTT_UP, 3999);
    OK(cai.broker == 1 && cai.red == 0 && cai.ult_duracion_s == 2 && cai.ult_inicio_uptime_s == 1,
       "un contador: %u %u %u", cai.broker, cai.red, cai.ult_duracion_s);
}

static void status(void)
{
    char b[400];
    pub_status_t s = {.online = true, .fw = "1", .reset = "usb", .uptime_s = 345, .hora_valida = true};
    pub_status_json(b, sizeof b, &s);
    OK(strstr(b, "\"eventos_perdidos\":0,\"caidas_red\":0,\"caidas_broker\":0,\"ultima_caida\":null}") != NULL, "%s", b);
    s.caidas_red = 1; s.caidas_broker = 2; s.hay_ultima = true; s.ult_tipo = "broker";
    s.ult_hay_inicio = true; s.ult_inicio = 1799999955; s.ult_inicio_uptime_s = 300; s.ult_duracion_s = 45;
    pub_status_json(b, sizeof b, &s);
    const char *fin = ",\"hora_valida\":true,\"eventos_perdidos\":0,\"caidas_red\":1,\"caidas_broker\":2,"
                      "\"ultima_caida\":{\"tipo\":\"broker\",\"inicio\":1799999955,\"inicio_uptime_s\":300,\"duracion_s\":45}}";
    OK(strlen(b) > strlen(fin) && strcmp(b + strlen(b) - strlen(fin), fin) == 0, "%s", b);
    OK(strncmp(b, "{\"estado\":\"online\",\"fw\":\"1\",\"rssi\":0,\"reset\":\"usb\",\"uptime_s\":345,", 66) == 0, "orden: %s", b);
    s.ult_hay_inicio = false;
    pub_status_json(b, sizeof b, &s);
    OK(strstr(b, "\"inicio\":null,") != NULL, "%s", b);
}

int main(void)
{
    secuencia();
    tope_y_arranque();
    status();
    if (fallos) printf("%d fallos\n", fallos); else printf("TC-CAI-A1: OK\n");
    return fallos != 0;
}
