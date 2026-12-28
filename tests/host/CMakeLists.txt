# Nivel host: núcleos puros compilados con el compilador nativo, sin ESP-IDF
# (docs/Method/standards/testing.md). /build añade un test por requisito.
cmake_minimum_required(VERSION 3.22)
project(nodo_agua_host_tests C)
enable_testing()
set(COMP ${CMAKE_CURRENT_SOURCE_DIR}/../../components)
add_compile_options(-Wall -Wextra -Werror)

# Comprueba que el nivel host funciona; no verifica ningún requisito del FSD.
add_executable(tier_smoke tier_smoke.c)
add_test(NAME tier_smoke COMMAND tier_smoke)

# TC-ID-01 · FR-ID-01
add_executable(test_identidad test_identidad.c ${COMP}/identidad/identidad.c)
target_include_directories(test_identidad PRIVATE ${COMP}/identidad/include)
add_test(NAME TC-ID-01 COMMAND test_identidad)

# TC-CON-01 · T01, T02 (filas de la tabla §6.3 implementadas)
add_executable(test_conectividad test_conectividad.c ${COMP}/conectividad/conectividad.c)
target_include_directories(test_conectividad PRIVATE ${COMP}/conectividad/include)
add_test(NAME TC-CON-01 COMMAND test_conectividad)

# TC-CON-13 · FR-CON-07 (seguridad mínima del STA, SEC-07)
add_executable(test_conectividad_sta test_conectividad_sta.c ${COMP}/conectividad/conectividad_sta.c)
target_include_directories(test_conectividad_sta PRIVATE ${COMP}/conectividad/include)
add_test(NAME TC-CON-13 COMMAND test_conectividad_sta)

# TC-POR-01 · FR-POR-03 (generador del formulario)
add_executable(test_portal_form test_portal_form.c ${COMP}/portal/portal_form.c)
target_include_directories(test_portal_form PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-01 COMMAND test_portal_form)

# TC-POR-13 · FR-POR-09 (POST incompleto → 408, SEC-05)
add_executable(test_portal_lectura test_portal_lectura.c ${COMP}/portal/portal_lectura.c)
target_include_directories(test_portal_lectura PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-13 COMMAND test_portal_lectura)

# TC-POR-14 · FR-POR-10 (portal solo por la IP del AP, SEC-06)
add_executable(test_portal_origen test_portal_origen.c ${COMP}/portal/portal_origen.c)
target_include_directories(test_portal_origen PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-14 COMMAND test_portal_origen)

# TC-POR-03 · FR-POR-04 (validador de §17)
add_executable(test_portal_validar test_portal_validar.c ${COMP}/portal/portal_validar.c ${COMP}/portal/portal_form.c)
target_include_directories(test_portal_validar PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-03 COMMAND test_portal_validar)

# TC-POR-04 · FR-POR-04 (respuesta a un envío inválido)
add_executable(test_portal_envio test_portal_envio.c ${COMP}/portal/portal_urlenc.c ${COMP}/portal/portal_validar.c ${COMP}/portal/portal_form.c)
target_include_directories(test_portal_envio PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-04 COMMAND test_portal_envio)

# TC-POR-06 · FR-POR-02 (redirección y DNS del portal cautivo)
add_executable(test_portal_cautivo test_portal_cautivo.c ${COMP}/portal/portal_cautivo.c)
target_include_directories(test_portal_cautivo PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-06 COMMAND test_portal_cautivo)

# TC-POR-10 · FR-POR-06 (los datos del formulario se guardan tal cual)
add_executable(test_portal_config test_portal_config.c ${COMP}/portal/portal_config.c ${COMP}/portal/portal_validar.c ${COMP}/portal/portal_form.c)
target_include_directories(test_portal_config PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-10 COMMAND test_portal_config)

# TC-SEC-02 · FR-SEC-03 (el log de páginas no escribe la consulta de la URL)
add_executable(test_log_ruta test_log_ruta.c ${COMP}/portal/portal_cautivo.c)
target_include_directories(test_log_ruta PRIVATE ${COMP}/portal/include)
add_test(NAME TC-SEC-02 COMMAND test_log_ruta)

# TC-LOG-02 · FR-LOG-02 (ensamblado de líneas del log UDP)
add_executable(test_udplog_lineas test_udplog_lineas.c ${COMP}/udplog/udplog_lineas.c)
target_include_directories(test_udplog_lineas PRIVATE ${COMP}/udplog/include)
add_test(NAME TC-LOG-02 COMMAND test_udplog_lineas)


# TC-CON-02 · FR-CON-02 (función de backoff)
add_executable(test_backoff test_backoff.c ${COMP}/conectividad/conectividad_backoff.c)
target_include_directories(test_backoff PRIVATE ${COMP}/conectividad/include)
add_test(NAME TC-CON-02 COMMAND test_backoff)

# TC-DIAG-01 · FR-MQTT-08 (valores de `reset` de §9.3, también en E1)
add_executable(test_diag_reset test_diag_reset.c ${COMP}/diagnostico/diag_reset.c)
target_include_directories(test_diag_reset PRIVATE ${COMP}/diagnostico/include)
add_test(NAME TC-DIAG-01 COMMAND test_diag_reset)

# TC-DIAG-A1 · línea «autoprueba» (decisión del 12-dic, punto 11; formato v=1 común con el piloto)
add_executable(test_diag_autoprueba test_diag_autoprueba.c ${COMP}/diagnostico/diag_autoprueba.c)
target_include_directories(test_diag_autoprueba PRIVATE ${COMP}/diagnostico/include)
add_test(NAME TC-DIAG-A1 COMMAND test_diag_autoprueba)

# TC-NIV-A2 · FR-NIV-02, línea «niv:» del cambio de validez (decisión de Rafael del 13-dic, opción a)
add_executable(test_diag_nivel test_diag_nivel.c ${COMP}/diagnostico/diag_nivel.c)
target_include_directories(test_diag_nivel PRIVATE ${COMP}/diagnostico/include)
add_test(NAME TC-NIV-A2 COMMAND test_diag_nivel)

# TC-MQTT-01 · FR-MQTT-02 y TC-MQTT-02 · FR-MQTT-08 (serializadores del publicador)
add_executable(test_publicador test_publicador.c ${COMP}/publicador/publicador.c)
target_include_directories(test_publicador PRIVATE ${COMP}/publicador/include)
add_test(NAME TC-MQTT-01 COMMAND test_publicador mqtt01)
add_test(NAME TC-MQTT-02 COMMAND test_publicador mqtt02)
add_test(NAME TC-PUB-A1 COMMAND test_publicador estados)

# TC-ORD-A1 · FR-ORD-02 y la forma de valvula/set, bomba/set y config/set (§13.1, §16)
add_executable(test_ordenes test_ordenes.c ${COMP}/ordenes/ordenes.c)
target_include_directories(test_ordenes PRIVATE ${COMP}/ordenes/include)
add_test(NAME TC-ORD-A1 COMMAND test_ordenes)

# TC-HA-01 · clima:FR-HA-02, clima:FR-HA-03, FR-HA-A1 (Discovery de §14)
add_executable(test_ha_discovery test_ha_discovery.c ${COMP}/ha_discovery/ha_discovery.c)
target_include_directories(test_ha_discovery PRIVATE ${COMP}/ha_discovery/include)
add_test(NAME TC-HA-01 COMMAND test_ha_discovery TC-HA-01)
add_test(NAME TC-HA-02 COMMAND test_ha_discovery TC-HA-02)

# TC-LOG-05 · FR-LOG-02, FR-LOG-03 (dos escritores a la vez; acumulador por escritor, H-55)
find_package(Threads REQUIRED)
add_executable(test_udplog_escritores test_udplog_escritores.c ${COMP}/udplog/udplog_escritores.c ${COMP}/udplog/udplog_lineas.c)
target_include_directories(test_udplog_escritores PRIVATE ${COMP}/udplog/include)
target_link_libraries(test_udplog_escritores Threads::Threads)
add_test(NAME TC-LOG-05 COMMAND test_udplog_escritores)

# TC-LOG-06 · FR-LOG-02, FR-LOG-03 (reintento del envío UDP, H-57)
add_executable(test_udplog_envio test_udplog_envio.c ${COMP}/udplog/udplog_envio.c)
target_include_directories(test_udplog_envio PRIVATE ${COMP}/udplog/include)
add_test(NAME TC-LOG-06 COMMAND test_udplog_envio)

# TC-TIME-02 · FR-TIME-02 (validez de la hora) y TC-TIME-07 · FR-TIME-04, FR-TIME-06 (planificador SNTP)
add_executable(test_hora test_hora.c ${COMP}/hora/hora.c)
target_include_directories(test_hora PRIVATE ${COMP}/hora/include)
add_test(NAME TC-TIME-02 COMMAND test_hora time02)
add_test(NAME TC-TIME-07 COMMAND test_hora time07)

# Núcleos puros de §5–§7: TC-FUG-A1 · FR-FUG-01, TC-ENE-A1 · FR-ENE-02, TC-NIV-A1 · FR-NIV-01,
# TC-PRE-A1 · FR-PRE-01, TC-CIC-A1 · FR-CIC-01/02
add_executable(test_nucleo test_nucleo.c ${COMP}/fugas/fugas.c ${COMP}/energia/energia.c ${COMP}/bomba/bomba.c)
target_include_directories(test_nucleo PRIVATE ${COMP}/fugas/include ${COMP}/energia/include ${COMP}/bomba/include)
target_link_libraries(test_nucleo m)
add_test(NAME TC-FUG-A1 COMMAND test_nucleo fug)
add_test(NAME TC-ENE-A1 COMMAND test_nucleo ene)
add_test(NAME TC-NIV-A1 COMMAND test_nucleo niv)
add_test(NAME TC-PRE-A1 COMMAND test_nucleo pre)
add_test(NAME TC-CIC-A1 COMMAND test_nucleo cic)

# Tablas y núcleos de §5–§8: TC-VAL-A1 · V01–V25, TC-EJE-A1 · FR-EJE-01, TC-BOM-A1 · B01–B11, TC-ENE-A2 · FR-ENE-04/05
# (+ FR-BOM-05/07 host), TC-BOM-A2 · FR-BOM-03, TC-LOC-A1 · FR-LOC-04, TC-SON-A1 · FR-SON-01
add_executable(test_tablas test_tablas.c ${COMP}/valvula/valvula.c ${COMP}/bomba/bomba.c ${COMP}/interfaz/interfaz.c ${COMP}/fugas/fugas.c ${COMP}/energia/energia.c)
target_include_directories(test_tablas PRIVATE ${COMP}/valvula/include ${COMP}/bomba/include ${COMP}/interfaz/include ${COMP}/fugas/include ${COMP}/energia/include)
target_compile_options(test_tablas PRIVATE -Wno-missing-field-initializers)   # las filas sin g_consumo (P58) valen false
add_test(NAME TC-VAL-A1 COMMAND test_tablas val)
add_test(NAME TC-EJE-A1 COMMAND test_tablas eje)
add_test(NAME TC-BOM-A1 COMMAND test_tablas bom)
add_test(NAME TC-BOM-A2 COMMAND test_tablas seco)
add_test(NAME TC-LOC-A1 COMMAND test_tablas loc)
add_test(NAME TC-SON-A1 COMMAND test_tablas son)
add_test(NAME TC-ENE-A2 COMMAND test_tablas bat)

# TC-IO-A1 · drivers de E/S, parte pura (§12); TC-PROT-A1 · la protección sobre una planta simulada (§5–§9, §12)
set(NUCLEOS ${COMP}/valvula/valvula.c ${COMP}/bomba/bomba.c ${COMP}/interfaz/interfaz.c ${COMP}/fugas/fugas.c ${COMP}/energia/energia.c ${COMP}/medidor/corte.c)
set(NUCLEOS_INC ${COMP}/valvula/include ${COMP}/bomba/include ${COMP}/interfaz/include ${COMP}/fugas/include ${COMP}/energia/include ${COMP}/es/include ${COMP}/medidor/include)
add_executable(test_es test_es.c ${COMP}/es/es.c ${COMP}/fugas/fugas.c ${COMP}/bomba/bomba.c)
target_include_directories(test_es PRIVATE ${NUCLEOS_INC})
target_link_libraries(test_es m)
add_test(NAME TC-IO-A1 COMMAND test_es)

# H-100: el reloj de FreeRTOS del proyecto, leído de sdkconfig.defaults (no fijo en el stub)
file(STRINGS ${CMAKE_CURRENT_SOURCE_DIR}/../../sdkconfig.defaults HZ_LINEA REGEX "^CONFIG_FREERTOS_HZ=")
string(REGEX REPLACE "^CONFIG_FREERTOS_HZ=" "" FREERTOS_HZ "${HZ_LINEA}")
# H-100 · ES_TICKS: espera constante de 0 ticks → no compila (positivo y negativo)
add_executable(test_es_ticks test_es_ticks.c)
target_include_directories(test_es_ticks PRIVATE ${COMP}/es/include ${CMAKE_CURRENT_SOURCE_DIR}/stubs)
target_compile_definitions(test_es_ticks PRIVATE configTICK_RATE_HZ=${FREERTOS_HZ})
add_test(NAME TC-IO-A2-ticks COMMAND test_es_ticks)
add_test(NAME TC-IO-A2-ticks-cero-no-compila
         COMMAND sh -c "! ${CMAKE_C_COMPILER} -fsyntax-only -DconfigTICK_RATE_HZ=${FREERTOS_HZ} -I${COMP}/es/include -I${CMAKE_CURRENT_SOURCE_DIR}/stubs ${CMAKE_CURRENT_SOURCE_DIR}/es_ticks_cero.c 2>err.txt && grep -q 'H-100: espera de 2 ms = 0 ticks' err.txt")
# Una lectura perdida de un ADS1115 no es una falla (P49, FR-IO-06): el lector real y el núcleo de protección juntos
add_executable(test_ads_sueltos test_ads_sueltos.c ${COMP}/proteccion/proteccion.c ${COMP}/es/es.c ${NUCLEOS}
               ${COMP}/ordenes/ordenes.c ${COMP}/configuracion/configuracion.c)
target_include_directories(test_ads_sueltos PRIVATE ${NUCLEOS_INC} ${COMP}/proteccion/include ${COMP}/ordenes/include ${COMP}/configuracion/include)
target_link_libraries(test_ads_sueltos m)
target_compile_options(test_ads_sueltos PRIVATE -Wno-missing-field-initializers)
add_test(NAME TC-IO-A8 COMMAND test_ads_sueltos)
add_executable(test_proteccion test_proteccion.c ${COMP}/proteccion/proteccion.c ${COMP}/es/es.c ${NUCLEOS} ${COMP}/eventos/cola_eventos.c
               ${COMP}/ordenes/ordenes.c ${COMP}/configuracion/configuracion.c)
target_include_directories(test_proteccion PRIVATE ${NUCLEOS_INC} ${COMP}/proteccion/include ${COMP}/ordenes/include ${COMP}/configuracion/include ${COMP}/eventos/include)
target_link_libraries(test_proteccion m)
target_compile_options(test_proteccion PRIVATE -Wno-missing-field-initializers)   # las estructuras de antes de A-38, sin sus campos
foreach(caso arranque fuga arranque_mojado restaurar ads sondas seco flotador bateria boton ejercicio flotador_falla vref ciego ciego_evento ciego_rearme aviso_rearme peor_ciclo falla_vref visibilidad rearme_reinicio portal ordenes fuzz sanear desgaste nvs_falla aviso_nvs trazas final_perdido)
  add_test(NAME TC-PROT-A1-${caso} COMMAND test_proteccion ${caso})
endforeach()
# FSD 0.8.20 (G6): TC-TIME-A8 · FR-TIME-A4/A5 (cada escenario con la hora saltando ±1 h; el ejercicio con saltos);
# TC-TIME-A11 · FR-TIME-A5 (reinicio a mitad de ejercicio_dias)
foreach(caso arranque fuga arranque_mojado restaurar ads sondas seco flotador bateria boton flotador_falla vref ciego ciego_evento ciego_rearme aviso_rearme falla_vref visibilidad rearme_reinicio portal ordenes fuzz sanear desgaste nvs_falla aviso_nvs trazas final_perdido)
  add_test(NAME TC-TIME-A8-${caso} COMMAND test_proteccion ${caso} saltos)
endforeach()
add_test(NAME TC-TIME-A8-ejercicio COMMAND test_proteccion eje_saltos)
add_test(NAME TC-TIME-A11 COMMAND test_proteccion eje_reinicio)
add_test(NAME TC-VAL-A2 COMMAND test_proteccion lector_caido)
add_test(NAME TC-IO-A9 COMMAND test_proteccion sin_medidas)
add_test(NAME TC-VAL-A3 COMMAND test_proteccion cierre_a_medias)
# A-38 · §6.8 sobre la planta simulada: V33–V36, B17–B19, FR-MED-14/15/20 y AGU-MF-76
foreach(caso consumo_corte consumo_rearme consumo_nvs consumo_red consumo_salida)
  add_test(NAME TC-MED-C-${caso} COMMAND test_proteccion ${caso})
  add_test(NAME TC-MED-C-${caso}-saltos COMMAND test_proteccion ${caso} saltos)
endforeach()
# A-22: main/publicador_tarea.c de verdad sobre un MQTT falso (tópico `visibilidad`: cuándo sale y en qué orden)
file(GLOB COMP_INC LIST_DIRECTORIES true ${COMP}/*/include)
add_executable(test_publicador_tarea test_publicador_tarea.c ${COMP}/publicador/publicador.c ${COMP}/ordenes/ordenes.c
               ${COMP}/configuracion/configuracion.c ${COMP}/fugas/fugas.c ${COMP}/medidor/medidor.c ${COMP}/medidor/corte.c ${COMP}/eventos/cola_eventos.c)
target_include_directories(test_publicador_tarea PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/stubs_publicador ${CMAKE_CURRENT_SOURCE_DIR}/stubs
                           ${CMAKE_CURRENT_SOURCE_DIR}/../../main ${COMP_INC})
target_compile_definitions(test_publicador_tarea PRIVATE configTICK_RATE_HZ=${FREERTOS_HZ})
target_link_libraries(test_publicador_tarea m)
add_test(NAME TC-PUB-A1-tarea COMMAND test_publicador_tarea)
# A-22: foto() de main/proteccion_tarea.c de verdad; el hardware, la NVS y FreeRTOS son falsos que abortan
add_executable(test_foto test_foto.c ${COMP}/proteccion/proteccion.c ${COMP}/proteccion/vigia.c ${COMP}/es/es.c ${NUCLEOS} ${COMP}/configuracion/configuracion.c
               ${COMP}/medidor/medidor.c ${COMP}/diagnostico/diag_autoprueba.c ${COMP}/diagnostico/diag_nivel.c ${COMP}/portal/portal_nodo.c)
target_include_directories(test_foto PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/stubs_proteccion ${CMAKE_CURRENT_SOURCE_DIR}/stubs_publicador
                           ${CMAKE_CURRENT_SOURCE_DIR}/stubs ${CMAKE_CURRENT_SOURCE_DIR}/../../main ${COMP_INC})
target_compile_definitions(test_foto PRIVATE configTICK_RATE_HZ=${FREERTOS_HZ})
target_link_libraries(test_foto m)
add_test(NAME TC-PUB-A5-foto COMMAND test_foto)
# FSD 0.8.24: TC-BOM-A3 · FR-BOM-11 (flotador pegado, P39); TC-NIV-A3 · FR-NIV-02 (3 lecturas, P40)
add_test(NAME TC-BOM-A3 COMMAND test_proteccion flotador_pegado)
add_test(NAME TC-NIV-A3 COMMAND test_proteccion nivel_filtro)

# FSD 0.7.1 (H-93/H-95): TC-CON-A1 · FR-CON-A1/A2 (vigilancia de IP y de broker); TC-PUB-A4 · FR-PUB-04/05 (cola de eventos críticos)
add_executable(test_vigia test_vigia.c ${COMP}/conectividad/conectividad_vigia.c)
target_include_directories(test_vigia PRIVATE ${COMP}/conectividad/include)
add_test(NAME TC-CON-A1 COMMAND test_vigia)
add_executable(test_cola_eventos test_cola_eventos.c ${COMP}/eventos/cola_eventos.c)
target_include_directories(test_cola_eventos PRIVATE ${COMP}/eventos/include)
add_test(NAME TC-PUB-A4 COMMAND test_cola_eventos)

# FSD 0.8.8–0.8.9: TC-MED-A9 · FR-MED-06 (periodo permitido) y FR-MED-10 (evento consumo_permitido)
add_executable(test_medidor test_medidor.c ${COMP}/medidor/medidor.c)
target_include_directories(test_medidor PRIVATE ${COMP}/medidor/include)
target_link_libraries(test_medidor m)
add_test(NAME TC-MED-A9 COMMAND test_medidor periodo)
add_test(NAME TC-MED-A1 COMMAND test_medidor pulsos)
add_test(NAME TC-MED-A3 COMMAND test_medidor nvs)
add_test(NAME TC-MED-A2 COMMAND test_medidor consumo)
add_test(NAME TC-MED-A11 COMMAND test_medidor orden)

# TC-MED-C1…B12 · FR-MED-11…17 (corte por consumo, A-38): la lógica pura
add_executable(test_corte test_corte.c ${COMP}/medidor/corte.c)
target_include_directories(test_corte PRIVATE ${COMP}/medidor/include)
target_link_libraries(test_corte m)
add_test(NAME TC-MED-C1 COMMAND test_corte limite)
add_test(NAME TC-MED-C2 COMMAND test_corte cuenta_cero)
add_test(NAME TC-MED-C3 COMMAND test_corte ventana)
add_test(NAME TC-MED-C4 COMMAND test_corte balance)
add_test(NAME TC-MED-C5 COMMAND test_corte lecturas)
add_test(NAME TC-MED-C6 COMMAND test_corte solo_aviso)
add_test(NAME TC-MED-C7 COMMAND test_corte rearme)
add_test(NAME TC-MED-C8 COMMAND test_corte gracia)
add_test(NAME TC-MED-C9 COMMAND test_corte reinicios)
add_test(NAME TC-MED-C10 COMMAND test_corte danada)
add_test(NAME TC-MED-C11 COMMAND test_corte estados)
add_test(NAME TC-MED-C12 COMMAND test_corte desgaste)
add_test(NAME TC-MED-C17 COMMAND test_corte margen)

# TC-CFG-A1 · FR-CFG-A1…A4 (catálogo de §19 y config/set, §16)
add_executable(test_configuracion test_configuracion.c ${COMP}/configuracion/configuracion.c)
target_include_directories(test_configuracion PRIVATE ${COMP}/configuracion/include)
target_link_libraries(test_configuracion m)
add_test(NAME TC-CFG-A1 COMMAND test_configuracion)

# TC-POR-A1 · parámetros del nodo en el portal (§19, FR-CFG-A3, FR-BOM-03 Q-09, FR-LOC-06)
add_executable(test_portal_nodo test_portal_nodo.c ${COMP}/portal/portal_nodo.c)
target_include_directories(test_portal_nodo PRIVATE ${COMP}/portal/include)
add_test(NAME TC-POR-A1 COMMAND test_portal_nodo)

# OTA (Fase 3, apagada hasta la auditoría de seguridad): política heredada del piloto con el repo
# de agua (clima:FR-OTA-09/14/02/11/13/05/12), guarda FR-OTA-A1 y comprobación de que sigue apagada
add_executable(test_ota_politica test_ota_politica.c ${COMP}/ota/ota_politica.c)
target_include_directories(test_ota_politica PRIVATE ${COMP}/ota/include)
foreach(tc TC-OTA-01 TC-OTA-02 TC-OTA-03 TC-OTA-04)
  add_test(NAME ${tc} COMMAND test_ota_politica ${tc})
endforeach()
add_executable(test_ota_guarda test_ota_guarda.c ${COMP}/ota/ota_guarda.c ${COMP}/ota/ota_politica.c)
target_include_directories(test_ota_guarda PRIVATE ${COMP}/ota/include)
add_test(NAME TC-OTA-A1 COMMAND test_ota_guarda)
add_test(NAME TC-OTA-A0 COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test_ota_apagada.py)
add_test(NAME ota-candados COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test_ota_candados.py)
# Estímulos de CR-TB-20 (tests/bench/estimulos.py) contra una API simulada del DAC
add_test(NAME estimulos-dac COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test_estimulos_dac.py)
add_test(NAME estimulos-es COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test_estimulos_es.py)
add_executable(test_ota_turno test_ota_turno.c ${COMP}/ota/ota_turno.c)
target_include_directories(test_ota_turno PRIVATE ${COMP}/ota/include)
add_test(NAME TC-OTA-16 COMMAND test_ota_turno)
add_executable(test_ota_diag test_ota_diag.c ${COMP}/ota/ota_diag.c ${COMP}/ota/ota_politica.c)
target_include_directories(test_ota_diag PRIVATE ${COMP}/ota/include)
add_test(NAME TC-OTA-05 COMMAND test_ota_diag)
# A-50 · FR-OTA-A2: confirmar la imagen nueva o volver atrás; el núcleo, y su adaptador de main con la protección de verdad
add_executable(test_ota_confirma test_ota_confirma.c ${COMP}/ota/ota_confirma.c ${COMP}/ota/ota_salud.c)
target_include_directories(test_ota_confirma PRIVATE ${COMP}/ota/include)
add_test(NAME TC-OTA-A2 COMMAND test_ota_confirma)
add_executable(test_ota_confirma_tarea test_ota_confirma_tarea.c ${CMAKE_CURRENT_SOURCE_DIR}/../../main/ota_confirma_tarea.c ${COMP}/ota/ota_confirma.c ${COMP}/ota/ota_salud.c
               ${COMP}/proteccion/proteccion.c ${COMP}/proteccion/vigia.c ${COMP}/es/es.c ${NUCLEOS} ${COMP}/configuracion/configuracion.c
               ${COMP}/medidor/medidor.c ${COMP}/diagnostico/diag_autoprueba.c ${COMP}/diagnostico/diag_nivel.c ${COMP}/portal/portal_nodo.c)
target_include_directories(test_ota_confirma_tarea PRIVATE ${CMAKE_CURRENT_SOURCE_DIR}/stubs_ota ${CMAKE_CURRENT_SOURCE_DIR}/stubs_proteccion
                           ${CMAKE_CURRENT_SOURCE_DIR}/stubs_publicador ${CMAKE_CURRENT_SOURCE_DIR}/stubs ${CMAKE_CURRENT_SOURCE_DIR}/../../main ${COMP_INC})
target_compile_definitions(test_ota_confirma_tarea PRIVATE configTICK_RATE_HZ=${FREERTOS_HZ} CONFIG_NODO_OTA=1)
target_link_libraries(test_ota_confirma_tarea m)
add_test(NAME TC-OTA-A3 COMMAND test_ota_confirma_tarea)
add_test(NAME TC-PER-A7 COMMAND test_ota_confirma_tarea formato)   # `estado` congelado (b3)
add_test(NAME TC-OTA-A9 COMMAND python3 ${CMAKE_CURRENT_SOURCE_DIR}/test_ota_orden_main.py)   # el orden de las llamadas en main.c

# FSD 0.8.20 (G2): TC-CAI-A1 · FR-CAI-A1…A4 (caídas sin reinicio en `status`)
add_executable(test_caidas test_caidas.c ${COMP}/conectividad/conectividad.c ${COMP}/conectividad/conectividad_caidas.c ${COMP}/publicador/publicador.c)
target_include_directories(test_caidas PRIVATE ${COMP}/conectividad/include ${COMP}/publicador/include)
add_test(NAME TC-CAI-A1 COMMAND test_caidas)

# FSD 0.8.20 (G6): TC-TIME-A1 · FR-TIME-A1, FR-POR-A1 (servidor principal y sntp_host); TC-TIME-A5 · FR-TIME-A2 (alternancia)
add_executable(test_hora_g6 test_hora_g6.c ${COMP}/hora/hora.c ${COMP}/portal/portal_validar.c ${COMP}/portal/portal_form.c ${COMP}/portal/portal_config.c)
target_include_directories(test_hora_g6 PRIVATE ${COMP}/hora/include ${COMP}/portal/include)
add_test(NAME TC-TIME-A1 COMMAND test_hora_g6 a1)
add_test(NAME TC-TIME-A5 COMMAND test_hora_g6 a5)
if(NOT FREERTOS_HZ)
  message(FATAL_ERROR "sdkconfig.defaults sin CONFIG_FREERTOS_HZ (H-100)")
endif()
