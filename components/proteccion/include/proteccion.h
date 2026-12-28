/* L2 proteccion — la tarea de protección sin hardware (FSD §5–§9, §12): une los núcleos
 * probados (fugas, valvula, bomba, energia, interfaz) con las lecturas de los drivers.
 * Núcleo puro, sin ESP-IDF; lo compila tests/host. El adaptador lo llama cada 10 ms con
 * las entradas crudas y aplica las salidas; no hace llamadas de red (§2.3). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "bomba.h"
#include "corte.h"
#include "energia.h"
#include "es.h"
#include "fugas.h"
#include "interfaz.h"
#include "valvula.h"

#define PROT_N_SONDAS 8
#define PROT_PERIODO_MS 10u            /* paso de la tarea (FR-VAL-05: ≤ 100 ms con el antirrebote) */
#define PROT_FALLA_SONDA_MS 5000u      /* FR-SON-02 */
#define PROT_FUGA_OLVIDO_MS 60000u     /* P52: sin ninguna lectura buena tanto tiempo, lo mojado que venga es otra fuga */
#define PROT_SIN_MEDIDAS_MS 5000u     /* P54, FR-IO-08: 20 ciclos sin medidas; el peor ciclo calculado, 1,3 s × 3 */
#define PROT_PASO_TOPE_MS 250u        /* P54: lo más que suma un paso */
#define PROT_MEDIDAS_VUELVEN 3        /* P54: entregas seguidas para volver a creerlas, como P49 */
#define PROT_FALLA_VREF_MS 5000u       /* FR-SON-04 (FSD 0.7.1) */
/* A-22: `ok` de `visibilidad` solo tras 3 × PROT_FALLA_VREF_MS seguidos de lecturas buenas. Solo cambia lo que se
 * publica: g_ciego, la válvula, el LED y los eventos siguen con sus propias reglas. */
#define PROT_VIS_OK_MS 15000u
#define PROT_VIS_HUECO_MS 5000u        /* 20 lecturas perdidas: sin lecturas no hay prueba, la cuenta empieza de nuevo */
#define PROT_CIEGO_MIN_SONDAS 2        /* FR-SON-05: N = 2 (H-93) */
#define PROT_CIEGO_REARME_MS 60000u    /* FR-SON-06 (F12): tiempo seguido sin g_ciego para volver a avisar `ciego` */
#define PROT_AVISO_REARME_MS 60000u    /* P59: lo mismo, por falla, para volver a avisar `falla_sonda`, `falla_vref` y `falla_adc` */
#define PROT_FLOTADOR_FALLA_S 600u     /* FR-BOM-10: 10 min */
#define PROT_FLOTADOR_PEGADO_S 600u    /* FR-BOM-11: 10 min (P39) */
#define PROT_FLOTADOR_MARGEN_PCT 10    /* FR-BOM-11: nivel < nivel_flotador_pct − 10 */
#define PROT_NIVEL_LECTURAS 3          /* FR-NIV-02 (P40): lecturas seguidas para cambiar la validez */

/* Valores de fábrica de §19 (la configuración por MQTT, §16, es de la Fase 2) */
typedef struct {
    bool sonda_activa[PROT_N_SONDAS];
    uint32_t t_carrera_max_s;
    int ejercicio_dias, ejercicio_hora;
    int nivel_critico_pct, nivel_rearme_pct, intentos_max;
    int nivel_flotador_pct;                  /* P39: nivel al que conmuta el flotador */
    uint32_t t_rearme_s;
    int rango_transductor_cm, altura_util_cm;
    float i_marcha_a, i_seco_a, p_min_psi;   /* i_seco_a ≤ 0: sin configurar */
    uint32_t t_seco_s;
    int ciclado_max;
    uint32_t ciclado_ventana_s;
    bool zumbador_activo;
    uint32_t zumbador_min;
    bool casa_cerrada;                       /* FR-SON-05 (P22): de fábrica true */
    double corte_gal, cisterna_gal_por_cm;   /* §6.8 (P58); factor 0 = sin medir */
    uint32_t corte_ventana_s;
} prot_config_t;
void prot_config_fabrica(prot_config_t *c);

/* Lo que se guarda en NVS (FR-PER-01) */
typedef struct {
    bool bloqueo_fuga;
    val_cerrada_por_t cerrada_por;
    bom_estado_t bomba;
    bom_motivo_t motivo;
    int n_cortes;          /* cortes por seco de las últimas 24 h */
    bool rearme_reciente;  /* rearme de hace 10 min o menos (P20; FR-PER-01, Q-06) */
    uint8_t cierre;        /* cierre de la válvula a medias (val_t.cierre, V31) */
    cor_marcas_t consumo;  /* §6.8: `bloqueo_consumo`, `solo_en_persona`, rearme a distancia y `modo_casa_recibido` */
    bool remoto_dudoso;    /* solo al leer: el dato del rearme a distancia falta o está dañado */
    bool dudoso;           /* lo guardado existe y no se pudo leer o no se entiende (decisión del 27-dic): bomba CORTADA, la válvula
                            * se queda como está y nada abre hasta la pulsación larga. En la NVS, en su propia clave */
} prot_persistente_t;

/* AGU-MF-76: el corte por consumo va en dos claves aparte, y en las de FR-PER-01 queda un valor que un firmware
 * anterior conoce (`orden`): con él, la válvula sigue cerrada y la bomba cortada. En la NVS se escribe primero lo de
 * FR-PER-01, luego el rearme y al final la marca: un corte de luz a mitad deja un cierre normal, nunca una marca sin cierre. */
typedef struct __attribute__((packed)) { uint8_t ver, bloqueo, cruce, modo; } prot_consumo_nvs_t;   /* cruce: bit 0, cerrada_por; bit 1, motivo */
typedef struct __attribute__((packed)) { uint8_t ver, solo_persona, remoto; } prot_remoto_nvs_t;
void prot_a_nvs(prot_persistente_t *p, prot_consumo_nvs_t *c, prot_remoto_nvs_t *r);
/* Tras prot_persistente_sanear. NULL: la clave no está (nodo nuevo o que se actualiza: sin marcas). `ok` false: está pero
 * no se puede leer, y vale el lado seguro (`bloqueo_consumo` puesto y rearme solo en persona) */
void prot_de_nvs(prot_persistente_t *p, const prot_consumo_nvs_t *c, bool c_ok, const prot_remoto_nvs_t *r, bool r_ok);

/* S1-04: deja cada campo leído de NVS dentro de su rango. Un valor fuera de rango (NVS
 * corrupta o manipulada) se sustituye por el conservador: `cerrada_por` = fuga si hay
 * `bloqueo_fuga` (si no, ninguno), permiso CORTADA (motivo orden) y n_cortes acotado.
 * Devuelve true si cambió algo. FR-PER-02: nunca pone `bloqueo_fuga` en 0 ni PERMITIDA. */
bool prot_persistente_sanear(prot_persistente_t *p);

/* FR-PER-04: estado de la NVS al arrancar. Con BORRADA o INIT, permiso CORTADA (motivo orden);
 * devuelve el `motivo` del evento `falla_nvs`, o NULL si la NVS está bien. Con la NVS bien y `dudoso`, `ilegible`. */
typedef enum { PNVS_OK, PNVS_BORRADA, PNVS_INIT } prot_nvs_t;
const char *prot_arranque_nvs(prot_persistente_t *p, prot_nvs_t e);
/* FR-PER-04: una escritura fallida; true solo la primera vez del arranque (*ya empieza en false) */
bool prot_nvs_escritura_fallida(bool *ya);

typedef struct {
    uint32_t t_ms;          /* reloj monótono en ms (las diferencias aguantan el desborde) */
    uint32_t t_s;           /* reloj monótono en s */
    /* digitales crudas, ya con su polaridad resuelta (true = activo) */
    bool fin_abierta, fin_cerrada, flotador_agua, red_presente, boton;
    /* medidas analógicas: solo cuando hay_medidas (cada 250 ms) */
    bool hay_medidas;
    bool ads_ok[ES_N_ADS];
    bool ads_repetida[ES_N_ADS];    /* P49: sus valores son la última lectura buena, no una nueva */
    bool ads_fresca[ES_N_ADS];      /* P52: en este ciclo hubo lectura; con !ads_ok, sus sondas solo cuentan para la fuga */
    float v_sonda[PROT_N_SONDAS];   /* V en el ADS */
    float v_nivel, v_presion, v_bat, v_ref;   /* v_ref: A3 del 0x4A (FSD 0.6.0) */
    bool hay_corriente;
    float i_rms;
    /* hora (FR-EJE-01) y conectividad (LED, prioridad 4) */
    bool hora_valida;
    int hora_local;
    uint32_t ahora_s;                   /* hora UTC: solo para el ts de lo que se encola; ningún plazo (FR-TIME-A4) */
    bool conectado;
    bool nvs_falla;                     /* FR-LOC-07: hubo un falla_nvs en este arranque */
    /* orden MQTT ya validada en su forma (FR-ORD-02), como mucho una por paso */
    enum { PORD_NINGUNA, PORD_CERRAR, PORD_ABRIR, PORD_EJERCICIO, PORD_POSPONER,
           PORD_CORTAR, PORD_PERMITIR, PORD_REARMAR, PORD_REARMAR_CONSUMO /* medidor/set, FR-MED-15 */ } orden;
    bool rearme_guardado;               /* con PORD_REARMAR_CONSUMO: el rearme ya está en la NVS */
    /* corte por consumo (§6.8) */
    double consumo_gal;                 /* galones de los pulsos llegados desde el paso anterior */
    bool consumo_permitido;             /* periodo permitido o su margen (FR-MED-06) */
    bool modo_recibido;                 /* llegó un config/set de casa_cerrada (FR-MED-17) */
    bool casa_cerro;                    /* casa_cerrada pasó de false a true, aunque ya haya vuelto a cambiar */
} prot_entrada_t;

typedef enum {
    PEV_VAL,             /* a = fila, b = desde, c = hacia, d = evento (línea A1) */
    PEV_BOM,             /* a = fila, b = desde, c = hacia, d = evento (línea A2) */
    PEV_SON,             /* a = sonda 1…8, b = clase o -1 si el ADS falla (línea A3) */
    PEV_FUGA,            /* a = sonda */
    PEV_FALLA_SONDA,     /* a = sonda, b = clase o -1 */
    PEV_FALLA_VALVULA,
    PEV_MOVIMIENTO_MANUAL,
    PEV_BOMBA_BLOQUEADA,
    PEV_CICLADO,         /* a = arranques, b = válvula abierta */
    PEV_BATERIA,         /* a = estado (ene_estado_t) */
    PEV_FALLA_ADC,       /* a = índice del ADS (0…2) */
    PEV_RECHAZO,         /* a = 1 válvula (fuga_activa) / 2 bomba (sin_agua) / 3 válvula (sondas_en_falla, V25) / 4 bomba (nivel_bajo, B16) / 5 válvula (bateria_critica, V26) / 6 estado (válvula, V28 y V37; bomba, B20) / 7 la marca del corte por consumo (V36, B19) por pulsación larga */
    PEV_FLOTADOR_FALLA,  /* a = 1 declarada (FR-BOM-10), 0 terminada */
    PEV_FLOTADOR_PEGADO, /* a = 1 declarado (FR-BOM-11), 0 terminado */
    PEV_VREF,            /* a = 1 se usa la referencia nominal, 0 vuelve la medida */
    PEV_FALLA_VREF,      /* a = 1 referencia en falla 5 s (evento falla_vref, FR-SON-04), 0 terminada */
    PEV_PORTAL,          /* FR-LOC-06 aceptada: línea A10, borrar Wi-Fi/MQTT/zona/sitio y reiniciar */
    PEV_ESTADO,          /* línea A11: a = cerrada_por, b = bloqueo_fuga, c = intentos (Q-06) */
    PEV_CONSUMO,         /* §6.8: a = 1 corte, 0 solo aviso; b = décimas de galón, c = ventana en min, d = 1 si se restó el nivel */
    PEV_REARME_CONSUMO,  /* a = 1 en persona, 0 a distancia */
    PEV_CIEGO,           /* a = 1 empieza un episodio (evento `ciego`, FR-SON-06), 0 termina (60 s sin g_ciego); independiente de la válvula */
    PEV_CONFIRMADO,      /* la pulsación larga confirmó los bloqueos que no se pudieron leer */
} prot_ev_tipo_t;

typedef struct { prot_ev_tipo_t tipo; int a, b, c, d; } prot_evento_t;

/* Peor ciclo medido (auditoría P07-2): los 3 ADS caen a la vez con la casa cerrada y 8 sondas activas = 23 eventos.
 * 32 deja holgura; lo que no cabe se cuenta en `n_ev_perdidos` y la tarea lo muestra en la consola. */
#define PROT_MAX_EVENTOS 32
typedef struct {
    bool in1, in2, rele, led_verde, led_rojo, zumbador;
    prot_evento_t ev[PROT_MAX_EVENTOS];
    int n_ev;
    int n_ev_perdidos;       /* eventos de este paso que no cupieron en `ev` (nunca debe pasar de 0) */
    bool persistir;          /* cambió algo de prot_persistente_t: guardarlo ya */
    bool persistir_antes;   /* V31: empieza o se retoma un cierre: guardar antes de mover (un arranque del motor que reinicie no lo pierde) */
    /* respuesta a la orden del paso (FR-ORD-01): rechazo con motivo, o fila 0 = ignorada
     * (se responde con el `…/state` actual) o la fila ejecutada (sale su `…/state`) */
    bool hay_resp;
    bool resp_bomba;         /* la orden era de bomba/set */
    bool resp_medidor;       /* la orden era de medidor/set */
    int resp_fila;
    const char *resp_rechazo;   /* NULL o fuga_activa | ocupado | sondas_en_falla | bateria_critica | estado |
                                 * sin_agua | nivel_bajo | bloqueada | consumo */
} prot_salida_t;

/* A-22: lo que se publica de la referencia y del lector. SIN_DATO: desde el arranque hasta poder decidir */
typedef enum { PVIS_SIN_DATO, PVIS_OK, PVIS_FALLA } prot_vis_estado_t;
typedef struct {
    prot_vis_estado_t estado;
    bool contando;                      /* hay lecturas buenas seguidas desde `desde_ms` */
    uint32_t desde_ms, ultima_ms;
} prot_vis_t;
/* P59: cuándo vuelve a salir el evento de una falla */
typedef struct {
    bool dicha;                /* ya se avisó y no han pasado 60 s seguidos sin ella */
    bool activa, callada;      /* está ahora; y esta vez no se avisó */
    uint32_t desde_ms, vista_ms;
} prot_aviso_t;

/* P53: por qué una sonda sin lectura cuenta como mojada para abrir */
typedef enum { PRET_NO, PRET_ARRANQUE, PRET_MOJADA } prot_ret_t;

typedef struct {
    prot_config_t cfg;
    val_t val;
    bom_t bom;
    corte_t corte;                      /* §6.8: su `bloqueo` es g_consumo */
    es_motor_t motor;
    bool dudoso;                        /* g_dudoso: ver prot_persistente_t */
    bool arrancado, t0_fijado;
    uint32_t t0_ms;
    uint32_t t_s;                       /* último reloj monótono visto, s (P20) */
    es_antirrebote_t ar_abierta, ar_cerrada, ar_flotador, ar_red, ar_boton;
    es_boton_t boton;
    uint8_t finales;
    bool flotador_agua, red_presente;   /* flotador_agua: el efectivo (con FR-BOM-10) */
    bool flotador_real, flotador_falla, flot_en_curso;
    uint32_t flot_desde_s;
    bool flotador_pegado, peg_en_curso;  /* FR-BOM-11 */
    uint32_t peg_desde_s;
    int niv_seguidas;                   /* FR-NIV-02 (P40): lecturas seguidas en el otro sentido */
    bool niv_conocido, niv_cand;        /* P40: la primera validez se fija tras 3 lecturas iguales */
    bool vref_nominal;
    float vref;
    bool vref_falla;                    /* FR-SON-04: nominal durante PROT_FALLA_VREF_MS */
    prot_vis_t vis_vref, vis_lector;    /* A-22: tópico `visibilidad` */
    bool ciego_activo;                  /* g_ciego en el último ciclo: `visibilidad` lo publica sin retraso (FR-IO-07) */
    bool ciego_avisado;                 /* FR-SON-06: episodio abierto, el evento `ciego` ya salió */
    uint32_t ciego_visto_ms;            /* último ciclo con g_ciego */
    bool est_hecho;                     /* A11 ya escrita al menos una vez */
    int est_cp, est_bl, est_n;          /* último A11 escrito */
    uint32_t vref_nominal_desde_ms;
    /* sondas */
    fug_sonda_t fug[PROT_N_SONDAS];
    int clase[PROT_N_SONDAS];           /* son_clase_t o -1 (ADS en falla) */
    bool mojada[PROT_N_SONDAS], confirmada[PROT_N_SONDAS];
    uint8_t retenida[PROT_N_SONDAS];    /* P53, prot_ret_t: con su ADS caído, la sonda sigue contando como mojada para abrir */
    bool fuga_dicha[PROT_N_SONDAS];     /* P52: ya se dio la fuga de esta sonda y no ha habido una lectura buena sin agua */
    uint32_t buena_ms[2];               /* última lectura buena del 0x48 y del 0x49 */
    bool en_falla[PROT_N_SONDAS], falla_avisada[PROT_N_SONDAS];
    uint32_t falla_desde_ms[PROT_N_SONDAS];
    prot_aviso_t av_sonda[PROT_N_SONDAS], av_vref, av_adc[ES_N_ADS];
    bool ads_ok[ES_N_ADS];
    /* P54: la tarea de medidas dejó de entregar */
    bool sin_medidas;
    uint32_t med_previo_ms, med_falta_ms;   /* paso anterior; tiempo sin medidas */
    int med_vueltas;
    /* medidas */
    bool nivel_valido, presion_valida;
    float nivel_cm, nivel_pct, presion_psi, vbat, i_rms;
    ene_estado_t bateria;
    bool bateria_conocida;
    ene_reap_t reap;
    sec_t seco;
    rea_t rearme;
    cic_t cic;
    bool marcha, marcha_cand;
    uint32_t marcha_cambio_ms;
    /* ejercicio y zumbador */
    uint32_t ultimo_mov_s;              /* reloj monótono (t_s) del último movimiento completo o del arranque */
    int32_t t_cierre_ms, t_apertura_ms;  /* últimos tiempos de carrera (V06, V12); -1 sin medir */
    bool pospuesto;                     /* FR-EJE-04: ya hubo un posponer_ejercicio en este ciclo */
    bool fuga_activa;
    uint32_t fuga_desde_ms;
    bool silenciado;
    uint32_t rechazo_hasta_ms, prio2_desde_ms;
    int prio_anterior;
    prot_persistente_t guardado;
} prot_t;

/* Arranque: relé en bajo hasta aquí (FR-BOM-02); restaura los valores de NVS (FR-PER-02) */
void prot_iniciar(prot_t *p, const prot_config_t *cfg, const prot_persistente_t *nvs, uint32_t t_s);
/* Un paso de 10 ms */
void prot_paso(prot_t *p, const prot_entrada_t *e, prot_salida_t *s);
prot_persistente_t prot_persistente(const prot_t *p);
/* No `g_seco`: alguna sonda activa en `mojada`, o retenida como mojada porque su ADS cayó (P53). Solo para abrir; la OTA usa prot_ota_ocupado */
bool prot_sonda_mojada(const prot_t *p);
/* FR-OTA-A1: la OTA se rechaza con la válvula en movimiento o con una sonda que cuenta como mojada,
 * incluida la retenida con su ADS caído (P53; [38], decisión del 22-dic). */
bool prot_ota_ocupado(const prot_t *p);
/* g_ciego (§5.2, FR-SON-05): casa_cerrada y (≥ 2 sondas activas en falla o referencia en falla) */
/* FR-CFG-A1: efecto inmediato de un parámetro de campo (§19, interfaz mqtt) */
void prot_reconfigurar(prot_t *p, const prot_config_t *c);
bool prot_g_bateria(const prot_t *p);   /* batería `critica` y red `ausente` (FR-ENE-04) */
bool prot_g_ciego(const prot_t *p);
