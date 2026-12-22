#pragma once
#include <stdbool.h>
typedef struct cliente_falso *esp_mqtt_client_handle_t;
typedef struct { char *topic; int topic_len; char *data; int data_len, total_data_len, current_data_offset; bool retain; } esp_mqtt_event_t;
int esp_mqtt_client_publish(esp_mqtt_client_handle_t c, const char *t, const char *d, int n, int qos, int retain);
int esp_mqtt_client_subscribe(esp_mqtt_client_handle_t c, const char *t, int qos);
int esp_mqtt_client_get_outbox_size(esp_mqtt_client_handle_t c);
