/* L2 ota — guardas del nodo de agua frente a una orden OTA (FSD §11). Núcleo puro. */
#pragma once
#include <stdbool.h>
#include "ota_politica.h"

/* FR-OTA-A1: con la válvula en movimiento (CERRANDO o ABRIENDO) o con alguna sonda activa en
 * «mojada», la orden se rechaza con rechazado:ocupado; si no, OTA_OK. */
ota_motivo_t ota_guarda_nodo(bool valvula_en_movimiento, bool alguna_mojada);

/* La OTA está compilada solo con CONFIG_NODO_OTA (por defecto apagada; se enciende tras la
 * auditoría de seguridad de la Fase 3). Sin ella, toda orden OTA se ignora: no hay forma de
 * activarla desde la red. */
bool ota_compilada(void);
