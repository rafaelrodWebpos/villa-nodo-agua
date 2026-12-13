/* L1 diagnostico — línea «autoprueba» de la consola (decisión de Rafael del 12-dic-2026, punto 11 del
 * «revisa todo»; formato común con el piloto, acordado con HARNESS el 13-dic):
 *
 *   autoprueba: v=1 motivo=arranque|hora res=ok|falla ads48=… ads49=… ads4a=… flotador=… fin=…
 *
 * Cada pieza: ok | falla | na, con un detalle opcional «:<token>». res=falla si alguna pieza es falla
 * (na no la vuelve falla). Sin ID de nodo, MAC, IP ni SSID. Núcleo puro; lo compila tests/host. */
#pragma once
#include <stdbool.h>
#include <stddef.h>

#define DIAG_AP_N_ADS          3
#define DIAG_AP_FALLOS_ADS     3        /* §7.2: falla solo tras 3 intentos fallidos seguidos */
#define DIAG_AP_ESPERA_ARR_MS  60000u   /* la línea de arranque espera a que cada ADS se decida; un ADS
                                           caído se reintenta cada 5 s (3 intentos ≈ 15 s; ×4) */
#define DIAG_AP_PERIODO_MS     3600000u /* una línea por hora */

typedef enum { DIAG_AP_NA = 0, DIAG_AP_OK, DIAG_AP_FALLA } diag_ap_estado_t;

typedef struct {
    bool ads_ultimo_ok[DIAG_AP_N_ADS];      /* el último intento de lectura de ese ADS1115 respondió */
    int ads_fallos_seguidos[DIAG_AP_N_ADS]; /* intentos fallidos seguidos (0 tras un intento bueno) */
    int ads_intentos[DIAG_AP_N_ADS];        /* intentos desde el arranque (satura; 0 = sin leer aún) */
    bool flotador_agua;                      /* valor estable (antirrebote), sin el FR-BOM-10 */
    bool flotador_falla;                     /* FR-BOM-10 declarado: sin agua con el nivel suficiente */
    bool fin_abierta, fin_cerrada;           /* valores estables de los dos fines de carrera */
} diag_ap_entrada_t;

/* ok si el último intento respondió; falla con ≥ DIAG_AP_FALLOS_ADS fallos seguidos; si no, na. */
diag_ap_estado_t diag_ap_ads(const diag_ap_entrada_t *e, int k);
/* La línea de arranque ya puede salir: ningún ADS en na. */
bool diag_ap_arranque_listo(const diag_ap_entrada_t *e);
/* Escribe la línea sin la etiqueta de ESP_LOG ni salto de línea: «v=1 motivo=… res=… …».
 * Devuelve true si el resultado es falla. */
bool diag_ap_linea(char *buf, size_t cap, bool arranque, const diag_ap_entrada_t *e);
