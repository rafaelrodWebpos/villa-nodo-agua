/* FSD 0.8.20 (G6), host:
 *   TC-TIME-A1 · FR-TIME-A1, FR-POR-A1: elección del servidor principal y validador de sntp_host
 *              (más la lectura de la configuración de la versión 1 con sntp_host vacío).
 *   TC-TIME-A5 · FR-TIME-A2: planificador SNTP, un servidor por intento y alternando.
 * argv[1] elige el test. */
#include <stdio.h>
#include <string.h>
#include "hora.h"
#include "portal_config.h"
#include "portal_validar.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)

static void valores(const char *v[PORTAL_N_CAMPOS], const char *sntp)
{
    memset(v, 0, sizeof(const char *) * PORTAL_N_CAMPOS);
    v[PORTAL_WIFI_SSID] = "red"; v[PORTAL_WIFI_PASS] = "clave-larga-1";
    v[PORTAL_MQTT_HOST] = "broker.example"; v[PORTAL_MQTT_PORT] = "1883";
    v[PORTAL_SITIO] = "sitio1"; v[PORTAL_ZONA] = "zona1"; v[PORTAL_SNTP_HOST] = sntp;
}

static void time_a1(void)
{
    OK(!strcmp(hora_principal("", "broker.example"), "broker.example"), "vacío → mqtt_host");
    OK(!strcmp(hora_principal(NULL, "broker.example"), "broker.example"), "NULL → mqtt_host");
    OK(!strcmp(hora_principal("ntp.example", "broker.example"), "ntp.example"), "sntp_host");
    OK(!strcmp(hora_principal("192.0.2.10", "broker.example"), "192.0.2.10"), "IPv4");
    OK(!strcmp(HORA_RESPALDO, "pool.ntp.org"), "respaldo");

    char l63[64], l64[65];
    memset(l63, 'a', 63); l63[63] = 0;
    memset(l64, 'a', 64); l64[64] = 0;
    const char *buenos[] = {"", "ntp.example", "192.0.2.10", l63};
    const char *malos[] = {l64, "ntp_casa", "ntp casa", "192.0.2.300"};
    const char *v[PORTAL_N_CAMPOS];
    portal_validacion_t r;
    for (unsigned i = 0; i < 4; i++) {
        valores(v, buenos[i]);
        portal_validar(v, &r);
        OK(r.n_errores == 0, "aceptado «%.10s»: %d errores", buenos[i], r.n_errores);
        valores(v, malos[i]);
        portal_validar(v, &r);
        OK(r.n_errores == 1 && r.error[PORTAL_SNTP_HOST], "rechazado «%.10s» con el campo nombrado", malos[i]);
    }
    valores(v, NULL);                                   /* el campo ausente del envío vale como vacío */
    portal_validar(v, &r);
    OK(r.n_errores == 0, "ausente");
    OK(!strcmp(PORTAL_NAME[PORTAL_SNTP_HOST], "sntp_host"), "name");

    /* Se guarda tal cual y vuelve igual */
    portal_config_t c;
    valores(v, "ntp.example");
    OK(portal_config_desde(v, &c) == 0 && !strcmp(c.sntp_host, "ntp.example") && c.version == 2, "guardar");
    char puerto[6];
    const char *w[PORTAL_N_CAMPOS];
    portal_config_valores(&c, puerto, w);
    OK(w[PORTAL_SNTP_HOST] && !strcmp(w[PORTAL_SNTP_HOST], "ntp.example"), "leer");

    /* Versión 1 de la NVS (nodos instalados): se migra con sntp_host vacío, todo lo demás igual */
    portal_config_v1_t v1;
    memset(&v1, 0, sizeof v1);
    v1.version = 1; strcpy(v1.wifi_ssid, "red"); strcpy(v1.mqtt_host, "broker.example"); v1.mqtt_port = 1883;
    strcpy(v1.sitio, "sitio1"); strcpy(v1.zona, "zona1"); strcpy(v1.mqtt_pass, "x");
    OK(portal_config_leer(&v1, sizeof v1, &c) == 0 && c.version == 2 && c.sntp_host[0] == 0 &&
       !strcmp(c.mqtt_host, "broker.example") && c.mqtt_port == 1883 && !strcmp(c.zona, "zona1") &&
       !strcmp(c.mqtt_pass, "x"), "migración v1");
    portal_config_t c2;
    OK(portal_config_leer(&c, sizeof c, &c2) == 0 && !memcmp(&c, &c2, sizeof c), "v2 tal cual");
    portal_config_t roto = c;                           /* NVS corrupta: una cadena sin su NUL */
    memset(roto.zona, 'z', sizeof roto.zona);
    OK(portal_config_leer(&roto, sizeof roto, &c2) == -1, "v2 con zona sin terminar");
    portal_config_v1_t r1 = v1;
    memset(r1.mqtt_pass, 'p', sizeof r1.mqtt_pass);
    OK(portal_config_leer(&r1, sizeof r1, &c2) == -1 && c2.mqtt_pass[0] == 0, "v1 con clave sin terminar, sin restos");
    v1.version = 7;
    OK(portal_config_leer(&v1, sizeof v1, &c) == -1, "versión desconocida");
    OK(portal_config_leer(&v1, sizeof v1 - 1, &c) == -1, "tamaño raro");
    printf("TC-TIME-A1: %s\n", fallos ? "FALLO" : "ok");
}

static void time_a5(void)
{
    hora_sntp_t h;
    hora_iniciar(&h);
    hora_red_lista(&h);                                     /* T08 */
    /* Principal sin respuesta y respaldo con ella */
    OK(hora_tick(&h, 0) == HORA_PEDIR && !hora_al_respaldo(&h), "1.er intento al principal");
    OK(hora_tick(&h, 10000) == HORA_PEDIR && !hora_al_respaldo(&h), "mismo intento, mismo servidor");
    OK(hora_tick(&h, 20000) == HORA_PEDIR && !hora_al_respaldo(&h), "mismo intento");
    OK(hora_tick(&h, 30000) == (HORA_FALLO | HORA_PEDIR) && hora_al_respaldo(&h), "tras el fallo, al respaldo");
    hora_sincronizada(&h, 35000);
    OK(h.sincronizado, "sincroniza en el primer intento al respaldo");

    /* Los dos sin respuesta 5 min: alterna cada 30 s, pide cada ≤ 15 s (tick de 10 s) */
    hora_iniciar(&h);
    hora_red_lista(&h);
    int cambios = 0, peticiones = 0, seguidos = 0;
    bool previo = false, primero = true;
    int64_t ult_pet = 0, max_hueco = 0;
    for (int64_t t = 0; t <= 300000; t += HORA_TICK_MS) {
        unsigned a = hora_tick(&h, t);
        if (a & HORA_PEDIR) {
            if (!primero && t - ult_pet > max_hueco) max_hueco = t - ult_pet;
            ult_pet = t; peticiones++;
            bool r = hora_al_respaldo(&h);
            if (primero) OK(!r, "empieza por el principal");
            else if (r != previo) { cambios++; OK(a & HORA_FALLO, "cambia solo tras un fallo"); }
            else if (a & HORA_FALLO) seguidos++;
            previo = r; primero = false;
        }
    }
    OK(seguidos == 0, "dos intentos seguidos al mismo servidor tras un fallo: %d", seguidos);
    OK(cambios == 10, "alternancias en 5 min: %d", cambios);
    OK(max_hueco <= 15000 && peticiones == 31, "peticiones %d, hueco máx %lld", peticiones, (long long)max_hueco);

    /* Resincronización: empieza por el principal aunque el último intento fuera al respaldo */
    hora_sincronizada(&h, 310000);
    OK(hora_tick(&h, 310000 + HORA_RESYNC_MS) == HORA_PEDIR && !hora_al_respaldo(&h), "resync al principal");
    /* Un fallo de la resincronización no invalida y la siguiente, en 1 h, también al principal */
    int64_t f = 310000 + HORA_RESYNC_MS + HORA_INTENTO_MS;
    OK(hora_tick(&h, f) == HORA_FALLO && h.sincronizado && !hora_al_respaldo(&h), "fallo con hora");
    /* Tras wifi_up sin hora y con el último intento al respaldo: el siguiente, al principal */
    hora_iniciar(&h);
    hora_red_lista(&h);
    hora_tick(&h, 0);
    hora_tick(&h, 30000);                                   /* fallo: ahora al respaldo */
    OK(hora_al_respaldo(&h), "al respaldo antes de la caída");
    hora_red_lista(&h);                                     /* wifi_down y wifi_up a mitad del intento */
    OK(hora_tick(&h, 41000) == HORA_PEDIR && !hora_al_respaldo(&h), "tras wifi_up, al principal");
    /* Con hora: wifi_up no adelanta la resincronización (clima:FR-TIME-04) */
    hora_sincronizada(&h, 50000);
    hora_red_lista(&h);
    OK(hora_tick(&h, 60000) == HORA_NADA, "con hora, sin petición extra tras wifi_up");

    /* A-39: una hora anterior al build no cuenta como sincronización (FR-TIME-02) y se sigue pidiendo (FR-TIME-06) */
    const int64_t B = 1766000000;
    hora_iniciar(&h);
    hora_red_lista(&h);
    hora_tick(&h, 0);
    OK(!hora_respuesta(&h, 1000, B - 1, B) && !h.sincronizado, "un segundo antes del build no vale");
    OK(hora_tick(&h, 10000) == HORA_PEDIR && !hora_al_respaldo(&h), "sigue el mismo intento, sin esperar 1 h");
    OK(!hora_respuesta(&h, 11000, 0, B), "1970 no vale");
    OK(hora_tick(&h, 20000) == HORA_PEDIR, "pide otra vez");
    OK(hora_tick(&h, 30000) == (HORA_FALLO | HORA_PEDIR) && hora_al_respaldo(&h), "un principal con hora mala da paso al respaldo");
    OK(hora_respuesta(&h, 31000, B, B) && h.sincronizado && !h.intento, "la hora del build vale");
    OK(hora_tick(&h, 40000) == HORA_NADA, "con hora buena, sin más peticiones");
    /* Un servidor que siempre da una hora vieja: el hueco entre peticiones nunca pasa de 15 s */
    hora_iniciar(&h);
    hora_red_lista(&h);
    int mudos = 0;
    for (int64_t t = 0; t <= 300000; t += HORA_TICK_MS) {
        if (!(hora_tick(&h, t) & HORA_PEDIR)) mudos++;
        hora_respuesta(&h, t + 100, B - 86400, B);
    }
    OK(mudos == 0 && !h.sincronizado, "ticks sin petición con hora vieja: %d", mudos);
    /* La resincronización trae una hora vieja: deja de valer y se vuelve a pedir ya */
    hora_sincronizada(&h, 310000);
    OK(hora_tick(&h, 310000 + HORA_RESYNC_MS) == HORA_PEDIR, "toca resincronizar");
    OK(!hora_respuesta(&h, 310100 + HORA_RESYNC_MS, B - 5, B) && !h.sincronizado, "la hora vieja quita la validez");
    OK(hora_tick(&h, 320000 + HORA_RESYNC_MS) == HORA_PEDIR, "pide en el siguiente tick");
    /* Fecha de build que no se entiende: nunca hay hora válida (igual que hora_es_valida) */
    OK(!hora_respuesta(&h, 0, B, -1) && !h.sincronizado, "build desconocido");
    printf("TC-TIME-A5: %s\n", fallos ? "FALLO" : "ok");
}

int main(int argc, char **argv)
{
    const char *q = argc > 1 ? argv[1] : "";
    if (!strcmp(q, "a1")) time_a1();
    else if (!strcmp(q, "a5")) time_a5();
    else { time_a1(); time_a5(); }
    return fallos ? 1 : 0;
}
