/* L2 medidor — corte por consumo anormal (A-38, FSD §6.8, FR-MED-11…17): cuenta de la ventana, balance con el nivel de la
 * cisterna, rearmes y lo que se guarda. Núcleo puro, sin ESP-IDF; lo compila tests/host. Solo decide: la válvula y la
 * bomba las mueve `proteccion` con V33–V36 y B17–B19. Todos los tiempos son del reloj monótono, en s. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define COR_TRAMOS 120                 /* la ventana se cuenta en tramos de ventana/120 (1 min con la de fábrica) */
#define COR_CAP (COR_TRAMOS + 8)
#define COR_MEDIANA_S 60               /* FR-MED-12: cada extremo del nivel es la mediana de 60 s válidos */
#define COR_HUECO_S 300u               /* FR-MED-12: un hueco mayor deja el nivel sin servir */
#define COR_ERROR_CM 2.0               /* FR-MED-12: error de medir el nivel */
#define COR_DIA_S 86400u               /* 24 h de FR-MED-13 y FR-MED-15 */
#define COR_GUARDAR_S 60u              /* FR-MED-16: como mucho una escritura cada 60 s */
#define COR_GUARDAR_CM 1.0f            /* sin pulsos, la ventana se vuelve a guardar si el nivel cambió esto */

typedef struct {
    bool casa_cerrada;
    double corte_gal;                  /* consumo_corte_gal */
    uint32_t ventana_s;                /* consumo_corte_ventana_min × 60 */
    double gal_por_cm;                 /* cisterna_gal_por_cm; 0 = sin medir */
} cor_cfg_t;

typedef enum { COR_SIN_MODO, COR_CASA_ABIERTA, COR_SIN_FACTOR, COR_REARME_EN_PERSONA, COR_ACTIVO } cor_estado_t;
const char *cor_nombre_estado(cor_estado_t e);    /* `corte_consumo` de config/state */

typedef struct { uint32_t t_s; float gal; float cm; bool hay_cm; } cor_tramo_t;   /* cm: nivel al empezar el tramo */

typedef struct {
    cor_cfg_t cfg;
    /* marcas (NVS) */
    bool bloqueo;                      /* bloqueo_consumo */
    bool solo_persona;                 /* solo_en_persona */
    bool modo_recibido;                /* modo_casa_recibido (FR-MED-17) */
    bool hay_remoto; uint32_t remoto_s;    /* último rearme a distancia, solo mientras tenga menos de 24 h */
    bool gracia; uint32_t gracia_fin_s;    /* 24 h de solo aviso tras el rearme en persona */
    /* ventana: tr[0] es el tramo más viejo */
    cor_tramo_t tr[COR_CAP];
    int n;
    bool en_permiso;                   /* hay un periodo permitido abierto: no se cuenta */
    /* nivel */
    float muestra[COR_MEDIANA_S]; int n_muestra, i_muestra;
    bool hay_cm; float cm;             /* última mediana */
    uint32_t valido_s;                 /* última lectura válida (o el arranque) */
    bool hueco; uint32_t hueco_fin_s;  /* hubo un hueco > 5 min que acabó en hueco_fin_s */
    /* solo_aviso: uno por episodio y como mucho uno cada 24 h */
    bool episodio, avisado; uint32_t aviso_s;
    uint32_t ult_s; bool inicio;       /* último segundo evaluado */
    /* guardado */
    bool ya;                           /* hay que guardar la ventana sin esperar los 60 s */
    bool cambio; float cm_guardado;    /* la ventana cambió desde la última escritura */
    uint32_t guardada_s, reloj_s; uint16_t sec; bool hay_guardada, hay_reloj, reloj_vivo;
    bool reloj_ya;                     /* las 24 h empezaron o acabaron: guardarlo ya */
    bool fallo; uint32_t fallo_s;      /* la última escritura falló */
} corte_t;

/* Lo que se guarda en cada cambio, aparte de la ventana */
typedef struct { bool bloqueo, solo_persona, remoto, modo_recibido; } cor_marcas_t;

/* Arranque. `remoto_dudoso`: el dato del último rearme a distancia falta o está dañado (con `bloqueo`, solo en persona) */
void cor_iniciar(corte_t *c, const cor_cfg_t *cfg, const cor_marcas_t *m, bool remoto_dudoso, uint32_t t_s);
cor_marcas_t cor_marcas(const corte_t *c);

/* Parámetros nuevos. `cerro`: hubo un paso de casa_cerrada de false a true, aunque aquí ya no se vea */
void cor_config(corte_t *c, const cor_cfg_t *cfg, bool cerro, uint32_t t_s);
cor_estado_t cor_estado(const corte_t *c);

typedef struct {
    bool cortar, solo_aviso;           /* como mucho uno */
    double gal;                        /* consumo que se comparó */
    int ventana_min;
    bool por_nivel;                    /* `fuente`: `nivel` si cambió más de 2 cm; si no, `medidor` */
} cor_accion_t;

typedef struct {
    uint32_t t_s;
    double gal;                        /* galones de los pulsos llegados desde el paso anterior */
    bool permitido;                    /* dentro de un periodo permitido o su margen (FR-MED-06) */
    bool nivel_valido; float nivel_cm;
} cor_entrada_t;
/* Un paso de la tarea. Con `cortar` ya quedó puesta la marca (y `solo_persona`, si toca) */
cor_accion_t cor_paso(corte_t *c, const cor_entrada_t *e);

/* Pulsación larga con las guardas cumplidas: borra las dos marcas y, con la casa cerrada, da las 24 h. false si no había marca */
bool cor_rearmar_persona(corte_t *c, uint32_t t_s);
typedef enum { CREA_OK, CREA_ESTADO, CREA_CONSUMO } cor_rearme_t;
/* ¿Se puede rearmar a distancia? No cambia nada: antes de rearmar hay que guardar el rearme en NVS (FR-MED-15) */
cor_rearme_t cor_remoto_puede(const corte_t *c);
cor_rearme_t cor_rearmar_remoto(corte_t *c, uint32_t t_s);

/* ---- NVS (FR-MED-16). La ventana es grande (≈ 1 kB) y solo se escribe si cambió; el tiempo que pasa después va en un
 * registro pequeño con el mismo número `sec`, que lleva también lo que falta de las 24 h. ---- */
#define COR_VER 1
typedef struct __attribute__((packed)) { uint16_t edad_2s; int16_t dcm; float gal; } cor_tramo_nvs_t;   /* dcm: décimas de cm */
typedef struct __attribute__((packed)) {
    uint8_t ver, n; uint16_t sec;
    uint32_t hueco_edad_s, aviso_edad_s;       /* UINT32_MAX: no hay */
    uint8_t episodio; int16_t dcm;             /* última mediana */
    cor_tramo_nvs_t tr[COR_CAP];
} cor_ventana_nvs_t;
typedef struct __attribute__((packed)) { uint8_t ver; uint16_t sec; uint32_t pasado_s, gracia_s; } cor_reloj_nvs_t;
#define COR_VENTANA_TAM(n) (offsetof(cor_ventana_nvs_t, tr) + (size_t)(n) * sizeof(cor_tramo_nvs_t))

/* ¿Qué toca escribir en t_s? La tarea escribe y dice si salió bien; si no, se reintenta a los 60 s */
bool cor_toca_ventana(const corte_t *c, uint32_t t_s);
bool cor_toca_reloj(const corte_t *c, uint32_t t_s);
size_t cor_exportar(const corte_t *c, uint32_t t_s, cor_ventana_nvs_t *v);    /* bytes que ocupa */
void cor_guardada(corte_t *c, uint32_t t_s, bool ok);
cor_reloj_nvs_t cor_exportar_reloj(const corte_t *c, uint32_t t_s);
void cor_reloj_guardado(corte_t *c, uint32_t t_s, bool ok);
/* Tras cor_iniciar. NULL o dañado: la ventana empieza en cero, o las 24 h se dan por acabadas */
void cor_restaurar(corte_t *c, const cor_ventana_nvs_t *v, size_t tam, const cor_reloj_nvs_t *r, uint32_t t_s);
