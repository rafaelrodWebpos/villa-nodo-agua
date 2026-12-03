/* L1 ha_discovery — configuraciones de Discovery de Home Assistant (FSD §14;
 * clima:FR-HA-01…03, FR-HA-A1): una por entidad, en
 * homeassistant/<componente>/<nodo>/<objeto>/config, con unique_id =
 * <nodo>_<objeto> (FR-HA-A1), sw_version = la versión en ejecución
 * (clima:FR-HA-02) y expire_after = 180 s en las medidas periódicas
 * (clima:FR-HA-03). Los tópicos de estado y de órdenes son los de §13.1, bajo
 * la base «~» = <sitio>/<zona>/<nodo>. Núcleo puro, sin ESP-IDF; lo compila
 * tests/host. Las funciones devuelven la longitud escrita, o -1 si no cabe
 * (el búfer queda vacío) o si la entidad no existe.
 *
 * Batería (FSD 0.4.0, §14): se anuncian la tensión y el estado ok/baja/critica
 * (P5); no hay entidad de % (con LiFePO4 la tensión no da un % fiable). */
#pragma once
#include <stddef.h>

#define HAD_PREFIJO "homeassistant"
#define HAD_EXPIRE_AFTER_S 180
/* FR-HA-A2: default_entity_id = <componente>.agua_<objeto>, igual en todas las instalaciones
 * (un solo nodo de agua por casa), para que las vistas de ha/ no dependan del sitio ni del id */
#define HAD_PREFIJO_ENTIDAD "agua_"
/* Tamaño del búfer de config que usa main.c; la prueba de host comprueba que todas caben */
#define HAD_JSON_MAX 1280
#define HAD_MODELO "Waveshare ESP32-S3-DEV-KIT-N8R8 + E/S nodo-agua"

int had_n_entidades(void);

/* «homeassistant/<componente>/<nodo>/<objeto>/config» */
int had_topico(char *buf, size_t cap, const char *nodo, int i);

/* «<nodo>_<objeto>» */
int had_unique_id(char *buf, size_t cap, const char *nodo, int i);

/* JSON de la entidad i */
int had_config_json(char *buf, size_t cap, const char *sitio, const char *zona,
                    const char *nodo, const char *fw, int i);
