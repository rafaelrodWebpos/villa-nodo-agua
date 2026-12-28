/* TC-OTA-A2 · FR-OTA-A2 (reglas de FR-OTA-S3/S5 de seguridad, P24 y P25) — cuándo se confirma la imagen nueva y cuándo se
 * vuelve atrás, con reloj simulado: cada condición faltando sola, tarde, nunca, protección que se para, válvula en movimiento,
 * sin imagen pendiente, y lo que se lee de la NVS. */
#include <stdio.h>
#include <string.h>
#include "ota_confirma.h"
#include "ota_salud.h"

static int fallos;
#define OK(c, ...) do { if (!(c)) { fallos++; printf("FALLO %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); puts(""); } } while (0)
#define T 1800000LL
#define NUNCA (-1)

/* Instantes desde el inicio, o NUNCA. La protección cicla en OPERATIVO cada 100 ms desde `op`, menos entre `para` y `sigue`. */
typedef struct { const char *n; int64_t bloq; bool bien; int64_t op, sana, para, sigue, mueve, quieta; ota_confirma_accion_t a; int64_t t; } caso_t;

static ota_confirma_accion_t correr(int64_t inicio, bool pendiente, const caso_t *k, int64_t *cuando)
{
    ota_confirma_t c; ota_racha_t r = { 0 };
    ota_confirma_iniciar(&c, pendiente, inicio, OTA_P_TODAS);
    for (int64_t t = 0; t <= T + 600000; t += 100) {
        uint32_t ms = (uint32_t)(inicio + t);
        if (k->op != NUNCA && t >= k->op && (t < k->para || t >= k->sigue)) ota_racha_ciclo(&r, ms);
        if (t == k->bloq) ota_confirma_bloqueos(&c, k->bien);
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
        { "todo bien",                     100, true, 20000, 1000,  0,       0,       0, 0, M, 140000 },
        { "OPERATIVO a los 10 min",        100, true, 600000, 1000, 0,       0,       0, 0, M, 720000 },
        { "OPERATIVO 120 s antes del tope", 100, true, T - 120000, 1000, 0,  0,       0, 0, M, T },
        { "OPERATIVO 119,9 s antes del tope", 100, true, T - 119900, 1000, 0, 0,      0, 0, V, T },
        { "OPERATIVO tarde",               100, true, T + 100, 1000, 0,      0,       0, 0, V, T },
        { "nunca OPERATIVO",               100, true, NUNCA, 1000,  0,       0,       0, 0, V, T },
        { "bloqueos sin restaurar: ya",    100, false, 20000, 1000, 0,       0,       0, 0, V, 100 },
        { "sin restaurar y válvula en movimiento", 100, false, 20000, 1000, 0, 0,  0, 30000, V, 30000 },
        { "sin restaurar y válvula que no para", 100, false, 20000, 1000, 0, 0,    0, T * 2, V, 300100 },
        { "bloqueos sin comprobar",        NUNCA, true, 20000, 1000, 0,      0,       0, 0, V, T },
        { "una parte nunca sana",          100, true, 20000, NUNCA, 0,       0,       0, 0, V, T },
        { "una parte sana a los 5 min",    100, true, 20000, 300000, 0,      0,       0, 0, M, 300000 },
        { "4 s sin ciclo o sin OPERATIVO", 100, true, 20000, 1000,  110000,  114000,  0, 0, M, 234000 },
        { "un hueco suelto de 2,5 s",      100, true, 20000, 1000,  110000,  112500,  0, 0, M, 140000 },
        { "se para del todo",              100, true, 20000, 1000,  110000,  T * 2,   0, 0, V, T },
        { "nunca cicla",                   100, true, 20000, 1000,  0,       T * 2,   0, 0, V, T },
        { "vuelve 119,9 s antes del tope", 100, true, 20000, 1000,  30000,   T - 119900, 0, 0, V, T },
        { "vuelve 120 s antes del tope",   100, true, 20000, 1000,  30000,   T - 120000, 0, 0, M, T },
        { "válvula en movimiento al vencer", 100, true, NUNCA, 1000, 0,      0,       T - 5000, T + 20000, V, T + 20000 },
        { "válvula que no para: 5 min",    100, true, NUNCA, 1000,  0,       0,       T - 5000, T * 2, V, T + 300000 },
        { "válvula que se movió antes",    100, true, NUNCA, 1000,  0,       0,       1000, T - 100, V, T },
        { "120 s cumplidos esperando la válvula", 100, true, T - 100000, 1000, 0, 0,  T - 5000, T + 60000, V, T + 60000 },
        { "la válvula no frena confirmar", 100, true, 20000, 1000,  0,       0,       0, T * 2, M, 140000 },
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
    ota_confirma_bloqueos(&c, false); ota_confirma_bloqueos(&c, true);
    OK(ota_confirma_evaluar(&c, &bien, 40) == OTA_CONFIRMA_VOLVER, "un bloqueo perdido se dio por restaurado");
    ota_confirma_iniciar(&c, true, 0, OTA_P_TODAS);
    ota_confirma_bloqueos(&c, true); ota_confirma_bloqueos(&c, false);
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
        ota_confirma_bloqueos(&c, true);
        const ota_confirma_ahora_t a = { true, (uint8_t)sa, false };
        OK((ota_confirma_evaluar(&c, &a, 1) == OTA_CONFIRMA_MARCAR) == !(ex & ~sa), "exigidas %x, sanas %x", ex, sa);
    }
}

/* El registro de la salud de antes. Bytes escritos por ota_salud_codificar() de seguridad: "0.4.0", el lector 0x4A roto */
static const uint8_t REG[OTA_SALUD_LEN] = { 'O', 'S', 1, 0x0b, '0', '.', '4', '.', '0', [36] = 0xb7, 0x81, 0x82, 0x93 };
static void salud_previa(void)
{
    const uint8_t TODAS = OTA_P_TODAS;
    OK(OTA_SALUD_LEN == 40 && ota_salud_exigidas(REG, 40, "0.4.0", TODAS) == 0x0b, "registro bueno");
    OK(ota_salud_exigidas(REG, 40, "0.4.0", 0x06) == 0x02, "exige una parte que no está configurada");
    OK(ota_salud_exigidas(REG, 0, "0.4.0", TODAS) == TODAS, "ausente");
    OK(ota_salud_exigidas(REG, 39, "0.4.0", TODAS) == TODAS, "corto");
    uint8_t largo[41]; memcpy(largo, REG, 40);
    OK(ota_salud_exigidas(largo, 41, "0.4.0", TODAS) == TODAS, "largo");
    static const char *const OTRAS[] = { "0.4.1", "0.4", "0.4.0-b", "" };
    for (int i = 0; i < 4; i++) OK(ota_salud_exigidas(REG, 40, OTRAS[i], TODAS) == TODAS, "de otra versión: %s", OTRAS[i]);
    for (int i = 0; i < 40 * 8; i++) {                                          /* cualquier bit cambiado */
        uint8_t r[40]; memcpy(r, REG, 40); r[i / 8] ^= (uint8_t)(1 << i % 8);
        OK(ota_salud_exigidas(r, 40, "0.4.0", TODAS) == TODAS, "bit %d cambiado", i);
    }
    /* bien sumados, pero con otra marca, otro formato o la versión sin terminar */
    static const struct { int pos; uint8_t v, crc[4]; } MAL[] = { { 0, 88, { 0x82, 0xc0, 0x73, 0x2e } }, { 1, 88, { 0xab, 0x1e, 0x14, 0xd2 } }, { 2, 2, { 0xed, 0x72, 0x04, 0xfe } }, { 35, 1, { 0x21, 0xb1, 0x85, 0xe4 } } };
    for (unsigned i = 0; i < sizeof MAL / sizeof *MAL; i++) {
        uint8_t r[40]; memcpy(r, REG, 40); r[MAL[i].pos] = MAL[i].v; memcpy(r + 36, MAL[i].crc, 4);
        OK(ota_salud_exigidas(r, 40, "0.4.0", TODAS) == TODAS, "byte %d = %d con la suma buena", MAL[i].pos, MAL[i].v);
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
    salud_previa();
    printf("TC-OTA-A2: %s\n", fallos ? "FALLO" : "ok");
    return fallos != 0;
}
