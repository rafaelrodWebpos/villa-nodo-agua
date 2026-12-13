# L1 diagnostico (FSD §9.3, FR-MQTT-08). Núcleo puro; también lo compila tests/host.
idf_component_register(SRCS "diag_reset.c" "diag_autoprueba.c" "diag_nivel.c" INCLUDE_DIRS "include")
