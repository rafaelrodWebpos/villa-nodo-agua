# L2 ota (FSD §11, heredada de clima §7 y §12). Por ahora solo los núcleos puros (también en
# tests/host). La descarga y la conexión con main van detrás de CONFIG_NODO_OTA, apagada hasta
# la auditoría de seguridad de la Fase 3.
idf_component_register(SRCS "ota_politica.c" "ota_guarda.c" "ota_turno.c" "ota_diag.c"
                            "ota_confirma.c" "ota_salud.c"
                       INCLUDE_DIRS "include")
