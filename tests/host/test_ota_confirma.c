/* TC-OTA-A2 · FR-OTA-A2 (reglas de FR-OTA-S3/S5 de seguridad, P24 y P25) — cuándo se confirma la imagen nueva y cuándo se
 * vuelve atrás, con reloj simulado: cada condición faltando sola, tarde, nunca, protección que se para, válvula en movimiento,
 * sin imagen pendiente, y lo que se lee de la NVS. */
#include <stdio.h>
#include "ota_confirma.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
#define T 1800000LL
#define NUNCA (-1)

/* Instantes desde el inicio, o NUNCA. La protección cicla cada 100 ms desde 0, menos entre `para` y `sigue`. */
typedef struct { const char *n; int64_t bloq; bool bien; int64_t op, sana, para, sigue, mueve, quieta; ota_confirma_accion_t a; int64_t t; } caso_t;

static ota_confirma_accion_t correr(int64_t inicio, bool pendiente, const caso_t *k, int64_t *cuando)
{
    ota_confirma_t c; ota_racha_t r = { 0 };
    ota_confirma_iniciar(&c, pendiente, inicio, OTA_P_TODAS);
    for (int64_t t = 0; t <= T + 600000; t += 100) {
        uint32_t ms = (uint32_t)(inicio + t);
        if (t < k->para || t >= k->sigue) ota_racha_ciclo(&r, ms);
        if (t == k->bloq) ota_confirma_bloqueos(&c, k->bien);
        if (t == k->op) ota_confirma_operativo(&c);
        ota_confirma_ahora_t a = { ota_racha_cumplida(&r, ms), k->sana != NUNCA && t >= k->sana ? OTA_P_TODAS : OTA_P_TODAS & ~OTA_P_ADS4A,
                                   t >= k->mueve && t < k->quieta };
        ota_confirma_accion_t x = ota_confirma_evaluar(&c, &a, inicio + t);
        if (x != OTA_CONFIRMA_ESPERAR) { *cuando = t; return x; }
    }
    *cuando = NUNCA;
    return OTA_CONFIRMA_ESPERAR;
}

static void decision(void)
{
    OK(OTA_TOPE_MS == T && OTA_VENTANA_MS == 120000 && OTA_HUECO_MS == 3000 && OTA_VALVULA_MS == 300000, "los plazos decididos");
#define M OTA_CONFIRMA_MARCAR
#define V OTA_CONFIRMA_VOLVER
    static const caso_t C[] = {      /* bloq  bien  op      sana   para     sigue    mueve   quieta */
        { "todo bien",                     100, true, 20000, 1000,  0,       0,       0, 0, M, 120000 },
        { "OPERATIVO a los 10 min",        100, true, 600000, 1000, 0,       0,       0, 0, M, 600000 },
        { "OPERATIVO a los 29 min",        100, true, 1740000, 1000, 0,      0,       0, 0, M, 1740000 },
        { "OPERATIVO a los 30 min justos", 100, true, T, 1000,      0,       0,       0, 0, M, T },
        { "OPERATIVO tarde",               100, true, T + 100, 1000, 0,      0,       0, 0, V, T },
        { "nunca OPERATIVO",               100, true, NUNCA, 1000,  0,       0,       0, 0, V, T },
        { "bloqueos sin restaurar",        100, false, 20000, 1000, 0,       0,       0, 0, V, T },
        { "bloqueos sin comprobar",        NUNCA, true, 20000, 1000, 0,      0,       0, 0, V, T },
        { "una parte nunca sana",          100, true, 20000, NUNCA, 0,       0,       0, 0, V, T },
        { "una parte sana a los 5 min",    100, true, 20000, 300000, 0,      0,       0, 0, M, 300000 },
        { "la protección para 4 s a los 110 s", 100, true, 20000, 1000, 110000, 114000, 0, 0, M, 234000 },
        { "un ciclo lento de 2,5 s",       100, true, 20000, 1000,  110000,  112500,  0, 0, M, 120000 },
        { "la protección se para del todo", 100, true, 130000, 1000, 110000, T * 2,   0, 0, V, T },
        { "la protección nunca cicla",     100, true, 20000, 1000,  0,       T * 2,   0, 0, V, T },
        { "la protección vuelve 119,9 s antes del tope", 100, true, 20000, 1000, 1000, T - 119900, 0, 0, V, T },
        { "la protección vuelve 120 s antes del tope", 100, true, 20000, 1000, 1000, T - 120000, 0, 0, M, T },
        { "válvula en movimiento al vencer", 100, true, NUNCA, 1000, 0,      0,       T - 5000, T + 20000, V, T + 20000 },
        { "válvula que no para: 5 min",    100, true, NUNCA, 1000,  0,       0,       T - 5000, T * 2, V, T + 300000 },
        { "válvula que se movió antes",    100, true, NUNCA, 1000,  0,       0,       1000, T - 100, V, T },
        { "OPERATIVO mientras se espera la válvula", 100, true, T + 5000, 1000, 0, 0, T - 5000, T + 20000, V, T + 20000 },
        { "la válvula no frena confirmar", 100, true, 20000, 1000,  0,       0,       0, T * 2, M, 120000 },
        { "nada",                          NUNCA, false, NUNCA, NUNCA, 0,    T * 2,   0, 0, V, T },
    };
    /* el reloj puede empezar en cualquier valor, también alrededor de 2^31 y 2^32 ms */
    static const int64_t INI[] = { 0, 1234, (1LL << 31) - 1000, (1LL << 32) - 1000, 1LL << 40 };
    for (unsigned k = 0; k < sizeof INI / sizeof *INI; k++) for (unsigned i = 0; i < sizeof C / sizeof *C; i++) {
        int64_t t;
        ota_confirma_accion_t a = correr(INI[k], true, &C[i], &t);
        OK(a == C[i].a && t == C[i].t, "%s (inicio %lld): acción %d a los %lld ms", C[i].n, (long long)INI[k], a, (long long)t);
        a = correr(INI[k], false, &C[i], &t);
        OK(a == OTA_CONFIRMA_ESPERAR, "%s: con la imagen ya válida pide %d", C[i].n, a);
    }
}

static void secuencias(void)
{
    ota_confirma_t c;
    const ota_confirma_ahora_t bien = { true, OTA_P_TODAS, false }, mueve = { true, OTA_P_TODAS, true };
    /* el primer resultado de los bloqueos manda, en los dos sentidos */
    ota_confirma_iniciar(&c, true, 0, OTA_P_TODAS);
    ota_confirma_bloqueos(&c, false); ota_confirma_bloqueos(&c, true); ota_confirma_operativo(&c);
    OK(ota_confirma_evaluar(&c, &bien, 40) == OTA_CONFIRMA_ESPERAR, "un bloqueo perdido se dio por restaurado");
    ota_confirma_iniciar(&c, true, 0, OTA_P_TODAS);
    ota_confirma_bloqueos(&c, true); ota_confirma_bloqueos(&c, false); ota_confirma_operativo(&c);
    OK(ota_confirma_evaluar(&c, &bien, 40) == OTA_CONFIRMA_MARCAR, "un rearme posterior deshizo la comprobación");
    /* nadie miró al vencer: lo logrado después del tope no vale, ni aunque la válvula se mueva */
    ota_confirma_t d = c;
    OK(ota_confirma_evaluar(&d, &bien, T + 1) == OTA_CONFIRMA_VOLVER, "confirma pasado el tope");
    d = c;
    OK(ota_confirma_evaluar(&d, &mueve, T + 1) == OTA_CONFIRMA_ESPERAR && ota_confirma_evaluar(&d, &bien, T + 2) == OTA_CONFIRMA_VOLVER, "espera a la válvula");
    /* se sigue pidiendo volver hasta que alguien lo cierre */
    OK(ota_confirma_evaluar(&d, &bien, T + 9000) == OTA_CONFIRMA_VOLVER, "deja de pedir volver");
    ota_confirma_cerrar(&d);
    OK(ota_confirma_evaluar(&d, &bien, T + 9999) == OTA_CONFIRMA_ESPERAR, "cerrada y sigue pidiendo");
    /* marcada: una vez; una escritura fallida se repite, con límite */
    d = c; ota_confirma_marcada(&d, true);
    OK(ota_confirma_evaluar(&d, &bien, T * 2) == OTA_CONFIRMA_ESPERAR, "ya válida y pide otra vez");
    int n = 0;
    while (n < 50 && ota_confirma_evaluar(&c, &bien, 40 + n) == OTA_CONFIRMA_MARCAR) { ota_confirma_marcada(&c, false); n++; }
    OK(n == 3, "%d escrituras fallidas", n);
    /* salud: solo las partes exigidas (una que ya fallaba antes de la OTA no se exigirá) */
    for (int ex = 0; ex < 16; ex++) for (int sa = 0; sa < 16; sa++) {
        ota_confirma_iniciar(&c, true, 0, (uint8_t)ex);
        ota_confirma_bloqueos(&c, true); ota_confirma_operativo(&c);
        const ota_confirma_ahora_t a = { true, (uint8_t)sa, false };
        OK((ota_confirma_evaluar(&c, &a, 1) == OTA_CONFIRMA_MARCAR) == !(ex & ~sa), "exigidas %x, sanas %x", ex, sa);
    }
}

#define CL(...) (&(ota_clave_t){ true, sizeof (uint8_t[]){ __VA_ARGS__ }, { __VA_ARGS__ } })
#define NO_HAY (&(ota_clave_t){ 0 })
#define ILEGIBLE (&(ota_clave_t){ .hay = true })

static void lee(int linea, const ota_clave_t *e, const ota_clave_t *c, const ota_clave_t *r, bool ok, int esperado)
{
    ota_bloqueos_t g;
    bool x = ota_bloqueos_leer(e, c, r, &g);
    int v = g.bloqueo_fuga * 1000 + g.bomba_cortada * 100 + g.bloqueo_consumo * 10 + g.solo_persona;
    OK(x == ok && (!ok || v == esperado), "línea %d: %d %04d", linea, x, v);
}
#define LEE(...) lee(__LINE__, __VA_ARGS__)

static void lectura(void)                      /* esperado: fuga, bomba, consumo, persona */
{
    LEE(NO_HAY, NO_HAY, NO_HAY, true, 0);                                       /* nodo nuevo */
    LEE(CL(2, 0, 0, 0, 0, 0, 0), NO_HAY, NO_HAY, true, 0);
    LEE(CL(2, 1, 1, 0, 0, 0, 0), NO_HAY, NO_HAY, true, 1000);
    LEE(CL(2, 0, 0, 1, 1, 1, 0), NO_HAY, NO_HAY, true, 100);
    LEE(CL(2, 0, 0, 2, 0, 3, 0), NO_HAY, NO_HAY, true, 100);
    LEE(CL(1, 1, 1, 2, 0, 3), NO_HAY, NO_HAY, true, 1100);                      /* versión 1 */
    LEE(CL(3, 1, 1, 2, 0, 3, 0), NO_HAY, NO_HAY, false, 0);                     /* versión que no se conoce */
    LEE(CL(2, 1, 1, 2, 0, 3), NO_HAY, NO_HAY, false, 0);                        /* tamaño que no es el suyo */
    LEE(CL(1, 1, 1, 2, 0, 3, 0), NO_HAY, NO_HAY, false, 0);
    LEE(ILEGIBLE, NO_HAY, NO_HAY, false, 0);
    LEE(CL(2, 0, 0, 0, 0, 0, 0), CL(1, 0, 0, 1), CL(1, 0, 0), true, 0);
    LEE(CL(2, 0, 0, 0, 0, 0, 0), CL(1, 1, 0, 1), CL(1, 0, 0), true, 10);
    LEE(CL(2, 0, 0, 0, 0, 0, 0), CL(1, 1, 0, 1), CL(1, 1, 1), true, 11);
    LEE(CL(2, 0, 0, 0, 0, 0, 0), CL(1, 0, 0, 1), CL(1, 1, 1), true, 0);
    LEE(CL(2, 0, 0, 0, 0, 0, 0), CL(1, 1, 0, 1), NO_HAY, true, 11);                              /* sin el rearme: solo en persona */
    LEE(CL(2, 0, 0, 0, 0, 0, 0), ILEGIBLE, CL(1, 0, 0), true, 11);                               /* AGU-MF-76: vale el lado seguro */
    LEE(CL(2, 0, 0, 0, 0, 0, 0), CL(9, 0, 0, 0), CL(1, 0, 0), true, 11);
    LEE(NO_HAY, CL(1, 1, 0, 1), CL(1, 0, 0), false, 0);                         /* `estado` se perdió y las otras no */
    LEE(NO_HAY, NO_HAY, CL(1, 0, 0), false, 0);
    /* todas las combinaciones: solo falla si falta uno guardado */
    for (int i = 0; i < 16; i++) for (int j = 0; j < 16; j++) {
        ota_bloqueos_t a = { i & 1, i & 2, i & 4, i & 8 }, b = { j & 1, j & 2, j & 4, j & 8 };
        OK(ota_bloqueos_siguen(&a, &b) == ((i & ~j) == 0), "guardado %d, aplicado %d", i, j);
    }
}

int main(void)
{
    decision();
    secuencias();
    lectura();
    printf("TC-OTA-A2: %s\n", fallos ? "FALLO" : "ok");
    return fallos != 0;
}
