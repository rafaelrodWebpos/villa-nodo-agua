# Nodo Agua — Especificación Funcional (FSD)

```yaml
document_status: vigente — Load defined (2026-11-14)
fsd_version: 0.8.50
repository: villa-nodo-agua (público)
baseline_commit: c3e5053 (Load defined, 2026-11-14); cada versión, el commit que la introduce
applicable_firmware_version: ninguna todavía
author: Rafael Rodriguez
reviewers: []
approval_status: D1–D18 y P1–P21 aceptadas por el propietario (2026-11-14; P14 con condición);
  H-93 (2026-11-20) y H-95 (2026-11-21, P22–P25) aceptados; H-96 (2026-11-21) aprobado,
  y P28–P34 aceptados (2026-11-21); P26/P27 aceptados para la próxima ronda (H-93)
created: 2026-11-14
last_updated: 2026-12-26
herencia: villa-nodo-clima-piloto, docs/Functionality/FSD-nodo-clima.md, versión 0.9.9 (commit ddf8016)
change_history:
  - >-
    0.1.0 (2026-11-14): versión inicial a partir de /define (D1–D18 del propietario).
  - >-
    0.2.0 (2026-11-14): P1–P20 aceptadas en bloque; P14 solo en la placa final de producción
    (S2/S4), nunca en placas del banco (C-SEC-A3, FR-SEC-A4); capacidades del banco
    CR-TB-16…22 (§3.1); P21 propuesta (lazo 4–20 mA a 24 V, C-HW-31).
  - >-
    0.3.0 (2026-11-14): P21 aceptada (elevador MT3608); Fase 0 cerrada (Load defined).
  - >-
    0.3.1 (2026-11-14): editorial — tabla de particiones copiada en §2.2 para la CI; contratos
    con los IDs completos (C-HW-20…29, FR-EJE-02, FR-CIC-01) y fila de C-BLD-01.
  - >-
    0.4.0 (2026-11-15): decisiones del propietario. §14: se quita la entidad de % de batería
    (con LiFePO4 la tensión no da un % fiable); se anuncian la tensión y el estado
    `ok`/`baja`/`critica` de P5, con sus avisos (FR-ENE-02/03). §20: clima:E13 se hereda en
    la redacción de la 0.9.10 del piloto (E13-USJ), solo en la imagen de banco.
  - >-
    0.4.1 (2026-11-15): aclaraciones del propietario. P4: cada banda incluye su borde
    superior (≤ 0,05 corto … > 0,90 abierta). FR-CIC-02: «una vez por ventana» = como mucho
    un aviso cada `ciclado_ventana_min`, contados desde el aviso.
  - >-
    0.5.0 (2026-11-15): decisiones del propietario sobre las tablas. §5: los dos finales
    activos = FALLA (V03b, V15), ninguno = DESCONOCIDA; V20 pone `cerrada_por`=`fuga`;
    filas nuevas V21 (fuga durante CERRANDO), V22 y V23 (cierre y reapertura por batería,
    P16); una fuga confirmada siempre gana. §6: B05 sin límite de intentos para los cortes
    por nivel o flotador; B09 con el transductor en falla; filas nuevas B10 (`sin_agua`) y
    B11 (`nivel_bajo`); motivo `nivel_bajo` en FR-ORD-01.
  - >-
    0.6.0 (2026-11-15): decisiones del propietario. §2.2: A3 del 0x4A mide la referencia
    de los lazos (fracción de P4 = V(lazo)/V(A3), con 3,3 V nominales si no es válida).
    §19: hora local = UTC−4 sin horario de verano. §6: FR-BOM-10 (flotador en falla tras
    10 min sin agua con nivel suficiente; evento `flotador_falla`), con excepciones en
    FR-BOM-04/08. Confirmados: GPIO5 sin señal = red ausente; los cortes por seco de antes
    de un reinicio cuentan como ocurridos al arrancar (FR-PER-02).
  - >-
    0.7.0 (2026-11-20): H-93 del propietario, a partir del análisis de cortes parciales
    (`testing/analisis-cortes-parciales.md`). Cola de eventos críticos (FR-PUB-04, P23);
    evento `falla_vref` y LED (FR-SON-04); cierre preventivo con la casa cerrada y ≥ 2
    sondas en falla o falla de la referencia (FR-SON-05, V24, V25, parámetro `casa_cerrada`,
    P22): **cambia D6**. §25 nuevo: vigilante externo de 15 min por un canal que no depende
    de la Pi (FR-VIG-01), UPS de la cadena de red (C-INS-01) y broker por IPv4 con reservas
    DHCP (C-INS-02). FR-CON-A1/A2 (heredados del análisis del piloto, H1 y H2: IP perdida y
    reasociación sin broker), propuestos con P24/P25. Valores aceptados para la próxima
    ronda: k = 3 reinicios en 10 min (P26) y RSSI mínimo −75 dBm (P27).
  - >-
    0.7.1 (2026-11-21): H-95 del propietario: P22, P23, P24 y P25 aceptados tal como
    estaban; FR-SON-05, FR-PUB-04/05 y FR-CON-A1/A2 pasan a normativos. Riesgo de
    `casa_cerrada`=false por (b′) aceptado con P22 (§21.1). Contrato de FR-IO-06 alineado con
    FR-SON-05: sin cierre solo con `casa_cerrada`=false.
  - >-
    0.7.2 (2026-11-21): decisión del propietario. El riesgo de P22 se acepta con una
    condición: cada cambio de `casa_cerrada` genera el evento `casa_cerrada` (FR-CFG-A5) y un
    aviso de HA al propietario (FR-VIG-02), para que un cambio que no hizo él se note.
    Contratos de FR-CON-A1/A2 con las capacidades del banco ya numeradas por el propietario:
    `bench-dhcp-off` (CR-TB-24) y `bench-broker-blackhole` (CR-TB-23), registradas en el
    análisis de cortes parciales del piloto (H-94).
  - >-
    0.8.0 (2026-11-21): H-96 del propietario: medidor testigo DAE AS200U-75P (pulsos por
    contacto seco) entre el medidor de la empresa de agua y la cisterna. **Propuesta**: §6.7 (FR-MED-01…08),
    entrada en GPIO18 (C-HW-32), tópicos `medidor` y `medidor/set`, eventos
    `consumo_casa_cerrada` y `medidor_falla`, parámetros nuevos en §19, línea A8 y P28–P33
    en §4.4. Nada de esto es normativo hasta que el propietario acepte P28–P33.
  - >-
    0.8.1 (2026-11-21): decisión del propietario: P28–P33 aceptados, y P34 nuevo. Con la
    casa cerrada, además del umbral por hora hay un **umbral diario** (`consumo_diario_l`,
    13 gal en 24 h fuera de riego y relleno; antes de 0.8.32 se llamaba `consumo_diario_l`): mismo evento `consumo_casa_cerrada`, con
    `motivo`=`diario` (FR-MED-09). Las fugas lentas solo se ven así, porque la boya rellena
    despacio y el medidor no cuenta bien por debajo de 0,25 GPM. §6.7 pasa a normativo.
    `bench-pulsos-medidor` es CR-TB-27.
  - >-
    0.8.2 (2026-11-23): decisión del propietario tras TC-CON-06 en el banco (2026-11-22).
    P24 y FR-CON-A1 aclarados: `IP_LOST` solo cuenta en los estados que tienen IP
    (CONECTANDO_BROKER y OPERATIVO). ESP-IDF lo avisa 120 s después de cada desconexión
    aunque el nodo nunca haya tenido IP; en los demás estados se ignora.
  - >-
    0.8.3 (2026-11-23): editorial, del cierre de la puerta Load defined (verificador
    independiente). Sin cambios de comportamiento: A8 en la Fase 1; asignación de fases de
    §6.6, §6.7, §10 y FR-CON-A1/A2; CR-TB-23/24 en §3; `consumo_casa_cerrada` en la lista de
    FR-PUB-04 (ya lo decía FR-MED-05); contratos de FR-MED-09 (tasa), FR-SON-04
    (`casa_cerrada`), FR-MED-03 (comando `reiniciar` de E13), FR-MED-06/09 y FR-EJE-04
    (casos que faltaban), C-HW-33 en campo; se quita «propuesta» de textos ya aceptados.
  - >-
    0.8.4 (2026-11-23): decisiones del propietario. `galones_por_pulso` 1,0 de fábrica,
    configurable, calibrado en la obra con una cubeta de 5 galones (C-INS-03). FR-VIG-01: aviso
    en ≤ 20 min. FR-VIG-02: aviso en ≤ 1 min. V13, V14 y V16 no mueven ni reabren con `g_ciego`;
    el propietario siempre puede reabrir a mano: con la palanca (V24 ya no vuelve a cerrar
    una posición puesta a mano, P12) o desde HA con confirmación (`casa_cerrada`=false y
    `abrir`, con el evento y el aviso de FR-CFG-A5/FR-VIG-02).
  - >-
    0.8.5 (2026-11-28): hallazgos de la revisión independiente de la puerta Load defined
    (testing/revision-load-defined-2026-11-28.md), con las decisiones del propietario. G-01:
    `sonda_activa` solo por el portal, con el evento `sondas_config` y el aviso de FR-VIG-03.
    G-02/G-03: `i_marcha_a`, `i_seco_a`, `rango_transductor_cm` y `altura_util_cm` pasan al
    portal. G-04: de BLOQUEADA solo se sale con la pulsación larga (B07); un `rearmar` remoto
    no pone `intentos_24h` a cero (B12–B14); P20 entra en B01/B15. G-05: columna «Límite» en
    §6.2 (≤ 1 s en B02–B04, B07, B09, B12, B13). G-07: guarda de batería crítica sin red en V08,
    V10 y V14 (V26, V27). G-08–G-10: editoriales (A1–A8 en la Fase 1, FR-VAL-10 y FR-BOM-05
    observables sin MQTT, V04 sin ABRIENDO, completitud de §6.2). FR-SEC-A1 ampliado.
  - >-
    0.8.6 (2026-11-28): 2.ª revisión de la puerta (testing/revision-load-defined-2026-11-28b.md)
    con las decisiones del propietario. R-01: `rearmar` y la pulsación larga rechazan con
    `nivel_bajo` (B16) y B03 es de nivel. R-08: vuelta al portal con una pulsación de 10 s
    (FR-LOC-06) que conserva los bloqueos, los intentos y el total del medidor. R-02…R-07 y
    R-09…R-11: FR-ENE-05 con las guardas de V23; V15 en DESCONOCIDA y FALLA, finales por flanco
    y V28; una orden ignorada responde con su `…/state`; línea A9 de eventos para la Fase 1;
    FR-HER-02 en la salida de la Fase 2; retain ignorado también en `medidor/set` y
    `config/set`; V29; FR-LOC-03 completo; `posponer_ejercicio` una vez por ciclo. R-12: T01–T26.
  - >-
    0.8.7 (2026-11-28): 3.ª revisión de la puerta (testing/revision-load-defined-2026-11-28c.md)
    con las decisiones del propietario. Q-01/Q-03: FR-LOC-06 borra solo Wi-Fi, MQTT, `zona` y
    `sitio`; conserva todos los parámetros del nodo de §19 (calibración y `sonda_activa`), que el
    portal muestra con su valor actual. Q-02: riesgo aceptado en §21.1 (carrera del AP abierto
    tras la pulsación). Q-04: el plazo de B05 en flotador en falla cuenta desde la declaración, y
    la falla trata el flotador «con agua» en todas las guardas de flotador (B02, B05, B07–B14,
    B16). Q-05: FR-LOC-06 se evalúa al soltar; ignorada, sin A10 ni acción de FR-LOC-03. Q-06:
    línea A11 de estado. Q-07: tabla de §5.3 unida. Q-08: V22 y V24 también desde FALLA.
  - >-
    0.8.8 (2026-11-28): 4.ª revisión de la puerta (testing/revision-load-defined-2026-11-28d.md)
    con las decisiones del propietario. Q-01: la fila de banco de FR-BOM-10 espera 10 min +
    `t_rearme_min`. Q-02: secuencia del contrato de FR-LOC-06. Q-03: clima:FR-CON-* por ID en
    cada fase. Q-04: B14 gana a B16. Q-05: FR-VAL-07 en CERRADA. Q-06: instante del último
    rearme en FR-PER-01. Q-07: D16 con la pulsación de 10 s. Q-08: AP reabierto en cada
    reinicio, en §21.1. Q-09: `i_seco_a` no se vacía; sin calibrar no hay seco. Q-10: la
    pulsación larga actúa en las dos máquinas. Q-11: evento `consumo_permitido` (FR-MED-10) y
    aviso de HA (FR-VIG-04). Q-12: V30 (ejercicio reevaluado mientras `cerrada_por`=`ejercicio`).
  - >-
    0.8.9 (2026-11-28): 5.ª revisión de la puerta, sobre el diff
    (testing/revision-load-defined-2026-11-28e.md). S-01: V15 pone `cerrada_por`=`ninguno` al
    llegar a CERRADA, así que ni V30 ni V23 reabren tras un cierre con la palanca. S-02:
    clima:FR-CON-01 en la Fase 2, como en clima §3; las filas host y de Wi-Fi de FR-CON-02 en la
    Fase 1. S-03: contrato y rango de «`i_seco_a` no se vacía». S-04: secuencia del contrato
    host de FR-BOM-10. S-05: episodio de V22/V24. S-06: tolerancias de la fila de banco de
    FR-BOM-10. S-07: `hasta_min` = `min` + `consumo_margen_min`. S-08: FR-VIG-02/03/04 en §21.1.
  - >-
    0.8.10 (2026-11-28): decisiones del propietario sobre la 6.ª revisión
    (testing/revision-load-defined-2026-11-28f.md). U-02: V22 respeta la palanca igual que V24
    (FR-ENE-04 con esa excepción). U-03: un final tardío tras V07 cuenta como palanca y la
    válvula queda CERRADA hasta una orden; riesgo aceptado por escrito.
  - >-
    0.8.11 (2026-11-28): guarda `g_bateria` definida en §5.2 (batería `critica` y red `ausente`,
    la condición de FR-ENE-04), como ya la usan V08, V10, V14 y V22–V30 [user, 2026-11-28].
  - >-
    0.8.12 (2026-11-28): redacción de los hallazgos bajos y de U-01 de la 6.ª revisión: fila de
    banco de FR-VAL-10 desde un ejercicio marcada Fase 2 (U-01); V15 nombra V08, V10 y V16 como
    las únicas que abren y anota `cerrada_por`=`ninguno` con `bloqueo_fuga`=true como esperado
    (U-04, U-08); observación concreta en la fila de `i_seco_a` vacío (U-05); alcance de «no
    vacío» en §19 (U-06); salida de la Fase 2 con FR-MED-04…10 (U-07). Sin cambio de conducta.
  - >-
    0.8.13 (2026-11-28): hallazgos S1-01, S1-02 y S1-05 de la auditoría S1 [user, 2026-11-28]:
    límite de las órdenes que relajan o configuran (FR-ORD-05), 60 s entre `cortar` y
    `permitir` (FR-ORD-06), arranque seguro si falla la NVS con el evento `falla_nvs`
    (FR-PER-04) y su aviso de HA (FR-VIG-05).
  - >-
    0.8.14 (2026-11-29): decisiones del propietario tras la re-revisión S1 [user, 2026-11-29]:
    R-02 aceptado en §21.1 (el límite de FR-ORD-05 cuenta la orden antes de que la protección la
    acepte); aviso local de `falla_nvs` con el LED y el zumbador (FR-LOC-07, R-01b); CR-TB-21
    retirada: las filas con señal en la pinza (FR-IO-04, FR-BOM-03, FR-CIC-02/03) pasan a
    `manual`, con transformador de 9 V CA, una carga conocida y el multímetro del propietario.
  - >-
    0.8.15 (2026-12-01): fila de banco de FR-ORD-05 corregida [user, 2026-12-01]: el 1.º
    `config/set` admitido cuenta para el tope de 30 por hora, así que el `abrir` rechazado es el
    30.º, no el 31.º. Sin cambio de conducta.
  - >-
    0.8.16 (2026-12-02): CR-TB-20 ampliada con un tercer canal hacia A3 del 0x4A, la referencia
    de los lazos, para `bench-vref-lazos` (TC-SON-A4/A5), con seguidor MCP6002 a 3,3 V; DAC genérico
    a 5 V con dos condiciones (pull-up del I²C y nada directo a 3,3 V) [user, 2026-12-02]. Solo cambia el banco;
    la conducta del nodo no cambia.
  - >-
    0.8.17 (2026-12-02) [user, 2026-12-02]: C-HW-27 pasa a 150 Ω ± 1 % (robustez, no precisión;
    con 1 % los 20 mA se leen como ≤ 20,2 mA y los 4 mA como ≥ 3,96 mA, dentro de los umbrales de
    falla de FR-NIV-02, 3,8 y 20,5 mA). El zumbador (GPIO15) queda fijado activo en alto: arranca
    callado. El firmware ya lo hacía así; solo se escribe.
  - >-
    0.8.18 (2026-12-02) [user, 2026-12-02]: los avisos de HA al teléfono van por Telegram en vez
    de WhatsApp (bot del propietario, D19 del FSD del tablero, notify.telegram_propietario). Solo
    cambia el texto de §1.2, §1.4 y el diagrama; el nodo no cambia.
  - >-
    0.8.19 (2026-12-03) [user, 2026-12-03]: FR-HA-A2 en §14 (cada entidad del Discovery con
    `default_entity_id` = `<componente>.agua_<objeto>`, para las vistas de HA del repositorio,
    `ha/`). Las entidades del medidor de §14 (total y caudal) se anuncian ya en el firmware.
  - >-
    0.8.20 (2026-12-05) [user, 2026-12-05]: faltas G2 y G6 (origen: tablero FSD §26.6,
    decisiones del propietario 2026-12-05), con el mismo diseño y los mismos nombres que clima
    0.9.14 (FR-MQTT-10/11, FR-TIME-07/08) y seguridad 0.7.6 (FR-RED-S1…S4, FR-TIME-S1…S4).
    (1) G2: `status` suma `caidas_red`, `caidas_broker` y `ultima_caida` (`tipo`, `inicio`,
    `inicio_uptime_s`, `duracion_s`; null sin caídas); una caída cuenta una vez, al salir de
    OPERATIVO; contadores en RAM que vuelven a 0 solo al reiniciar y nunca bajan (§13.3,
    FR-CAI-A1…A4). (2) G6: servidor SNTP principal `sntp_host` (campo opcional del portal,
    validado como `mqtt_host`; §19, FR-POR-A1) o, vacío, `mqtt_host`, la Pi; respaldo
    `pool.ntp.org`; un servidor por intento y alternando tras cada fallo; hora en ≤ 30 s con la
    Pi y ≤ 75 s solo con el respaldo (FR-TIME-A1, FR-TIME-A2; FR-TIME-A1 sustituye a
    clima:FR-TIME-01 en este nodo). Sin hora el nodo sigue y publica con `ts` nulo, sin
    reiniciarse (FR-TIME-A3). Lo propio de agua: todos los plazos, sobre todo los de fugas y
    válvula, van con el reloj monótono y un salto de la hora no adelanta, retrasa ni repite
    ningún evento (FR-TIME-A4); el ejercicio, lo único que usa la hora del día, no se repite
    ni se adelanta por un salto (FR-TIME-A5, P35 aceptado). FR-SEC-A2 nombra los dos
    servidores. `sntp_host` entra en la próxima auditoría del portal (S1). Avisos por Telegram
    de caídas o de falta de hora: no por ahora, solo en HA. Capacidad del banco
    `bench-ntp-lan` pedida como CR-TB-33. Sin 24 h por esta ronda: la de agua va en la primera
    versión completa (regla de la 24 h). (3) §3.6, ronda de la caja negra. (4) §4.5, modos de
    falla de esta ronda (regla 7 del propietario). Requisitos propios de este nodo: la herencia
    sigue en clima 0.9.9. El firmware va en la ronda siguiente.
  - >-
    0.8.21 (2026-12-06) [user, 2026-12-06]: regla del propietario, la presión va siempre en psi,
    nunca en bar. C-HW-28 y P9: el sensor de 0–1 MPa (10 bar) se anota también en psi
    (0–145,04 psi). FR-PRE-01: `(V − 0,5) / 4,0 × 145,04 psi`. Tópico `presion` con `"u":"psi"`
    y la entidad de HA en psi. El parámetro `p_min_bar` pasa a `p_min_psi`: 7 psi de fábrica
    (antes 0,5 bar = 7,25 psi), rango 3–75 psi (antes 0,2–5 bar). Una configuración guardada
    en bar se convierte al arrancar (× 14,5038, redondeada a 0,5 psi). Línea A4 con `p=<psi>`.
    FR-BOM-03 con 3 psi y 30 psi (antes 0,2 y 2 bar).
  - >-
    0.8.22 (2026-12-07) [user, 2026-12-07]: regla del propietario, las MAC nunca van al repo.
    El contrato de FR-ID-01 usa la MAC de ejemplo `AA:BB:CC:DD:EE:FF` → `agua-ddeeff` (antes
    una MAC con un prefijo real de Espressif). Sin cambio de comportamiento.
  - >-
    0.8.23 (2026-12-13) [user, 2026-12-13]: (1) P36: el vigilante externo avisa a los **3 min**
    sin latido y en **≤ 4 min** desde el último (antes 15 y ≤ 20 min), igual que el tablero
    0.26.0; el latido es el mismo (FR-VIG-T13 de HA) y el nodo publica `status` cada 60 s
    (clima:FR-MQTT-08), así que avisa con 2 `status` seguidos perdidos; uno suelto (hueco de 120 s)
    no avisa. Cambian FR-VIG-01 y su
    contrato, los modos de falla 1 y 3 de §4.5 y el riesgo aceptado de §21.1. (2) P37: línea de
    consola **A12** `niv: <antes> -> <ahora> i=<mA>|ads` al cambiar la validez del nivel, el
    observable del «falla en ≤ 2 s» de FR-NIV-02 (antes solo se veía en la publicación de
    medidas y en la A4, cada 60 s); FR-OBS-A1 pasa a A1–A12 y la fila de banco de FR-NIV-02 se
    mide con A12. El firmware ya la escribe (PR #107, autorizado por el propietario). (3) §4.6,
    modos de falla de esta ronda (regla 7 del propietario). Sin 24 h: no es un cambio grande.
  - >-
    0.8.24 (2026-12-13) [user, 2026-12-13]: decisiones sobre `testing/propuestas-ronda-0.8.24.md`
    y el hallazgo 8 de la revisión de la 0.8.23. (1) P38: el flotador de la cisterna (6–10 m)
    llega al GPIO10 por un **optoacoplador a 12 V** (C-HW-34 nuevo; fila del GPIO10 de §2.2);
    misma lógica y mismo firmware: cerrado = agua, cable cortado = sin agua. (2) P39:
    **FR-BOM-11**, aviso `flotador_pegado` cuando el flotador dice «agua» 10 min con el
    transductor válido por debajo de `nivel_flotador_pct` − 10 (parámetro nuevo de §19); solo
    avisa, no cambia el permiso; HA lo manda al teléfono (FR-VIG-06). (3) P40: FR-NIV-02 cambia la validez del nivel solo tras **3
    lecturas seguidas** (regla 7.2 del propietario); el «≤ 2 s» se mantiene. (4) P41: **ventana
    de mantenimiento**, primer sábado del mes de 8:00 a 10:00 a. m. (hora de RD), configurada en
    `casa.yaml` y usada por HA (FR-MAN-01…03 en §25): OTA solo dentro de ella, ejercicio de la
    válvula por orden de HA y recordatorio de pruebas; `ejercicio_dias` pasa a 35 de fábrica. El
    nodo no conoce la ventana: nada de ella frena la protección. (5) §4.7, modos de falla de esta
    ronda. El firmware de P39 y P40 va en un PR aparte que espera la autorización del propietario.
  - >-
    0.8.25 (2026-12-13) [user, 2026-12-13]: decisión del propietario sobre el catálogo de largos de
    cable (P42). (1) Regla general, **C-HW-35** nuevo: todo contacto seco que sale del gabinete más
    de 3 m llega a su GPIO por un **optoacoplador a 12 V** con el montaje del flotador (C-HW-34),
    uno por contacto. (2) Pasan a ese montaje los **finales de carrera de la válvula** (GPIO6 y
    GPIO7; C-HW-21) y el **medidor DAE** (GPIO18; C-HW-32, cable de hasta 10 m); el flotador ya lo
    tenía (P38). (3) Misma polaridad que hoy (contacto cerrado = opto conduce = GPIO en bajo) y el
    opto con su filtro tarda < 5 ms frente a los 50 ms del antirrebote: FR-IO-05, FR-VAL-05
    (≤ 100 ms) y FR-MED-01 (≥ 50 ms) no cambian y **el firmware no cambia**. C-HW-32 deja de
    pedir la pull-up interna del GPIO18 (el firmware nunca la activó; basta la externa). (4) C-HW-21
    pide finales libres de potencial, en un cable propio; C-HW-35 dice cómo va un común. (5) §4.8,
    modos de falla de esta ronda. Sin 24 h: no es un cambio grande.
  - >-
    0.8.26 (2026-12-16) [user, 2026-12-16]: cola de trabajo A-03 (diagnóstico guiado A-34). (1) §13.1
    agrega la tabla **«Avisos de lectura»**: `nivel_invalido`, `presion_invalida`, `nivel_atascado` y
    `nivel_deriva`, los avisos que la hoja de fallas (`diagnostico/historico_fallas.yaml`) ya
    nombraba. **No son eventos del nodo**: no entran en la lista de `tipo` del tópico `evento`, y el
    firmware, FR-PUB-04 y la cola de eventos no cambian. Los dos primeros los calcula HA con el campo
    `valido` de `nivel` y `presion`; los otros dos, el hub con `diagnostico/motor.py`, con `nivel` y
    `medidor`. (2) FR-VIG-07 (validez, dos publicaciones seguidas) y FR-VIG-08 (atascado y deriva), con su
    contrato. (3) Textos en `ha/avisos_texto.yaml` (`avisos_lectura`) y en la guía del propietario.
    (4) §4.9, modos de falla de esta ronda. Ninguno de los avisos cambia el permiso de la bomba ni la
    válvula. Sin 24 h: no cambia el firmware.
  - >-
    0.8.27 (2026-12-16) [user, 2026-12-16]: decisión del propietario sobre `nivel_atascado` (cola A-05;
    1.ª pregunta de la 0.8.26). (1) FR-VIG-08: `nivel_atascado` cuenta **solo los tramos sin consumo de la
    casa**: con `casa_cerrada`=true o con el permiso de la bomba en `cortada`. Con la casa abierta y la
    bomba permitida el flotador rellena a la par del gasto y el nivel queda quieto sin falla (el falso
    positivo de la revisión). Una señal que falta cuenta como que no hay tramo. (2) FR-VIG-08 pide la
    ventana móvil de 14 días de `nivel_deriva` (ya estaba dicha; ahora la implementa el hub). (3) Contrato,
    §13.1 y §4.9 fila 14. `nivel_deriva` sigue sin el filtro: queda en fsd_pending. El nodo y su firmware no
    cambian. Sin 24 h.
  - >-
    0.8.28 (2026-12-16) [user, 2026-12-16]: decisión del propietario (cola A-07), 1.ª pregunta del informe de
    A-05. FR-VIG-08: `nivel_atascado` excluye además los tramos dentro de un **periodo permitido de consumo**
    (riego o relleno de la piscina, `medidor/set`, FR-MED-06/10, con el margen de 120 min de P32): la boya
    rellena la cisterna durante y después y el nivel queda quieto sin falla. El hub toma el fin del periodo del
    evento `consumo_permitido` (`hasta_min` ya incluye el margen). Contrato (a4). El selector «Puenteado»
    (C-HW-23), con `bomba/state`=`cortada` y la bomba trabajando, queda solo anotado como límite conocido
    (decisión del propietario, 3.ª pregunta). El nodo y su firmware no cambian. Sin 24 h.
  - >-
    0.8.29 (2026-12-16) [user, 2026-12-16]: decisión del propietario (cola A-08), 2.ª pregunta del informe de
    A-05. FR-VIG-08: `nivel_deriva` usa el mismo filtro de tramos que `nivel_atascado` (casa cerrada o bomba
    cortada, y fuera de un periodo permitido de consumo), y cada semana necesita al menos 24 h así; una semana
    con menos no prueba nada y cuenta como sin caída. Quita el falso positivo de «sin entrada no es sin consumo».
    Contrato (i), (j) y §13.1. El nodo y su firmware no cambian. Sin 24 h.
  - >-
    0.8.30 (2026-12-16) [derived, 2026-12-16]: cola A-09 (parte de HA de FR-VIG-07). El disparador MQTT de Home
    Assistant no expone la marca `retain` del mensaje (solo `topic`, `payload`, `payload_json` y `qos`), así que
    FR-VIG-07 no se podía cumplir como estaba escrito. HA reconoce lo retenido por frescura, con tres reglas:
    (1) continuidad: si el mensaje anterior llegó hace más de 120 s (HA o el broker caídos, el nodo callado, o la
    primera vez), el mensaje que llega pudo ser un retenido: no cuenta y los contadores vuelven a 0; (2) con `ts`,
    solo cuenta si su `ts` es posterior al último ya contado (el retenido de una reconexión corta es el mismo
    mensaje y trae el mismo `ts`; si el `ts` retrocede más de 10 min, ese mensaje no cuenta y los contadores vuelven a 0); (3) sin `ts` (FR-TIME-A3), solo si pasaron ≥ 45 s desde el anterior. Límite
    conocido: sin `ts`, un retenido que llegue ≥ 45 s después del anterior puede contar. Costo: tras un hueco el
    aviso tarda una publicación más. Salió de la revisión independiente (un duplicado de una reconexión corta daba
    un aviso con una sola publicación). §4.9 filas 5–6 y contrato. El nodo y su firmware no cambian. Sin 24 h.
    0.8.31 (2026-12-19) [user, 2026-12-18]: P-07, regla del propietario «nunca litros, solo galones» (cambio del contrato
    MQTT `medidor`, riesgo medio). El campo `total_l` pasa a `total_gal` y `caudal_lh` a `caudal_gph` (gal/h); el total
    interno del nodo se acumula en galones (`galones_por_pulso` por pulso) y la NVS vieja (unidad anterior, ver 1) se lee como
    galones al arrancar. HA anuncia `gal` y `gal/h` (sin `device_class`, para que HA métrico no lo convierta de unidad) y el
    consumo del día se saca con un `utility_meter` en galones. Diagnóstico (`nivel_atascado`): ≥ 50 gal (antes 52,8 gal) de
    entrada; el motor sigue leyendo `total_l` de historiales viejos. Línea A8: `total_gal=<gal> caudal_gph=<gal/h>`.
    **No cambia todavía** (fase 2, pendiente de decisión del propietario): `consumo_alerta_l`, `consumo_diario_l` y los
    avisos `consumo_casa_cerrada` (campo `l`), que siguen en la unidad anterior. El 1,0 gal por pulso sigue siendo supuesto de fábrica.
    0.8.32 (2026-12-19) [user, 2026-12-19]: P-07 fase 2, consumos de la casa cerrada en galones (firmware del nodo, riesgo alto).
    `consumo_alerta_l` pasa a `consumo_alerta_gal` (5 gal de fábrica, antes 5,3 gal; rango 1–250 gal, antes 1,3–264 gal) y
    `consumo_diario_l` a `consumo_diario_gal` (13 gal, antes 13,2 gal; rango 3–500 gal, antes 2,6–528 gal). El campo `l` del aviso
    `consumo_casa_cerrada` pasa a `gal` (galones) y la línea de consola A9 trae `gal=`. La configuración guardada en la NVS
    (bloque de versión 1 o 2, en la unidad anterior) se convierte al arrancar (÷ 3,78541, redondeada a entero y recortada al rango nuevo) y
    el bloque se escribe en la versión 3; un valor ya fuera del rango viejo (NVS corrupta) invalida el bloque y el nodo usa los
    de fábrica. Los nombres viejos `consumo_alerta_l` y `consumo_diario_l` en `config/set` ya no existen (`desconocido`). El
    aviso de HA y la guía del propietario dicen «gal». §4.4 P32 y P34, FR-MED-05, FR-MED-09, §13.1, §19 y las filas de prueba.
    Se corrigieron además restos de la fase 1: §10 (umbral del hub 52,8 gal → 50 gal), FR-MED-02 (el total suma galones, sin
    factor de unidad) y las filas de prueba de FR-MED-02, FR-MED-06, FR-LOC-06 y FR-VIG-08, más el texto de FR-VIG-08 (≥ 50 gal) y la
    fila 14 de §4.10, todo en galones. Solo texto: ningún firmware cambia (el hub ya usaba 50 gal). Sin 24 h.
    0.8.33 (2026-12-19) [user, 2026-12-17 y 2026-12-18]: solo documento (el nodo y su firmware no cambian). (1) A-17, respuestas
    A1–A3 del propietario del 17-dic: P43 (A1: la semana de casa abierta y `nivel_deriva` se deja como está; nota en FR-VIG-08),
    P44 (A2: FR-CAI-A1…A4 y FR-TIME-A1/A2 se heredan de clima; comparación hecha en `testing/comparacion-fr-cai-time-clima.md`:
    sin diferencia de fondo, solo nombres; se anota la equivalencia y se dejan los ID; subir la herencia a 0.9.14 queda en
    fsd_pending), P45 (A3: autonomía de **96 h** solo con batería, por el cálculo teórico, sin medir antes: 0,6 W × 96 h ≈ 58 Wh,
    ≈ 6 % de la batería de litio de alta potencia de 12 V y 100 Ah; FR-ENE-06) y FR-ENE-07 (medir el drenado real con el sistema en
    vivo para el mantenimiento predictivo). (2) A-19, decisión del 18-dic: P46 y FR-VIG-09, mensaje humano de una frase por
    Telegram, tablets y troubleshooting para `ciego`, `bloqueo_fuga`, `falla_vref`, `falla_adc`, `falla_sonda`, batería crítica y
    nivel inválido, con la tabla de frases por causa (§25). §4.10 (modos de falla de la ronda). Lo que choca o falta se anotó en
    fsd_pending, sin resolverlo.
    0.8.34 (2026-12-19) [user, 2026-12-19]: cambio de firmware (riesgo ALTO, sin unir hasta el «autorizo» y la auditoría reforzada
    de P-07): P47 y FR-SON-06, el evento `ciego` (una vez por episodio, aunque la válvula ya esté CERRADA por una orden). Entra en
    §13.1 (`evento`), en la cola de FR-PUB-04 y en las filas 1 y 3 de la tabla de FR-VIG-09. El nodo lo emite al empezar `g_ciego`;
    no cambia ninguna fila de V ni de B, solo suma el evento. El fin del episodio solo va al log. Sin 24 h.
    0.8.35 (2026-12-19) [user, 2026-12-19]: solo texto (el nodo y su firmware no cambian). La frase 7 de la tabla de FR-VIG-09 (§25,
    `bloqueo_fuga`) empieza ahora «No tengo visibilidad de si la fuga ya se arregló; …», como las otras nueve; antes «No sé si la
    fuga ya se arregló; …». Mismo significado. Se ajustan `ha/avisos_texto.yaml`, la guía de avisos, el chequeo de CI (solo acepta
    «No tengo visibilidad de…») y TC-VIG-A6.
    0.8.36 (2026-12-19) [user, 2026-12-19]: solo documento (el nodo y su firmware no cambian). (1) Línea de consola A13,
    `eve: descartados=<n> total=<n>` (WARN): ya la escribe el firmware desde #185 (P07-2) cuando un paso del núcleo de protección
    no cabe en `PROT_MAX_EVENTOS` (32) y descarta eventos; debe quedar siempre en 0. Entra en la tabla de §20 y en FR-OBS-A1
    (A1–A13); la línea A4 no cambia. Aprobada por el propietario el 19-dic. (2) A-17, A1–A3: ya estaban escritas en la 0.8.33 (P43,
    P44, P45, con A3 = 96 h por el cálculo teórico y sin marca de batería); no cambian. (3) Herencia de clima 0.9.14: se volvió a
    comparar `FR-CAI-A1…A4` y `FR-TIME-A1/A2` con clima 0.9.14 (`testing/comparacion-fr-cai-time-clima.md`, ahora con la lista
    completa de lo que cambió de la 0.9.9 a la 0.9.14): mismo comportamiento, y lo demás que cambió en clima (T27, FR-CON-08/09,
    `sntp_host` en el portal, DNS del portal) agua ya lo tiene escrito propio o no lo usa todavía. **No hace falta subir la
    herencia ahora**: queda en 0.9.9 (más E13 de la 0.9.10), con la subida en `fsd_pending` para una ronda con revisión
    independiente.
    0.8.37 (2026-12-21) [user, 2026-12-21, «1 sí, 2 sí, 3 sí, 4 sí»]: el fin de los estados «ciego» (P48, A-22). (1) Tópico retenido
    `visibilidad` (§13.1) y FR-IO-07: el nodo deja a la vista si lee bien la referencia de los lazos y el 0x4A. (2) `ok` solo tras
    15 s seguidos de lecturas buenas. (3) Con el lector caído, las frases 5 y 6 ganan a la 3 y la 4. (4) Frase 11: volvió la
    lectura y el agua sigue cerrada. Cambian FR-PUB-01, FR-SON-06 y FR-VIG-09; `hub/frase` queda escrito en §13.1. Modos de falla
    en §4.11 (AGU-MF-20 a 36). `g_ciego`, la válvula, la bomba, el LED y los eventos del nodo no cambian por (1)–(4).
    (5) [user, 2026-12-21] P49, FR-IO-06: un ADS1115 se declara caído tras 3 intentos fallidos seguidos, no con el primero; con la
    casa cerrada, una sola lectura perdida del 0x48 o del 0x49 cerraba el agua. Caído, lo levantan 3 lecturas buenas seguidas, y se
    dice qué cuenta una lectura repetida. (6) Las frases 10 y 11 exigen la válvula en
    `cerrada`, y la 11 espera 15 s seguidos con todas las sondas activas con lectura. (7) P47 y P48 llevan su Estado.
  - >-
    0.8.38 (2026-12-21) [user, 2026-12-21, «1 a», «2 a, 3 a, 4 a»]: qué dice el sistema cuando hay una fuga o el agua puede estar
    abierta (P50, A-22). (1) La frase 7 (fuga) gana a todas y sale con `bloqueo_fuga`, sea cual sea `cerrada_por`. (2) Con la
    válvula sin cerrar, las frases que hablan de agua cerrada dicen «ojo: el agua puede estar abierta, revisa la válvula». (3) La
    frase 8 se mantiene hasta que el nodo reabra, o hasta que vuelva la luz si la válvula ya no está cerrada. (4) FR-VIG-10: HA avisa por
    Telegram de `fuga` y `falla_valvula`. Con las respuestas del mismo día, por medio del PM (tras la revisión independiente, «1 a, 2 a,
    3 a»): P52, un convertidor caído que da lecturas buenas mojadas cierra el agua; plazos de FR-FUG-01 ≤ 8 s y ≤ 6 s; el fin de la 8. [derived]
    (5) FR-PUB-06 (P51): el retenido del broker es el estado vigente también tras un freno de la red. (6) Regla (i) de FR-VIG-09:
    qué sale cuando la causa no se queda quieta, y qué se dice en `cerrando`. (7) Se precisan P2, P49 y FR-FUG-01 con lo medido en host: `falla_vref` con un
    corte del 0x4A de entre 2,5 y 4 s, y el cierre por fuga con 3 o más lecturas perdidas. Modos de falla en §4.12 (AGU-MF-37 a
    46). En la protección del nodo solo cambia P52: la bomba, `g_ciego` y los permisos de apertura siguen igual.
  - >-
    0.8.39 (2026-12-21) [user, 2026-12-21, «2 a», por medio del PM]: P53 y FR-VAL-12. Con el convertidor de una sonda caído y su última lectura
    mojada, el nodo rechaza `abrir` (V09 y V11) y no reabre solo, hasta que el convertidor vuelve y la lee seca. Cambia `g_seco` y
    precisa P13. Modos de falla en §4.13 (AGU-MF-47 y 48). Los cierres, la bomba y `g_ciego` siguen igual.
  - >-
    0.8.40 (2026-12-21) [user, 2026-12-21, «3 a», por medio del PM]: P54, FR-IO-08 y NFR-WDT-A1. Si la tarea que lee las sondas deja de entregar
    medidas 5 s, el nodo declara caídos los tres convertidores (con la casa cerrada, cierra el agua) y si esa tarea no vuelve,
    el nodo se reinicia cuando la válvula termina de moverse. Se ajusta FR-IO-07: un hueco de 5 s pasa a ser `falla`. Modos de falla en §4.14 (AGU-MF-49 a 52).
  - >-
    0.8.41 (2026-12-22) [user, 2026-12-21, «4 a», por medio del PM]: P55 y la regla (l) de FR-VIG-09. Mientras sale la frase de la fuga, la
    tablet muestra debajo una lista corta con las otras causas que hay a la vez; Telegram sigue con una sola frase. `hub/frase`
    lleva `tapadas`. Cambian el hub y HA; el firmware no. Modos de falla en §4.15 (AGU-MF-53 y 54).
  - >-
    0.8.42 (2026-12-22) [user, 2026-12-22]: decisiones de `fsd_pending`. Frases 12 (dos o más sondas sin lectura con la casa abierta)
    y 13 (una sonda sin lectura con el agua cerrada por `sondas`); la frase de una sonda no suena más de 1 vez por hora mientras vaya y
    venga (regla (m)); la 11 aguanta un `sin_dato` de menos de 1 min (regla (n)); un aviso con más de 24 h sin salir se reintenta 1 vez
    al día (FR-VIG-10). Cambian el hub y HA; el firmware no. Modos de falla en §4.16 (AGU-MF-55 y 56).
  - >-
    0.8.43 (2026-12-22) [user, 2026-12-22]: un cierre cortado por un reinicio se termina al arrancar (FR-VAL-13, V31 y V32, marca
    `cierre` en NVS) y la OTA se rechaza también con una sonda retenida como mojada (FR-OTA-A1). Cambia el firmware. Modos de falla en
    §4.17 (AGU-MF-59 y 60).
  - >-
    0.8.44 (2026-12-24) [user, 2026-12-24, condiciones F12 y F9 de instalación]: P56, el evento `ciego` no vuelve a salir hasta que
    pasen 60 s seguidos sin `g_ciego` (FR-SON-06; la válvula y `visibilidad` siguen sin retraso). P57, condiciones para activar la OTA
    (§3.4); el rechazo con una sonda retenida ya estaba desde la 0.8.43. Cambia el firmware. Modos de falla en §4.18 (AGU-MF-61 y 62).
  - >-
    0.8.45 (2026-12-26) [user, 2026-12-26, A-38, por medio del PM]: PROPUESTA hasta que el PR se una. Con la casa cerrada, un consumo
    anormal corta la bomba y cierra la válvula en el nodo, sin Pi ni internet (§6.8, FR-MED-11…20; cambia FR-MED-07; filas V33–V36 y B17–B19); con la casa
    abierta solo avisa. Avisos del hub `nivel_baja_sin_causa` y `consumo_nocturno` (FR-VIG-11/12). Avisos de HA en FR-VIG-13/14. P58 decidida entera por el
    propietario [user, 2026-12-26]. Modos de falla en §4.19 (AGU-MF-63…78). El firmware no está escrito.
  - >-
    0.8.46 (2026-12-26) [derived, auditoría U-32, A-40; referencia y lectores, por medio del PM]: PROPUESTA hasta que el PR se una.
    **Cambio de comportamiento** en FR-SON-02, FR-SON-04 y FR-IO-06 (P59): `falla_sonda`, `falla_vref` y `falla_adc` ya no se repiten en cada
    ida y vuelta; salen una vez por episodio de cada falla. Así, sin red, una falla que va y viene cada pocos segundos no saca de la cola al
    `ciego`. `eventos_perdidos` cuenta también lo que se pierda antes de la cola (FR-PUB-05). FR-SON-06 aclarado, sin cambio. Cambia el
    firmware; la detección, la válvula, `g_ciego`, el LED y `visibilidad` no. Modos de falla en §4.18 y §4.20 (AGU-MF-79 y 80).
  - >-
    0.8.47 (2026-12-26) [user, 2026-12-26, auditoría de A-38, por medio del PM]: PROPUESTA hasta que el PR se una. **Cambio de
    comportamiento** en FR-MED-12 (P58 i): con el factor medido y el nivel válido, el límite del corte es siempre `consumo_corte_gal`
    + 2 cm × factor, y el balance cuenta todo cambio de nivel, también el de 2 cm o menos. Así un relleno normal no corta por el
    error del sensor. `consumo_corte_gal` sigue en 50. Cambia el firmware. FR-MED-16 aclara qué pasa con el nivel que baja con el
    nodo apagado, sin cambio.
  - >-
    0.8.48 (2026-12-26) [derived, H-119, por medio del PM]: PROPUESTA hasta que el PR se una. **Cambio de comportamiento** en
    FR-VIG-10: el aviso de válvula trabada de HA sale la primera vez y después como mucho una vez por hora (una hora para «no abrió» y
    otra para «no cerró»); el tope retrasa o agrupa y nunca calla una falla que sigue; el de fuga sigue saliendo siempre. Cambia HA y el hub; el firmware no. Modos de falla en §4.21.
  - >-
    0.8.49 (2026-12-27) [derived, A-45, por medio del PM]: PROPUESTA hasta que el PR se una. Los avisos del hub FR-VIG-11
    (`nivel_baja_sin_causa`) y FR-VIG-12 (`consumo_nocturno`) quedan escritos como reglas probadas en la laptop: dos filas en
    la tabla «Avisos de lectura» de §13.1, con lo que no ven y el orden inverso. FR-VIG-11 suma un recordatorio cada 24 h mientras el nivel siga bajando, y los textos de los
    dos avisos quedan aprobados por el propietario (decisiones del 27-dic, por medio del PM). Todavía nada las llama en la Pi. El nodo y su
    firmware no cambian.
  - >-
    0.8.50 (2026-12-27) [derived, A-44, por medio del PM]: PROPUESTA hasta que el PR se una. **Cambio de comportamiento** en
    FR-PUB-05: con la cola llena sale primero una repetición (nunca un `fuga`), así queda la primera vez de cada evento; antes
    salía el más antiguo que no fuera `fuga` y una falla que iba y venía sacaba el único `ciego` (U32-1). Cambia el firmware; no
    cambian tópicos, formato, detección ni válvula. Fila 16 de §4.20.
```

## Convenciones de este documento

Las convenciones son las mismas del FSD del piloto (`FSD-clima`, §«Convenciones»):
identificadores estables `FR-`, `NFR-`, `C-` y filas de transición; prioridades
`[Must]`/`[Should]`/`[May]`; procedencia `[user]`, `[derived]`, `[pack:esp32]`;
niveles de prueba `host`, `target`, `bench`, `bench⁺`, `field`, `other` y `manual`.
Además:

- **`clima:<ID>`** cita un requisito del FSD del piloto, versión 0.9.9. Ese requisito
  aplica a este nodo **con su contrato de verificación**, con las adaptaciones de
  §10.1. Un requisito heredado no se reescribe aquí. Si el piloto cambia, este FSD
  sigue atado a la 0.9.9 hasta que una enmienda diga lo contrario.
- **`Dnn`** son decisiones aceptadas por el propietario. **`Pnn`** son valores
  **propuestos**: el requisito que contiene un `Pnn` queda en estado `propuesto`
  hasta que el propietario acepte el valor (§4.4). Ningún `Pnn` pasa a normativo
  de forma implícita.
- Los nombres de zona y sitio de los ejemplos (`sitio1`, `zona1`) son ficticios. El
  repositorio es público y describe el **dispositivo**, no la vivienda (NFR-SEC-01).

---

## 1. Visión general del sistema

### 1.1 Propósito

Nodo ESP32-S3 que protege una vivienda contra **fugas de agua** y protege la
**bomba de la cisterna** (automatizaciones A-11 y A-12 del catálogo del
propietario). La vivienda pasa varios días seguidos cerrada, las fugas son el
riesgo n.º 1 y los cortes de la red eléctrica son frecuentes. Por eso, la protección
**funciona en local**, sin red, sin broker y sin Home Assistant (D18).

### 1.2 Usuarios y partes interesadas

| Parte | Interés |
|---|---|
| Propietario | Que una fuga con la casa cerrada se corte sola y le llegue un aviso; que la bomba no se queme en seco |
| Persona en el sitio (conserje, plomero) | Ver el estado en el nodo, silenciar el zumbador y abrir el agua en persona cuando ya no hay fuga |
| Home Assistant (hub) | Recibir estados y eventos, mandar órdenes de cierre o apertura, alertar por Telegram |
| Auditor de seguridad independiente | Puertas S1–S4 (nodo crítico, D14) |

### 1.3 Objetivos

1. Cerrar la válvula general ante una fuga detectada por una sonda cableada, sin depender de la red.
2. Cortar el permiso de la bomba si trabaja en seco o si la cisterna está en nivel crítico, y rearmarlo de forma automática y limitada.
3. Mantener la protección durante los cortes de la red eléctrica (mini UPS propia, D2).
4. Informar a Home Assistant de cada estado, evento, falla de sensor y estado de la batería (regla de batería baja, idea #33).
5. Reutilizar sin rediseñar los módulos comunes ya auditados del piloto (§10).

### 1.4 No-objetivos

- El nodo **no** arranca ni para la bomba por presión: eso lo sigue haciendo el presostato (D3).
- El nodo **no** interpreta los modos de la casa (`Casa cerrada`, `Preparar llegada`). Esos modos son escenas de HA que mandan órdenes al nodo (D11). La única huella de esos modos en el nodo es el parámetro `casa_cerrada` (§19), que HA fija y que el nodo guarda en NVS para seguir actuando sin red (FR-SON-05, H-93).
- El nodo **no** recibe los sensores inalámbricos WH31LA. Le llegan como orden de cierre de HA (D4).
- El nodo **no** envía Telegram. Las alertas y los recordatorios son de HA.

### 1.5 Flujo de alto nivel

```text
 sondas cableadas (8) ─┐                       ┌─► puente H ─► válvula de bola 12 V (finales A/C)
 flotador mínimo ──────┤                       ├─► relé 12 V ─► contactor (contacto NC) ─► bomba
 nivel 4–20 mA ────────┤   ┌──────────────┐    ├─► zumbador · LED de estado
 presión salida ───────┼──►│  nodo-agua   │────┤
 pinza de corriente ───┤   │ protección   │    └─► MQTT ─► broker ─► Home Assistant ─► Telegram
 finales de carrera ───┤   │ local (L2)   │◄────── MQTT: órdenes de válvula/bomba/config/OTA
 red presente · Vbat ──┤   └──────────────┘
 botón local ──────────┘
```

Topología hidráulica (D7): calle → cisterna → bomba/hidroneumático → derivación a
piscina y riego → **válvula general** → casa. La ubicación física de la cisterna, la
bomba y el nodo es un asunto de instalación y no afecta al firmware.

---

## 2. Arquitectura del sistema

### 2.1 Arquitectura lógica

La protección (fugas, válvula, bomba, energía) es una **región independiente** de la
conectividad. Corre igual en cualquier estado del gestor de conectividad heredado
(clima §6), incluidos PORTAL, ESPERA y OTA_DESCARGA. La conectividad solo transporta
estados y órdenes.

### 2.2 Plataforma hardware y restricciones que lee el build

Heredadas sin cambios: **clima:C-HW-01** (Waveshare ESP32-S3-DEV-KIT-N8R8),
**clima:C-HW-02** (8 MB fijos), **clima:C-HW-03** (sin PSRAM), **clima:C-HW-07**
(pines prohibidos) y **clima:C-HW-08** (consola UART0 + USB-Serial/JTAG). La tabla de
particiones y **clima:C-BLD-01…04** también se heredan tal cual (dos slots OTA de 3 MB,
ESP-IDF 6.x, rollback activado).

**Tabla de particiones (normativa).** Es la de clima §2.2, copiada aquí porque la CI la
lee de este documento (`scripts/ci/build_checks.py`).

| Nombre | Tipo | Subtipo | Offset | Tamaño |
|---|---|---|---|---|
| nvs | data | nvs | 0x9000 | 0x6000 (24 KB) |
| otadata | data | ota | 0xF000 | 0x2000 (8 KB) |
| phy_init | data | phy | 0x11000 | 0x1000 (4 KB) |
| ota_0 | app | ota_0 | 0x20000 | 0x300000 (3 MB) |
| ota_1 | app | ota_1 | 0x320000 | 0x300000 (3 MB) |

- **C-BLD-01** [Must] heredado (clima:C-BLD-01): la tabla de particiones debe ser la anterior.

No se hereda clima:C-HW-04/05/06 (SHT41 y alimentación por USB). Las nuevas son:

| ID | Restricción | Procedencia |
|---|---|---|
| C-HW-20 [Must] | El nodo y la válvula deben alimentarse de una fuente de **12 V CC con batería LiFePO4 propia** (mini UPS de CC). La fuente debe conectarse a un circuito respaldado por el inversor de la vivienda. La placa toma 5 V de un regulador CC-CC desde los 12 V. | [user] D2 |
| C-HW-21 [Must] | La válvula debe ser **de bola motorizada de 12 V CC, de dos hilos con inversión de polaridad**, con finales de carrera de «abierta» y «cerrada» (contactos secos libres de potencial: sin ningún hilo compartido con el motor, confirmado en la hoja de la válvula; llegan al nodo por C-HW-35 en un cable propio, no en el mismo forro que el del motor) y palanca manual. Debe mantener su posición sin alimentación. | [user] D1 |
| C-HW-22 [Must] | El motor de la válvula debe manejarse con un **puente H** (tipo DRV8871 o equivalente de ≥ 2 A) que no permita activar los dos sentidos a la vez. | [user] D13 |
| C-HW-23 [Must] | El permiso de la bomba debe actuar sobre una **bobina de relé de 12 V** que maneje un contactor dimensionado para la bomba. El circuito de la bomba debe pasar por el **contacto NC**: relé sin energía = bomba permitida. El tablero debe tener un selector manual «Auto / Puenteado». El ESP32 no conmuta 120/240 V. | [user] D3 |
| C-HW-24 [Must] | Las entradas analógicas de las sondas, del nivel, de la presión y de Vbat deben leerse con **3 ADS1115** en el bus I²C (SDA = GPIO8, SCL = GPIO9, 100 kHz) en las direcciones **0x48, 0x49 y 0x4A** (P1). | [user] D13 · direcciones P1 |
| C-HW-25 [Must] | La pinza de corriente debe ser **no invasiva, de salida en tensión** (tipo SCT-013-030, 30 A → 1 V) y leerse con el ADC1 interno (P10). | [user] D9 · modelo P10 |
| C-HW-26 [Must] | Cada sonda de fuga debe cablearse como **lazo supervisado** con resistencia de fin de línea de 10 kΩ ± 1 % y resistencia de polarización de 10 kΩ ± 1 % a la referencia del ADS1115 (P4). | [user] D6 · valores P4 |
| C-HW-27 [Must] | El transductor de nivel debe ser **sumergible, de presión hidrostática, de 4–20 mA**, leído sobre una resistencia de 150 Ω ± 1 % (P18; ± 1 % por regla del propietario: robustez, no precisión [user, 2026-12-02]). | [user] D8 · shunt P18 |
| C-HW-28 [Must] | El sensor de presión de salida debe ser **ratiométrico de 0,5–4,5 V y 0–1 MPa (0–145,04 psi; 10 bar)**, alimentado a 5 V y leído con un divisor 2:3 (P9). | [derived] · P9 |
| C-HW-29 [Must] | El nodo debe ir en una **caja IP65**. | [user] D13 |
| C-HW-30 [Must] | La asignación de pines debe ser exactamente la de la tabla siguiente (P1). | P1 |
| C-HW-32 [Must] | La salida de pulsos del medidor testigo (C-HW-33), un contacto seco (reed), debe llegar a GPIO18 por un **optoacoplador a 12 V** con el montaje de C-HW-34 (C-HW-35; el cable mide hasta 10 m): la resistencia de ≈ 1 kΩ y ½ W va del lado de 12 V, antes del cable, y en el nodo van la pull-up externa de 10 kΩ a 3,3 V y 100 nF a GND. El reed debe aguantar ≥ 15 V y ≥ 15 mA (un reed típico aguanta 100 V y 0,5 A; se confirma en la hoja o la etiqueta del DAE antes de montarlo); si aguanta menos, esa resistencia sube a 2,2 kΩ (≈ 6 mA con 14,6 V y ≈ 4 mA con 10 V: el opto sigue con margen, pero limpia menos el contacto que los ≈ 10 mA de la 1 kΩ) | [user] H-96 · P28 · [user, 2026-12-13] P42 |
| C-HW-33 [Must] | El medidor testigo debe ser el **DAE AS200U-75P** (¾", galones US, ±1,5 %, 0,25–10 GPM), instalado en horizontal, con la esfera hacia arriba, techado y seco, entre el medidor de la empresa de agua y la válvula de llenado de la cisterna. | [user] H-96 |
| C-HW-31 [Must] | El lazo 4–20 mA del transductor debe alimentarse a 24 V CC ± 5 % desde un elevador CC-CC alimentado por los 12 V (P21). | [derived] P21 |
| C-HW-34 [Must] | El flotador de la cisterna debe llegar al GPIO10 por un **optoacoplador** (tipo PC817 o equivalente) alimentado con los 12 V del nodo (C-HW-20): la resistencia de ≈ 1 kΩ y ½ W va en el nodo, del lado de 12 V y antes del cable, y limita también un cable a tierra (unos 12 mA, sin fusible); el flotador cierra esos 12 V hacia el LED del opto (≈ 8 mA con 10 V, 11 mA con 12 V y 13 mA con 14,6 V, que mantienen limpio el contacto con salitre), con un diodo en antiparalelo con el LED (aguanta solo 6 V en inversa) y un TVS bidireccional de ≥ 15 V de trabajo (tipo SMBJ15CA: la LiFePO4 carga hasta 14,6 V) en la entrada; el transistor de salida va del GPIO10 a GND, con pull-up externa de 10 kΩ a 3,3 V y 100 nF a GND junto al nodo. Vale para el largo de la cisterna (6–10 m) y más: el GPIO directo solo llega a ~3 m (catálogo de largos de cable del propietario, 13-dic) | [user, 2026-12-13] P38 |
| C-HW-35 [Must] | Todo **contacto seco que salga del gabinete más de 3 m** debe llegar a su GPIO por un **optoacoplador a 12 V** con el montaje de C-HW-34, uno por contacto: TVS bidireccional de ≥ 15 V de trabajo en la entrada, ≈ 1 kΩ y ½ W del lado de 12 V antes del cable, diodo en antiparalelo con el LED, y la salida del opto del GPIO a GND con pull-up externa de 10 kΩ a 3,3 V y 100 nF a GND junto al nodo. Si dos contactos comparten un hilo común (los finales de muchas válvulas), los 12 V entran por el común a través de una sola ≈ 1 kΩ ½ W y cada contacto va a su propio opto. Contacto cerrado = opto conduce = GPIO en bajo: la misma polaridad que un contacto a GND. Hoy son el flotador (GPIO10, C-HW-34), los finales de la válvula (GPIO6 y GPIO7) y el medidor (GPIO18, C-HW-32). Quedan fuera el botón local (GPIO11) y la señal de red presente (GPIO5), que deben ir dentro del gabinete o a ≤ 3 m, y las sondas y los transductores, que no son contactos (C-HW-26…28) | [user, 2026-12-13] P42 |

**Asignación de pines (P1 y P28).** Ningún pin usado está en la lista
prohibida de clima:C-HW-07.

| GPIO | Función | Tipo |
|---|---|---|
| 8 / 9 | I²C SDA / SCL (3 × ADS1115) | bus |
| 4 | Pinza de corriente (ADC1_CH3) | analógica |
| 5 | Red presente (salida «AC OK» de la fuente u optoacoplador; nivel alto = red presente; con pull-down: sin señal = red ausente [user, 2026-11-15]) | entrada |
| 6 | Final de carrera «abierta», por optoacoplador a 12 V (C-HW-35, P42): salida del opto a GND con pull-up; final cerrado = opto conduce = GPIO en bajo = activo; cable cortado = inactivo [user, 2026-11-15; 2026-12-13] | entrada |
| 7 | Final de carrera «cerrada», por optoacoplador a 12 V (C-HW-35, P42): salida del opto a GND con pull-up; final cerrado = opto conduce = GPIO en bajo = activo; cable cortado = inactivo [user, 2026-11-15; 2026-12-13] | entrada |
| 10 | Flotador de nivel mínimo, por optoacoplador a 12 V (C-HW-34, P38): salida del opto a GND con pull-up; flotador cerrado = opto conduce = GPIO en bajo = hay agua; cable cortado = sin agua [user, 2026-11-15; 2026-12-13] | entrada |
| 11 | Botón local (a GND, pull-up) | entrada |
| 12 / 13 | Puente H IN1 (cerrar) / IN2 (abrir) | salida |
| 14 | Relé de permiso de la bomba (alto = relé energizado = **permiso cortado**) | salida |
| 15 | Zumbador (**activo en alto**: 1 = suena; arranca callado con el pin en 0 [user, 2026-12-02]) | salida |
| 16 / 17 | LED de estado verde / rojo (externos) | salida |
| 18 | Pulsos del medidor testigo, por optoacoplador a 12 V (C-HW-32, C-HW-35): salida del opto a GND con pull-up externa; reed cerrado = GPIO en bajo — H-96 (P28, P42) | entrada |

**Canales de los ADS1115 (P1).** 0x48: sondas 1–4; 0x49: sondas 5–8; 0x4A: A0 = nivel
4–20 mA, A1 = presión, A2 = Vbat (divisor 1:6, P5), A3 = referencia de polarización de
los lazos (la misma tensión que alimenta las resistencias de 10 kΩ de C-HW-26)
[user, 2026-11-15]. La fracción de P4 es V(lazo) / V(A3). Con A3 fuera de 3,0–3,6 V o
el 0x4A sin responder, se usa la referencia nominal de 3,3 V y se registra
`son: vref nominal`.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| C-BLD-01 | `gen_esp32part.py` sobre la tabla de la imagen (CI, `scripts/ci/build_checks.py`) | Coincide fila a fila con la tabla de §2.2 | Tabla por defecto del toolchain | other (CI) |
| C-HW-20, C-HW-21, C-HW-25, C-HW-26, C-HW-27, C-HW-28, C-HW-29, C-HW-32 | Revisión del montaje contra la lista de materiales | Cada componente coincide con su restricción | Una válvula sin finales; una bomba conectada al contacto NA; alimentación sin batería | other (revisión) |
| C-HW-33 | Medidor instalado | Modelo AS200U-75P, horizontal con la esfera arriba, techado y seco, entre el medidor de la empresa de agua y la válvula de llenado | Otro modelo; instalado vertical, enterrado o a la intemperie | field (instalación) |
| C-HW-22 | Firmware de prueba que pide abrir y cerrar a la vez | IN1 e IN2 nunca están en alto a la vez (osciloscopio o GPIO del banco) | Los dos en alto, aunque sea un instante | bench |
| C-HW-23 | Nodo sin alimentación | La bomba recibe tensión a través del contacto NC | Bomba sin tensión con el nodo apagado | field (puesta en marcha) |
| C-HW-24 | Arranque con los 3 ADS1115 conectados | Línea `i2c: scan … ack=0x48,0x49,0x4a` (§20) | Falta alguna dirección | target |
| C-HW-31 | Medir la tensión del lazo con el transductor conectado, a 4 y a 20 mA | 22,8–25,2 V a la salida del elevador; ≥ 12 V en bornes del transductor | < 12 V en bornes | bench + field |
| C-HW-34 | Montaje en la obra con el cable real: flotador cerrado, flotador abierto y, al final, un hilo suelto en la bornera | Tópico `flotador` (§13.1) con `estado`=`agua` con el flotador cerrado y `sin_agua` abierto y con el hilo suelto | `agua` con el flotador abierto o con el hilo suelto | field |
| C-HW-35 | Montaje en la obra con el cable real. Finales: la palanca en un extremo (ese final activo), luego en el otro; con la palanca en cada extremo, un hilo de ese final suelto en la bornera y, aparte, su hilo de 12 V a tierra 5 s. Medidor: con agua pasando, lo mismo (hilo suelto y hilo de 12 V a tierra) | Finales: `valvula/state` = `abierta` o `cerrada` según la palanca; con el hilo del final activo suelto o a tierra, `desconocida` y `movimiento_manual` (V15), y al reponerlo vuelve a `abierta` o `cerrada`. Medidor: `pulsos` sube con agua pasando, deja de subir con el hilo suelto o a tierra aunque siga pasando agua, y vuelve a subir al reponerlo. Sin reinicio | Un final activo con su hilo suelto o a tierra; que no vuelva a `abierta` o `cerrada` al reponerlo; pulsos sin agua; pulsos que siguen subiendo con el hilo suelto o a tierra; que no vuelva a contar al reponerlo; un reinicio | field |
| C-HW-30 | Revisión del código + grep en la CI | Solo los pines de la tabla | Un pin fuera de la tabla o de la lista prohibida | other (CI) |

### 2.3 Arquitectura software

- Tareas FreeRTOS: **protección** (prioridad más alta de la aplicación, periodo de
  muestreo de P2), **medición analógica** (nivel, presión, corriente, Vbat),
  **interfaz local** y las de conectividad y OTA heredadas.
- **Persistencia** (D15): configuración (§19) y **bloqueos** (§9) en NVS. Los bloqueos
  se escriben solo cuando cambian.
- La protección no espera nunca por la red: ninguna llamada de red se hace desde la
  tarea de protección.

### 2.4 Capas de componentes

```text
┌───────────────────────────────────────────────────────────────────────────┐
│ L2 Lógica de aplicación                                                   │
│  [Protección de fugas + válvula §5] [Bomba y cisterna §6] [Energía §7]    │
│  [Interfaz local §8] [Persistencia de bloqueos §9]                         │
│  [Gestor de conectividad — heredado §10] [Política OTA — heredada §11]    │
├───────────────────────────────────────────────────────────────────────────┤
│ L1 Interfaces                                                             │
│  [Drivers de E/S §12] [Publicador MQTT y órdenes §13] [Discovery HA §14]   │
│  [Portal cautivo — heredado §15] [Configuración por MQTT §16]              │
├───────────────────────────────────────────────────────────────────────────┤
│ L0 Fundación (heredada §17)                                               │
│  [Wi-Fi STA/AP + DNS] [esp-mqtt] [esp_https_ota] [NVS] [SNTP] [I²C] [ADC]  │
│  [FreeRTOS + TWDT]                                                        │
└───────────────────────────────────────────────────────────────────────────┘
```

La correspondencia con el código fuente es HOW y está en `docs/Method/project/arquitectura.md`.

---

## 3. Fases de implementación

Cada fase se entra solo con lo que entregaron las anteriores.

### 3.1 Fase 1 — Protección local sin red

**Entrega:** drivers de E/S (§12), protección de fugas y válvula (§5), bomba y
cisterna (§6; del medidor testigo, solo el conteo y la NVS de §6.7), energía (§7, sin publicar), interfaz local (§8), persistencia (§9),
identidad (§18), líneas de log A1–A13 de §20 (A6, la de las órdenes, en la Fase 2), y portal + Wi-Fi heredados (§15, §10) para
dejar el nodo aprovisionado.

**Salida:** en verde, en host, target y bench, **con el broker apagado**, los contratos
de §5–§9, §12, §18 y FR-OBS-A1 cuyo estímulo es local (sondas, finales, flotador,
botón, red, tensiones, reloj, pulsos del medidor) y que se observan por GPIO o por las
líneas A1–A13 (A9 da los eventos sin MQTT; A11, `cerrada_por` e intentos). Los parámetros del portal (§19, como `i_seco_a` o `sonda_activa`) se fijan al
aprovisionar, sin MQTT. Los contratos cuyo estímulo, cuya precondición o cuya observación es un
mensaje MQTT (órdenes, `…/state`, eventos, parámetros fijados por `config/set`, como
`casa_cerrada`=false) se cierran en la Fase 2, igual que §5.6 (el ejercicio necesita la hora SNTP). Los contratos de §15 y, de los
heredados de clima, las filas host y de Wi-Fi de FR-CON-02, FR-CON-06 sin broker y FR-CON-07,
en verde; FR-CON-01 (exige OPERATIVO y un caso con el broker parado), FR-CON-03, FR-CON-04,
FR-CON-05 y la fila de MQTT de FR-CON-02 se cierran en la Fase 2, como en clima §3.

**Necesita del banco** (capacidades nuevas, numeradas por el propietario; se
implementan en el fork del banco con la puerta S6). Se prueba con las mismas piezas
que se instalarán cuando es posible (válvula, finales, flotador, ADS1115, resistencias
de fin de línea, shunt, transductores y pinza reales):

| CR-TB | Capacidad | Qué hace el banco |
|---|---|---|
| CR-TB-16 | `bench-lazos-fuga` | Pone cada uno de los 8 lazos en `seca`, `mojada`, `abierta` o `corto` |
| CR-TB-17 | `bench-finales-valvula` | Con la válvula real: fuerza cada final como activo o lo corta (simula un final que no llega) |
| CR-TB-18 | `bench-entradas-digitales` | Flotador (agua / sin agua), red presente, botón local (pulsación de duración dada) |
| CR-TB-19 | `bench-fuente-4-20ma` | Inyecta una corriente programable de 0–25 mA en la entrada del nivel |
| CR-TB-20 | `bench-tensiones`, `bench-vref-lazos` | Tensión programable de 0–5 V en la entrada de presión y tensión equivalente de Vbat; tercer canal de 0–3,3 V con ≥ 3 mA en A3 del 0x4A (referencia de los lazos), a través de un seguidor MCP6002 alimentado a 3,3 V para que A3 nunca pase de 3,3 V. DAC MCP4728 genérico alimentado a 5 V (presión de 0–5 V); al llegar se mide a qué tensión van las pull-up del I²C de la placa: si van a 5 V, no se conecta a la Pi sin adaptador de nivel o sin quitarlas. Ninguna salida del DAC va directa a una entrada de 3,3 V: pasa por el seguidor a 3,3 V o por un divisor [user, 2026-12-02] |
| CR-TB-21 | `bench-senal-pinza` | Retirada [user, 2026-11-29]: las filas con señal en la pinza son `manual` (transformador de 9 V CA, carga conocida y multímetro) |
| CR-TB-22 | `bench-salidas-dut` | Lee IN1, IN2, el relé de la bomba, el zumbador y los dos LED con marca de tiempo |
| CR-TB-23 | `bench-broker-blackhole` | Descarta (DROP, sin RST) el tráfico del DUT al puerto 1883 (FR-CON-A2; H-94 del piloto) |
| CR-TB-24 | `bench-dhcp-off` | Apaga solo el DHCP del AP del banco con el AP arriba (FR-CON-A1; H-94 del piloto) |
| CR-TB-27 | `bench-pulsos-medidor` | Tren de cierres de contacto seco en GPIO18 con duración, periodo y rebote programables (H-96) |

### 3.2 Fase 2 — Telemetría, órdenes y configuración

**Entrega:** publicador MQTT y órdenes (§13), Discovery (§14), configuración por MQTT
(§16), publicación de energía y batería (§7), ciclado (§6.6), publicación y alertas
del medidor testigo (§6.7) y observabilidad (§20).

**Salida:** contratos de §13, §14, §16, §7 (publicación), §6.6, §6.7 (FR-MED-04…10), §10
(FR-HER-01, FR-HER-02 salvo su caso OTA, FR-CON-A1/A2, clima:FR-CON-01, -03, -04, -05 y la fila
de MQTT de clima:FR-CON-02; los de bench⁺ cuando existan CR-TB-23/24), §20 y FR-SEC-A1 en verde en
bench; contratos heredados clima:FR-MQTT-*, clima:FR-HA-* y clima:FR-TIME-* en verde.
Los casos marcados «Fase 3» (OTA en FR-FUG-02, FR-HER-02 y FR-PER-02) y FR-SEC-A2 se
cierran en la Fase 3, porque necesitan la OTA.

### 3.3 Puerta S1 (entre la Fase 2 y la Fase 3)

Auditoría independiente de todo el código de las Fases 1 y 2 (`auditoria-seguridad.md`
del propietario, S1). Con especial atención al punto 6 (ningún mensaje se salta las
protecciones; §21). Un hallazgo crítico o alto bloquea la Fase 3.

### 3.4 Fase 3 — Actualización OTA

**Entrega:** OTA heredada (§11) con sus adaptaciones, y la variante de build de
producción firmada (P14, §22). Esa variante **no se graba** en placas del banco (C-SEC-A3);
la activación de Secure Boot y del cifrado ocurre solo en la placa final, al instalar (§3.5).

**Salida:** contratos de §11 en verde; puerta **S3**.

**Antes de activarla (P57) [user, 2026-12-24]:** auditoría de agua y puerta **S3**; la cadena de firma probada en una placa de
prueba; la primera instalación en la villa va por cable.

### 3.5 Antes de instalar — S2 y S4

Auditoría completa del nodo y de su configuración de producción (S2), más la revisión
reforzada de nodo crítico (S4, D14). Después, la puesta en marcha en el sitio
(calibración de §6, requisitos de instalación de §25 y contratos `field`).

### 3.6 Ronda de la caja negra: caídas sin reinicio y hora local (G2, G6)

- **Origen.** FSD del tablero §26.6 (faltas G2 y G6), abiertas en este FSD por decisión del
  propietario (2026-12-05) [user]. HA guarda la causa de cada falla (A-32, «caja negra»). El
  diseño es el mismo de clima 0.9.14 y seguridad 0.7.6, con los mismos nombres.
- **Alcance.** §13.3 (FR-CAI-A1…A4: `caidas_red`, `caidas_broker` y `ultima_caida` en
  `status`); §17.1 (FR-TIME-A1…A5: servidores SNTP, alternancia, nodo sin hora y plazos con el
  reloj monótono); el campo `sntp_host` del portal (§19, FR-POR-A1); FR-SEC-A2 con los dos
  servidores.
- **Fase.** Las filas host, bench y bench⁺ entran en la salida de la Fase 2 (§3.2); las
  `field`, en la puesta en marcha (§3.5).
- **Nivel por riesgo.** El nodo es CRÍTICO (agua, fugas y válvula): host, banco y villa. Esta
  ronda no agrega una prueba de 24 h: la de agua va en la primera versión completa antes de
  instalar (regla de la 24 h del propietario; TC-WDT-01).
- **Criterios de salida.** Pasan las filas host de FR-CAI-A1…A4, FR-TIME-A1, FR-TIME-A2,
  FR-TIME-A4, FR-TIME-A5 y FR-POR-A1; las bench y bench⁺ de FR-CAI-A1…A4, FR-TIME-A2…A4; la
  `other` de FR-TIME-A1; más la regresión corta de banco de hora y conectividad heredada
  (TC-TIME-01, TC-TIME-04, TC-TIME-06…08 y TC-CON-*) con el mismo firmware.
- **Dependencias.** La fila bench de FR-TIME-A1 necesita un servidor NTP en la red del AP del
  banco (`bench-ntp-lan`, petición al banco CR-TB-33). Hasta que exista, esa fila queda
  bloqueada y se declara como salvedad; la cubre la fila `field` (casa sin internet). Las filas
  de FR-TIME-A3 y FR-TIME-A4 que mueven la válvula necesitan la E/S del banco (CR-TB-16, 17 y
  22) y la válvula real; su lógica se prueba ya en host.
- **Auditoría.** `sntp_host` entra en la próxima auditoría del portal (S1): que el validador sea
  el de `mqtt_host` y que clima:C-CFG-01 lo cubra.

---

## 4. Riesgos, supuestos y dependencias

### 4.1 Riesgos

| Riesgo | Mitigación |
|---|---|
| Una fuga en un punto sin sonda cableada no se detecta en local | WH31LA vía HA (D4) + detección de ciclado (§6.6) |
| Un WH31LA detecta una fuga mientras HA o la red están caídos: no se cierra | Riesgo aceptado (D4); el ciclado sigue avisando cuando vuelva la red |
| La válvula se pega por el sarro | Ejercicio periódico (§5.6, D12) |
| Un cable de sonda cortado deja un punto sin protección | Lazo supervisado y aviso `abierta` (D6); con la casa cerrada, cierre preventivo con ≥ 2 sondas en falla (FR-SON-05) |
| Se cae la referencia de los lazos y todas las sondas quedan ciegas | Evento `falla_vref` y LED (FR-SON-04); con la casa cerrada, cierre preventivo (FR-SON-05) |
| Una fuga ocurre con el broker inalcanzable y su evento se pierde | Cola de eventos críticos que se envía al volver (FR-PUB-04) |
| La Pi, el switch o internet caen y ninguna alerta sale | Vigilante externo por un canal que no depende de la Pi (FR-VIG-01) y UPS de la cadena de red (C-INS-01) |
| Una falsa alarma deja la casa sin agua con nadie dentro | Reapertura remota con todas las sondas secas (D5) |
| Un apagón largo agota la batería con la válvula abierta | Cierre preventivo con batería crítica y sin red (§7) |
| Un atacante en la LAN manda abrir la válvula durante una fuga | Guardas en el firmware (§5) que ningún mensaje salta; nodo crítico S4 (D14) |
| El nodo falla y la bomba queda cortada | Contacto NC: nodo sin energía = bomba permitida (D3) |
| El cable del medidor testigo se corta y se lee «consumo cero» (un contacto seco no se supervisa) | `medidor_falla` cuando el nivel de la cisterna sube sin pulsos (FR-MED-08); comparación mensual con la factura de la empresa de agua |

### 4.2 Supuestos

- La piscina y el riego se derivan **antes** de la válvula general (D7). Es un requisito para la instalación hidráulica.
- La fuente de 12 V ofrece una salida «AC OK» o se añade un optoacoplador en la entrada de red (P1).
- Las protecciones propias de la bomba (térmico, presostato) siguen instaladas (regla de seguridad del propietario).

### 4.3 Explícitamente fuera de alcance

- Control de arranque y parada de la bomba por presión (D3, opción 3 rechazada).
- Una segunda válvula en la acometida de la calle (D7, opción 3 rechazada).
- Interpretar los modos de la casa en el firmware (D11, opción 3 rechazada).
- Recepción directa de los WH31LA.
- Medidor de energía por Modbus (D9, opción 3 rechazada).

### 4.4 Decisiones de valores

| ID | Decisión | Estado | Afecta a |
|---|---|---|---|
| D1 | Válvula de bola motorizada 12 V CC con finales y palanca | aceptada [user] | C-HW-21, §5 |
| D2 | Fuente 12 V con LiFePO4 propia, conectada a un circuito respaldado por el inversor | aceptada [user] | C-HW-20, §7 |
| D3 | Permiso de la bomba con contactor por contacto NC + selector «Auto / Puenteado» | aceptada [user] | C-HW-23, §6 |
| D4 | 8 sondas cableadas con cierre local; WH31LA solo vía HA (riesgo aceptado) | aceptada [user] | §5, §13 |
| D5 | Reapertura remota solo con todas las sondas cableadas secas; en persona con botón o palanca; recierre si vuelve la fuga | aceptada [user] | FR-VAL-07…09 |
| D6 | Lazos supervisados (seca, mojada, abierta, corto); una falla de lazo avisa, no cierra. **Cambiada por H-93 (2026-11-20):** con `casa_cerrada`=true, ≥ 2 sondas activas en falla o la falla de la referencia cierran la válvula en preventivo; con la casa ocupada, solo aviso | aceptada [user]; H-93 | FR-SON-*, FR-SON-05 |
| D7 | Válvula a la salida de la bomba, con piscina y riego antes; con la válvula cerrada se mantiene el permiso de la bomba | aceptada [user] | FR-BOM-09 |
| D8 | Nivel por transductor 4–20 mA + flotador de nivel mínimo independiente | aceptada [user] | §6 |
| D9 | Trabajo en seco = corriente baja **y** presión baja durante T; umbrales en NVS, calibrados al instalar | aceptada [user] | FR-BOM-03 |
| D10 | Rearme automático si la causa desaparece; límite de intentos y bloqueo manual | aceptada [user]; números en P6 | FR-BOM-05…07 |
| D11 | El nodo detecta el ciclado y lo publica; HA decide; el nodo no cierra por ciclado | aceptada [user] | §6.6 |
| D12 | Ejercicio de la válvula cada 30 días a una hora configurable | aceptada [user] | §5.6 |
| D13 | Placa del piloto + ADS1115 + puente H + relé 12 V en caja IP65 | aceptada [user] | §2.2 |
| D14 | Nodo crítico: puertas S1–S4 | aceptada [user] | §3, §21 |
| D15 | Los bloqueos se guardan en NVS y un reinicio nunca rearma | aceptada [user] | §9 |
| D16 | LED + zumbador; pulsación corta silencia, pulsación larga de 3 s rearma/abre; pulsación de 10 s vuelve al portal (R-08, 2026-11-28, FR-LOC-06); zumbador 5 min | aceptada [user] | §8 |
| D17 | Parámetros por MQTT con rangos fijos en el firmware; ninguno apaga una protección | aceptada [user] | §16 |
| D18 | La protección es local y no depende de la red | aceptada [user] | §2.1, §5, §6 |
| P1 | Pines y direcciones de §2.2 | aceptado [user] | C-HW-24, C-HW-30 |
| P2 | Muestreo de sondas cada 250 ms; mojada **confirmada** tras 4 muestras seguidas (1 s); orden de cierre ≤ 500 ms después de confirmar (≤ 1,5 s desde el agua; hasta 2 s si en ese momento se pierden 1 o 2 lecturas, P49; con 3 o más, ver FR-FUG-01) | aceptado [user] | FR-FUG-01/02 |
| P3 | Tiempo máximo de carrera = `t_carrera_max_s`, 30 s de fábrica (rango 5–120 s) | aceptado [user] | FR-VAL-04 |
| P4 | Bandas del lazo (fracción de la referencia): corto ≤ 0,05; mojada (0,05–0,40]; seca (0,40–0,60]; indeterminada (0,60–0,90]; abierta > 0,90. Cada banda incluye su borde superior, para que en la duda gane la protección [user, 2026-11-15] | aceptado [user] | FR-SON-01 |
| P5 | Batería LiFePO4 4S: «baja» < 12,4 V, «crítica» < 12,0 V, histéresis 0,2 V; divisor 1:6 | aceptado [user] | FR-ENE-* |
| P6 | Bomba: `i_marcha_a` 0,5 A; `i_seco_a` sin valor de fábrica (detección por corriente inactiva hasta calibrar); `p_min_psi` 7 psi; `t_seco_s` 10 s; rearme con nivel ≥ 30 % y flotador con agua durante 10 min; 3 intentos en 24 h; nivel crítico < 10 % | aceptado [user] | §6 |
| P7 | Ciclado: arranque = corriente ≥ `i_marcha_a` sostenida 2 s tras ≥ 2 s por debajo; aviso con ≥ 6 arranques en 60 min | aceptado [user] | §6.6 |
| P8 | Medidas cada 60 s; estados y eventos ≤ 1 s tras el cambio (en OPERATIVO) | aceptado [user] | §13 |
| P9 | Sensor de presión 0,5–4,5 V, 0–1 MPa (0–145,04 psi), divisor 2:3 | aceptado [user] | C-HW-28 |
| P10 | Pinza SCT-013-030; RMS sobre 10 ciclos de 60 Hz con ≥ 2000 muestras/s | aceptado [user] | C-HW-25, FR-IO-04 |
| P11 | La OTA se rechaza (`ocupado`) con la válvula en movimiento o con una sonda mojada | aceptado [user] | FR-OTA-A1 |
| P12 | Movimiento manual (palanca): el nodo no vuelve a mover el motor por su cuenta; publica `movimiento_manual` | aceptado [user] | FR-VAL-10 |
| P13 | Una sonda en falla (abierta, corto, indeterminada) cuenta como «no mojada» para la reapertura. Si estaba mojada cuando cayó su convertidor, vale P53 | aceptado [user] | FR-VAL-07 |
| P14 | Firma de imagen + Secure Boot v2 + cifrado de flash **solo en la placa final de producción, al instalar** (puertas S2/S4); **nunca** en las placas de desarrollo del banco, porque los eFuses son irreversibles | aceptado con condición [user] | §21, Fase 3 |
| P15 | Órdenes y configuración: payload ≤ 256 bytes; una orden de válvula durante un movimiento se rechaza con `ocupado` | aceptado [user] | §13 |
| P16 | Cierre preventivo por batería crítica **y** red ausente; reapertura automática con red presente 5 min, Vbat ≥ 12,8 V y sin bloqueo | aceptado [user] | FR-ENE-04/05 |
| P17 | Patrones del LED y del zumbador de §8.2 | aceptado [user] | §8 |
| P18 | 4–20 mA sobre 150 Ω; falla < 3,8 mA o > 20,5 mA | aceptado [user] | FR-NIV-02 |
| P19 | Con el transductor en falla, el rearme automático queda inhibido (solo manual) | aceptado [user] | FR-BOM-06 |
| P21 | El lazo 4–20 mA del transductor se alimenta a **24 V CC** con un elevador CC-CC desde los 12 V: un transmisor de 12–36 V no funciona con 12 V menos los 3 V del shunt (elevador MT3608) | aceptado [user] | C-HW-31 |
| P20 | Bloqueo `bomba_bloqueada` también al rearmar en seco dentro de los 10 min siguientes a un rearme | aceptado [user] | FR-BOM-07 |
| H-93 | Cola de eventos críticos; vigilante externo con T = 15 min y canal que no depende de la Pi; `falla_vref` + LED; cierre preventivo con la casa cerrada y N = 2 sondas en falla o falla de la referencia (con la casa ocupada, solo aviso); UPS de la cadena de red y broker por IPv4 con reservas DHCP como requisitos de instalación | aceptado [user] 2026-11-20 | FR-PUB-04, FR-SON-04/05, §25 |
| P22 | `casa_cerrada` es un parámetro de §19 que fijan las escenas de HA (`Casa cerrada` → true; `Preparar llegada` y llegada → false); se guarda en NVS; **valor de fábrica `true`** (sin configurar, gana la protección) | aceptado [user] H-95; riesgo de (b′) aceptado con la condición de FR-CFG-A5 y FR-VIG-02 (2026-11-21) | FR-SON-05 |
| P23 | Cola de eventos críticos en RAM con **32** entradas; llena, se descarta primero una repetición y, sin repetidos, el evento más antiguo que no sea `fuga` (FR-PUB-05), y se cuenta en `eventos_perdidos` | aceptado [user] H-95 | FR-PUB-04 |
| P24 | Asociado al AP sin dirección IP durante **60 s** (o `IP_LOST` en CONECTANDO_BROKER u OPERATIVO, los estados con IP; en los demás se ignora [user, 2026-11-23]) → se trata como `wifi_down` | aceptado [user] H-95 (H1 del análisis del piloto) | FR-CON-A1 |
| P25 | Con el Wi-Fi asociado y el broker inalcanzable durante **10 min**, una reasociación del Wi-Fi, sin reiniciar; como mucho una vez por cada periodo de 10 min | aceptado [user] H-95 (H2 del análisis del piloto) | FR-CON-A2 |
| P26 | Bucle de reinicios: k = **3** reinicios en **10 min** | aceptado [user] H-93; el requisito va en la próxima ronda | próxima ronda |
| H-96 | Medidor testigo DAE AS200U-75P entre el medidor de la empresa de agua y la cisterna, leído por una entrada del nodo, sin la nube de DAE | aprobado [user] 2026-11-21 | §6.7, C-HW-32/33 |
| P28 | Entrada del medidor en **GPIO18**: libre, fuera de la lista de clima:C-HW-07, sin función de arranque ni de JTAG. Contacto seco a GND con pull-up externa de 10 kΩ, 1 kΩ en serie y 100 nF. Alternativa: GPIO21. El montaje (contacto a GND, 1 kΩ en serie) lo reemplaza P42: optoacoplador a 12 V [user, 2026-12-13] | aceptado [user] H-96 | C-HW-30, C-HW-32 |
| P29 | Pulso válido = contacto cerrado ≥ 50 ms tras ≥ 50 ms abierto (el mismo antirrebote de FR-IO-05); conteo exacto hasta 5 pulsos/s. `galones_por_pulso` de fábrica **1,0**, configurable, rango 0,1–100; se calibra en la obra con una cubeta de 5 galones (C-INS-03) [user, 2026-11-23] | aceptado [user] H-96 | FR-MED-01/02 |
| P30 | Total y pulsos en NVS **como mucho una vez cada 60 s** y solo si cambiaron, y además antes de un reinicio ordenado. Ante un reinicio inesperado se pierden como mucho los pulsos de los últimos 60 s. Desgaste: ≤ 1440 escrituras al día con flujo continuo, repartidas por el nivelado de la NVS | aceptado [user] H-96 | FR-MED-03 |
| P31 | Caudal = galones de los últimos **5 min** × 12, en gal/h (P-07), publicado con las medidas cada 60 s (P8) | aceptado [user] H-96 | FR-MED-04 |
| P32 | Alerta con `casa_cerrada`=true: más de **5 gal** en **60 min** fuera de un periodo permitido. **HA abre el periodo** con `medidor/set` al empezar el riego o el relleno de la piscina (1–720 min), y el periodo se alarga **120 min** después, porque la cisterna se rellena cuando la boya abre, que puede ser después del riego. Alternativa: franjas horarias fijas en §19 (necesitan hora válida) | aceptado [user] H-96 | FR-MED-05/06 |
| P33 | `medidor_falla`: el nivel sube ≥ 10 cm (nivel válido) sin ningún pulso durante esa subida | aceptado [user] H-96 | FR-MED-08 |
| P34 | Con `casa_cerrada`=true, umbral **diario**: más de **13 gal** en las últimas 24 h fuera de los periodos permitidos → `consumo_casa_cerrada` con `motivo`=`diario`; configurable (`consumo_diario_gal`). Las fugas lentas solo se ven así: la boya rellena despacio y el medidor no cuenta bien por debajo de 0,25 GPM | aceptado [user] H-96 | FR-MED-09 |
| P27 | RSSI mínimo de instalación **−75 dBm** | aceptado [user] H-93; el requisito va en la próxima ronda | próxima ronda (hueco P8) |
| P35 | Ejercicio y saltos de la hora (G6): `ejercicio_dias` se cuenta con el reloj monótono desde el último movimiento completo o, si no lo hubo desde el arranque, desde el arranque; un reinicio vuelve a empezar la cuenta (el ejercicio puede retrasarse, nunca adelantarse). Un salto de la hora que se salta toda la hora `ejercicio_hora` deja el ejercicio para esa hora del día siguiente (retraso ≤ 24 h): es mantenimiento, no protección | aceptado [user] 2026-12-05 (por el PM) | FR-TIME-A5 |
| P36 | Vigilante externo (FR-VIG-01): aviso a los **3 min** sin latido y en **≤ 4 min** desde el último latido, igual que el vigilante del tablero (FSD del tablero 0.26.0, periodo 1 min y gracia 2 min). Antes 15 y ≤ 20 min (H-93). Con `status` cada 60 s, avisa con 2 `status` seguidos perdidos (hueco > 180 s); uno suelto (hueco de 120 s) no avisa (regla 7.2 del propietario) | aceptado [user] 2026-12-13 | FR-VIG-01, §4.5, §21.1 |
| P38 | Flotador de la cisterna a 6–10 m: **optoacoplador a 12 V** en el GPIO10 (C-HW-34), no lazo supervisado. No cambia el firmware ni la lógica (cerrado = agua; cortado = sin agua, el lado seguro) y la corriente de 12 V aguanta mejor el salitre. El lazo supervisado pedía un cuarto ADS1115, porque los 12 canales están usados (P1). Su hueco, el cable en corto o el flotador pegado arriba (se lee «agua»), lo cubren B03 y B01 y lo avisa FR-BOM-11 (P39) | aceptado [user] 2026-12-13 | C-HW-34, §2.2, FR-BOM-04 |
| P39 | Aviso de flotador pegado (FR-BOM-11): el flotador «con agua» 10 min seguidos con el transductor válido y el nivel < `nivel_flotador_pct` − 10 puntos. `nivel_flotador_pct` (§19, 20 de fábrica, 15–90) es el nivel al que conmuta el flotador de esa cisterna (`casa.yaml`, D25); no se usa `nivel_critico_pct` porque el flotador suele conmutar por debajo de él y entre los dos puntos «agua» es correcto. Los 10 puntos de margen cubren la histéresis del flotador y el montaje (regla 7.1). Con los valores de fábrica (20 y `nivel_critico_pct` = 10) el aviso solo sale por debajo del nivel crítico, con la bomba ya cortada por B03. Solo avisa | aceptado [user] 2026-12-13 | FR-BOM-11, FR-VIG-06, §19 |
| P40 | La validez del nivel (FR-NIV-02) cambia solo tras **3 lecturas seguidas** del 0x4A en el mismo sentido (las lecturas son cada 250 ms: unos 0,75 s, dentro del ≤ 2 s); con 1 o 2 lecturas sueltas se conserva el nivel anterior y su validez. Aplica también al 0x4A sin responder y a la vuelta a válido (regla 7.2 del propietario; hallazgo 8 de la revisión de la 0.8.23) | aceptado [user] 2026-12-13 | FR-NIV-02, A12 |
| P41 | Ventana de mantenimiento: **primer sábado de cada mes, de 8:00 a 10:00 a. m. (hora de RD)**, en `casa.yaml` (día, hora de inicio y duración; D25), usada por HA y no por el nodo: OTA solo dentro de ella (FR-MAN-01), ejercicio de la válvula por orden de HA al abrirla (FR-MAN-02) y recordatorio de las pruebas del mes (FR-MAN-03). `ejercicio_dias` pasa a **35** de fábrica: por el reloj monótono (P35), si HA ejercita el sábado a las 8:00 a. m., a los 35 días a las 3:00 a. m. solo han pasado 34 d 19 h, así que el respaldo del nodo no se adelanta a la ventana siguiente (28 o 35 días después) y, si HA no lo mandó, cae el domingo a las 3:00 a. m. Un nodo ya configurado conserva su valor (`config/set` lo cambia). Si una casa pone otra ventana en `casa.yaml`, HA fija por `config/set` `ejercicio_dias` = el periodo más largo entre dos ventanas, en días (D25; con la de fábrica, 35). Nada de la ventana frena la protección | aceptado [user] 2026-12-13 | FR-MAN-01…03, FR-EJE-01, §19 |
| P37 | Observable de FR-NIV-02: línea A12 de la consola en cada cambio de validez del nivel (y al fijar la primera validez tras el arranque, P40), con la corriente o `ads` si el 0x4A no respondió. No cambia la protección ni lo que se publica | aceptado [user] 2026-12-13 | FR-NIV-02, FR-OBS-A1, §20 |
| P42 | Contactos lejanos por **optoacoplador a 12 V** (C-HW-35): todo contacto que sale del gabinete más de 3 m usa el montaje del flotador (P38), porque el GPIO directo solo llega a ~3 m (catálogo de largos de cable del propietario, 13-dic). Pasan a opto los finales de la válvula (su cable, propio, corre junto al del motor hasta 10 m) y el medidor (hasta 10 m). **Tiempos:** el PC817 con la pull-up de 10 kΩ se apaga en unos 50–150 µs y el filtro de 10 kΩ × 100 nF (τ = 1 ms) cruza el umbral alto del ESP32-S3 (0,75 × VDD) en τ·ln 4 ≈ 1,4 ms; con el margen × 3 de la regla 7.1, < 5 ms (al cerrar, el opto descarga los 100 nF en µs), frente al antirrebote de 50 ms (FR-IO-05, P29). FR-VAL-05: 5 ms + 50 ms + el paso de 10 ms de la tarea de protección = ≤ 65 ms, dentro de los 100 ms. FR-MED-01: hasta 5 pulsos/s con cierres de ≥ 50 ms, sin cambio. **CTR:** el PC817 da ≥ 50 % a 5 mA (≥ 2,5 mA de colector) y la pull-up solo pide 0,33 mA (3,3 V / 10 kΩ): más de 7 veces de margen con 5 mA y más con los 8–13 mA del montaje, aun con el envejecimiento del LED. Misma polaridad que el contacto a GND: **el firmware no cambia**. **Ventajas:** un hilo a tierra o a la estructura se lee «contacto abierto», que se detecta (final: DESCONOCIDA o FALLA por tiempo; medidor: `medidor_falla`, FR-MED-08), y no «cerrado» como con el GPIO directo; los ≈ 10 mA limpian el contacto con salitre y aguantan el ruido del cable del motor. **Consumo:** ≈ 11 mA a 12 V por contacto cerrado; en reposo están cerrados un final, el flotador con agua y, según donde pare el imán, el reed: ≤ 40 mA (≈ 0,6 W con 14,6 V) más de la batería, a sumar al dimensionado de C-HW-20 (fsd_pending: el FSD no tiene todavía un presupuesto de batería) | aceptado [user] 2026-12-13 | C-HW-21, C-HW-32, C-HW-35, §2.2, §4.8 |
| P43 | **A1 · Casa abierta una semana y `nivel_deriva`:** se deja como está. Si la casa pasa una semana abierta, esa semana cuenta como sin caída; pasados 7 días el episodio termina y, si la fuga sigue, al cerrar la casa sale un aviso nuevo. Se acepta como recordatorio | aceptado [user] 2026-12-17 | FR-VIG-08 |
| P44 | **A2 · Herencia de clima:** FR-CAI-A1…A4 y FR-TIME-A1/A2 se heredan de clima (clima:FR-MQTT-10/11, clima:FR-TIME-01/07/08, 0.9.14). Comparados el 19-dic (`testing/comparacion-fr-cai-time-clima.md`): mismo comportamiento; solo cambian nombres (FR-CON-A1/A2 por FR-CON-08/T27) y agua añade `eventos_perdidos` al `status`. FR-TIME-A3/A4/A5 son propios de agua y no se heredan. Los ID de agua se conservan como equivalentes hasta subir la herencia desde 0.9.9 (fsd_pending) | aceptado [user] 2026-12-17 | §13.3, §17.1 |
| P45 | **A3 · Autonomía con batería: 96 h.** La casa queda cerrada unos 4 días. Cálculo teórico, aceptado por el propietario en lugar de medir antes: el nodo con el lazo 4–20 mA y los optos consume hasta 40 mA (≈ 0,6 W con 14,6 V, P42); 0,6 W × 96 h ≈ **58 Wh**, ≈ **6 %** de los ~1.000 Wh útiles de la batería de litio de alta potencia de 12 V y 100 Ah; con un consumo 10 veces mayor serían ≈ 580 Wh, ≈ 58 %. Sin marca de batería en el FSD. **Mantenimiento:** el drenado real se mide con el sistema en vivo (FR-ENE-07), aunque haya paneles solares | aceptado [user] 2026-12-17 | FR-ENE-06, FR-ENE-07, C-HW-20 |
| P46 | **A-19 · Todo estado degradado o «ciego» se explica al propietario en español simple.** Cuando el nodo pierde visibilidad de algo (sonda, referencia, lectura, batería, nivel) y toma una medida de seguridad, el propietario recibe **una frase corta**: «No tengo visibilidad de X; por seguridad hago Y hasta Z.», por Telegram, en las tablets y en troubleshooting. Sin tecnicismos ni códigos en la frase; el detalle técnico va aparte. Agua en galones | aceptado [user] 2026-12-18 | FR-VIG-09, §25 |
| P47 | **El estado «ciego» tiene evento propio.** Si la válvula ya estaba CERRADA por una orden cuando empieza `g_ciego`, V24 no cambia nada en `valvula/state` y el propietario no se enteraría de que el nodo perdió visibilidad. Desde 0.8.34 el nodo publica el evento `ciego` (FR-SON-06) una vez por episodio, con la casa cerrada y haya o no cierre; el hub y HA lo usan para la frase 1 o 3 de FR-VIG-09. Respuesta del propietario del 19-dic a la pregunta de la ronda 0.8.33 | aceptado [user] 2026-12-19 | A-19, FR-VIG-09 |
| P48 | **El nodo dice cuándo vuelve a leer bien, y la frase lo sigue.** (1) Tópico retenido `visibilidad` con `ok`, `falla` o `sin_dato` (FR-IO-07). (2) `ok` solo tras **15 s seguidos** de lecturas buenas: 3 × los 5 s de FR-SON-04, para que un cable flojo dé un solo aviso. (3) Con el lector 0x4A caído ganan las frases 5 y 6 a la 3 y la 4, porque cuentan también el nivel, la presión y la bomba. (4) Frase 11 cuando la lectura volvió y el agua sigue cerrada por `sondas`: la 10 diría que no se sabe por qué, y no es cierto. La 11 espera además 15 s seguidos con todas las sondas activas con lectura, para que un cable flojo no la repita | aceptado [user] 2026-12-21 | A-22, FR-IO-07, FR-VIG-09 |
| P49 | **Una lectura perdida no es una falla, y una lectura suelta no es una recuperación.** (1) Un ADS1115 se declara caído tras **3 intentos fallidos seguidos**, uno por ciclo de medidas de 250 ms (~0,5 s si no contesta; hasta ~1,3 s calculados con el bus trabado; el tope de FR-IO-06 sigue en 2 s). (2) Caído, se prueba cada 1 s y lo levantan **3 lecturas buenas seguidas**: si bastara una, un 0x4A que responde a ratos reiniciaría los 5 s de FR-SON-04 y el nodo nunca cerraría con la casa cerrada. (3) Con 1 o 2 fallos valen sus últimas lecturas buenas (≤ 0,5 s; ≤ 1 s con el bus trabado), **repetidas**. Una repetida **no** cuenta como lectura para FR-NIV-02 y reinicia los 15 s de FR-IO-07; **sí** cuenta como muestra de FR-FUG-01, que es el lado seguro. (4) Como la comprobación tarda 2 s o más, un corte del 0x4A de **entre 2,5 y 4 s** ya da `falla_vref` (según cómo caiga el corte en el ciclo de medidas); con la casa cerrada, cierra el agua: es el lado seguro. Hasta la 0.8.36 bastaba un intento fallido, el reintento era a los 5 s y con una lectura buena se levantaba | aceptado [user] 2026-12-21 | FR-IO-06, FR-IO-07, FR-NIV-02, FR-FUG-01, FR-SON-04, FR-SON-05 |
| P50 | **La fuga se dice primero, y nunca «agua cerrada» sin saberlo.** (1) La frase 7 gana a las demás, también a las de falta de lectura, y sale mientras haya `bloqueo_fuga`. (2) Con la válvula sin cerrar, las frases que dicen que el agua está cerrada cambian a «ojo: el agua puede estar abierta, revisa la válvula»: el propietario lo decidió para la 1, la 3, la 5 y la 7; la 8 lleva el mismo cambio por el mismo motivo [derived]. (3) La 8 se mantiene hasta que el nodo reabra (V23); si alguien abrió con la palanca o la válvula quedó en `falla`, el nodo no va a reabrir, y la 8 termina cuando vuelve la luz. (4) HA avisa por Telegram de `fuga` y `falla_valvula` antes de instalar el hub | aceptado [user] 2026-12-21 | FR-VIG-09, FR-VIG-10 |
| P51 | **Lo que el broker guarda es lo que el nodo ve.** Con la red frenada, o al volver a conectar con el broker, el cliente MQTT reenvía mensajes sin confirmar, y uno viejo puede llegar después del nuevo y quedarse retenido. El nodo repite una vez el estado de ese tópico al confirmarse todo. 5 s = 5 × el paso de reenvío del cliente (1 s) | [derived] 2026-12-21 | FR-PUB-06 |
| P52 | **Un convertidor que falla a ratos no deja de ver una fuga.** Con el 0x48 o el 0x49 caído (P49), cada lectura buena que llegue cuenta como muestra de FR-FUG-01, y un ciclo sin lectura no suma ni borra la cuenta: 4 lecturas buenas seguidas en `mojada` cierran el agua, también con la casa abierta. Antes, un convertidor que contestaba 2 s sí y 2 s no nunca se levantaba y la fuga no cerraba. Riesgo aceptado: un convertidor dañado puede cerrar el agua sin fuga. Solo cuenta para la fuga: para lo demás el convertidor sigue caído (FR-IO-06), y su sonda, para abrir, sigue P53 | aceptado [user] 2026-12-21, por medio del PM | FR-FUG-01, FR-IO-06 |
| P53 | **Con el lector dañado y la última lectura mojada, el nodo no abre.** Si el convertidor de una sonda (0x48 o 0x49) cae y la última lectura buena de esa sonda fue `mojada`, la sonda sigue contando como mojada para abrir: orden, botón, ejercicio y reapertura por batería. También cuenta una lectura mojada suelta con el convertidor caído. Deja de contar cuando el convertidor vuelve (P49) y la lee `seca`: si vuelve y la lee `mojada` o con el cable en falla, sigue contando. Si el nodo se reinicia con `bloqueo_fuga` y un convertidor no contesta, todas sus sondas activas cuentan como mojadas hasta que vuelva. Si el convertidor no tiene arreglo pronto, la salida es desactivar por el portal **las cuatro sondas de ese convertidor** (el nodo se reinicia) y pedir `abrir`. Cambia P13 solo en esto: si el convertidor no ha caído con la sonda mojada, una sonda con el cable en falla sigue contando como no mojada. Costo aceptado: la casa puede quedarse sin agua hasta arreglar el lector; la palanca abre siempre | aceptado [user] 2026-12-21, por medio del PM; tras un reinicio con el convertidor aún dañado no se exige leerla seca: vale P13, salvo que después del reinicio llegue una lectura suelta mojada (§4.13, fila 11) [user, 2026-12-22, «1 a», por medio del PM] | FR-VAL-12 |
| P54 | **Si las medidas dejan de llegar, el nodo no sigue con el dato viejo.** (1) Con 5 s sin medidas nuevas, la protección trata los tres convertidores como caídos: `falla_adc`, `falla_sonda`, nivel y presión no válidos y `visibilidad` en `falla`; con la casa cerrada, `g_ciego` cierra el agua (V24). El ciclo es de 250 ms y el peor calculado, con el bus lento y fallos en cada convertidor, es de unos 1,3 s: 5 s dan más de 3 veces ese margen (regla 7.1). (2) Hacen falta **3 entregas seguidas** para volver a creerlas, como en P49; lo que llegue mientras tanto cuenta para la fuga (P52) y para P53. (3) Si no vuelve, el nodo se reinicia con el watchdog de 30 s (D16), pero **solo cuando el motor lleva esos 30 s parado**, para no dejar la válvula a medio camino. Tras 3 reinicios seguidos por esta causa, el siguiente espera 10 min con la casa cerrada y 2 min con la abierta, donde el agua sigue abierta [user, 2026-12-22, «1», por medio del PM]: el nodo se queda en línea avisando y el motor trabaja menos (cifras en §4.14). Un minuto de medidas normales borra la cuenta. (4) Si se para el nodo entero, el hueco no cuenta como falla de las medidas: de eso se encarga el watchdog | aceptado [user] 2026-12-21, por medio del PM; plazos [derived] | FR-IO-08, NFR-WDT-A1 |
| P55 | **La tablet también dice lo que tapa la fuga.** Mientras sale la frase 7, la tablet muestra debajo una lista corta con las otras causas que hay a la vez (sondas, referencia, lector, batería, nivel). Telegram sigue con una sola frase. La arma el hub con los textos de una tabla y HA solo la enseña. Una causa se queda en la lista hasta 15 s después de verse por última vez, para que un cable flojo no la haga parpadear [derived] | aceptado [user] 2026-12-21, «4 a», por medio del PM | FR-VIG-09 |
| P56 | **Un `ciego` que va y viene es un solo episodio.** El evento `ciego` sale al empezar el episodio y el episodio termina cuando pasan 60 s seguidos sin `g_ciego`; antes de eso no se vuelve a avisar. La válvula (V24) y `visibilidad` siguen a `g_ciego` sin retraso. Se descartó un mínimo de 10 min entre dos `ciego`. Dato: el 24-dic a las 6:03 a. m., en el banco, las sondas s1–s4 parpadearon dos veces en 6 s; sin red, un `ciego` repetido llena la cola de 32 eventos | aceptado [user] 2026-12-24 | FR-SON-06 |
| P57 | **La OTA no se activa todavía.** Queda apagada hasta la auditoría de agua y la puerta S3; no se activa antes de probar la cadena de firma en una placa de prueba; la primera instalación en la villa va por cable. Se rechaza con una sonda `mojada` o retenida como mojada (FR-OTA-A1) | aceptado [user] 2026-12-24 | §3.4, FR-OTA-A1 |
| P58 | **Cierre por consumo anormal (A-38).** Decidido [user, 2026-12-26]: casa cerrada, fuera de riego y relleno, más de 50 gal en 2 h (ajustable), o por bajada de nivel → corta, cierra y avisa sin Pi; casa abierta, solo aviso. **Decidido también [user, 2026-12-26, por medio del PM]**, solo para este corte: (a) **rearme** a distancia con confirmación, una sola vez cada 24 h; si vuelve a cortar dentro de esas 24 h, solo en la casa; no cambia el rearme por fuga, sondas ni batería; con un reinicio o sin hora válida, el lado seguro; (b) **falla del sensor de nivel:** sigue el medidor y se avisa de la falla; no corta por precaución; (c) **riego sin declarar o Pi caída:** corta igual y avisa cuando pueda. Decisión técnica [derived]: (d) tras un reinicio la ventana sigue desde NVS; (e) el nivel cuenta por balance con `cisterna_gal_por_cm`, no con un umbral propio en cm. **Segunda tanda [user, 2026-12-26, por medio del PM]**, también solo para este corte: (f) **relleno de la cisterna** (1A): el medidor cuenta lo que entra a la cisterna, no lo que gasta la casa; el nodo resta el relleno con el nivel y el factor `cisterna_gal_por_cm`, y mientras ese factor no esté medido solo avisa. Con el factor medido y el sensor de nivel caído vale (b): sigue el medidor solo y corta. (g) **riesgo por la red** (3A): se acepta, como en P22, que quien tenga las credenciales del broker pueda dejar el corte en solo aviso, siempre con aviso al propietario. (h) **rearme en persona con el modo todavía en «cerrada»** (2A): solo avisa durante 24 h, porque hay alguien en la casa; después el corte vuelve a quedar activo, con la cuenta en cero. **Tras la auditoría [user, 2026-12-26, por medio del PM]:** (i) **margen del sensor de nivel:** el error de medir (2 cm × factor) se suma siempre al límite de 50 gal cuando el nivel es válido | (a)–(c) y (f)–(i) aceptado [user] 2026-12-26; (d) y (e) [derived] | FR-MED-11…20 |
| P59 | **Una falla que va y viene es un solo aviso.** Vale para `falla_sonda`, `falla_vref` y `falla_adc`; cada sonda, cada lector y la referencia llevan su propia cuenta. (a) La primera vez el evento sale al instante. (b) Si la misma falla vuelve antes de 60 s seguidos sin ella, no sale otro evento. (c) Si esa vuelta se queda 60 s seguidos, sale uno. (d) Solo se limita el aviso: la detección, la válvula, `g_ciego`, el LED, `fuga/<n>` y `visibilidad` siguen sin retraso. Dato: sin red, dos sondas flojas sacaban al `ciego` de la cola de 32 a los 184 s; un lector, a los 59 s; la referencia, a los 360 s | propuesto [derived] 2026-12-26 | FR-SON-02, FR-SON-04, FR-IO-06 |

**Próxima ronda del FSD (H-93):** huecos P4 (brownout al arrancar el motor y bucle de
reinicios, con P26), P5 (`red` mide la salida del inversor, no la red pública), P8 (elegir
el AP por señal, con P27), P9 (ejercicio vencido sin hora válida) y P10 (seco con el sensor
de presión en falla) de `testing/analisis-cortes-parciales.md`. P11 no se hace: lo cubre
el térmico de la bomba [user, H-93]. Con G6 (0.8.20) la hora la da la Pi aunque no haya
internet (FR-TIME-A1), así que P9 se da menos; el hueco sigue abierto para esa ronda.

### 4.5 Modos de falla — ronda 0.8.20 (G2 y G6)

*A-34 F3: la última columna de §4.5–§4.8, «Procedimiento A-34», enlaza cada modo con los síntomas `AGU-SIN-01…07` de `diagnostico/sintomas.yaml` (primer paso físico y multímetro); «—» = el modo no tiene un síntoma de cable. Solo referencias, sin cambio de requisitos.*

Plantilla del propietario (`compartido/plantilla-modos-de-falla.md`), recorrida completa para lo
que cambia en esta ronda: el conteo de caídas (G2) y la hora (G6). Cada fila dice qué pasa con
las caídas y con la hora en ese modo; lo que ya cubrían las rondas anteriores se cita, no se
repite. El nodo es CRÍTICO (agua, fugas y válvula): sus contratos van a host, banco y villa
(`field`). La protección (§5–§9) nunca depende de la red ni de la hora (FR-HER-02,
FR-TIME-A3, FR-TIME-A4). Caja negra (A-32): el historial que guarda HA en el nodo-tablero; este
nodo solo le da los datos por MQTT. «Red» en `caidas_red` es la red Wi-Fi/IP, no la red
eléctrica del tópico `red` (§7).

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz total, largo | El nodo no se apaga: sigue con su batería (D2) y lo publica en `red` = `ausente` (FR-ENE-01). Para G2 y G6 no cambia nada mientras el AP y la Pi sigan arriba (C-INS-01) | La protección sigue (§5–§9); si la batería llega a crítica, cierre preventivo (FR-ENE-04). Si el AP o la Pi caen, es el modo 3 | `red` y `bateria` a HA; vigilante externo si el nodo calla 3 min, aviso en ≤ 4 min (FR-VIG-01, P36) | Al volver la luz; si el nodo llegó a apagarse, arranca con contadores en 0 y `ultima_caida` = null (FR-CAI-A3) y pide la hora otra vez a la Pi (FR-TIME-A1) | `red`, `bateria`, los contadores y, tras un reinicio, `reset` y `uptime_s` | FR-ENE-01, FR-CAI-A3, FR-TIME-A1 · TC-CAI-A4, TC-TIME-A10 | — |
| 2 | Corte breve o parpadeo (arranque de la planta), y vuelta en bucle | El nodo no lo ve si la batería sostiene la fuente; si se reinicia, `reset` = `poweron` o `brownout` | Un reinicio no es una caída (FR-CAI-A2): los contadores vuelven a 0; los bloqueos se restauran (FR-PER-02). Bucle de reinicios: P26, próxima ronda | Cada reinicio con su `reset` en el primer `status` | Solo | Cada reinicio con su `reset`; HA suma las caídas a través de reinicios | FR-CAI-A2, FR-CAI-A3, FR-PER-02 · TC-CAI-A1, TC-CAI-A4 | — |
| 3 | Corte parcial: el nodo vivo, pero cae la red, el AP, el broker o la Pi | `wifi_down` (incluido FR-CON-A1) o `mqtt_down` | La protección sigue sin red (FR-HER-02); los eventos críticos van a la cola (FR-PUB-04); la caída se cuenta una sola vez al empezar (FR-CAI-A2); si cae la Pi, la hora pasa al respaldo (FR-TIME-A2) y, ya válida, se conserva (clima:FR-TIME-04) | HA ve `offline` (LWT); al volver, `ultima_caida` con tipo, inicio y duración; vigilante externo a los 3 min, aviso en ≤ 4 min (FR-VIG-01, P36) | Solo: reconexión heredada, FR-CON-A2 si el broker falta 10 min; la caída termina en T11 | La caída con su tipo, inicio y duración aunque no hubo reinicio (eso es G2) | FR-HER-02, FR-CAI-A1…A4, FR-TIME-A2 · TC-CAI-A2, TC-CAI-A3 | — |
| 4 | Batería o fuente baja; batería agotada en un corte largo | `bateria` `baja`/`critica` (FR-ENE-02/03); agotada: el nodo se apaga y al volver arranca con `reset` = `poweron` o `brownout` | Cierre preventivo con la batería crítica y sin red eléctrica (FR-ENE-04); los plazos de esa lógica van por el reloj monótono (FR-TIME-A4). Contadores a 0 tras el apagado | `bateria_baja`, `bateria_critica` (por la cola si no hay broker); tras el apagado, reinicio con su `reset` | Al volver la red eléctrica: FR-ENE-05 | Los eventos de batería y el reinicio | FR-ENE-03, FR-ENE-04, FR-TIME-A4, FR-CAI-A3 · TC-TIME-A8 | — |
| 5 | Pérdida de Wi-Fi o de IP; reconexión | `wifi_down`, `IP_LOST` con IP o 60 s sin IP (FR-CON-A1) | T16 o T22 por `wifi_down`: `caidas_red` + 1 solo al salir de OPERATIVO u OTA_DESCARGA, no en cada reintento ni en T14 dentro de la caída (FR-CAI-A2) | El primer `status` al volver lleva `caidas_red` y `ultima_caida` `red` | Solo, ≤ 90 s tras volver el AP (clima:FR-CON-03) | Inicio y duración de la caída de red | FR-CAI-A2, FR-CAI-A4 · TC-CAI-A1, TC-CAI-A2, TC-CAI-A3 | — |
| 6 | Broker caído o lento; mensajes acumulados | `mqtt_down` con el Wi-Fi arriba; el broker que no contesta (DROP), FR-CON-A2 | T15 o T22 por `mqtt_down`: `caidas_broker` + 1; la cola de 32 eventos con prioridad de `fuga` (FR-PUB-04/05); los contadores viven en RAM, no en el broker | Al volver, `status` con `caidas_broker`, `ultima_caida` `broker` y `eventos_perdidos` si se llenó la cola | Solo, ≤ 75 s desde que vuelve el broker (clima:FR-CON-04) | Contadores, `ultima_caida`, eventos con `edad_s` | FR-CAI-A2, FR-PUB-04, FR-PUB-05 · TC-CAI-A2, TC-CAI-A3 | — |
| 7 | Pi o HA caído (lo crítico sigue local) | Como el 6 si el broker está en la Pi; para la hora, el principal no contesta | Fugas, válvula, bomba y LED/zumbador siguen sin la Pi (FR-HER-02, §8); la hora pasa al respaldo si hay internet (FR-TIME-A2) y, ya válida, se conserva | HA no puede avisar mientras está caído; vigilante externo (FR-VIG-01); al volver, las caídas con su hora | Solo, al volver la Pi | La caída del broker vista desde el nodo, con su hora | FR-HER-02, FR-TIME-A2, FR-CAI-A4 · TC-TIME-A4, TC-CAI-A3 | — |
| 8 | Internet caído; Telegram no disponible | El respaldo `pool.ntp.org` no contesta; el nodo no usa internet para nada más | Nada cambia: la hora sale de la Pi, que no necesita internet (FR-TIME-A1). Esto es lo que arregla G6 | Telegram es de HA; el vigilante externo no depende del internet de la casa (FR-VIG-01) | No hace falta | Nada nuevo desde el nodo | FR-TIME-A1 · TC-TIME-A3, TC-TIME-A10 | — |
| 9 | Sin hora (SNTP no responde), reloj que salta o zona horaria mal puesta | `hora_valida` = false (clima:FR-TIME-02); un salto llega con una sincronización | Sin hora: protege, mide y publica igual, con `ts` nulo, sin reiniciarse, alternando principal y respaldo (FR-TIME-A2, FR-TIME-A3). Salto: los plazos van por el reloj monótono, así que no adelanta, retrasa ni repite ningún evento (FR-TIME-A4); el ejercicio no se repite ni se adelanta (FR-TIME-A5). Zona horaria: solo la usa el ejercicio, fija en `AST4` (§19) | `hora_valida` = false en cada `status`, visible en HA; `ultima_caida.inicio` = null sin hora. Sin aviso por Telegram (propietario, 2026-12-05) | Solo, cuando contesta cualquiera de los dos (≤ 15 s entre peticiones, clima:FR-TIME-06) | `hora_valida`; `inicio_uptime_s` para ubicar la caída; HA pone la hora de llegada a lo que llega con `ts` nulo | FR-TIME-A2…A5, FR-CAI-A4 · TC-TIME-A5…A9 | — |
| 10 | NVS vacía, corrupta o llena; configuración de la casa inválida o faltante | Configuración no válida al leer la NVS (portal heredado); FR-PER-04 para los bloqueos | Un `sntp_host` inválido no se puede guardar (FR-POR-A1); vacío o perdido con la NVS, vale `mqtt_host`. Los contadores no usan la NVS: no la gastan ni dependen de ella. FR-PER-04 sin cambios | `falla_nvs` (FR-VIG-05) y LED/zumbador (FR-LOC-07), sin cambios | Reaprovisionar por el portal | El `offline` o el `falla_nvs` | FR-POR-A1, FR-TIME-A1, FR-PER-04 · TC-TIME-A1 | — |
| 11 | Reinicio por watchdog, en bucle, o arranque tras un corte a mitad de escritura | `reset` = `task_wdt` u otro en el primer `status` | Los contadores vuelven a 0 por diseño (FR-CAI-A3); nada de G2 se escribe en la NVS, así que un corte a mitad no lo corrompe. Una caída abierta se pierde y no se publica. La cuenta de `ejercicio_dias` vuelve a empezar (P35) | Reinicio con su `reset`; contadores en 0 delatan el reinicio | Solo; bloqueos restaurados (FR-PER-02); la hora se pide otra vez | El reinicio; la duración del hueco la da HA (`offline` → `online`) | FR-CAI-A3, NFR-WDT-A1, FR-TIME-A5 · TC-CAI-A4 | — |
| 12 | Sensor desconectado, fuera de rango, atascado o con ruido | No aplica a G2/G6: lo cubren §5–§6 (`abierta`, `corto`, `falla_adc`, `falla_vref`). Sin hora esos eventos salen igual, con `ts` nulo (FR-TIME-A3) | — | — | — | — | FR-TIME-A3 · TC-TIME-A7 | AGU-SIN-01…03, AGU-SIN-07 |
| 13 | Actuador que no responde (válvula que no cierra, relé pegado) | `t_carrera_max_s` sin final (FR-VAL-04) | FALLA (V07) y `falla_valvula`, sin cambios; ese plazo va por el reloj monótono y un salto de la hora a mitad de carrera no lo adelanta ni lo retrasa (FR-TIME-A4) | `falla_valvula` (por la cola si no hay broker) | En persona | `falla_valvula` con `edad_s` | FR-VAL-04, FR-TIME-A4 · TC-TIME-A8, TC-TIME-A9 | — |
| 14 | Contradicción entre dos fuentes | Hora de la Pi frente a `pool.ntp.org`: el nodo usa la primera que contesta en cada intento, empezando por la Pi (FR-TIME-A2), y no las compara. Caída frente a `offline`: el LWT llega hasta 100 s tarde y `ultima_caida` da el inicio del lado del nodo. (Medidor frente a nivel: FR-MED-08, sin cambios) | No se mezclan dentro de un intento | No avisa; la deriva entre la Pi y `pool.ntp.org` la vigila la Pi (tablero) | La resincronización de cada hora vuelve al principal | `ts` del nodo y hora de llegada | FR-TIME-A2, FR-CAI-A4 · TC-TIME-A5 | — |
| 15 | Orden remota duplicada, vieja o fuera de ventana | No aplica: G2 y G6 no añaden órdenes; `sntp_host` solo se cambia en el portal (no por `config/set`, FR-CFG-A4). Los límites de FR-ORD-05/06 van por el reloj monótono (FR-TIME-A4) | — | — | — | — | FR-CFG-A4, FR-ORD-05, FR-TIME-A4 | — |
| 16 | Evento o alarma crítica que se pierde (cola llena, sin red), nunca en silencio | `eventos_perdidos` (FR-PUB-05) | Una caída no se pierde en silencio: va en los contadores aunque el `status` de en medio no salga, y `ultima_caida` guarda la última; las anteriores se ven por el contador. `edad_s` de la cola va por el reloj monótono (FR-TIME-A4) | Contadores, `ultima_caida` y `eventos_perdidos` en el `status` | Solo | Cada subida del contador; la última con su detalle | FR-CAI-A1, FR-CAI-A3, FR-PUB-05 · TC-CAI-A2 | — |
| 17 | Dos automatizaciones que se pisan | No aplica: el nodo no tiene automatizaciones; los contadores y la hora solo se publican | — | — | — | — | — | — |
| 18 | OTA interrumpida o imagen mala | T22 por red o broker cuenta como caída (FR-CAI-A2); el reinicio de T19 no | OTA heredada (clima §7 y §12) y FR-OTA-A1/A2 | `ota` = `error:red` y la caída | Rollback heredado | La caída y el resultado OTA | FR-CAI-A2 · TC-CAI-A1 | — |
| 19 | Degradación lenta por salitre, humedad o calor | Para G2: un Wi-Fi que empeora con los meses se ve en `caidas_red` que sube y en `rssi`. Para G6 no aplica | Nada nuevo en el nodo | HA puede comparar los contadores semana a semana (no se pide en esta ronda) | Revisión en persona | Contadores en cada `status` | FR-CAI-A1 · TC-CAI-A5 | — |
| 20 | Casa cerrada 4 días: nadie ve el fallo en persona | Las caídas cortas sin reinicio ya no pasan en silencio (G2); la hora no depende de internet (G6) | Sigue protegiendo, contando y con hora de la Pi | Al teléfono: los avisos de HA de siempre (fuga, válvula, bomba, FR-VIG-*) y el vigilante externo; caídas cortas y falta de hora solo se ven en HA, sin Telegram (propietario, 2026-12-05) | Solo, o en la siguiente visita | Contadores, `ultima_caida`, `hora_valida` | FR-CAI-A1, FR-TIME-A1 · TC-CAI-A5, TC-TIME-A10 | — |


### 4.6 Modos de falla — ronda 0.8.23 (vigilante a 3 min y línea A12)

Plantilla del propietario (`compartido/plantilla-modos-de-falla.md`), recorrida completa para lo
que cambia en esta ronda: el plazo del vigilante externo (P36, FR-VIG-01) y la línea A12 del nivel
(P37, FR-NIV-02). Lo que ya cubrían §4.5 y las rondas anteriores se cita, no se repite. El vigilante
no es del firmware: lo cumplen HA y un servicio externo (§25), y el nodo solo publica `status` cada
60 s (clima:FR-MQTT-08). La A12 no cambia la protección ni lo que se publica.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz total, largo | Como §4.5; si el AP, la Pi o el internet caen con la luz, el servicio externo deja de recibir el latido | La protección sigue con la batería (D2, §4.5) | Vigilante externo: aviso en ≤ 4 min desde el último latido (P36) | Como §4.5 | Como §4.5 | FR-VIG-01 · fila field de §25 | — |
| 2 | Corte breve o parpadeo, y vuelta en bucle | Un reinicio deja de publicar `status` unos segundos; la A12 vuelve a salir con «inicio» | Como §4.5 | No avisa por el vigilante si el hueco entre dos `status` es < 3 min (reinicio + reconexión + hasta 60 s desde el último `status`); un bucle que deja ≥ 3 min sin `status` sí | Como §4.5 | Cada reinicio con su `reset` | FR-VIG-01, FR-OBS-A1 | — |
| 3 | Corte parcial: nodo vivo, cae la red, el AP, el broker o la Pi | Sin `status` en vivo: el servicio externo no recibe el latido | Como §4.5: la protección sigue sin red (FR-HER-02) | Vigilante externo a los 3 min, aviso en ≤ 4 min (P36) | Solo, al volver; el latido vuelve con el primer `status` | Como §4.5 | FR-VIG-01, FR-CAI-A1…A4 | — |
| 4 | Batería o fuente baja; agotada | Como §4.5; agotada = sin `status` | Como §4.5 | Agotada: vigilante en ≤ 4 min | Como §4.5 | Como §4.5 | FR-ENE-02…04, FR-VIG-01 | — |
| 5 | Pérdida de Wi-Fi o de IP | Como §4.5 | Como §4.5 | Si dura ≥ 3 min, vigilante en ≤ 4 min; las reconexiones de menos de 3 min no avisan por el vigilante y se ven en `caidas_red` | Como §4.5 | Como §4.5 | FR-VIG-01, FR-CAI-A2 | — |
| 6 | Broker caído o lento | Como §4.5 | Como §4.5 | Como el 5 | Como §4.5 | Como §4.5 | FR-VIG-01, FR-CAI-A2 | — |
| 7 | Pi o HA caído | Como §4.5 | Como §4.5 | Vigilante externo en ≤ 4 min, por un canal que no depende de la Pi | Como §4.5 | Como §4.5 | FR-VIG-01 | — |
| 8 | Internet caído; Telegram no disponible | Como §4.5 | Como §4.5 | El vigilante no depende del internet de la casa (FR-VIG-01): avisa en ≤ 4 min | Como §4.5 | Como §4.5 | FR-VIG-01 | — |
| 9 | Sin hora o reloj que salta | La A12 no lleva hora: el banco y la consola la sellan | Nada nuevo | Nada nuevo | — | — | FR-OBS-A1 | — |
| 10 | NVS vacía, corrupta o llena | No aplica: P36 y P37 no guardan nada en la NVS | — | — | — | — | — | — |
| 11 | Reinicio por watchdog o en bucle | Como el 2 | Como §4.5 | Como el 2 | Como §4.5 | Como §4.5 | FR-VIG-01 | — |
| 12 | Sensor desconectado, fuera de rango, atascado o con ruido | Transductor de nivel fuera de 3,8–20,5 mA o 0x4A sin responder: A12 `-> falla` con la corriente o `ads` (P37) | Como §6: el nivel no válido no rearma (FR-BOM-06) y la bomba sigue protegida por el flotador y el seco | La A12 en la consola; `nivel` con `valido`=false en HA en la siguiente publicación (≤ 60 s) | Solo: A12 `-> valido` al volver la corriente | `nivel` con `valido` cada 60 s | FR-NIV-02, FR-OBS-A1 · TC-NIV-A2, TC-NIV-B1 | AGU-SIN-01, AGU-SIN-07 |
| 13 | Actuador que no responde | No aplica: P36 y P37 no tocan actuadores | — | — | — | — | — | — |
| 14 | Contradicción entre dos fuentes | No aplica a esta ronda (flotador frente a transductor: FR-BOM-10, sin cambios) | — | — | — | — | — | — |
| 15 | Orden remota duplicada, vieja o fuera de ventana | No aplica: esta ronda no añade órdenes | — | — | — | — | — | — |
| 16 | Evento o alarma crítica que se pierde | El aviso del vigilante no sale de la casa: no depende de la cola del nodo | Nada nuevo | Si el nodo calla, el vigilante avisa igual en ≤ 4 min | — | — | FR-VIG-01 | — |
| 17 | Dos automatizaciones que se pisan | No aplica: el nodo no tiene automatizaciones; el vigilante es uno solo para el nodo | — | — | — | — | — | — |
| 18 | OTA interrumpida o imagen mala | Un OTA que tarda ≥ 3 min sin `status` (descarga y reinicio) avisa por el vigilante | OTA heredada (§11) | Vigilante en ≤ 4 min: es el aviso correcto si el nodo no vuelve; si vuelve, HA lo ve | Rollback heredado | El resultado OTA | FR-VIG-01, FR-OTA-A1/A2 | — |
| 19 | Degradación lenta por salitre, humedad o calor | Borneras del lazo de nivel con salitre: corriente que se corre o que cae fuera de 3,8–20,5 mA, con A12 cada vez | Como el 12 | Varias A12 `-> falla` y `-> valido` seguidas delatan un contacto flojo; el aviso de HA por el nivel no válido | Revisión en persona (borneras) | `nivel` con `valido` | FR-NIV-02, FR-OBS-A1 | AGU-SIN-01 |
| 20 | Casa cerrada 4 días: nadie ve el fallo en persona | Un nodo que calla avisa a los 3 min, no a los 15 | Sigue protegiendo | Al teléfono en ≤ 4 min por el vigilante; el nivel en falla, por HA | Solo o en la siguiente visita | Como §4.5 | FR-VIG-01, FR-NIV-02 | — |
### 4.7 Modos de falla — ronda 0.8.24 (flotador por optoacoplador, flotador pegado, filtro del nivel y ventana)

Plantilla del propietario, recorrida completa para lo que cambia en esta ronda: el flotador por
optoacoplador (P38, C-HW-34), el aviso de flotador pegado (P39, FR-BOM-11), las 3 lecturas del
nivel (P40, FR-NIV-02) y la ventana de mantenimiento (P41, FR-MAN-01…03). Lo que ya cubrían §4.5,
§4.6 y las rondas anteriores se cita, no se repite. La ventana es de HA: el nodo no la conoce.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz total, largo | El opto se alimenta de los 12 V del nodo, con batería (C-HW-20): el flotador se sigue leyendo | Como §4.5 | Como §4.6 | Como §4.5 | Como §4.5 | C-HW-34 | — |
| 2 | Corte breve o parpadeo, y vuelta en bucle | Tras un reinicio, el nivel arranca no válido y pasa a válido a la 3.ª lectura (P40); la cuenta de FR-BOM-11 vuelve a cero | Hasta la 3.ª lectura el nivel no rearma (FR-BOM-06): el lado seguro | Como §4.6 | Solo, en menos de 1 s | Como §4.5 | FR-NIV-02, FR-BOM-11 | — |
| 3 | Corte parcial: nodo vivo, cae la red, el AP, el broker o la Pi | `flotador_pegado` generado sin red va a la cola (FR-PUB-04); sin HA no hay ejercicio de la ventana ni recordatorio | La protección sigue sin red; el ejercicio del nodo (FR-EJE-01) queda de respaldo | El evento sale al volver la red, con `edad_s`; el vigilante como §4.6 | Solo, al volver | El evento en la cola | FR-BOM-11, FR-PUB-04, FR-EJE-01 | — |
| 4 | Batería o fuente baja; agotada | Con los 12 V bajos el LED del opto da menos corriente: con 10 V, donde corta el BMS de la LiFePO4, da unos 8 mA, de sobra para que el opto conduzca con la pull-up | Agotada: como §4.5 | Como §4.5 | Como §4.5 | Como §4.5 | C-HW-34 | — |
| 5 | Pérdida de Wi-Fi o de IP | Como el 3 | Como el 3 | Como el 3 | Como el 3 | Como el 3 | FR-PUB-04 | — |
| 6 | Broker caído o lento | Como el 3 | Como el 3 | Como el 3 | Como el 3 | Como el 3 | FR-PUB-04 | — |
| 7 | Pi o HA caído | Sin HA, la ventana no hace nada: ni OTA ni ejercicio ni recordatorio | La protección no depende de la ventana; el ejercicio del nodo es el respaldo (35 días) | El vigilante como §4.6 | Al volver HA, en la ventana siguiente | — | FR-MAN-01…03, FR-EJE-01 | — |
| 8 | Internet caído; Telegram no disponible | El recordatorio y los avisos de la ventana no salen | Nada cambia en el nodo | Como §4.6 | En la ventana siguiente; el propietario puede hacer las pruebas a mano | — | FR-MAN-02, FR-MAN-03 | — |
| 9 | Sin hora o reloj que salta | La ventana la mide HA con la hora de la Pi (G6); sin hora en el nodo, el ejercicio propio no corre (FR-EJE-01) y FR-BOM-11 cuenta con el reloj monótono | Nada nuevo | — | Al volver la hora | — | FR-BOM-11, FR-EJE-01, P35 | — |
| 10 | NVS vacía, corrupta o llena | `nivel_flotador_pct` y `ejercicio_dias` vuelven a los de fábrica (20 y 35), como los demás de §19 | Valores de fábrica | Como FR-PER-04 | `config/set` desde HA con `casa.yaml` | Como FR-PER-04 | §19, FR-PER-04 | — |
| 11 | Reinicio por watchdog o en bucle | Como el 2 | Como el 2 | Como el 2 | Como el 2 | Como el 2 | FR-NIV-02 | — |
| 12 | Sensor desconectado, fuera de rango, atascado o con ruido | Nivel: 3 lecturas seguidas fuera de rango (P40), A12. Flotador: cable cortado = sin agua (el lado seguro, como hoy); en corto o pegado arriba = «agua» con el nivel bajo → FR-BOM-11 a los 10 min | Nivel en falla: como §6. Flotador pegado: B03 y B01 siguen cortando la bomba | `flotador_pegado` al teléfono por HA (FR-VIG-06); la A12 por el nivel | Revisión en persona; termina solo al bajar el flotador | El evento | FR-NIV-02, FR-BOM-11 | AGU-SIN-01, AGU-SIN-05 |
| 13 | Actuador que no responde | Ejercicio de la ventana que falla (finales que no llegan): FR-VAL heredado, con el propietario avisado por FR-MAN-02 | Como §5 | Aviso de FR-MAN-02 con el rechazo o la falla | Como §5 | Como §5 | FR-MAN-02, FR-EJE-01…04 | — |
| 14 | Contradicción entre dos fuentes | Flotador «agua» y transductor bajo (FR-BOM-11, nuevo); flotador «sin agua» y transductor alto (FR-BOM-10, sin cambios) | En los dos casos la bomba queda protegida por el transductor y el seco | `flotador_pegado` o `flotador_falla` | Termina sola al coincidir otra vez | Los eventos | FR-BOM-10, FR-BOM-11 | AGU-SIN-05, AGU-SIN-01 |
| 15 | Orden remota duplicada, vieja o fuera de ventana | Un `cmd/ota` o un `ejercicio` fuera de la ventana: HA no los manda (FR-MAN-01); el nodo aplica sus guardas de siempre (FR-OTA-A1, FR-EJE-04) | Las guardas del nodo no cambian | — | — | — | FR-MAN-01, FR-OTA-A1 | — |
| 16 | Evento o alarma crítica que se pierde | `flotador_pegado` es crítico: va a la cola sin red (FR-PUB-04) | — | Sale al volver la red | — | La cola | FR-PUB-04 | — |
| 17 | Dos automatizaciones que se pisan | El ejercicio de HA y el del nodo: el de HA reinicia la cuenta del nodo (movimiento completo), y con 35 días el del nodo no se adelanta a la ventana (P41) | — | — | — | — | FR-MAN-02, FR-EJE-01 | — |
| 18 | OTA interrumpida o imagen mala | Solo dentro de la ventana (FR-MAN-01), cuando el propietario sabe que se actualiza | Rollback heredado (§11) | El vigilante como §4.6 | Rollback; en persona si hace falta | El resultado OTA | FR-MAN-01, FR-OTA-A2 | — |
| 19 | Degradación lenta por salitre, humedad o calor | Los 10 mA a 12 V del opto mantienen limpio el contacto; el salitre en el lazo de nivel da lecturas sueltas que ya no cambian la validez (P40) | Como el 12 | La revisión de borneras del recordatorio mensual (FR-MAN-03) | En persona, en la ventana | — | C-HW-34, FR-MAN-03, FR-NIV-02 | AGU-SIN-01, AGU-SIN-05 |
| 20 | Casa cerrada 4 días: nadie ve el fallo en persona | El flotador pegado avisa solo (FR-BOM-11); la OTA no corre sin la ventana (FR-MAN-01) | Sigue protegiendo | Al teléfono por HA (FR-VIG-06) | En la siguiente visita o ventana | El evento | FR-BOM-11, FR-VIG-06, FR-MAN-01 | — |

### 4.8 Modos de falla — ronda 0.8.25 (finales de la válvula y medidor por optoacoplador)

Plantilla del propietario, recorrida completa para lo que cambia en esta ronda: los finales de la
válvula (GPIO6 y GPIO7) y el medidor (GPIO18) por optoacoplador a 12 V (P42, C-HW-35, C-HW-32).
El flotador por opto ya está en §4.7. El firmware y la lógica no cambian: lo que ya cubrían §4.5–§4.7
se cita, no se repite.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz total, largo | Los optos se alimentan de los 12 V del nodo, con batería (C-HW-20): finales y medidor se siguen leyendo. Con los contactos cerrados el consumo sube hasta 40 mA (P42) | Como §4.5 | Como §4.5 | Como §4.5 | Como §4.5 | C-HW-35, FR-ENE-04 | — |
| 2 | Corte breve o parpadeo, y vuelta en bucle | En ARRANQUE los finales se leen con su antirrebote (V01–V03); el retardo del opto (< 5 ms) cae dentro de esa lectura | La válvula no se mueve al arrancar (FR-VAL-06) | Como §4.5 | Como §4.5 | Como §4.5 | FR-VAL-06, FR-IO-05 | — |
| 3 | Corte parcial: nodo vivo, se cae un periférico, la red o la Pi | Nuevo: si solo falta el 12 V de los optos (un borne suelto), los finales quedan inactivos y el medidor sin pulsos. Red, broker o Pi: como §4.5 | Válvula quieta: DESCONOCIDA y `movimiento_manual` (V15); el nodo lo toma como un movimiento de palanca, así que **V22 (batería crítica) y V24 (sondas ciegas) vuelven a cerrar pasados 3 × P3** con la válvula en DESCONOCIDA (un final perdido no es palanca, [user, 2026-12-16]; antes no cerraban hasta que el nodo moviera el motor). Si el borne de 12 V es común con el del flotador, el flotador pasa a «sin agua» y la bomba queda cortada (B02, el lado seguro). Válvula en marcha: el motor sigue hasta P3 y pasa a FALLA (V07). Una fuga igual manda cerrar (V04, V20): sin final, el motor corre P3 entero. Medidor: `medidor_falla` si el nivel sube sin pulsos (FR-MED-08) | Eventos `movimiento_manual`, `falla_valvula` y `medidor_falla` a HA; LED rojo 1 Hz con la válvula en FALLA (§8.2) | Al volver el 12 V, V15 devuelve ABIERTA o CERRADA; el medidor vuelve a contar | Los eventos | V15, V07, V04, FR-MED-08 | AGU-SIN-04, AGU-SIN-05, AGU-SIN-06 |
| 4 | Batería o fuente baja; agotada | Con 10 V, donde corta el BMS de la LiFePO4, cada LED da unos 8 mA, de sobra para que el opto conduzca (como el flotador, §4.7 fila 4) | Agotada: como §4.5 | Como §4.5 | Como §4.5 | Como §4.5 | C-HW-35 | — |
| 5 | Pérdida de Wi-Fi o de IP | No aplica: el cambio es de hardware local; como §4.5 | — | — | — | — | — | — |
| 6 | Broker caído o lento | No aplica: como el 5 | — | — | — | — | — | — |
| 7 | Pi o HA caído | No aplica: finales y medidor son locales y siguen; como §4.5 | — | — | — | — | — | — |
| 8 | Internet caído; Telegram no disponible | No aplica: como el 7 | — | — | — | — | — | — |
| 9 | Sin hora o reloj que salta | No aplica: el antirrebote y P3 van con el reloj monótono (FR-TIME-A4) | — | — | — | — | FR-TIME-A4 | — |
| 10 | NVS vacía, corrupta o llena | No aplica: no hay parámetros nuevos | — | — | — | — | — | — |
| 11 | Reinicio por watchdog o en bucle | Como el 2 | Como el 2 | Como el 2 | Como el 2 | Como el 2 | FR-VAL-06 | — |
| 12 | Sensor desconectado, fuera de rango, atascado o con ruido | Hilo suelto o a tierra: ese final queda inactivo y el medidor deja de contar (antes, con el GPIO directo, un hilo a tierra daba un final activo falso). Los dos hilos en corto entre sí: el final queda activo, igual que hoy. Ruido del cable del motor: los ≈ 10 mA del opto y el antirrebote de 50 ms | Final inactivo: como el 3, también lo de V22 y V24. Un roce de un hilo del motor con un hilo de un final metería los 12 V del puente H en el LED sin resistencia y quemaría el opto: por eso C-HW-21 pide finales libres de potencial en un cable propio. Final en corto con la válvula en el otro extremo: los dos activos → FALLA (V15, V03b) | `movimiento_manual`, `falla_valvula`, `medidor_falla` a HA; LED rojo 1 Hz en FALLA | Revisión en persona del cable y la bornera | Los eventos | V15, V03b, V07, FR-MED-08, TC-VAL-B1, TC-MED-B2 | AGU-SIN-04, AGU-SIN-06 |
| 13 | Actuador que no responde | Válvula que no llega a su final: FALLA a P3 (V07), sin cambio | Como §4.5 | Como §4.5 | Como §4.5 | Como §4.5 | FR-VAL-04 | AGU-SIN-04 |
| 14 | Contradicción entre dos fuentes | Los dos finales activos (FALLA, V15) y el nivel que sube sin pulsos (FR-MED-08), sin cambio: el opto no agrega fuentes | Como §4.5 | Como §4.5 | Como §4.5 | Como §4.5 | V15, FR-MED-08 | AGU-SIN-04, AGU-SIN-06 |
| 15 | Orden remota duplicada, vieja o fuera de ventana | No aplica: no hay órdenes nuevas | — | — | — | — | — | — |
| 16 | Evento o alarma crítica que se pierde | `falla_valvula` y `movimiento_manual` van a la cola sin red, sin cambio (FR-PUB-04) | — | Salen al volver la red | — | La cola | FR-PUB-04 | — |
| 17 | Dos automatizaciones que se pisan | No aplica: no hay automatizaciones nuevas | — | — | — | — | — | — |
| 18 | OTA interrumpida o imagen mala | No aplica: el firmware no cambia | — | — | — | — | — | — |
| 19 | Degradación lenta por salitre, humedad o calor | Los ≈ 10 mA a 12 V limpian el contacto de los finales y del reed (menos si el medidor lleva la 2,2 kΩ de C-HW-32; con el GPIO directo pasaban ≤ 0,3 mA de la pull-up); el TVS protege la entrada de los picos del cable largo | Como el 12 | La revisión de borneras del recordatorio mensual (FR-MAN-03) | En persona, en la ventana | — | C-HW-35, FR-MAN-03 | AGU-SIN-04, AGU-SIN-05, AGU-SIN-06 |
| 20 | Casa cerrada 4 días: nadie ve el fallo en persona | Un final o el medidor que fallan generan su evento solos (`falla_valvula`, `movimiento_manual`, `medidor_falla`) | Una fuga confirmada sigue cerrando, por tiempo aunque falte el final (fila 3); V22 y V24 cierran pasados 3 × P3 con el final perdido (fila 3) | Eventos a HA; LED rojo en FALLA | En la siguiente visita o ventana | Los eventos | V07, V15, FR-MED-08 | — |

**Final «cerrada» ya activo al ordenar cerrar** [user, 2026-12-16]: con los hilos del final «cerrada»
en corto y la válvula abierta, la válvula queda en FALLA (los dos finales activos). Si llega una
fuga, V20 manda cerrar y el motor corre P3 entero: la válvula cierra de verdad y queda en FALLA con
`falla_valvula` (V07), el lado seguro. El texto de «Finales» (§5.3) se corrigió para decir lo mismo
que hace el firmware; el firmware no cambia por esto.

**Final perdido ≠ palanca** [user, 2026-12-16, pregunta 2-1]: un borne suelto de 12 V deja sin señal
los dos finales (el opto los comparte) y V15 lo tomaba como palanca, así que V22 y V24 no cerraban.
Ahora, si después de V15 la válvula sigue en DESCONOCIDA (ningún final activo) pasados 3 × P3
(90 s de fábrica, regla 7.1), V22 y V24 cierran como sin palanca. Una palanca real llega a un final
(ABIERTA o CERRADA) y sigue valiendo; también la de FALLA con un final tardío (U-03, aceptada).
Firmware: PR aparte, con autorización del propietario.

---

# Parte A — Lógica de aplicación (L2)

### 4.9 Modos de falla — ronda 0.8.26 (avisos de lectura)

Plantilla del propietario, recorrida completa para lo que cambia en esta ronda: cuatro avisos nuevos
al propietario (§13.1, FR-VIG-07 y FR-VIG-08) que salen de lo que el nodo ya publica. El nodo, su
firmware y sus protecciones no cambian: lo que ya cubrían §4.5–§4.8 se cita, no se repite.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz total, largo | Sin luz el nodo sigue con batería (C-HW-20); HA y el hub dependen de la Pi, que puede apagarse (como el 7) | Como §4.5 | Como §4.5 | Como §4.5 | Como §4.5 | FR-VIG-01 | — |
| 2 | Corte breve o parpadeo, y vuelta en bucle | Tras un reinicio, el nivel arranca no válido y pasa a válido a la 3.ª lectura (P40): son menos de dos publicaciones seguidas con `valido`=false y no avisa (FR-VIG-07) | Como §4.6 fila 2 | Ningún aviso falso por un reinicio | Solo | Como §4.5 | FR-VIG-07, FR-NIV-02 | — |
| 3 | Corte parcial: se cae un periférico, la red o la Pi | Si cae el convertidor (0x4A), `nivel` y `presion` quedan `valido`=false y HA da `nivel_invalido` y `presion_invalida` con la segunda publicación seguida, además del evento `falla_adc` (FR-PUB-04), que es el aviso importante | Con `casa_cerrada`=true, la válvula cierra por V24 (falla de lectura, FR-SON-04); la bomba no rearma sola (FR-BOM-06) y sigue protegida por el flotador y el seco; sin cambio | `falla_adc` («hoy») y, además, los dos avisos de lectura; el texto de cada aviso de lectura dice que mire también el aviso del convertidor | Como §4.5 | Como §4.5 | FR-VIG-07, FR-IO-06 | AGU-SIN-01, AGU-NIV-04, AGU-SIN-07 |
| 4 | Batería o fuente baja; agotada | No aplica: los avisos no consumen nada del nodo | — | — | — | — | — | — |
| 5 | Pérdida de Wi-Fi o de IP | Sin Wi-Fi no llegan `nivel` ni `presion`: HA no puede calcular ni avisa. Eso lo cubre el vigilante (FR-VIG-01), no estos avisos | Como §4.5 | Vigilante de 3 min (FR-VIG-01) | Al volver la red llegan los retenidos y se evalúa de nuevo | Como §4.5 | FR-VIG-01 | — |
| 6 | Broker caído o lento | Como el 5: un mensaje retenido que llega al reconectar no cuenta como segunda publicación (FR-VIG-07) | Como §4.5 | Como §4.5 | Se reconecta solo | Como §4.5 | FR-VIG-07 | — |
| 7 | Pi o HA caído | El aviso depende de HA y del hub; el nodo protege solo. Al volver, HA muestra el último valor retenido, pero no cuenta para FR-VIG-07 | Lo local sigue (como §4.5) | El vigilante avisa que la Pi no responde (FR-VIG-01); los avisos de lectura se retrasan, no se pierden | Al arrancar HA y el hub evalúan con el historial que haya; el hub, sin historial que cubra la ventana de 24 h o de 14 días, no avisa (FR-VIG-08) | Como §4.5 | FR-VIG-01, FR-VIG-08 | — |
| 8 | Internet caído; Telegram no disponible | No aplica: el aviso sale por el mismo canal que FR-VIG-06; como §4.5 | — | — | — | — | — | — |
| 9 | Sin hora o reloj que salta | Si el mensaje no trae `ts`, la hora del aviso es la de llegada a HA; la hora de RD sale de `America/Santo_Domingo` en HA y en el hub (nunca se suma ni resta 4 a mano). Las ventanas de 24 h y de 14 días del hub cuentan con su propio reloj (NTP). HA no compara el `ts` del nodo con su hora (solo lo ordena contra el último contado), así que un reloj del nodo atrasado o adelantado no silencia `nivel_invalido` | — | La hora de RD del aviso | — | — | FR-VIG-07, FR-VIG-08 | — |
| 10 | NVS vacía, corrupta o llena; configuración inválida | El nodo no tiene parámetros nuevos. Los umbrales del hub (2 cm, 50 gal, 0,5 cm/día, 14 días) salen de los procedimientos AGU-NIV-05/06; si la configuración del hub falta o es inválida, usa los de fábrica y lo anota en su registro | — | — | Se corrige la configuración del hub | — | FR-VIG-08 | — |
| 11 | Reinicio por watchdog o en bucle | Un reinicio en bucle mantiene el nivel en no válido menos de dos publicaciones seguidas cada vez y no avisa por nivel; el vigilante y `status` sí lo notan | Como §4.5 | Como el 2 | Como §4.5 | Como §4.5 | FR-VIG-07 | — |
| 12 | Sensor desconectado, fuera de rango, atascado o con ruido | Es el modo que estos avisos cubren: lazo abierto o en corto, presión fuera de 0,3–4,7 V, nivel atascado (FR-VIG-08) o con deriva lenta. La corriente exacta no se publica todavía (`ma`, fsd_pending): el aviso dice solo que no es válido | El nivel no válido no rearma la bomba (FR-BOM-06); la protección sigue en el flotador | `nivel_invalido`, `presion_invalida`, `nivel_atascado`, `nivel_deriva` al propietario; el procedimiento A-34 dice qué mirar | Revisión en persona | La A12 en la consola | FR-VIG-07, FR-VIG-08 · TC-VIG-A4, TC-VIG-A5 | AGU-NIV-01…06, AGU-SIN-01, AGU-SIN-02 |
| 13 | Actuador que no responde | No aplica: los avisos no mandan órdenes | — | — | — | — | — | — |
| 14 | Contradicción entre dos fuentes | `nivel_atascado` nace justo de una: el nivel quieto mientras el medidor cuenta. El medidor cuenta lo que **entra** a la cisterna (§6.7): con la casa abierta y la bomba permitida el flotador rellena a la par del gasto y el nivel queda quieto sin falla; por eso el hub solo cuenta los tramos con `casa_cerrada`=true o con la bomba cortada (FR-VIG-08). Si falta una de esas dos señales, o el nivel no tiene lecturas válidas en el tramo, no hay tramo y no avisa. Los tramos dentro de un periodo permitido (riego o relleno de la piscina: la boya rellena la cisterna durante y después) tampoco cuentan (evento `consumo_permitido`, FR-MED-10). Si el evento `consumo_permitido` no llega al hub (no pasa por la cola de FR-PUB-04 y no es retenido), el hub cuenta los galones del riego o del relleno y puede avisar de más: es un aviso de urgencia «visita», sin acción sobre válvula ni bomba. Límite conocido, solo anotado (decisión del propietario): con el selector «Puenteado» (C-HW-23) `bomba/state` puede decir `cortada` con la bomba trabajando. Si el medidor falla (`medidor_falla`), el hub no tiene entrada y no avisa atascado; avisa lo del medidor | Como §4.5 | `medidor_falla` y `nivel_atascado` no se dan a la vez por la misma causa; el aviso es de urgencia «visita», igual que `nivel_deriva` | Revisión en persona | Como §4.5 | FR-VIG-08, FR-MED-08 | AGU-NIV-05, AGU-SIN-06 |
| 15 | Orden remota duplicada, vieja o fuera de ventana | No aplica: no hay órdenes nuevas | — | — | — | — | — | — |
| 16 | Evento o alarma crítica que se pierde | Los avisos de lectura no son críticos ni van por la cola del nodo: si HA no está, se evalúan al volver (fila 7). Las alarmas críticas siguen por FR-PUB-04 | — | Los críticos, sin cambio | — | — | FR-PUB-04 | — |
| 17 | Dos automatizaciones que se pisan | Un episodio da un solo aviso y termina con la regla de fin de FR-VIG-07 y FR-VIG-08 (dos publicaciones válidas; una ventana completa sin la condición), sin avisar de nuevo por el vaivén de la ventana móvil. Dos avisos de causas distintas (por ejemplo, fila 3) son mensajes distintos | — | Un aviso por episodio | — | — | FR-VIG-07, FR-VIG-08 | — |
| 18 | OTA interrumpida o imagen mala | No aplica: el firmware no cambia | — | — | — | — | — | — |
| 19 | Degradación lenta por salitre, humedad o calor | Es lo que `nivel_deriva` y `nivel_invalido` repetido delatan: borneras con salitre, transductor que se corre (AGU-NIV-06). Límite: `nivel_deriva` usa la entrada del medidor y no el consumo de la casa, así que con uso normal y la banda muerta del flotador de llenado puede avisar sin fuga (fsd_pending) | Como §4.5 | `nivel_deriva` como aviso de mantenimiento | Revisión en persona | Como §4.5 | FR-VIG-07, FR-VIG-08 | AGU-NIV-02, AGU-NIV-06 |
| 20 | Casa cerrada 4 días: nadie ve el fallo en persona | Los avisos llegan al teléfono por HA aunque nadie esté; si HA o la Pi están caídos, el vigilante avisa de eso (FR-VIG-01) | Sigue protegiendo | Al teléfono por HA, urgencia «visita» | En la siguiente visita | Como §4.5 | FR-VIG-01, FR-VIG-07, FR-VIG-08 | — |

### 4.10 Modos de falla — ronda 0.8.33 (autonomía de 96 h y mensaje humano)

Plantilla del propietario, recorrida completa para lo que cambia en esta ronda: la autonomía de la batería (P45, FR-ENE-06/07) y la frase de una línea para los estados «ciego» (P46, FR-VIG-09). Es una ronda de documento: el nodo y su firmware no cambian. Lo que ya cubrían §4.5–§4.9 se cita.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz total, largo | El nodo sigue con su batería 96 h (FR-ENE-06); HA y el hub dependen de la Pi, que puede apagarse (fila 7) | Como §4.5; la válvula cierra con batería crítica y red ausente (FR-ENE-04) | Frase 8 de la tabla de FR-VIG-09 si la batería llega a crítica; el vigilante (FR-VIG-01) si cae la Pi | Vuelve la luz y se reabre sola (FR-ENE-05) | Como §4.5 | FR-ENE-06, FR-ENE-07, FR-VIG-09 | — |
| 2 | Corte breve o parpadeo, y vuelta en bucle | La frase sale una vez por episodio (FR-VIG-09 d): un bucle de reinicios no repite la frase | Como §4.5 | Una frase por episodio | Solo | Como §4.5 | FR-VIG-09 | — |
| 3 | Corte parcial: se cae un periférico, la red o la Pi | El 0x4A caído da `falla_adc` y la frase 5 o 6, que ganan a la 3 y la 4 (P48); solo la referencia caída, la 3 o la 4; el 0x48 o el 0x49, la 1 o la 2 | Las medidas de §5 y §6 no cambian | Frase por Telegram, tablets y troubleshooting en ≤ 1 min | Al volver la lectura | Como §4.5 | FR-VIG-09 | AGU-SIN-01, AGU-NIV-04 |
| 4 | Batería o fuente baja; agotada | `bateria` = `critica` con `red` = `ausente` | Cierra el agua (FR-ENE-04) | Frase 8 | Vuelve la luz y la batería se recupera | Como §4.5 | FR-ENE-04, FR-VIG-09 | — |
| 5 | Pérdida de Wi-Fi o de IP | Sin Wi-Fi el nodo no publica: no sale frase por HA | Como §4.5 | Vigilante de 3 min (FR-VIG-01); la frase llega al volver la red, con los retenidos, sin repetirse | Al volver la red | Como §4.5 | FR-VIG-01, FR-VIG-09 | — |
| 6 | Broker caído o lento | Como la fila 5: la frase no sale hasta que vuelva el broker | Como §4.5 | Como la fila 5 | Se reconecta solo | Como §4.5 | FR-VIG-01, FR-VIG-09 | — |
| 7 | Pi o HA caído | La frase se arma en HA y en el hub: sin ellos no sale | El nodo protege solo | Vigilante externo (FR-VIG-01); la frase no tiene vía de respaldo en esta ronda (fsd_pending) | Al volver la Pi o HA | Como §4.5 | FR-VIG-01 | — |
| 8 | Internet caído; Telegram no disponible | Las tablets y troubleshooting siguen con la frase; el Telegram no | Sin cambio | Tablets y troubleshooting; el Telegram llega al volver internet | Solo | Como §4.5 | FR-VIG-09 | — |
| 9 | Sin hora o reloj que salta | La frase no depende de la hora del nodo (FR-VIG-09 e) | Como §4.5 | La hora de la frase, de RD, la pone HA | — | Como §4.5 | FR-VIG-09, FR-TIME-A3 | — |
| 10 | NVS vacía, corrupta o llena; configuración inválida | `falla_nvs` ya tiene su aviso (FR-VIG-05); `bloqueo_fuga` se guarda en NVS (FR-PER-01) y la frase 7 sale tras un reinicio | Como §4.5 | Frase 7 si hay `bloqueo_fuga` | Como §4.5 | Como §4.5 | FR-PER-01, FR-VIG-09 | — |
| 11 | Reinicio por watchdog, en bucle, o tras un corte a mitad de escritura | Los eventos de los primeros segundos del arranque se pierden hoy (fsd_pending A-19); la frase se arma con el estado ya publicado, no con el evento perdido | Como §4.5 | La frase de la causa que siga vigente al estabilizarse | Solo | Como §4.5 | FR-VIG-09 | — |
| 12 | Sensor desconectado, fuera de rango, atascado o con ruido | Es lo que la tabla de FR-VIG-09 explica: sondas, referencia, lector de medidas y nivel | Como §5 y §6 | Frases 1 a 6 y 9 | Al volver la lectura | Como §4.5 | FR-VIG-09, FR-VIG-07 | AGU-SIN-01, AGU-NIV-04 |
| 13 | Actuador que no responde | `falla_valvula` ya tiene su aviso («hoy»); fuera de esta ronda | Como §5 | Aviso existente | Revisión en persona | Como §4.5 | FR-VAL-04 | — |
| 14 | Contradicción entre dos fuentes | Dos causas a la vez: sale la frase de número menor de la tabla (FR-VIG-09), con la excepción de P48 | Sin cambio | Una sola frase, no dos | Al cesar la primera | Como §4.5 | FR-VIG-09 | — |
| 15 | Orden remota duplicada, vieja o fuera de ventana | No aplica: esta ronda no añade órdenes | — | — | — | — | — | — |
| 16 | Evento o alarma crítica que se pierde, nunca en silencio | Si la cola pierde el evento (`eventos_perdidos`, FR-PUB-05), la frase se arma con el estado de `valvula/state`, que es retenido | Como §4.5 | La frase sale del estado aunque falte el evento | Al reconectar | Como §4.5 | FR-PUB-05, FR-VIG-09 | — |
| 17 | Dos automatizaciones que se pisan | Una frase por episodio y la de número menor si hay dos causas (FR-VIG-09 d) | — | — | — | — | FR-VIG-09 | — |
| 18 | OTA interrumpida o imagen mala | No aplica a esta ronda (solo documento) | — | — | — | — | — | — |
| 19 | Degradación lenta por salitre, humedad o calor | La batería que se vacía más rápido de lo esperado se ve por la deriva de FR-ENE-07; las sondas con salitre, en las frases 1 y 2 | Como §4.5 | Aviso por deriva (FR-ENE-07) y frases 1 y 2 | Mantenimiento | Como §4.5 | FR-ENE-07, FR-VIG-09 | — |
| 20 | Casa cerrada 4 días: nadie ve el fallo en persona | Es el caso de esta ronda: el propietario se entera por una frase simple en el teléfono y en las tablets, sin ir a la villa | El nodo protege solo hasta 96 h con batería (FR-ENE-06) | Frase por Telegram, tablets y troubleshooting | Cuando alguien revise y pida abrir, o vuelva la causa | Como §4.5 | FR-ENE-06, FR-VIG-09 | — |

### 4.11 Modos de falla — ronda 0.8.37 (`visibilidad` y el fin de los estados «ciego»)

Plantilla del propietario, recorrida completa para lo que cambia en esta ronda (P48, P49, FR-IO-06, FR-IO-07, FR-VIG-09). En la válvula cambian dos cosas (P49, fila 12): una o dos lecturas perdidas de un convertidor ya no la cierran, y uno que responde a ratos sigue contando como caído hasta 3 lecturas buenas seguidas. Los códigos AGU-MF-20 a 36 son de esta ronda.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz largo (AGU-MF-20) | El nodo sigue con batería; la Pi puede apagarse | Protege igual | Al volver la Pi, la frase según el retenido | Solo | Sin cambio | FR-PUB-02 | — |
| 2 | Corte breve o en bucle (AGU-MF-21) | `sin_dato` en cada arranque | `sin_dato` no termina ninguna causa | Una frase por episodio | `ok` o `falla` al decidir | Sin cambio | FR-IO-07, FR-VIG-09 | — |
| 3 | Corte parcial (0x4A caído) (AGU-MF-22) | 3 intentos fallidos seguidos: `lector`=`falla` en ≤ 2 s (P49); `vref` a los 5 s | Cierra con la casa cerrada (FR-SON-05) | Frase 5 o 6 (P48) | 15 s de lecturas buenas | Sin cambio | FR-IO-06, FR-IO-07 | AGU-SIN-01, AGU-NIV-04 |
| 4 | Batería baja o agotada (AGU-MF-23) | Sin cambio | Sin cambio | Frase 8 | Sin cambio | Sin cambio | FR-ENE-04 | — |
| 5 | Sin Wi-Fi o sin IP (AGU-MF-24) | El cambio no sale | Protege igual | Vigilante (FR-VIG-01) | Al reconectar sale el estado vigente | Sin cambio | FR-PUB-02 | — |
| 6 | Broker caído o lento (AGU-MF-25) | Como la 5 | Igual | Como la 5 | Como la 5 | Sin cambio | FR-PUB-02 | — |
| 7 | Pi o HA caídos (AGU-MF-26) | El retenido espera en el broker, o lo repone el nodo al reconectar | Protege igual | Vigilante | El hub lee el retenido | Sin cambio | FR-VIG-09 | — |
| 8 | Sin internet (AGU-MF-27) | Sin cambio | Sin cambio | Tablets sí; Telegram, al volver | Solo | Sin cambio | FR-VIG-09 | — |
| 9 | Sin hora o reloj que salta (AGU-MF-28) | Los 15 s van por el reloj monótono | — | `ts` ausente | — | Sin cambio | FR-TIME-A3, A4 | — |
| 10 | NVS dañada | `visibilidad` no se guarda en NVS. `cerrada_por`, que usan las frases 10 y 11, sí: ver FR-PER-01/02 | Como §4.5 | `falla_nvs`; con `cerrada_por` perdido no sale la 11 | Como §4.5 | Como §4.5 | FR-PER-01, FR-PER-02 | — |
| 11 | Reinicio por watchdog o en bucle (AGU-MF-29) | Con reinicios más cortos que el paso a OPERATIVO (~11 s) no publica y el broker conserva el último estado; si llega a publicar antes de decidir, `sin_dato` | `sin_dato` no termina ninguna causa | La frase vigente; si no publica en 3 min, el vigilante (FR-VIG-01) | Al dejar de reiniciarse | Sin cambio | FR-IO-07, FR-VIG-01 | — |
| 12 | Sensor flojo o con ruido (AGU-MF-30) | Convertidor: 1 o 2 lecturas perdidas no cuentan; si responde a ratos, cuenta como caído hasta 3 buenas seguidas (P49). Referencia y 0x4A: la cuenta de 15 s empieza de nuevo. Sondas: la frase 11 pide 15 s seguidos con todas con lectura | Sigue con la última lectura buena (≤ 0,5 s; ≤ 1 s con el bus trabado) o en `falla` | Una sola frase mientras no haya 15 s buenos seguidos; ver el límite de abajo | 15 s seguidos | Sin cambio | FR-IO-06, FR-IO-07, FR-VIG-09 | AGU-SIN-01 |
| 13 | Actuador que no responde | Válvula trabada al cerrar por `sondas`: queda en `falla` con `cerrada_por`=`sondas` | Como §5 | `falla_valvula`; las frases 10 y 11 no salen, porque el agua puede estar abierta | Revisión en persona | Como §4.5 | FR-VAL-04, FR-VIG-09 | — |
| 14 | Dos fuentes que se contradicen (AGU-MF-31) | Evento viejo de la cola frente al retenido | Manda `visibilidad` | Una frase | Solo | Sin cambio | FR-VIG-09 | — |
| 15 | Orden duplicada o vieja | No aplica: no añade órdenes | — | — | — | — | — | — |
| 16 | Evento crítico perdido (AGU-MF-32) | Si se pierde `falla_vref`, el estado sale igual | — | La frase sale del estado | Al reconectar | Sin cambio | FR-PUB-02, 04 | — |
| 17 | Dos automatizaciones que se pisan (AGU-MF-33) | Una sola frase, con el orden de FR-VIG-09 | — | — | — | Sin cambio | FR-VIG-09 | — |
| 18 | OTA mala o vuelta a una versión anterior (AGU-MF-34) | El retenido viejo de `visibilidad` queda en el broker | Un evento nuevo empieza la causa aunque el retenido diga `ok`; un `falla` viejo la mantiene (lado seguro) | La frase vigente | Borrar el retenido al volver de versión | Sin cambio | FR-VIG-09 | — |
| 19 | Salitre o humedad (AGU-MF-35) | Cable que falla a ratos: como la 12 | Como la 12 | Como la 12 | Mantenimiento | Sin cambio | FR-IO-06, FR-IO-07 | AGU-SIN-01 |
| 20 | Casa cerrada 4 días (AGU-MF-36) | El fin llega solo, sin nadie en la villa | El agua sigue cerrada hasta que alguien pida abrir | Frase 1, 3 o 5 y luego la 11 (P48) | Alguien revisa y abre | Sin cambio | FR-VIG-09 | — |

**Límites conocidos** (en `fsd_pending`):
- Si la tarea de medidas se detiene del todo sin reiniciar el nodo, `visibilidad` conserva el último valor, igual que `nivel` y `fuga/<n>`, y tampoco se detectan fugas.
- Si `sin_dato` dura más de 12 s con el agua ya cerrada por `sondas`, sale la frase 10 hasta que vuelva la 11; en un reinicio normal dura unos 4 s.
- Unas sondas que alternan ratos sin lectura con ratos buenos de más de 15 s dan una frase por cada cambio.

### 4.12 Modos de falla — ronda 0.8.38 (la fuga primero y el retenido al día)

Plantilla del propietario, recorrida completa para lo que cambia en esta ronda (P50, P51, FR-PUB-06, FR-VIG-09, FR-VIG-10). En la protección del nodo solo cambia P52 (filas 3 y 12). Los códigos AGU-MF-37 a 46 son de esta ronda.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz largo (AGU-MF-37) | `cerrada_por`=`bateria` | Como V22 y V23 | Frase 8 hasta que el nodo reabra; si la válvula no cerró o la abrieron con la palanca, la de agua abierta hasta que vuelva la luz | Sola, con V23 | Sin cambio | FR-VIG-09 | — |
| 2 | Corte breve o en bucle | Los retenidos se reponen al reconectar | Como §4.11 | Como §4.11 | Como §4.11 | Sin cambio | FR-PUB-02 | — |
| 3 | Corte parcial: un convertidor caído justo con una fuga (AGU-MF-38) | Sus lecturas buenas cuentan para la fuga aunque siga caído (P52) | Cierra en los plazos de FR-FUG-01; con la casa cerrada, antes por `g_ciego` | Frase 7 al confirmarse | Sola | Sin cambio | FR-FUG-01, FR-IO-06 | AGU-SIN-01 |
| 4 | Batería baja o agotada | Sin cambio | Sin cambio | Frase 8, como la fila 1 | Sin cambio | Sin cambio | FR-VIG-09 | — |
| 5 | Sin Wi-Fi o sin IP | Sin Wi-Fi, el cliente se detiene y borra lo pendiente | Protege igual | Vigilante (FR-VIG-01) | Al reconectar salen todos los retenidos | Sin cambio | FR-PUB-02, FR-PUB-06 | — |
| 6 | Broker caído, o broker o red lentos (AGU-MF-39) | Un tópico se publica con un mensaje suyo sin confirmar. Si cae solo el broker, lo pendiente se conserva y se reenvía al volver, detrás de lo nuevo | Protege igual | La frase puede atrasarse lo que dure el freno | El nodo repite el estado vigente una vez | Sin cambio | FR-PUB-06 | — |
| 7 | Pi, HA o hub caídos (AGU-MF-40) | Hub: no sale la frase | Protege igual | Sin hub, `fuga` y `falla_valvula` salen por HA; sin Pi, el vigilante. Con solo HA caído no sale nada hasta que vuelva | Al arrancar, HA avisa de lo que siga vigente en `valvula/state` | Sin cambio | FR-VIG-01, FR-VIG-10 | — |
| 8 | Sin internet | Telegram no sale | Protege igual | Tablets; Telegram, al volver, con la bandeja de salida de `script.villa_mensaje` (H1, del tablero; sin ella se pierde) | Solo | Sin cambio | FR-VIG-09, FR-VIG-10 | — |
| 9 | Sin hora o reloj que salta | Evento sin `ts` | — | La hora del aviso sale de la llegada menos `edad_s` | — | Sin cambio | FR-VIG-10 | — |
| 10 | NVS dañada | Con `bloqueo_fuga` perdido no sale la 7 | Como §4.5 | `falla_nvs` | Como §4.5 | Como §4.5 | FR-PER-01, FR-PER-02 | — |
| 11 | Reinicio por watchdog o en bucle | Las repeticiones pendientes se pierden | Protege igual | — | Al entrar en OPERATIVO salen todos los retenidos | Sin cambio | FR-PUB-02 | — |
| 12 | Sensor flojo o con ruido (AGU-MF-41) | Causas que cambian cada pocos segundos; un convertidor que contesta a ratos | Con agua, cierra tras 4 lecturas buenas mojadas, también con la casa abierta (P52); lo demás, como §4.11 | Regla (i): una frase en ≤ 1 min, de algo visto en los últimos 15 s; con una fuga, siempre la 7 | Como §4.11 | Sin cambio | FR-VIG-09 | AGU-SIN-01 |
| 13 | Actuador que no responde (AGU-MF-42) | `estado`=`falla` | Como §5 | `falla_valvula` por Telegram y la frase de agua abierta | Revisión en persona | Como §4.5 | FR-VIG-09, FR-VIG-10 | — |
| 14 | Dos fuentes que se contradicen (AGU-MF-43) | `ciego`=true con `casa_cerrada` sin llegar | Manda `ciego` | Frase 3 | Solo | Sin cambio | FR-VIG-09 | — |
| 15 | Orden duplicada o vieja | No aplica: no añade órdenes | — | — | — | — | — | — |
| 16 | Evento crítico perdido (AGU-MF-44) | Si se pierde `fuga`, `bloqueo_fuga` queda retenido | Protege igual | La frase 7, y el aviso de FR-VIG-10 a los 30 s, salen del estado | Sola, con el retenido | Sin cambio | FR-PUB-02, FR-PUB-04, FR-VIG-09, FR-VIG-10 | — |
| 17 | Dos automatizaciones que se pisan (AGU-MF-45) | Una fuga da el aviso del evento y la frase 7 | — | Dos mensajes distintos a propósito: qué pasó y cómo queda el agua | — | Sin cambio | FR-VIG-09, FR-VIG-10 | — |
| 18 | OTA mala o vuelta a una versión anterior (AGU-MF-46) | Firmware sin FR-PUB-06 | Protege igual | Puede quedar un retenido viejo hasta el próximo cambio | Al reconectar | Sin cambio | FR-PUB-02 | — |
| 19 | Salitre o humedad | Como la 12 | Como la 12 | Como la 12 | Mantenimiento | Sin cambio | FR-VIG-09 | AGU-SIN-01 |
| 20 | Casa cerrada 4 días | Nadie ve la válvula en persona | El agua sigue como quedó | La frase dice si el agua puede estar abierta | Alguien revisa | Sin cambio | FR-VIG-09, FR-VIG-10 | — |

**Límites conocidos** (en `fsd_pending`):
- Con una fuga sin resolver, una sonda o la referencia que falle después no tiene frase propia hasta que se quite el bloqueo.
- Con un convertidor que contesta a ratos no hay un plazo fijo de cierre: depende de cuántas lecturas lleguen. Si no contesta nada y la casa está
  abierta, una fuga en sus sondas no se ve; solo sale `falla_adc`.
- Un convertidor dañado que dé lecturas falsas en la banda de `mojada` cierra el agua sin fuga (P52).
- Si una fuga ya avisada se resuelve y empieza otra con HA apagado, y se pierde también el evento, HA las toma por la misma. La frase 7
  del hub sí sale.

### 4.13 Modos de falla — ronda 0.8.39 (no abrir con el lector dañado y la última lectura mojada)

Plantilla del propietario, recorrida completa para P53. Las filas que no están (2, 5 a 9, 13, 14, 16, 17 y 19) quedan como en §4.12: P53 no
cambia ningún cierre, aviso ni tópico, solo cuándo se abre.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 1 | Corte de luz largo, con una sonda retenida como mojada | `cerrada_por`=`bateria` y la sonda retenida | Al volver la luz **no** reabre sola (V23 pide `g_seco`) | Los de la fila 3 y la frase 1 o la 8, según `casa_cerrada` | Reabre con V23 cuando el convertidor vuelve y la lee seca | Sin cambio | FR-VAL-12 / TC-VAL-A2 | — |
| 3 | Convertidor caído con la última lectura mojada (AGU-MF-47) | `falla_adc` (P49) | No abre: ni la orden, ni el botón, ni el ejercicio, ni la reapertura por batería | `falla_adc` y `falla_sonda`; la orden responde `rechazado: fuga_activa` y el botón da el patrón de rechazo | Sola, cuando el convertidor vuelve y lee la sonda seca. Si no tiene arreglo pronto: la palanca, o desactivar por el portal las cuatro sondas de ese convertidor (el nodo se reinicia) y pedir `abrir` | Sin cambio | FR-VAL-12 / TC-VAL-A2 | AGU-SIN-07 |
| 4 | Batería baja o agotada | Sin cambio | Como la fila 1 | Como la fila 1 | Como la fila 1 | Sin cambio | FR-VAL-12 | — |
| 10 | NVS dañada | Con `bloqueo_fuga` perdido y el convertidor caído al arrancar no se sabe que había agua | Abre si se lo ordenan | `falla_nvs`, `falla_adc` | Como §4.5 | Como §4.5 | FR-PER-02 | — |
| 11 | Reinicio con una fuga sin resolver y un convertidor caído (AGU-MF-48) | `bloqueo_fuga` guardado y ninguna lectura desde el arranque | No abre | Como la fila 3 | Cuando el convertidor vuelve (P49), manda lo que lea; si antes dio una lectura suelta mojada, tiene que leerla seca | Sin cambio | FR-VAL-12 / TC-VAL-A2 | — |
| 12 | Convertidor que contesta a ratos | Lecturas sueltas con el convertidor caído (P52) | Una mojada retiene; una seca suelta no libera: hacen falta las 3 seguidas de P49 | Como la fila 3 | Sola | Sin cambio | FR-VAL-12 / TC-VAL-A2 | AGU-SIN-07 |
| 15 | Orden `abrir` repetida o vieja | — | Se rechaza cada vez, sin mover el motor | La respuesta de cada orden | — | Sin cambio | FR-VAL-12 / TC-VAL-A2 | — |
| 18 | OTA mala o vuelta a una versión anterior | Firmware sin P53 | Abre como antes de la 0.8.39 | — | Actualizar | Sin cambio | — | — |
| 20 | Casa cerrada 4 días con el convertidor dañado | `falla_adc` | El agua sigue cerrada; el dueño que llega y pide `abrir` recibe el rechazo | `falla_adc` sale al momento, si hay HA e internet | Como la fila 3 | Sin cambio | FR-VAL-12 | — |

**Límites conocidos:**
- Con el convertidor dañado para siempre, la casa se queda sin agua hasta repararlo, desactivar por el portal sus cuatro sondas o usar la palanca. Es lo aceptado en P53.
- Una sonda con el cable en falla y su convertidor bien cuenta como no mojada (P13), aunque antes estuviera mojada, salvo si su convertidor cayó con ella
  mojada (P53).
- Si el nodo se reinicia antes de confirmar la fuga (menos de 4 lecturas mojadas), no queda guardado que la sonda estaba mojada.
- Qué sonda estaba mojada no se guarda. Con `bloqueo_fuga` puesto, tras un reinicio cuentan todas las del convertidor caído: una casa que se podía
  abrir (la sonda de la fuga ya seca y el otro convertidor caído) queda cerrada hasta que ese convertidor vuelva.
- Si se abre tras desactivar las cuatro sondas, el bloqueo se borra. Al activarlas otra vez con el convertidor aún caído, el nodo ya no recuerda la
  fuga y abre si se lo ordenan.
- Si el convertidor volvió pero la sonda quedó con el cable en falla, el nodo no abre; tras un reinicio, sí, si se lo ordenan: al arrancar manda lo que
  lea (P13) y una sonda con el cable en falla no cuenta como mojada.

### 4.14 Modos de falla — ronda 0.8.40 (la tarea de medidas deja de entregar)

Plantilla del propietario, recorrida completa para P54. Las filas que no están (1, 2, 4 a 10, 14 a 17 y 19) quedan como en §4.13.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 3 | La tarea de medidas se cuelga y el resto del nodo sigue (AGU-MF-49) | 5 s sin medidas nuevas | Cuenta los tres convertidores como caídos: con la casa cerrada, cierra; con la casa abierta, solo avisa. El flotador y los finales no dependen de esa tarea | `falla_adc` de los tres, `falla_sonda`, `falla_vref`, `visibilidad`; en la consola, `medidas: sin lecturas nuevas` | Sola con 3 entregas seguidas; si no, reinicio 30 s después de que el motor pare | Sin cambio | FR-IO-08, NFR-WDT-A1 / TC-IO-A9 | AGU-SIN-07 |
| 11 | La tarea se cuelga otra vez en cada arranque (AGU-MF-50) | `reset`=`task_wdt` repetido | En cada arranque, a los 5 s, lo mismo que la fila 3. Tres reinicios rápidos y después uno cada 10 min (cada 2 min con la casa abierta). La válvula no se mueve por reiniciarse, salvo para terminar un cierre cortado (FR-VAL-06, FR-VAL-13) y `bloqueo_fuga` se conserva | Hasta 13 eventos críticos por arranque; esperan en RAM y salen si el nodo conecta antes del reinicio siguiente, cosa que la espera permite. HA puede repetir el aviso en cada arranque | Revisar el nodo | Sin cambio | FR-IO-08, NFR-WDT-A1, FR-PER-02 / TC-IO-A10 | — |
| 12 | La tarea entrega a ratos (AGU-MF-51) | Huecos de 5 s o más | Con menos de 5 s entre entregas, nada. Con más, sigue en falla y no repite eventos; las lecturas sueltas mojadas cuentan para la fuga | Un aviso por episodio | 3 entregas seguidas | Sin cambio | FR-IO-08 / TC-IO-A9 | — |
| 13 | La tarea colgada en cada arranque y, además, la válvula trabada o los finales perdidos (AGU-MF-52) | `falla_valvula` a los `t_carrera_max_s` del intento | Un cierre y un reintento por arranque; medido en host, el motor trabaja el 11 % del tiempo con `t_carrera_max_s`=30, el 21 % con 60 y el 41 % con 120. Si la tarea aguanta más de 60 s en cada arranque, la cuenta se borra y sube al 38 % (30 s) y al 71 % (120 s) | `falla_valvula` en cada arranque, más los de la fila 3 | Revisar la válvula y el nodo | Sin cambio | FR-VAL-04, NFR-WDT-A1 / TC-IO-A10 | — |
| 18 | OTA mala o vuelta a una versión anterior | Firmware sin P54 | Con la tarea colgada sigue con el último dato, como antes de la 0.8.40 | — | Actualizar | Sin cambio | — | — |
| 20 | Casa cerrada varios días con la tarea colgada en cada arranque | Como la fila 11 | El agua queda cerrada; un reinicio cada 10 min | Como la fila 11 | Visita | Sin cambio | FR-IO-08, NFR-WDT-A1 | — |

**Límites conocidos:**
- Con la casa abierta y la tarea colgada, una fuga no se ve hasta que vuelva o el nodo se reinicie: unos 35 s más el arranque, o unos 2,5 min si ya van 3 reinicios seguidos.
- Sin medidas no hay presión válida, y sin ella no se declara marcha en seco (igual que con el 0x4A caído): la bomba queda con el flotador y su propia protección.
- La palanca no se recuerda entre arranques: si alguien abre a mano con la casa cerrada y la tarea sigue colgada, el nodo vuelve a cerrar en cada arranque.
- La cuenta de consumo (FR-MED-05) sigue durante el cuelgue, pero está en RAM y empieza de nuevo en cada reinicio.
- Un reinicio por otra causa a mitad de un cierre lo termina el arranque siguiente (FR-VAL-13, V31).
- La tarea que mide la corriente de la bomba no está vigilada: si se cuelga, la detección de marcha en seco sigue con el último valor (en `fsd_pending`).

### 4.15 Modos de falla — ronda 0.8.41 (lo que tapa la frase de la fuga)

Plantilla del propietario, recorrida completa para P55. El nodo no cambia: las filas que no están (1 a 6, 8 a 11, 13 a 15 y 17 a 19) quedan
como en §4.14.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 7 | El hub se cae o se reinicia con la lista puesta (AGU-MF-53) | — | La tablet conserva la última frase y su lista, que pueden quedar viejas. Al volver, el hub parte de su retenido: la lista no se vacía ni sale otro Telegram | Hub caído: el vigilante externo (FR-VIG-01) si cayó la Pi | A los 15 a 20 s de volver, la lista es la de ese momento | Sin cambio | FR-VIG-09 (l) / TC-VIG-A13 | — |
| 12 | Una sonda con el cable flojo durante una fuga (AGU-MF-54) | `fuga/<n>` cambia cada pocos segundos | Se queda en la lista mientras no pase más de 15 s sin fallar | Solo en la tablet | Sale de la lista a los 15 s de leer bien | Sin cambio | FR-VIG-09 (l) / TC-VIG-A13 | — |
| 16 | Una falla nueva durante una fuga sin resolver | Las causas de FR-VIG-09 | Antes no se veía en la frase; ahora sale en la lista | En la tablet. Por Telegram no sale una frase nueva hasta que se quite el bloqueo; los avisos propios (`falla_valvula`, nivel y presión no válidos) siguen saliendo | — | Sin cambio | FR-VIG-09 (l) / TC-VIG-A13 | — |
| 20 | Casa cerrada varios días con una fuga y otra falla | Como la fila 16 | Igual | Nadie ve la tablet: por Telegram solo llegó la fuga. Es lo que decidió el propietario | Visita | Sin cambio | FR-VIG-09 | — |

**Límites conocidos:**
- Si cae solo el hub y la Pi sigue, nadie avisa: la frase y la lista quedan como estaban (ya era así antes de P55).
- Si el hub se reinicia una y otra vez cada menos de 15 s, una causa que terminó puede quedarse en la lista.
- Un cable que falla cada más de 15 s sí entra y sale de la lista; no manda ningún Telegram.
- La lista no dice desde cuándo está cada causa. Al cambiar un texto entre versiones del hub puede vaciarse un momento.

### 4.16 Modos de falla — ronda 0.8.42 (sonda floja, `sin_dato` corto y avisos que no salen)

Plantilla del propietario, recorrida completa. El nodo no cambia: las filas que no están (1 a 6, 8 a 11, 13 a 15 y 17 a 20) quedan
como en §4.14 y §4.15.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 7 | El hub se reinicia con la hora del último aviso de sonda (AGU-MF-55) | — | La hora va en `hub/frase`: al volver se sigue callando la sonda floja hasta cumplir la hora | Nada nuevo | Sola | Sin cambio | FR-VIG-09 (m) / TC-VIG-A8 | — |
| 12 | Una sonda con el cable flojo, sin fuga (AGU-MF-56) | La frase de una sonda vuelve después de haber terminado | La protección del nodo no cambia | El primer Telegram en el acto; las vueltas de la hora siguiente, solo en la tablet. Otra sonda distinta, o dos a la vez, sí suenan | Al arreglar el cable | Sin cambio | FR-VIG-09 (m) / TC-VIG-A8 | — |
| 3 | El hub se reinicia con la 13 puesta y sin ver todavía la válvula (AGU-MF-57) | — | No pasa a «sigo vigilando» sin ver `valvula/state` | Nada nuevo | Sola | Sin cambio | FR-VIG-09 (m) / TC-VIG-A8 | — |
| 12 | Cierre real poco después de un aviso de sonda floja (AGU-MF-58) | `valvula/state` cerrada por sondas | El nodo cierra igual | La 13 suena si el aviso de ese cierre no había sonado | — | Sin cambio | FR-VIG-09 (m) / TC-VIG-A8 | — |
| 12 | `sin_dato` de menos de 1 min con la 11 puesta | `visibilidad`=`sin_dato` | No se cambia la 11 | Ningún aviso repetido | Sola | Sin cambio | FR-VIG-09 (n) / TC-VIG-A8 | — |
| 20 | Aviso de HA que lleva más de 24 h sin salir | Cola de avisos con edad | Se reintenta 1 vez al día y al arrancar HA; no se descarta | Telegram cuando vuelva el canal | Sola | Sin cambio | FR-VIG-10 | — |
| 16 | El canal de avisos falla durante días | El envío no termina | El aviso se queda en la lista y no se descarta | Cada 10 min las primeras 24 h y después 1 vez al día (mediodía) y al arrancar HA | Al volver el canal | Sin cambio | FR-VIG-10 / TC-VIG-A12 | — |

### 4.17 Modos de falla — ronda 0.8.43 (cierre cortado por un reinicio y OTA)

Las filas de la plantilla que no aparecen quedan como en §4.14.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 2 | Corte de luz o reinicio a mitad de un cierre (AGU-MF-59) | Marca `cierre` en NVS y sin el final «cerrada» | Termina el cierre al arrancar (V31) | Los del cierre | Sola | Guarda la marca | FR-VAL-13 / TC-VAL-A3 | — |
| 10 | El arranque del motor reinicia el nodo (fuente floja) (AGU-MF-60) | La marca cuenta los reintentos | 3 reintentos y deja de retomarlo (V32); una causa activa sigue cerrando como antes | `falla_valvula` | Revisar la fuente y la válvula | La cuenta va en NVS antes de mover | FR-VAL-13 / TC-VAL-A3 | — |
| 10 | La NVS falla al escribir o borrar la marca | `falla_nvs` | Cierra igual; una marca sin borrar puede cerrar en el arranque siguiente | `falla_nvs` | Revisar el nodo | — | FR-PER-04 | — |
| 7 | Marca `cierre` corrupta en NVS | Fuera de rango | Se lee como «hay que cerrar» | Los del cierre | Sola | Se sanea | FR-VAL-13 / TC-VAL-A3 | — |
| 18 | OTA con una sonda retenida como mojada | `prot_ota_ocupado` | La OTA se rechaza (`ocupado`) | El resultado OTA | Secar y revisar la sonda | Sin cambio | FR-OTA-A1 / TC-VAL-A3 | — |

### 4.18 Modos de falla — ronda 0.8.44 (`ciego` que va y viene)

Las filas de la plantilla que no aparecen quedan como en §4.17.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 12 | Sonda o cable flojo: `g_ciego` va y viene (AGU-MF-61) | `g_ciego` cambia varias veces en menos de 60 s | Cierra el agua cada vez que está ciego (V24); `visibilidad` dice lo que ve en el momento | Un solo `ciego` por episodio | Sola, a los 60 s seguidos de ver | Sin cambio | FR-SON-06 / TC-SON-A6 | — |
| 16 | La cola de eventos se llena sin red | — | El `ciego` repetido no entra, ni desde la 0.8.46 `falla_sonda`, `falla_vref` y `falla_adc` (P59) | — | Al volver la red | Sin cambio | FR-PUB-04 | — |
| 11 | Reinicio en medio de un episodio (AGU-MF-62) | La memoria del episodio no se guarda | Si sigue ciego, cierra y avisa `ciego` otra vez: es el lado de avisar de más | Un `ciego` nuevo | Sola | Sin cambio | FR-SON-06 | — |

**Volver a cerrar la casa dentro del episodio no avisa otra vez** (U32-4): si la falla sigue viva y la casa pasa a abierta y vuelve a
cerrada antes de 60 s, la válvula cierra y `valvula/state` lo dice, pero no sale otro `ciego`.

### 4.19 Modos de falla — ronda 0.8.45 (cierre por consumo anormal)

Las filas de la plantilla que no aparecen quedan como en §4.14.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 2 | Reinicio a mitad de la ventana o del cierre (AGU-MF-63) | Suma y marca en NVS | La suma sigue; el cierre se termina | El del cierre | Sola | Suma y marca | FR-MED-14/16 | — |
| 7 | Pi caída con riego sin declarar (AGU-MF-64) | No llega el periodo | Cuenta y puede cortar el riego y la casa cerrada | `consumo_anormal` desde la cola | Rearme (FR-MED-15) | El evento | FR-MED-11 | — |
| 12 | Nivel no válido con el factor medido (AGU-MF-65) | Validez del nivel | Sigue el medidor solo y corta, sin restar rellenos (P58 b) | `nivel_invalido` (FR-VIG-07) | Revisar el transductor | — | FR-MED-12 | AGU-NIV-01…06 |
| 7 | Factor de la cisterna sin medir (AGU-MF-77) | `corte_consumo`=`sin_factor` | Solo avisa por consumo (P58 f); fuga, seco y batería protegen igual | FR-VIG-14 | Medir el factor en la puesta en marcha | — | FR-MED-12, FR-VIG-14 | — |
| 7 | Alguien rearmó en la casa, se fue y nadie volvió a cerrar el modo (AGU-MF-78) | `corte_consumo`=`rearme_en_persona` | Solo avisa hasta 24 h; después corta (P58 h) | `consumo_anormal` con `motivo`=`solo_aviso` | Sola, a las 24 h o al cerrar la casa | Lo que falta | FR-MED-15 | — |
| 12 | Cable del medidor cortado y sin agua de la calle (AGU-MF-66) | `medidor_falla`; balance | Cierra por nivel si es válido | `medidor_falla` | Revisar el cable | El evento | FR-MED-12 | — |
| 13 | La válvula o el relé no responden (AGU-MF-67) | `falla_valvula`; corriente de la bomba | Reintentos como en V16; el otro corte sigue | `falla_valvula` | En persona | El evento | FR-MED-11 | — |
| 12 | Relleno de la cisterna con la casa cerrada: parece consumo (AGU-MF-71) | El nivel sube más de 2 cm | Resta el relleno; sin factor, solo avisa (P58 f) | `consumo_anormal` con `motivo`=`solo_aviso` | Sola | El evento | FR-MED-12 | — |
| 7 | Modo guardado viejo: dice «cerrada» y hay gente (AGU-MF-72) | HA compara `config/state` con el modo de la casa; sin Pi, el nodo no puede saberlo | Puede cortar el agua con gente | `consumo_anormal`; LED | Pulsación larga: 24 h de solo aviso (P58 h) | El evento | FR-MED-18 | — |
| 7 | Modo guardado viejo: dice «abierta» y no hay nadie (AGU-MF-73) | Igual | Solo avisa; fuga y batería protegen igual | «el nodo no tiene el modo de la casa» | HA reenvía el modo | El evento | FR-MED-18, FR-VIG-14 | — |
| 15 | Una orden de red debilita el corte: periodo permitido repetido, modo abierta, límite alto, factor falso (AGU-MF-74) | Evento en cada cambio | Queda en solo aviso; fuga, seco, flotador y cierre local no cambian | `consumo_permitido`, `casa_cerrada`, `corte_config` | El propietario corrige | El evento | FR-MED-19/20, FR-SEC-A1, P58 g | — |
| 12 | Lectura del nivel suelta mala o hueco corto (AGU-MF-75) | Hueco ≤ 5 min | El balance sigue con los extremos buenos | — | Sola | — | FR-MED-12 | — |
| 2 | Vuelta a un firmware anterior con `consumo` guardado (AGU-MF-76) | Valor fuera de su lista | No abre ni permite solo: el firmware con el corte deberá guardar la marca en una clave aparte y no cambiar las de FR-PER-01 a un valor que el anterior lea como «abierta» o PERMITIDA | — | En persona | — | FR-PER-01 / caso con el firmware | — |
| 10 | NVS nueva o borrada: el nodo no sabe el modo de la casa (AGU-MF-70) | Sin `modo_casa_recibido` | No corta por consumo; lo demás protege igual | «el corte por consumo no está activo» | HA manda `casa_cerrada` | La marca | FR-MED-17 | — |
| 15 | `rearmar_consumo` viejo o repetido (AGU-MF-68) | Sin marca puesta, o un corte a menos de 24 h del último rearme a distancia | Se rechaza | `orden_rechazada` | En persona | — | FR-MED-15 | — |
| 20 | Casa cerrada varios días tras un cierre falso (AGU-MF-69) | — | Sigue sin agua | Aviso al momento y recordatorio diario | Rearme a distancia | El evento | FR-MED-15 | — |

**Límites:** un consumo por debajo del límite no cierra; el medidor no cuenta bien por debajo de 0,25 GPM; un periodo permitido tapa
un consumo anormal mientras dura (las sondas de fuga siguen cerrando). Si la boya no cierra y la cisterna rebosa, el corte no detiene el
agua que entra de la calle: solo avisa del consumo. El riego y la piscina están antes de la válvula: a ellos los para el corte de la bomba.

### 4.20 Modos de falla — ronda 0.8.46 (eventos de falla que se repiten)

Las filas de la plantilla que no aparecen quedan como en §4.18 y §4.19.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 12 | Una sonda, la referencia o un lector va y viene durante horas, sin red (AGU-MF-79) | Falla declarada varias veces con menos de 60 s entre una y otra | La válvula cierra como siempre (V24) | Un evento por falla y un `ciego`, que siguen en la cola | Sola, a los 60 s sin falla | Sin cambio | FR-SON-02, FR-SON-04, FR-IO-06 / TC-SON-A6 | — |
| 12 | La falla vuelve antes de 60 s y se queda | 60 s seguidos en falla | Igual que la primera vez | Otro evento a los 60 s; `fuga/<n>` y `visibilidad`, al momento | Arreglar la pieza | Sin cambio | FR-SON-02 / TC-SON-A6 | — |
| 16 | La falla va y viene despacio: más de 60 s mal y menos de 60 s bien, sin red (AGU-MF-80) | — | La válvula cierra igual | Cada vuelta da un evento; con la cola llena salen las repeticiones y quedan la primera falla de cada una y el `ciego` (FR-PUB-05, 0.8.50). Se pierden las horas intermedias; `valvula/state` y `visibilidad` van retenidos | Al volver la red | `eventos_perdidos` | FR-PUB-05 / — | — |
| 16 | El publicador se para y no recibe los eventos | La cola de paso de 32 se llena | Nada cambia en la protección | `eventos_perdidos` del `status`; `bloqueo_fuga` sigue retenido | Al volver el publicador | Sin cambio | FR-PUB-05 / — | — |

### 4.21 Modos de falla — ronda 0.8.48 (tope del aviso de válvula)

Las filas de la plantilla que no aparecen quedan como en §4.20.

| # | Modo | Cómo lo detecta | Qué hace solo (estado seguro) | Qué avisa y a quién | Cómo se recupera | Qué guarda la caja negra (A-32) | FR / TC que lo cubren | Procedimiento A-34 |
|---|---|---|---|---|---|---|---|---|
| 12 | Un final de carrera suelto: `falla` va y viene (AGU-MF-81) | `estado` entra y sale de `falla` | El nodo no cambia | Como mucho uno por hora de «no abrió» y otro de «no cerró»; lo que siga en falla sale al vencer la hora; la fuga, siempre | Arreglar el final de carrera | Sin cambio | FR-VIG-10 / TC-VIG-A11 | — |
| 13 | La válvula se traba otra vez dentro de la hora | Otro `falla_valvula` | El nodo no cambia | Si es del mismo sentido («no abrió» o «no cerró») que el ya avisado, se agrupa: sale al vencer la hora si sigue en `falla` (**límite:** si se arregla antes, no sale); si es del otro sentido, sale enseguida | Revisión en persona | Sin cambio | FR-VIG-09, FR-VIG-10 | — |

## 5. Protección de fugas y válvula general (A-11)

### 5.1 Propósito

Cerrar la válvula general ante una fuga confirmada por una sonda cableada activa,
mantenerla cerrada hasta una reapertura permitida y confirmar cada movimiento con
los finales de carrera.

### 5.2 Estados de la válvula

| Estado | Significado | Persistente |
|---|---|---|
| DESCONOCIDA | Ningún final activo (sin movimiento en curso) | No |
| ABIERTA | Final «abierta» activo, motor parado | Derivado de los finales |
| CERRADA | Final «cerrada» activo, motor parado | Derivado de los finales |
| CERRANDO / ABRIENDO | Motor en marcha hacia ese sentido | No |
| FALLA | Movimiento sin confirmar a tiempo, o los dos finales activos a la vez [user, 2026-11-15] | No (se reevalúa al arrancar) |

**Marcas persistentes** (NVS, §9): `bloqueo_fuga` (cierre por sonda cableada) y
`cerrada_por` ∈ {`ninguno`, `fuga`, `orden`, `bateria`, `ejercicio`, `sondas`, `consumo`}; `bloqueo_consumo` (§6.8).

**Guarda `g_seco`:** ninguna sonda **activa** está en estado `mojada` (P13: una sonda
con el cable en falla cuenta como no mojada) ni retenida como mojada desde que cayó su convertidor (P53, FR-VAL-12).

**Guarda `g_ciego`** (H-93): `casa_cerrada`=true **y** (≥ 2 sondas activas en falla según
FR-SON-02 **o** la referencia en falla según FR-SON-04).

**Guarda `g_consumo`** (P58): `bloqueo_consumo`=1. Con ella no se cumple ninguna fila que abra o que empiece un ejercicio:
V08, V10, V13, V14, V16 (al abrir), V23 y V30 (rama de abrir). No cambia ninguna fila que cierre (V04, V05, V17, V18, V20–V22, V24, V31).

**Guarda `g_bateria`** [user, 2026-11-28]: batería `critica` (FR-ENE-02) **y** red `ausente`
(FR-ENE-01), la misma condición de FR-ENE-04.

### 5.3 Tabla de transiciones (normativa)

Todas las filas son [Must]. Procedencia: [user] D1, D5, D12, D18; [derived] el resto.

| Fila | Desde | Evento | Guarda | Hacia | Acción | Límite |
|---|---|---|---|---|---|---|
| V01 | ARRANQUE | fin de lectura de finales | solo «abierta» | ABIERTA | ninguna (no mueve el motor) | — |
| V02 | ARRANQUE | fin de lectura de finales | solo «cerrada» | CERRADA | ninguna | — |
| V03 | ARRANQUE | fin de lectura de finales | ninguno | DESCONOCIDA | publicar | — |
| V03b | ARRANQUE | fin de lectura de finales | los dos | FALLA | publicar; evento `falla_valvula` | — |
| V04 | ABIERTA, DESCONOCIDA | fuga confirmada | — | CERRANDO | `bloqueo_fuga`=1, `cerrada_por`=`fuga` | orden ≤ P2 |
| V05 | ABIERTA, DESCONOCIDA | orden `cerrar` válida | — | CERRANDO | `cerrada_por`=`orden` | ≤ 500 ms |
| V06 | CERRANDO | final «cerrada» | — | CERRADA | parar el motor | ≤ P3 |
| V07 | CERRANDO / ABRIENDO | tiempo de carrera > P3 | — | FALLA | parar el motor; evento `falla_valvula` | P3 |
| V08 | CERRADA | orden `abrir` válida | `g_seco` y no `g_bateria` | ABRIENDO | `bloqueo_fuga`=0, `cerrada_por`=`ninguno` | ≤ 500 ms |
| V09 | CERRADA | orden `abrir` | no `g_seco` | CERRADA | rechazar `fuga_activa` | — |
| V10 | CERRADA | pulsación larga | `g_seco` y no `g_bateria` | ABRIENDO | igual que V08 | ≤ 500 ms |
| V11 | CERRADA | pulsación larga | no `g_seco` | CERRADA | patrón de rechazo (§8) | — |
| V12 | ABRIENDO | final «abierta» | — | ABIERTA | parar el motor | ≤ P3 |
| V13 | ABIERTA | ejercicio vencido | `g_seco`, `bloqueo_fuga`=0 y no `g_ciego` | CERRANDO | `cerrada_por`=`ejercicio` | — |
| V14 | CERRADA | final «cerrada» confirmado | `cerrada_por`=`ejercicio`, `g_seco`, no `g_ciego` y no `g_bateria` | ABRIENDO | registrar tiempo de carrera | — |
| V15 | ABIERTA, CERRADA, DESCONOCIDA, FALLA | cambia un final sin orden | — | solo «abierta» → ABIERTA; solo «cerrada» → CERRADA; ninguno → DESCONOCIDA; los dos → FALLA | evento `movimiento_manual` (P12); con los dos, `falla_valvula`; al llegar a CERRADA, `cerrada_por`=`ninguno` (`bloqueo_fuga` sin cambio), así que V23 y V30 no reabren y solo V08, V10 o V16 abren (FR-VAL-10); con fuga, `cerrada_por`=`ninguno` y `bloqueo_fuga`=true es lo esperado: la fuga sigue visible en `bloqueo_fuga` | — |
| V16 | FALLA | orden `cerrar` u `abrir` válida, o pulsación larga | según V05/V08/V10; para abrir, además no `g_ciego` (si no, rechazo `sondas_en_falla` y, con la pulsación, patrón de rechazo, como V25) | CERRANDO / ABRIENDO | un reintento por orden | P3 |
| V17 | CERRADA | fuga confirmada | — | CERRADA | `bloqueo_fuga`=1, `cerrada_por`=`fuga` | — |
| V18 | ABRIENDO | fuga confirmada | — | CERRANDO | como V04 | ≤ P2 |
| V19 | CERRANDO, ABRIENDO | orden de válvula | — | sin cambio | rechazar `ocupado` (P15) | — |

**Completitud.** Cualquier par (estado × evento) no listado se **ignora** y se
registra en el log con `val: ignorado <estado> <evento>`; si el evento es una orden, el nodo
responde con su `valvula/state` actual (FR-ORD-01). Una fuga confirmada en
FALLA dispara el reintento de cierre de V16 (fila V20).
Fila V15 [user, 2026-11-28, U-03]: el nodo no distingue la palanca de un final que llega sin
orden después de V07 (por ejemplo, la carrera lenta de un ejercicio); ese final cuenta como
movimiento de palanca: `cerrada_por` pasa a `ninguno` y la válvula queda CERRADA hasta una orden
del propietario, con los avisos `falla_valvula` (V07) y `movimiento_manual`. Riesgo aceptado por
escrito: la casa puede quedarse sin agua hasta esa orden.

| Fila | Desde | Evento | Guarda | Hacia | Acción | Límite |
|---|---|---|---|---|---|---|
| V20 | FALLA | fuga confirmada | — | CERRANDO | `bloqueo_fuga`=1, `cerrada_por`=`fuga`; un reintento | P3 |
| V21 | CERRANDO | fuga confirmada | — | CERRANDO (sigue cerrando) | `bloqueo_fuga`=1, `cerrada_por`=`fuga` | — |
| V22 | ABIERTA, DESCONOCIDA, FALLA | batería `critica` y red `ausente` (FR-ENE-04) | la posición no la puso la palanca (V15) sin que el nodo haya movido el motor después, como V24 [user, 2026-11-28, U-02]; **un final perdido no es palanca** [user, 2026-12-16]: si tras V15 la válvula sigue en DESCONOCIDA (ningún final activo) pasados 3 × P3, vale como si no hubiera palanca | CERRANDO | `cerrada_por`=`bateria`; desde FALLA, un solo reintento por episodio (como V16): el episodio dura hasta que la condición deja de cumplirse o la válvula sale de FALLA por otra fila | ≤ 500 ms |
| V23 | CERRADA | reapertura por batería cumplida (FR-ENE-05) | `cerrada_por`=`bateria`, `bloqueo_fuga`=0, `g_seco` y no `g_ciego` (H-93) | ABRIENDO | `cerrada_por`=`ninguno` | ≤ 500 ms |
| V24 | ABIERTA, DESCONOCIDA, FALLA | `g_ciego` (FR-SON-05) | la posición no la puso la palanca (V15) sin que el nodo haya movido el motor después; **un final perdido no es palanca** [user, 2026-12-16]: DESCONOCIDA tras V15 pasados 3 × P3 = sin palanca (como V22) | CERRANDO | `cerrada_por`=`sondas`; `bloqueo_fuga` sin cambio; desde FALLA, un solo reintento por episodio (como V16): el episodio dura hasta que la condición deja de cumplirse o la válvula sale de FALLA por otra fila | ≤ 500 ms |
| V25 | CERRADA | orden `abrir` válida o pulsación larga | `g_seco` y `g_ciego` | CERRADA | rechazar `sondas_en_falla`; con la pulsación, patrón de rechazo (§8) | — |
| V26 | CERRADA | orden `abrir` válida o pulsación larga | `g_seco`, no `g_ciego` y `g_bateria` | CERRADA | rechazar `bateria_critica`; con la pulsación, patrón de rechazo (§8) | — |
| V27 | CERRADA | final «cerrada» confirmado | `cerrada_por`=`ejercicio`, `g_bateria` y no `g_ciego` | CERRADA | `cerrada_por`=`bateria` (la reabre V23) | — |
| V28 | DESCONOCIDA | orden `abrir` válida o pulsación larga | — | DESCONOCIDA | rechazar `estado`; con la pulsación, patrón de rechazo (§8) | — |
| V29 | CERRADA | final «cerrada» confirmado | `cerrada_por`=`ejercicio` y `g_ciego` | CERRADA | `cerrada_por`=`sondas` (como V24) | — |
| V30 | CERRADA | cada ciclo de medidas (de nivel; también tras un reinicio) | `cerrada_por`=`ejercicio` con el final «cerrada» activo; V14, V27 y V29 tienen prioridad en el flanco | CERRADA o ABRIENDO | con `g_ciego`, `cerrada_por`=`sondas`; si no, con `g_bateria`, `cerrada_por`=`bateria`; si no, con `g_seco`, ABRIENDO como V14; si no, sigue CERRADA | ≤ 1 s desde que se cumple |
| V31 | ARRANQUE | fin de lectura de finales | marca `cierre` puesta, menos de 3 reintentos, sin el final «cerrada» (ninguno o solo «abierta») | CERRANDO | cerrar; contar el reintento y guardarlo antes de mover | ≤ 1 s |
| V32 | ARRANQUE | fin de lectura de finales | como V31, con 3 reintentos ya hechos | FALLA | no mover; publicar; evento `falla_valvula` | — |
| V33 | ABIERTA, DESCONOCIDA, ABRIENDO | corte por consumo (FR-MED-11) | — | CERRANDO | `bloqueo_consumo`=1, `cerrada_por`=`consumo` | ≤ 500 ms |
| V34 | CERRANDO, CERRADA | corte por consumo | — | sin cambio | `bloqueo_consumo`=1; `cerrada_por`=`consumo`, salvo si es `fuga` | — |
| V35 | FALLA | corte por consumo | — | CERRANDO | como V33, salvo que `cerrada_por` sea `fuga`, que se conserva; un solo reintento | P3 |
| V36 | CERRADA, FALLA | orden `abrir` válida | `g_consumo`, y no aplica antes V09, V25 ni V26 | sin cambio | rechazar `consumo` | — |

**Finales.** Los eventos de final son **flancos** del valor filtrado (FR-IO-05). Si al entrar en
CERRANDO o ABRIENDO el final esperado ya está activo, **no se genera evento** (no hay flanco): el
motor corre hasta P3 y la válvula pasa a FALLA con `falla_valvula` (V07), el lado seguro
[user, 2026-12-16]. Excepción: en el ejercicio, V14, V27 y V29 reaccionan al nivel del final. Filas V28 y V29 [user, 2026-11-28] (R-03, R-09): en
DESCONOCIDA no se abre (primero `cerrar`, V05); un ejercicio que termina con `g_ciego` queda
cerrado por sondas, como V24, y si se cumplen `g_ciego` y `g_bateria` a la vez gana V29.

`g_bateria` = batería `critica` y red `ausente` (FR-ENE-04), la condición de V22. Filas V26
y V27 [user, 2026-11-28] (G-07): con `g_bateria` no se reabre, porque V22 volvería a cerrar y
el bucle gastaría la batería y el motor; V23 reabre cuando la batería se recupera.

Filas V33–V36 (P58): el corte es un evento único, al ponerse la marca; mientras siga puesta no se repite. Así, si alguien abre
con la palanca después del corte, el nodo no vuelve a cerrar por consumo (P12), aunque la bomba sigue cortada. Una fuga posterior cierra
y pone `cerrada_por`=`fuga` como siempre, y `bloqueo_consumo` se conserva.

Filas V20–V23 [user, 2026-11-15]. Filas V24 y V25 [user] H-93; V24 es de nivel, como V22.
V25 tiene prioridad sobre V08 y V10: mientras se cumple `g_ciego` no se reabre, porque V24
volvería a cerrar. **El propietario siempre puede reabrir a mano** [user, 2026-11-23]: con la
palanca (V15; V24 no vuelve a cerrar esa posición hasta que el nodo mueva el motor por otra
causa, P12 y FR-VAL-10; la marca vive en RAM, así que tras un reinicio con `g_ciego` V24
vuelve a cerrar) o desde HA con una confirmación que pone `casa_cerrada`=false y manda
`abrir` (V08), con el evento y el aviso de FR-CFG-A5 y FR-VIG-02. Una fuga confirmada cierra
igual (V04). No hay reapertura automática cuando `g_ciego` deja de cumplirse: la
reapertura es la de D5 (remota con todo seco, o en persona); con la llegada, HA pone
`casa_cerrada`=false y la reapertura vuelve a ser posible [derived]. **Una fuga confirmada siempre gana:** en ABIERTA,
DESCONOCIDA, ABRIENDO, CERRANDO, FALLA y CERRADA (V04, V18, V21, V20, V17) la válvula
termina CERRADA con `bloqueo_fuga`=1 y `cerrada_por`=`fuga`. El par (ARRANQUE × fuga
confirmada) es imposible por construcción: ARRANQUE dura la primera lectura de los
finales (antirrebote de 50 ms, FR-IO-05) y una confirmación necesita 4 muestras cada
250 ms (FR-FUG-01). Los eventos de V22 y V23 son de nivel: la tarea de protección los
envía en cada ciclo mientras se cumple su condición. V14 deja `cerrada_por`=`ninguno`.

### 5.4 Requisitos

- **FR-FUG-01** [Must] [user] D18 (P2): una sonda activa que pase a `mojada` deberá
  quedar **confirmada** tras 4 muestras seguidas en `mojada` con muestreo cada 250 ms. Con 1 o 2 lecturas perdidas, la última
  muestra buena se repite y cuenta (P49): bastan 2 muestras mojadas reales, y el cierre puede llegar hasta 0,5 s más tarde.
  Con 3 o más, el convertidor cuenta como caído y se prueba cada 1 s: sus lecturas buenas siguen contando como muestras, y un
  ciclo sin lectura no suma ni borra la cuenta (P52). Con un corte de hasta 2 s, el cierre llega en ≤ 8 s desde el agua; con uno
  más largo, en ≤ 6 s desde que el convertidor vuelve a contestar sin más fallos [user, 2026-12-21, por medio del PM]. Si contesta
  a ratos, cierra al juntar las 4 muestras, sin plazo fijo. Con el bloqueo por fuga puesto, la misma fuga (sin ninguna lectura buena de
  esa sonda que no sea `mojada`) no repite el evento ni otro intento del motor porque el convertidor vaya y venga; tras 60 s sin
  ninguna lectura buena de ese convertidor, lo que se confirme con otras 4 muestras cuenta como fuga nueva, porque la sonda pudo secarse sin que nadie
  lo viera y la válvula abrirse con la palanca (V15). Mientras sea la misma fuga, la alarma local (FR-LOC-01 y 02) sigue sin cortes y
  sin empezar de nuevo entre lecturas; si el convertidor muere del todo, a los 60 s queda la indicación de sonda en falla. Límite
  conocido: con la válvula trabada y un convertidor que calla más de 60 s entre lecturas puede haber hasta unos 55 intentos del motor por
  hora (unos 13 si solo da una lectura suelta por minuto), cada uno con su evento; es el lado seguro. Con la casa
  cerrada y 2 o más sondas activas en ese convertidor, `g_ciego` cierra antes (FR-SON-05).
- **FR-FUG-02** [Must] [user] D4 (P2): con una fuga confirmada y la válvula en ABIERTA,
  el nodo deberá activar IN1 (cerrar) en ≤ 500 ms, sin ninguna condición de red.
- **FR-FUG-03** [Must] [derived] D7: una fuga confirmada no deberá cambiar el permiso
  de la bomba.
- **FR-VAL-04** [Must] [derived] (P3): si el final esperado no se activa dentro de
  `t_carrera_max_s`, el nodo deberá cortar el motor y pasar a FALLA (V07).
- **FR-VAL-05** [Must] [derived]: el motor deberá quedar sin alimentación (IN1 = IN2 = 0)
  en ≤ 100 ms desde que se activa el final esperado.
- **FR-VAL-06** [Must] [user] D18: el nodo no deberá mover el motor en el arranque (V01–V03), salvo para terminar un cierre
  cortado (FR-VAL-13).
- **FR-VAL-13** [Must] [user, 2026-12-22]: si un reinicio corta un cierre, el nodo deberá terminarlo al arrancar (V31), también
  con el final «abierta» todavía puesto. La marca `cierre` se guarda en NVS al empezar a cerrar y se borra al llegar a «cerrada», al
  fallar el recorrido (V07), al abrir o al verse la palanca. Tras 3 reintentos que no llegan, el nodo deja de mover el motor y
  declara `falla_valvula` (V32). El tope es solo del cierre retomado: una causa activa (fuga, batería crítica o `g_ciego`) sigue
  cerrando por V20, V22 o V24, como antes, sin tope [user, 2026-12-22, por medio del PM]. Todo cierre se guarda antes de mover; si la NVS falla, se mueve igual (cerrar es el lado
  seguro) y la marca puede perderse o quedar puesta. Límite conocido: tras un rollback el firmware anterior no borra la marca. Riesgo aceptado: si durante el corte alguien abrió a mano,
  el nodo vuelve a cerrar.
- **FR-VAL-07** [Must] [user] D5: con la válvula CERRADA, una orden `abrir` con alguna sonda
  activa en `mojada` deberá rechazarse con el motivo `fuga_activa` y la válvula no deberá moverse (V09).
- **FR-VAL-08** [Must] [user] D5: tras una reapertura (V08/V10), una nueva fuga
  confirmada deberá cerrar la válvula otra vez (V04).
- **FR-VAL-09** [Must] [user] D5: la pulsación larga deberá abrir con las mismas guardas
  que la orden remota (V10/V11).
- **FR-VAL-10** [Must] [derived] (P12): un movimiento hecho con la palanca manual no
  deberá provocar ningún movimiento del motor por parte del nodo (V15).
- **FR-VAL-11** [Must] [derived]: el nodo no deberá activar IN1 e IN2 a la vez.
- **FR-VAL-12** [Must] [user, 2026-12-21] (P53): con el ADS1115 de una sonda activa caído (FR-IO-06), si su última lectura buena fue `mojada`, o si llega
  una lectura buena `mojada` mientras sigue caído, `g_seco` no se cumple hasta que el ADS1115 vuelve y clasifica esa sonda como
  `seca`. Tras un arranque con `bloqueo_fuga`=1, cada sonda activa cuenta igual hasta que su ADS1115 vuelve
  (P49); desde ahí manda lo que lea (P13), salvo que antes llegara una lectura suelta `mojada`: entonces hace falta `seca`. El rechazo es el de V09 y
  V11 (`fuga_activa`). El tiempo no lo quita. Una sonda inactiva no cuenta (FR-SON-03); `sonda_activa` solo cambia por el portal, con reinicio.

### 5.5 Contratos de verificación

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-FUG-01, FR-FUG-02 | Lógica pura, casa abierta: una sonda se moja antes, al empezar o durante un corte de su ADS1115 de 0,75 a 2 s (cada 0,25 s) y de 5, 10 y 30 s, con el ciclo exacto y con hasta 20 ms de variación, fija y al azar | IN1 en ≤ 8 s desde el agua con cortes de hasta 2 s; en ≤ 6 s desde que el convertidor vuelve, con los más largos | Más tarde; no cerrar | host |
| FR-FUG-01, FR-IO-06 | Lógica pura, casa abierta (P52): cortes de 0,75 a 5 s, cada 0,25 s; un ADS1115 que contesta 2 s sí y 2 s no, 1 de cada 5 ciclos y la mitad al azar, 10 min, con la sonda mojada y seca; con 2 s sí y 2 s no, además, una lectura seca cada 4 buenas; bloqueo quitado con la sonda aún mojada; valor viejo sin lectura nueva; tras cerrar por fuga, abierta con la palanca y 55 y 61 s sin lecturas, y vuelve mojada (0x48 y 0x49); válvula trabada y una lectura mojada cada 65 s, 1 h; la alarma con 1 de cada 5 lecturas | Mojada: un evento `fuga` y un solo arranque del motor, en ≤ 60 s en los tres; vuelve a cerrar si se quitó el bloqueo, y tras los 61 s con 4 muestras (no con 3, ni tras los 55); con la trabada, ≤ 15 eventos en 1 h. El zumbador suena seguido, y se calla con la pulsación y a los `zumbador_min`. Seca, con una seca cada 4 o sin lectura nueva: ni fuga ni cierre | Un convertidor a ratos que no cierra nunca; el evento o el motor repetidos con la válvula en FALLA; una fuga nueva callada por la anterior; una alarma entrecortada o que no se puede callar; cerrar con menos de 4 muestras (las repetidas de P49 cuentan) | host |
| FR-FUG-01 | Lógica pura: secuencias de muestras | Confirma con 4 `mojada` seguidas; no confirma con 3 + 1 `seca` | Confirmar con < 4; no confirmar con 4 | host |
| FR-FUG-02 | Válvula ABIERTA; **broker apagado y Wi-Fi caído**; el banco pasa la sonda 3 a `mojada` | IN1 en alto ≤ 1,5 s desde el estímulo; línea `val: ABIERTA -> CERRANDO (fuga s3)` | Esperar a la red; IN2 en alto; ninguna acción | bench |
| FR-FUG-02 | Igual, con el nodo en PORTAL, en ESPERA y durante OTA_DESCARGA (Fase 3) | Igual | Igual | bench |
| FR-FUG-03 | Fuga confirmada con el permiso en PERMITIDA | GPIO14 sigue en bajo | Permiso cortado | bench |
| FR-VAL-04 | CERRANDO; el banco no activa el final «cerrada» | A P3 ± 1 s: IN1 = IN2 = 0, línea A1 a FALLA y A9 `eve: falla_valvula`; en la Fase 2, además, el evento MQTT | Motor en marcha > P3 + 1 s | bench |
| FR-VAL-05 | CERRANDO; el banco activa el final «cerrada» | IN1 = 0 en ≤ 100 ms | Motor en marcha tras 100 ms | bench |
| FR-VAL-06 | 10 arranques sin cierre pendiente con cada combinación de finales (A, C, ninguno, ambos) | IN1 = IN2 = 0 durante todo el arranque | Un pulso del motor | bench |
| FR-VAL-07 | CERRADA, sonda 2 `mojada`; orden `abrir` | Respuesta `rechazado: fuga_activa`; IN2 = 0 | Movimiento | bench |
| FR-VAL-12, FR-VAL-07, FR-VAL-09 | Lógica pura, casa abierta, con cada una de las 8 sondas: fuga, cae su ADS1115, orden `abrir` y pulsación larga; 4 días después, otra vez; vuelve y lee seca, mojada, abierta, o mojada 250 ms y después abierta, en corto o indeterminada; lecturas secas sueltas con el ADS1115 caído; cae el otro; una y las cuatro sondas del ADS1115 desactivadas, con reinicio; una sola lectura mojada antes de caer; una mojada suelta ya caído; reinicio con `bloqueo_fuga`, también cerrada por orden y con una mojada suelta; cerrada por batería y vuelve la luz; palanca | Rechazo `fuga_activa` y patrón de rechazo, IN2 = 0, hasta que vuelve y lee seca o se desactivan las cuatro; con la última lectura seca o la sonda inactiva, abre | Abrir con la última lectura mojada; quedarse cerrada tras leer seca | host |
| FR-VAL-08 | Reapertura válida; luego sonda 5 `mojada` | Cierre según FR-FUG-02 | Quedarse abierta | bench |
| FR-VAL-09 | CERRADA con fuga activa: pulsación de 3 s; luego seca: pulsación de 3 s | 1.º: patrón de rechazo, sin movimiento. 2.º: ABRIENDO | Abrir con fuga | bench |
| FR-VAL-10 | Fase 2 (el ejercicio necesita SNTP o la orden `ejercicio`): ejercicio terminado en FALLA (V07, `cerrada_por`=`ejercicio`), todo seco; el banco simula el cierre con la palanca (solo el final «cerrada» activo) | Línea A1 de V15 (FALLA -> CERRADA); A11 `cerrada_por=ninguno`; IN1 = IN2 = 0 durante 60 s | Apertura por V30; cualquier movimiento del motor | bench |
| FR-VAL-10 | Lógica pura: batería `critica` y red `ausente` con la válvula CERRADA; palanca a «abierta» | V15 a ABIERTA; V22 no actúa; sin movimiento del motor | Cierre por V22 tras la palanca | host |
| FR-VAL-10 | Lógica pura: CERRADA por batería (V22); palanca a «abierta» y luego a «cerrada»; red presente y 12,9 V durante 5 min | `cerrada_por`=`ninguno` tras V15; sin V23 | Reapertura por V23 | host |
| FR-VAL-10 | CERRADA con `bloqueo_fuga`; el banco simula la palanca (final «abierta» activo, «cerrada» inactivo) | Línea A1 de V15 (CERRADA -> ABIERTA); IN1 = IN2 = 0 durante 60 s; en la Fase 2, además, el evento `movimiento_manual` | Intento de cierre por el motor | bench |
| FR-VAL-11 | Lógica pura: todas las filas de §5.3 y combinaciones de eventos simultáneos | Nunca IN1 = IN2 = 1 | Cualquier caso con los dos en alto | host + bench |
| FR-VAL-13 | Lógica pura: fuga, reinicio a medio camino y con «abierta» todavía puesta; sin marca; motor que reinicia el nodo cada vez; ya cerrada; marca corrupta | Termina el cierre; sin marca no se mueve; 3 reintentos y `falla_valvula` | Un pulso sin marca, o reintentos sin fin | host (TC-VAL-A3) |
| V01–V32 | Tabla de transiciones como prueba parametrizada | Cada fila produce su estado y su acción | Una transición no listada | host |

### 5.6 Ejercicio periódico (D12)

- **FR-EJE-01** [Must] [user] D12: si han pasado `ejercicio_dias` desde el último
  movimiento completo y la hora local es `ejercicio_hora`, el nodo deberá ejecutar
  V13 → V06 → V14 → V12, siempre que se cumplan las guardas de V13 y la hora sea
  válida (clima:FR-TIME-02).
- **FR-EJE-02** [Must] [user] D12: el nodo deberá medir y publicar el tiempo de carrera
  de cierre y de apertura del ejercicio en `valvula/state` (`t_cierre_ms`, `t_apertura_ms`).
- **FR-EJE-03** [Must] [user] D12: si una fuga se confirma durante el ejercicio, la
  válvula deberá terminar CERRADA con `bloqueo_fuga`=1 (V17/V18).
- **FR-EJE-04** [Should] [user] D12: una orden `ejercicio` deberá iniciar un ejercicio
  con las mismas guardas, y la orden `posponer_ejercicio` deberá reiniciar la cuenta como
  mucho una vez entre dos ejercicios completados; una segunda deberá rechazarse con `estado`
  (R-11).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-EJE-01 | Lógica pura con un reloj simulado | Dispara solo en la hora configurada y con los días cumplidos | Disparo sin hora válida, con bloqueo o con sonda mojada | host |
| FR-EJE-01, FR-EJE-02 | `ejercicio_dias`=1, hora = ahora + 2 min; el banco responde a los finales con 3 s de retardo | Cierre y apertura; `t_cierre_ms` ≈ 3000 ± 300 | Quedarse cerrada sin fuga | bench |
| FR-EJE-03 | Durante CERRANDO del ejercicio, sonda 1 `mojada` | Termina CERRADA con `bloqueo_fuga`=1 | Reapertura | bench |
| FR-EJE-04 | Orden `ejercicio` con todo seco | Ciclo completo | Rechazo sin motivo | bench |
| FR-EJE-04 | Lógica pura: `posponer_ejercicio` a los 29 días | El siguiente ejercicio, `ejercicio_dias` después de la orden | Ejercicio al día 30 | host |
| FR-EJE-04 | Lógica pura: dos `posponer_ejercicio` seguidos sin ejercicio entre ellos | El 2.º rechazado con `estado`; ejercicio a `ejercicio_dias` del 1.º | Ejercicio aplazado dos veces | host |

## 6. Bomba y cisterna (A-12)

### 6.1 Estados del permiso de la bomba

| Estado | Relé (GPIO14) | Persistente |
|---|---|---|
| PERMITIDA | sin energía (contacto NC cerrado) | Sí |
| CORTADA(`seco` \| `nivel` \| `flotador` \| `orden` \| `consumo`, §6.8) | energizado | Sí, con el motivo |
| BLOQUEADA | energizado | Sí, con los intentos |

### 6.2 Tabla de transiciones (normativa)

| Fila | Desde | Evento | Guarda | Hacia | Acción | Límite |
|---|---|---|---|---|---|---|
| B01 | PERMITIDA | trabajo en seco (FR-BOM-03) | más de 10 min desde el último rearme (P20) | CORTADA(seco) | intentos_24h += 1 | `t_seco_s` ± 1 s |
| B02 | PERMITIDA | flotador sin agua | — | CORTADA(flotador) | — | ≤ 1 s |
| B03 | PERMITIDA | nivel < `nivel_critico_pct` con transductor válido (de nivel: se evalúa en cada medida mientras dure) | — | CORTADA(nivel) | — | ≤ 1 s |
| B04 | PERMITIDA | orden `cortar` | — | CORTADA(orden) | — | ≤ 1 s |
| B05 | CORTADA(seco\|nivel\|flotador) | condición de rearme cumplida (FR-BOM-05) | motivo `nivel` o `flotador`; o motivo `seco` con intentos_24h < `intentos_max` | PERMITIDA | — | `t_rearme_min` ± 10 s |
| B06 | CORTADA(seco) | condición de rearme cumplida | intentos_24h ≥ `intentos_max` | BLOQUEADA | evento `bomba_bloqueada` | `t_rearme_min` ± 10 s |
| B07 | CORTADA(any), BLOQUEADA | pulsación larga | flotador con agua y (nivel ≥ crítico o transductor en falla) | PERMITIDA | intentos_24h = 0 | ≤ 1 s |
| B08 | CORTADA(any), BLOQUEADA | orden `rearmar` o pulsación larga | flotador sin agua | sin cambio | rechazar `sin_agua` | — |
| B09 | CORTADA(orden) | orden `permitir` | flotador con agua y (nivel ≥ crítico o transductor en falla) | PERMITIDA | — | ≤ 1 s |
| B10 | CORTADA(orden) | orden `permitir` | flotador sin agua | sin cambio | rechazar `sin_agua` | — |
| B11 | CORTADA(orden) | orden `permitir` | flotador con agua, transductor válido y nivel < crítico | sin cambio | rechazar `nivel_bajo` | — |
| B12 | CORTADA(any) | orden `rearmar` | flotador con agua, (nivel ≥ crítico o transductor en falla) y (motivo distinto de `seco` o intentos_24h < `intentos_max`) | PERMITIDA | intentos_24h sin cambio | ≤ 1 s |
| B13 | CORTADA(seco) | orden `rearmar` | flotador con agua e intentos_24h ≥ `intentos_max` | BLOQUEADA | evento `bomba_bloqueada` | ≤ 1 s |
| B14 | BLOQUEADA | orden `rearmar` | flotador con agua | sin cambio | rechazar `bloqueada` | — |
| B16 | CORTADA(any), BLOQUEADA | orden `rearmar` o pulsación larga | flotador con agua, transductor válido y nivel < crítico | sin cambio | rechazar `nivel_bajo`; con la pulsación, patrón de rechazo (§8) | — |
| B15 | PERMITIDA | trabajo en seco (FR-BOM-03) | 10 min o menos desde el último rearme (B05, B07, B12) (P20) | BLOQUEADA | intentos_24h += 1; evento `bomba_bloqueada` | `t_seco_s` ± 1 s |
| B17 | PERMITIDA | corte por consumo (FR-MED-11) | — | CORTADA(consumo) | intentos_24h sin cambio | ≤ 1 s |
| B18 | CORTADA(any), BLOQUEADA | corte por consumo | — | sin cambio (conserva el motivo y los intentos) | — | — |
| B19 | CORTADA(any), BLOQUEADA | orden `permitir` o `rearmar`, condición de rearme cumplida, o pulsación larga que no borró la marca (FR-MED-15) | `bloqueo_consumo`=1 | sin cambio | con una orden, rechazar `consumo`; con la pulsación, patrón de rechazo | — |

Filas B17–B19 (P58): B19 tiene prioridad sobre B05–B14 y B16. B18 conserva
el motivo para que un corte por consumo no sirva para saltarse el bloqueo por seco. Borrada la marca, CORTADA(consumo) sale solo por B07
o B12.

**Completitud.** Cualquier par (estado × evento) no listado se **ignora**: el permiso y el
relé no cambian, y se registra en el log con `bom: ignorado <estado> <evento>`; si el evento
es una orden, el nodo responde con su `bomba/state` actual (FR-ORD-01).
Filas B12–B15 [user, 2026-11-28] (G-04): de BLOQUEADA solo se sale en persona, con la
pulsación larga (B07); un `rearmar` remoto saca de un corte pero no pone a cero los intentos,
así que repetirlo no evita el bloqueo, y un nuevo seco a 10 min o menos de un rearme bloquea (P20).
Fila B16 [user, 2026-11-28] (R-01): ni `rearmar` ni la pulsación larga anulan el corte por
nivel crítico, igual que `permitir` (B11); B16 tiene prioridad sobre B07, B12 y B13. Con la
orden `rearmar` en BLOQUEADA, B14 tiene prioridad sobre B16: se rechaza con `bloqueada`
[user, 2026-11-28, Q-04].

Filas B05, B09–B11 [user, 2026-11-15]: solo los cortes por seco cuentan como intentos y
para el bloqueo de 3 en 24 h; los cortes por nivel o flotador se rearman solos al
recuperarse. Con el transductor en falla, la bomba sigue protegida por el flotador y
la detección de seco, y el nivel se publica como `falla` (FR-NIV-02).

### 6.3 Requisitos

- **FR-BOM-01** [Must] [user] D3: con el permiso CORTADA o BLOQUEADA, GPIO14 deberá
  estar en alto; en PERMITIDA, en bajo.
- **FR-BOM-02** [Must] [user] D3: desde el reset hasta restaurar el estado de NVS,
  GPIO14 deberá estar en bajo, y el estado de NVS deberá aplicarse en ≤ 2 s desde el reset.
- **FR-BOM-03** [Must] [user] D9 (P6): el nodo deberá declarar **trabajo en seco**
  cuando, durante más de `t_seco_s` seguidos, la corriente sea ≥ `i_marcha_a` **y**
  < `i_seco_a` **y** la presión sea < `p_min_psi`. Mientras `i_seco_a` no esté
  configurado, el nodo no deberá declarar trabajo en seco (la presión sola no basta) y
  deberá publicar `bomba/state.calibrada`=false. Una vez configurado, el portal no deberá
  admitir vaciarlo [user, 2026-11-28, Q-09].
- **FR-BOM-04** [Must] [user] D8: el flotador sin agua deberá cortar el permiso (B02)
  aunque el transductor esté en falla o indique otro nivel, salvo con el flotador en
  falla (FR-BOM-10).
- **FR-BOM-05** [Must] [user] D10 (P6): la condición de rearme automático es
  nivel ≥ `nivel_rearme_pct` **y** flotador con agua, sin interrupción, durante
  `t_rearme_min`.
- **FR-BOM-06** [Must] [derived] (P19): con el transductor en falla, B05 no deberá
  ejecutarse.
- **FR-BOM-07** [Must] [user] D10 (P6, P20): al alcanzar `intentos_max` cortes por
  seco en 24 h móviles, o con un seco a 10 min o menos de un rearme (P20, B15), el permiso
  deberá pasar a BLOQUEADA y solo deberá salir por B07 (pulsación larga); un `rearmar`
  remoto deberá rechazarse con `bloqueada` (B14) y no deberá poner `intentos_24h` a cero (B12).
- **FR-BOM-08** [Must] [user] D3: ninguna orden ni valor de configuración deberá
  llevar el permiso a PERMITIDA con el flotador sin agua, salvo con el flotador en
  falla (FR-BOM-10).
- **FR-BOM-09** [Must] [user] D7: el estado de la válvula no deberá cambiar el permiso
  de la bomba.
- **FR-BOM-10** [Must] [user, 2026-11-15]: con el transductor válido indicando nivel
  ≥ `nivel_rearme_pct` y el flotador sin agua durante 10 min seguidos, el nodo deberá
  declarar el **flotador en falla**: publicar una vez el evento `flotador_falla` y, mientras
  dure, tratar el flotador como «con agua» en todas las guardas de flotador de §6.2 (B02, B05,
  B07–B14 y B16), de modo que la bomba
  quede protegida por el transductor (B03) y la detección de seco (B01), el mismo
  criterio que B09 con el transductor en falla. La falla termina cuando el flotador
  vuelve a «con agua» o cuando el transductor deja de ser válido; en ese caso se aplica
  B02 otra vez. El flotador sigue con pull-up: un cable cortado se lee «sin agua». El plazo
  `t_rearme_min` de B05 (FR-BOM-05) cuenta desde la declaración de la falla: antes, el
  flotador estaba «sin agua» y el plazo no corre.
- **FR-BOM-11** [Must] [user, 2026-12-13] (P39): con el transductor válido y el flotador
  **leído en el GPIO10** «con agua» (nunca el sustituido por FR-BOM-10), la cuenta empieza con el
  nivel < `nivel_flotador_pct` − 10 (puntos de %) y sigue mientras el nivel esté por debajo de
  `nivel_flotador_pct`, el flotador siga «con agua» y el transductor siga válido; a los 10 min
  seguidos el nodo deberá declarar el **flotador pegado**: publicar una vez el evento
  `flotador_pegado` (crítico, FR-PUB-04) con la línea A9. Solo avisa: no cambia el permiso de
  la bomba, que ya protegen el nivel crítico (B03) y el seco (B01). Termina cuando el flotador
  pasa a «sin agua», cuando el transductor deja de ser válido o cuando el nivel llega a
  ≥ `nivel_flotador_pct`; un episodio nuevo cuenta otra vez 10 min desde cero.

### 6.4 Contratos de verificación

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-BOM-01 | Cada estado de §6.1 | Nivel de GPIO14 según la tabla | Otro nivel | bench |
| FR-BOM-02 | NVS con CORTADA(seco); reset | GPIO14 en bajo durante el arranque y en alto ≤ 2 s tras el reset | Alto antes del reset lógico; bajo después de 2 s | bench |
| FR-BOM-03 | Lógica pura: series de corriente y presión | Declara seco solo con las tres condiciones durante > `t_seco_s` | Seco con presión alta; seco con 1 s de menos | host |
| FR-BOM-03 | Manual: `i_seco_a`=1,0; el operador pasa por la pinza 0,8 A ± 0,05 A de 60 Hz (transformador de 9 V CA y carga conocida, comprobado con el multímetro); presión 3 psi, 11 s | CORTADA(seco) a los 10 ± 1 s | No cortar; cortar con presión 30 psi | manual |
| FR-BOM-03 | `i_seco_a`=1,0 configurado; enviar el portal con `i_seco_a` vacío | Error en el campo; `i_seco_a` sigue en 1,0 en NVS y en el portal; la línea A4 sigue mostrando `i_seco_a`=1,0 | `i_seco_a` vaciado; en la Fase 2, además, `calibrada`=false | bench |
| FR-BOM-03 | `i_seco_a` sin configurar | No hay corte por corriente (GPIO14 en bajo); en la Fase 2, además, `calibrada`=false | Corte por corriente | bench |
| FR-BOM-04 | Transductor indicando 80 %; flotador sin agua | CORTADA(flotador) ≤ 1 s | Seguir permitida | bench |
| FR-BOM-05 | CORTADA(seco); nivel 35 %, flotador con agua durante `t_rearme_min` (host: reloj simulado con 10 min; banco: `t_rearme_min`=2 por `config/set`, Fase 2) | PERMITIDA a los `t_rearme_min` ± 10 s | Rearme con una interrupción del flotador a mitad del plazo | host + bench |
| FR-BOM-06 | CORTADA(seco), transductor a 2 mA, flotador con agua | Sin rearme en 2 × `t_rearme_min` | Rearme | bench |
| FR-BOM-07 | 3 cortes por seco en 24 h simuladas | BLOQUEADA; `bomba_bloqueada`; `rearmar` rechazado con `bloqueada`; solo la pulsación larga la saca | Rearme automático; salida por `rearmar` | host + bench |
| FR-BOM-07 | Seco; `rearmar` remoto; seco a los 5 min; `rearmar` | 2.º seco → BLOQUEADA (P20); 2.º `rearmar` rechazado | Seguir rearmando por orden | host + bench |
| FR-BOM-07 | Ciclo seco → `rearmar` remoto repetido 5 veces, con más de 10 min entre ellos | BLOQUEADA al llegar a `intentos_max` (B13); `intentos_24h` nunca vuelve a 0 por orden | Seco repetido sin bloqueo | host |
| FR-BOM-08 | Flotador sin agua; órdenes `permitir`, `rearmar`; configuración con cualquier valor dentro de rango | Rechazo `sin_agua`; GPIO14 en alto | GPIO14 en bajo | bench |
| FR-BOM-09 | Válvula CERRADA y ABIERTA | Permiso sin cambio | Corte por la válvula | bench |
| FR-BOM-10 | Lógica pura con planta simulada: nivel 50 % y flotador sin agua 10 min; después transductor en falla | Secuencia: (a) B02 al empezar; `flotador_falla` a los 10 min; PERMITIDA por B05 a los 10 min + `t_rearme_min`; (b) `cortar` y luego `permitir` → PERMITIDA (B09); (c) `cortar` y luego `rearmar` → PERMITIDA (B12); (d) transductor en falla → CORTADA(flotador) otra vez | `flotador_falla` antes de 10 min o con nivel < `nivel_rearme_pct`; PERMITIDA por B05 antes de 10 min + `t_rearme_min`; rechazo `sin_agua` durante la falla; seguir permitida sin transductor | host |
| FR-BOM-11 | Lógica pura con planta simulada, `nivel_flotador_pct` = 20: (a) flotador «con agua» y nivel 5 % 10 min, luego flotador «sin agua»; (b) nivel 15 % y 10,2 %, 25 min cada uno; (c) nivel 5 % y transductor en falla a los 5 min; (d) nivel 5 %, cortado a los 8 min y otra vez; (e) nivel a 21 % tras el aviso y luego 5 % otra vez; (f) nivel 5 % con una subida a 12 % a los 5 min; (g) FR-BOM-10 declarada con el nivel en 50 % y luego la cisterna a 5 % | (a) `flotador_pegado` a los 10 min, una sola vez, y termina con el flotador «sin agua»; (b), (c) ninguno; (d) el aviso a los 10 min del episodio nuevo; (e) termina con 21 % y el episodio siguiente avisa a sus 10 min; (f) avisa a los 10 min del principio; (g) ninguno; el permiso de la bomba, igual que sin FR-BOM-11 | Evento antes de 10 min o repetido; evento en (b), (c) o (g); cuenta reiniciada por la subida a 12 %; cambio del permiso por el evento | host |
| FR-BOM-11 | Banco: flotador «con agua» (IO26), transductor a 4,50 mA (7,8 % con los valores de fábrica) durante 10 min | Línea A9 `eve: flotador_pegado` a los 10 min ± 10 s; en la Fase 2, además, el evento MQTT. El relé queda cortado por B03 (7,8 % < `nivel_critico_pct`), no por el evento | Evento antes de 9 min 50 s; ninguno a los 10 min 10 s; un cambio del relé al salir el evento | bench |
| FR-BOM-10 | Banco: flotador abierto, transductor a 12 mA durante 10 min + `t_rearme_min` (10 de fábrica) | Línea A9 `eve: flotador_falla` a los 10 min ± 10 s; relé en bajo a los 10 min + `t_rearme_min` ± 10 s; en la Fase 2, además, el evento MQTT | Relé bajo antes de 10 min + `t_rearme_min` − 10 s; relé alto después de 10 min + `t_rearme_min` + 10 s | bench |
| B01–B16 | Tabla como prueba parametrizada | Cada fila produce su estado | Transición no listada | host |

### 6.5 Nivel y presión

- **FR-NIV-01** [Must] [user] D8: el nivel deberá calcularse como
  `(I − 4 mA) / 16 mA × rango_transductor_cm` y publicarse en cm y en % de
  `altura_util_cm`.
- **FR-NIV-02** [Must] [user] D8 (P18): una corriente < 3,8 mA o > 20,5 mA deberá
  marcar el transductor en `falla` y publicar el nivel como no válido. La validez cambia solo
  tras 3 lecturas seguidas en el mismo sentido, también al volver a válido y con el 0x4A sin
  responder; con 1 o 2 lecturas sueltas se conservan el nivel y la validez anteriores. Al
  arrancar, el nivel es no válido hasta 3 lecturas iguales, que fijan la primera validez
  [user, 2026-12-13, P40]. Una lectura repetida (P49) no cuenta en ningún sentido.
- **FR-PRE-01** [Must] [derived] (P9): la presión deberá calcularse como
  `(V − 0,5) / 4,0 × 145,04 psi`; una tensión < 0,3 V o > 4,7 V deberá marcar el sensor
  en `falla`.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-NIV-01 | Función pura con 4, 12 y 20 mA, rango 500 cm, altura útil 400 cm | 0 cm; 250 cm / 62,5 %; 500 cm / 100 % (saturado) | Otro valor; % > 100 | host |
| FR-NIV-01 | El banco inyecta 12,00 mA | Nivel publicado a ± 2 % del rango | Error mayor | bench |
| FR-NIV-02 | Lógica pura: 12 mA; luego 1 y 2 lecturas a 3,5 mA entre lecturas a 12 mA; luego 3 seguidas a 3,5 mA; luego 1, 2 y 3 seguidas a 12 mA; lo mismo con el 0x4A sin responder | Con 1 o 2 lecturas, validez y nivel sin cambio; falla a la 3.ª; válido otra vez a la 3.ª lectura en rango; al arrancar, no válido hasta la 3.ª lectura (en rango → válido; fuera → falla conocida) | Cambio de validez con 1 o 2 lecturas; un nivel calculado con una lectura fuera de rango; válido al arrancar con menos de 3 lecturas | host |
| FR-NIV-02 | 3,5 mA y 21 mA (desde 12 mA) | Línea A12 `niv: valido -> falla` en ≤ 2 s; la siguiente publicación de `nivel` con `valido`=false y sin `v`; al volver a 12 mA, `niv: falla -> valido` | Nivel numérico válido después de 2 s; A12 ausente o tarde | bench |
| FR-PRE-01 | Función pura con 0,5 / 2,5 / 4,5 V; banco con 2,5 V | 0 / 72,5 / 145,0 psi; ± 3 psi en banco | Otro valor | host + bench |

### 6.6 Ciclado anormal (D11)

- **FR-CIC-01** [Must] [user] D11 (P7): el nodo deberá contar los arranques de la bomba
  en una ventana móvil de `ciclado_ventana_min`.
- **FR-CIC-02** [Must] [user] D11 (P7): al alcanzar `ciclado_max` arranques en la ventana,
  el nodo deberá publicar el evento `ciclado_anormal` con el número de arranques y el
  estado de la válvula (`abierta` o `cerrada`), una vez por ventana: como mucho un aviso
  cada `ciclado_ventana_min`, contados desde el aviso [user, 2026-11-15].
- **FR-CIC-03** [Must] [user] D11: el ciclado no deberá mover la válvula ni cambiar el
  permiso de la bomba.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-CIC-01, FR-CIC-02 | Lógica pura: 6 arranques en 50 min; 5 en 60 min | Un evento en el primer caso; ninguno en el segundo | Evento con 5; dos eventos en la misma ventana | host |
| FR-CIC-02 | Manual: con la válvula CERRADA, el operador conecta y desconecta 6 veces una carga conocida a 9 V CA cuyo cable pasa por la pinza con las vueltas necesarias para superar `i_marcha_a` (corriente comprobada con el multímetro) | Evento con `valvula`=`cerrada` | Otro valor | manual |
| FR-CIC-03 | Igual | Válvula y permiso sin cambios | Cambio | manual |

### 6.7 Medidor testigo de agua (H-96)

El DAE AS200U-75P (C-HW-33) mide todo lo que entra a la cisterna: lo mismo que factura
la empresa de agua. Su salida de pulsos es un contacto seco (reed) que llega a GPIO18 por un optoacoplador (C-HW-32, C-HW-35). Sirve de testigo
de la factura, deja un histórico en HA y avisa de consumo con la casa cerrada. Las fugas
después de la bomba ya las ven la corriente y la presión (§6). El medidor agrega la boya
que no cierra (la cisterna rebosa) y las fugas de la acometida. Una fuga lenta de la casa
baja la cisterna poco a poco y la boya la rellena despacio, a un caudal que el medidor
puede no contar bien (< 0,25 GPM): por eso hay un umbral por hora y otro diario (P34).

- **FR-MED-01** [Must] [user] H-96 (P29): el nodo deberá contar un pulso por cada cierre del
  contacto que dure ≥ 50 ms después de ≥ 50 ms abierto. Los rebotes más cortos no deberán
  sumar pulsos. El conteo deberá seguir en cualquier estado de conectividad, de la válvula
  y de la bomba.
- **FR-MED-02** [Must] [user] H-96 (P29): cada pulso deberá sumar `galones_por_pulso`
  galones al total acumulado (el total se lleva en galones, P-07), con el valor del parámetro en ese momento. Un cambio de
  `galones_por_pulso` no deberá recalcular lo ya acumulado. El total no deberá bajar nunca.
- **FR-MED-03** [Must] [user] H-96 (P30): el total y los pulsos deberán guardarse en NVS
  como mucho una vez cada 60 s y solo si cambiaron. También deberán guardarse antes de un
  reinicio ordenado (OTA, orden). Tras cualquier reinicio deberán restaurarse, con una
  pérdida de como mucho los pulsos de los últimos 60 s.
- **FR-MED-04** [Must] [user] H-96 (P31): el nodo deberá publicar `medidor` con el total en
  galones (`total_gal`), el caudal en gal/h (`caudal_gph`) y los pulsos, con las medidas (FR-PUB-03; P-07).
- **FR-MED-05** [Must] [user] H-96 (P32): con `casa_cerrada`=true, si los galones contados
  fuera de un periodo permitido en los últimos `consumo_ventana_min` superan
  `consumo_alerta_gal`, el nodo deberá publicar el evento `consumo_casa_cerrada` con
  `motivo`=`hora`, los galones (`gal`) y la ventana.
  Deberá publicarlo una vez por episodio: el siguiente solo después de una ventana completa
  sin pulsos. El evento es crítico: pasa por la cola de FR-PUB-04 con las mismas reglas.
- **FR-MED-06** [Must] [user] H-96 (P32): la orden `medidor/set`
  `{"accion":"permitir_consumo","min":<1–720>}` deberá abrir un periodo permitido hasta
  ahora + `min` + `consumo_margen_min`. Una orden nueva solo alarga el periodo, nunca lo
  acorta. Un payload no válido se rechaza como en FR-ORD-02. El periodo vive en RAM: un
  reinicio lo borra.
- **FR-MED-10** [Must] [user] (Q-11, 2026-11-28): cada `permitir_consumo` aceptado que abra un
  periodo o mueva su fin deberá publicar en ≤ 1 s el evento
  `{"tipo":"consumo_permitido","hasta_min":<minutos hasta el fin>,…}`, con `hasta_min` =
  minutos desde ahora hasta el fin del periodo, incluido `consumo_margen_min`. Como FR-CFG-A5, solo
  ocurre en OPERATIVO y no pasa por la cola de FR-PUB-04.
- **FR-MED-07** [Must] [derived] H-96: el medidor no deberá mover la válvula ni cambiar el
  permiso de la bomba (como FR-CIC-03), **salvo el cierre por consumo anormal de §6.8**
  (FR-MED-11…20). Los avisos de 5 y 13 gal (FR-MED-05/09) siguen sin mover nada.
- **FR-MED-09** [Must] [user] H-96 (P34): con `casa_cerrada`=true, si los galones contados
  fuera de un periodo permitido en las últimas 24 h superan `consumo_diario_gal`, el nodo
  deberá publicar el evento `consumo_casa_cerrada` con `motivo`=`diario` y los galones (`gal`), como
  mucho una vez cada 24 h contadas desde el aviso. Es independiente del umbral por hora:
  pueden salir los dos. Es crítico como en FR-MED-05. La suma de 24 h vive en RAM: un
  reinicio la pone a cero.
- **FR-MED-08** [Should] [derived] H-96 (P33): si el nivel válido de la cisterna sube
  ≥ 10 cm sin ningún pulso durante esa subida, el nodo deberá publicar `medidor_falla` una
  vez, hasta el siguiente pulso.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-MED-01 | Lógica pura con marcas de tiempo: pulsos de 60/60 ms, de 40 ms, cierres con 5 rebotes de 3 ms, 5 pulsos/s | Un pulso por cierre ≥ 50 ms; ninguno por el de 40 ms; uno por el cierre con rebotes | Pulsos de más o de menos | host |
| FR-MED-01 | El banco da 1000 cierres de 100 ms cada 200 ms, con 3 rebotes de 2 ms en cada flanco; el Wi-Fi cae a la mitad | `pulsos` = 1000 exactos | Otro número; conteo parado sin Wi-Fi | bench |
| FR-MED-02 | Lógica pura: 10 pulsos a 1,0 gal; cambio a 0,5; 10 pulsos más | 10 gal y luego 15 gal (± 0,01 gal) | Recalcular los 10 primeros; total que baja | host |
| FR-MED-03 | Lógica pura con reloj simulado: pulsos seguidos 5 min; 10 min sin pulsos | ≤ 1 escritura cada 60 s; 0 escrituras sin cambios | Escritura por pulso; escrituras sin cambios | host |
| FR-MED-03 | El banco da 300 pulsos (uno cada 200 ms); reinicio con el comando serie `reiniciar` (E13, imagen de banco). Luego 300 más, 90 s de espera y corte de alimentación | Tras el reinicio: 300 exactos. Tras el corte: 600 exactos; `nvs=1` en la línea A8 | Total menor que el guardado; total a cero | bench |
| FR-MED-04 | Lógica pura: 50 gal en los últimos 5 min | `caudal_gph` = 600 | Otro valor | host |
| FR-MED-04 | Suscriptor a `medidor`; 5 min con un pulso cada 6 s a 1,0 gal | 5 ± 1 publicaciones; `caudal_gph` ≈ 600 ± 5 % al final; `total_gal` creciente | Total que baja; sin publicaciones | bench |
| FR-MED-05, FR-MED-06 | Lógica pura: `casa_cerrada` × periodo (sin, dentro, en el margen, vencido) × galones (19, 21; con `consumo_alerta_gal`=20 en la prueba) | Evento `motivo`=`hora` solo con true, fuera de periodo y 21 gal; uno por episodio | Evento con false, dentro del periodo o en el margen; dos en un episodio | host |
| FR-MED-09 | Lógica pura con reloj simulado: 2,5 gal/h durante 30 h, con `consumo_alerta_gal`=20 y `consumo_diario_gal`=50 en la prueba (por debajo del umbral por hora); igual con `casa_cerrada`=false; igual dentro de periodos permitidos | Con true: un evento `diario` al pasar de 50 gal (hora 20) y ninguno más antes de 24 h desde el aviso; con false o dentro de periodos, ninguno | Evento con false; dos en 24 h; `motivo`=`hora` | host |
| FR-MED-09 | Lógica pura: 40 gal acumulados en 24 h y reinicio | La suma de 24 h vuelve a 0 tras el reinicio | Suma conservada | host |
| FR-MED-09 | `casa_cerrada`=true, `consumo_alerta_gal`=250, `consumo_diario_gal`=3; el banco da 4 pulsos (4 gal a 1,0 gal por pulso) | Un `consumo_casa_cerrada` con `motivo`=`diario` | `motivo`=`hora`; ningún evento | bench |
| FR-MED-05 | `casa_cerrada`=true; broker apagado; 7 gal en 10 min; broker encendido a los 3 min | `consumo_casa_cerrada` desde la cola, con `edad_s` | Evento perdido | bench |
| FR-MED-06 | Lógica pura: periodo hasta t+90; orden de 10 min en t+20; reinicio dentro del periodo | El periodo sigue hasta t+90 (no se acorta); tras el reinicio, sin periodo | Periodo acortado; periodo que sobrevive al reinicio | host |
| FR-MED-10 | Suscriptor a `#`; `permitir_consumo` 30 min; a los 5 min, 60 min; a los 6 min, 10 min | Un evento `consumo_permitido` por cada una de las dos primeras órdenes en ≤ 1 s, con `hasta_min` = 30 + `consumo_margen_min` y 60 + `consumo_margen_min` (± 1); ninguno con la tercera (no mueve el fin) | Sin evento; evento con la orden que no mueve el fin | bench |
| FR-MED-06 | `permitir_consumo` 30 min; 7 gal a los 10 min; `min`=0, `min`=721, `{"accion":5}` | Sin evento; las tres órdenes inválidas se rechazan con `orden_rechazada` | Evento dentro del periodo; orden inválida aceptada | bench |
| FR-MED-07 | Válvula ABIERTA, permiso PERMITIDA; provocar `consumo_casa_cerrada` sin llegar a `consumo_corte_gal` | Válvula y permiso sin cambios | Movimiento o corte | bench |
| FR-MED-08 | Lógica pura: nivel de 100 → 112 cm sin pulsos; con 1 pulso; nivel en falla | Un `medidor_falla` en el primer caso; ninguno en los otros | Evento con pulsos o con el nivel en falla | host |

### 6.8 Cierre por consumo anormal (A-38) — propuesta

Lo decidido [user, 2026-12-26]: con `casa_cerrada`=true y fuera de un periodo permitido, un consumo mayor que un límite ajustable
(de fábrica **más de 50 gal en 2 h**, más el margen del sensor de nivel, FR-MED-12) corta la bomba, cierra la válvula y avisa, sin internet ni Pi; también por bajada del nivel de
la cisterna, para cuando no entra agua de la calle. Con la casa abierta, solo aviso. P58 recoge las decisiones del propietario. Nada de
esta sección cambia el corte por fuga, sondas o batería.

El corte está **activo** solo si se cumplen todas; si falta una, la misma condición solo avisa (`motivo`=`solo_aviso`):

| Condición | Si falta, `corte_consumo` en `config/state` | FR |
|---|---|---|
| El nodo recibió el modo de la casa al menos una vez | `sin_modo` | FR-MED-17 |
| `casa_cerrada`=true | `casa_abierta` | FR-MED-13 |
| `cisterna_gal_por_cm` > 0 (factor medido) | `sin_factor` | FR-MED-12 |
| No está en las 24 h que siguen a un rearme en persona | `rearme_en_persona` | FR-MED-15 |

Con todas, `corte_consumo` es `activo`. Si faltan varias, vale la primera de la tabla. `config/state` deberá publicarse también en ≤ 1 s
cuando `corte_consumo` cambie sin un `config/set` (por ejemplo, al acabar las 24 h). Las pruebas de abajo parten del corte activo y con
un factor tan pequeño que el margen no cuenta (el límite es 50 gal), salvo que digan otra cosa.

- **FR-MED-11** [Must] [user]: con el corte activo (tabla de arriba) y `bloqueo_consumo`=0, si el consumo
  (FR-MED-12) fuera de un periodo permitido en los últimos `consumo_corte_ventana_min` supera el límite de FR-MED-12, el nodo deberá, en
  ≤ 2 s: poner `bloqueo_consumo`, cerrar la válvula (V33–V35), cortar la bomba (B17/B18) y publicar el evento crítico
  `consumo_anormal` (FR-PUB-04) con `motivo`=`corte`, `gal`, `ventana_min` y `fuente` (`nivel` si el nivel cambió más de 2 cm; si no,
  `medidor`). La marca se guarda en
  NVS antes de mover; si la NVS falla, se cierra y corta igual. La cuenta empieza de cero con cada paso de `casa_cerrada` de false a
  true (repetir el mismo valor no la toca), al terminar un periodo permitido (con su margen, FR-MED-06), al rearmar y al acabar las
  24 h de FR-MED-15, y al pasar `cisterna_gal_por_cm` de 0 a otro valor.
- **FR-MED-12** [Must] [user, 2026-12-26] (P58 b, f, i; el cálculo [derived], P58 e): el medidor cuenta lo que entra a la cisterna, no lo
  que gasta la casa. El consumo de la ventana es:

  | `cisterna_gal_por_cm` | Nivel | Consumo que se compara | Límite | Qué hace |
  |---|---|---|---|---|
  | > 0 | Válido, haya cambiado poco o mucho | Galones del medidor − (nivel al final − nivel al principio) × factor | `consumo_corte_gal` + 2 cm × factor (el error de medir) | Corta |
  | > 0 | No sirve (sensor caído) | Galones del medidor, sin restar relleno | `consumo_corte_gal` | Corta, y avisa de la falla (`nivel_invalido`, FR-VIG-07); no corta solo por la falla |
  | 0 (sin medir) | Cualquiera, también con el sensor caído | Galones del medidor | `consumo_corte_gal` | Solo avisa |

  El límite que vale sale de `config/state`: `consumo_corte_gal` + 2 × `cisterna_gal_por_cm` (con factor 13,2, 76,4 gal).
  Cada extremo es la mediana de 60 s de medidas válidas. Los huecos sin nivel válido de hasta 5 min seguidos no anulan la ventana; con
  uno mayor el nivel no sirve. Consecuencia: con el factor medido y el sensor caído, un relleno de más de 50 gal también corta.
- **FR-MED-13** [Must] [user]: con `casa_cerrada`=false, la misma condición solo publica `consumo_anormal` con `motivo`=`solo_aviso`;
  no mueve la válvula ni la bomba. Todo `solo_aviso` de §6.8 sale una vez por episodio (termina cuando la suma baja del límite) y
  como mucho una vez cada 24 h.
- **FR-MED-14** [Must] [derived]: con `bloqueo_consumo`, una orden `abrir`, `permitir` o `rearmar` deberá rechazarse con `consumo` (V36,
  B19); no hay reapertura ni rearme automáticos (ni por batería, nivel, flotador, ejercicio o cambio de `casa_cerrada`). La marca se
  conserva tras cualquier reinicio. Una fuga, las sondas en falla y la batería actúan como siempre, y ninguna acción de §6.8 borra
  `bloqueo_fuga`, da por seca una sonda ni saca la bomba de BLOQUEADA a distancia.
- **FR-MED-15** [Must] [user, 2026-12-26] (P58 a): rearme, solo de este corte.
  - **En persona:** la pulsación larga borra `bloqueo_consumo` solo si se cumplen `g_seco`, no `g_ciego` y no `g_bateria`, y en la misma
    pulsación actúan V10/V16 y B07/B08; si no se cumplen, la marca sigue y sale el patrón de rechazo. Vale siempre, sin límite de 24 h.
  - **24 h de solo aviso tras el rearme en persona** (P58 h): si la pulsación borró `bloqueo_consumo` con `casa_cerrada`=true, el corte
    solo avisa durante 24 h; después vuelve a quedar activo, con la cuenta en cero. Esas 24 h acaban antes si `casa_cerrada` pasa de
    false a true [derived: alguien cerró la casa de nuevo]; repetir true no las toca y otra pulsación no las alarga. Lo que falta se
    cuenta con el reloj monótono y se guarda en NVS con la frecuencia de FR-MED-16: tras un reinicio sigue por donde iba, sin
    contar el tiempo apagado; si el dato falta o está dañado, se dan por acabadas y el corte queda activo. Un rearme a distancia no
    las da.
  - **A distancia:** `medidor/set {"accion":"rearmar_consumo"}`, que HA solo manda tras confirmar el propietario en el celular, borra la marca
    y no mueve nada: después valen `abrir` (V08) y `rearmar` (B12) con sus guardas. Sin la marca puesta se rechaza con `estado`.
  - **Una vez cada 24 h:** un corte a menos de 24 h del último rearme a distancia aceptado queda marcado `solo_en_persona` (NVS), y con esa
    marca todo rearme a distancia se rechaza con `consumo`, también pasadas las 24 h: solo se sale con la pulsación larga, que borra
    las dos marcas.
  - **Lado seguro:** las 24 h se cuentan con el reloj monótono, así que no dependen de la hora. Tras un reinicio, el último rearme a
    distancia cuenta como hecho al arrancar: el plazo puede alargarse, nunca acortarse. Si ese dato falta o está dañado con
    `bloqueo_consumo` puesto, vale `solo_en_persona`. El rearme a distancia se guarda en NVS antes de borrar la marca; si no se puede
    guardar, se rechaza con `ocupado`.
- **FR-MED-16** [Must] [derived] (P58 d): la suma de la ventana, por tramos con su edad y con su nivel, deberá guardarse en NVS
  con la misma frecuencia que el total (FR-MED-03) y restaurarse tras un reinicio. El tiempo apagado no cuenta como tiempo de la
  ventana, y se pierde como mucho lo de los últimos 60 s. Si el nivel bajó con el nodo apagado y la casa cerrada, esa bajada cuenta: es
  agua que se perdió. Un reinicio borra el periodo permitido (FR-MED-06): HA deberá mandarlo de
  nuevo, con los minutos que falten, cuando vea un arranque del nodo con riego o relleno en curso.
- **FR-MED-17** [Must] [derived]: el corte por consumo deberá quedar **inactivo hasta que el nodo reciba al menos una vez
  `casa_cerrada` por `config/set`** (cualquier valor, también el que ya tenía). El nodo deberá guardar esa marca
  (`modo_casa_recibido`) en NVS, conservarla en la vuelta al portal (FR-LOC-06), perderla solo si se pierde la NVS y publicarla en
  `config/state`. Sin la marca, la condición de FR-MED-11 solo avisa (`motivo`=`solo_aviso`). Un nodo que se actualiza a este
  firmware arranca sin la marca, aunque ya tuviera `casa_cerrada` guardado.
- **FR-MED-18** [Must] [derived]: el modo guardado puede ser viejo, porque un `config/set` mandado con el nodo desconectado se pierde. HA
  deberá comparar `casa_cerrada` y `modo_casa_recibido` de `config/state` con el modo de la casa al conectar el nodo, al arrancar HA y
  en cada cambio, y reenviar `casa_cerrada` si no coinciden durante 1 min. Sin Pi, el nodo sigue con el último modo guardado.
- **FR-MED-19** [Must] [user, 2026-12-26] (P58 g; el evento [derived]): cada `config/set` aceptado que cambie `consumo_corte_gal`, `consumo_corte_ventana_min`,
  `cisterna_gal_por_cm` o `galones_por_pulso` deberá publicar en ≤ 1 s el evento `corte_config` con `motivo` (el parámetro), `v` (el valor
  nuevo) y `antes`. `consumo_corte_gal` no admite 0. Lo que sí lo deja en solo
  aviso por la red (`casa_cerrada`=false, un periodo permitido, límites altos o el factor en 0) está aceptado, y siempre avisa al
  propietario (FR-VIG-13, FR-VIG-14).
- **FR-MED-20** [Must] [derived]: ningún mensaje de red de §6.8 (`rearmar_consumo`, `permitir_consumo`, `casa_cerrada`, límites) deberá
  impedir ni retrasar el cierre por fuga (V04, V17, V18, V20, V21), el corte por seco, nivel o flotador (B01–B03), ni la acción del botón.

Efecto de FR-MED-17: un nodo nuevo, o con la NVS borrada, no deja sin agua una casa ocupada por el valor de fábrica; a cambio, no
corta por consumo hasta que alguien le diga el modo una vez (si la Pi nunca llega, nunca corta; el evento `solo_aviso` queda en la cola
y no sale hasta que haya red). Las demás protecciones no cambian: fuga, sondas en falla (que siguen usando `casa_cerrada` de fábrica en
true) y batería actúan desde el primer arranque.

**Riego y relleno sin declarar, o Pi caída** [user, 2026-12-26, P58 c]: el nodo cuenta ese agua y corta igual; el aviso sale cuando
haya red (FR-PUB-04). HA deberá mandar `permitir_consumo` **antes** de empezar el riego o el relleno de la piscina y
no empezarlo hasta ver el evento `consumo_permitido`.

Relación con los otros avisos: 5 gal en 60 min (FR-MED-05) y 13 gal en 24 h (FR-MED-09) siguen como aviso temprano; el corte es el
tercer escalón. `consumo_corte_gal` deberá ser mayor que `consumo_alerta_gal`: un `config/set` de cualquiera de los dos que lo incumpla
se rechaza.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-MED-11 | Lógica pura, casa cerrada, nivel quieto: 49, 50 y 51 gal en 119 y 121 min | Cierra y corta solo con 51 gal dentro de la ventana; un evento | Cerrar con 50 o repartido en más de la ventana; segundo evento con la marca puesta | host |
| FR-MED-11 | 60 gal con un periodo permitido; en el margen; 40 gal antes del periodo y 20 después; 60 gal antes de pasar a `casa_cerrada`=true y 10 después; 30 gal, `casa_cerrada`=true repetido y 21 gal | Solo corta en el último caso | Corte en los demás; cuenta a cero por un valor repetido | host |
| FR-MED-11 | Corte en cada estado de §5.2 y §6.1; en mitad de un ejercicio; con `cerrada_por`=`bateria` y vuelve la luz; con la escritura de NVS fallando; palanca a «abierta» después del corte | V33–V35 y B17/B18; la válvula termina CERRADA y no reabre; con la palanca no vuelve a cerrar y la bomba sigue cortada | V14, V23 o V30 reabren; BLOQUEADA pasa a CORTADA; no cerrar por la NVS | host |
| FR-MED-12 | Factor 5 gal/cm. Sin pulsos, nivel −13 cm (65 gal) y −11 cm (55 gal); 40 gal del medidor y −6 cm (30 gal); 60 y 61 gal del medidor con el nivel quieto | Cierra en el primero (65 > 60), el tercero (70 > 60) y el quinto (61 > 60); no en el segundo (55 ≤ 60) ni en el cuarto (60 ≤ 60) | Cierre sin sumar el error de medir a un balance | host |
| FR-MED-12 | Relleno: 200 gal del medidor y nivel +38 cm (190 gal) con factor 5; 200 gal y +20 cm (100 gal) con factor 5 | Nada; corte (100 > 60) | Corte por un relleno normal | host |
| FR-MED-12 | Factor 13,2 (límite 76,4 gal). Relleno de 500 gal a 2, 5, 10 y 20 gal/min, con el sensor 0, 1, 1,5 y 2 cm bajo y alto; 76 y 77 gal sin cambio de nivel; nivel de ± 1,9, ± 2,0 y ± 2,1 cm con el gasto justo en el límite y un galón más | Nada en los rellenos; corta con 77 y con el galón de más | Corte por un relleno normal; un salto del límite en 2 cm | host |
| FR-MED-12 | 51 gal del medidor con: factor 5 y nivel no válido; factor 0 y nivel no válido; factor 0 y nivel quieto; factor 0 y nivel +38 cm; factor de 0 a 5 y 1 gal más | Corta solo en el primero, con `nivel_invalido`; los tres siguientes, `solo_aviso`; en el último, nada (la cuenta empezó en cero) | Corte sin el factor medido; con el factor medido, quedarse sin corte por el sensor caído | host |
| FR-MED-12 | Bajada de 65 gal con factor 5: con lecturas malas sueltas, un hueco de 4 min y uno de 6 min; ruido de ± 1 cm; pico de 10 s | Cierra con las sueltas y con 4 min; con 6 min no cierra por nivel y sigue contando el medidor; ni el ruido ni el pico cierran | Una lectura suelta que apaga el corte | host |
| FR-MED-13 | Casa abierta, 200 gal al día durante 3 días | `solo_aviso`, como mucho uno cada 24 h; válvula y permiso sin cambio | Movimiento o corte; un aviso por cada ventana | host |
| FR-MED-14 | Tras el corte: `abrir`, `permitir`, `rearmar`, batería, nivel y flotador recuperados, ejercicio, `casa_cerrada`=false, reinicio | Todo rechazado con `consumo` o ignorado; sigue cerrado y cortado | Reapertura o rearme | host |
| FR-MED-15 | Pulsación larga con todo seco, con una sonda mojada, con `g_ciego` y con `g_bateria`; `rearmar_consumo` con y sin marca; tras rearmar, 1 gal más | Con todo seco abre y permite; en los otros, la marca sigue; a distancia borra la marca sin mover nada; la cuenta empieza en cero | Abrir con sonda mojada; un corte nuevo por la suma de antes del rearme | host |
| FR-MED-15 | Rearme a distancia y corte a las 23 h y a las 25 h, y otro intento a las 30 h; lo mismo con un reinicio a las 10 h, sin hora válida, con saltos de la hora de ± 1 día, con el dato dañado y con la NVS que no escribe; en todos, pulsación larga | Corte a las 23 h: rechazo remoto también a las 30 h; a las 25 h: acepta uno; con el reinicio a las 10 h, el de las 25 h también se rechaza; dato dañado o sin escribir: rechazo; la pulsación larga siempre rearma | Dos rearmes a distancia en 24 h por reiniciar o por la hora; quedarse sin salida en persona | host |
| FR-MED-15 | Corte con casa cerrada y pulsación larga; 51 gal a las 1 h y a las 23 h 59 min; 49 gal antes de las 24 h y 2 después; 51 gal pasadas las 24 h; con un reinicio a las 10 h; con el dato dañado; `casa_cerrada`=true repetido; paso a false y a true a las 2 h y 51 gal; rearme a distancia en vez de la pulsación | Dentro de las 24 h, `solo_aviso`; 49 + 2 no corta; pasadas, corta; tras el reinicio sigue lo que faltaba; con el dato dañado, con el paso a true y con el rearme a distancia, corta | Corte con gente dentro de las 24 h; 24 h que no acaban por reiniciar o por pulsar otra vez; cuenta que no empieza en cero | host |
| FR-MED-15 | Dentro de esas 24 h: sonda mojada, `g_ciego`, batería crítica sin red y marcha en seco | Cierra o corta igual que siempre | Una protección distinta del consumo en solo aviso | host |
| FR-MED-16 | 40 gal, reinicio, 11 gal; reinicio cada 5 min con 10 gal entre uno y otro; 5 gal cada 90 min con un reinicio cada vez durante 24 h; reinicio a mitad del cierre | Cierra al pasar de 50 en los dos primeros; en el tercero no; el cierre se termina (V31) | Ventana a cero tras reiniciar; suma de más de una ventana por reiniciar | host |
| FR-MED-17 | Lógica pura: NVS vacía y 200 gal; NVS de la versión anterior con `casa_cerrada`=true y 200 gal; después `casa_cerrada`=true por `config/set` y 51 gal; reinicio; portal; NVS borrada | Los dos primeros, `solo_aviso`; corta tras recibir el modo; la marca sigue al reiniciar y al pasar por el portal, y se pierde al borrar | Corte sin la marca; fuga o `g_ciego` sin actuar por faltar la marca | host |
| FR-MED-18 | HA: nodo desconectado durante la escena y luego conectado; HA que arranca con el nodo en otro modo; nodo sin `modo_casa_recibido`; modo igual | Un `casa_cerrada` reenviado en ≤ 2 min en los tres primeros; ninguno en el último | Modo viejo sin corregir; reenvíos sin fin | host |
| FR-MED-19 | `config/set` de cada parámetro del corte: valor nuevo, el mismo valor, 0, fuera de rango y `consumo_alerta_gal` ≥ `consumo_corte_gal` | Un `corte_config` con el valor nuevo; ninguno con el mismo; los demás se rechazan, salvo el factor en 0, que se acepta con su evento y deja `corte_consumo`=`sin_factor` | Un cambio que debilita el corte sin evento | host |
| FR-MED-20 | Cada mensaje de §6.8, repetido y mezclado, durante: sonda mojada en cada estado de la válvula, seco, flotador sin agua y pulsación larga | Mismo resultado y mismo tiempo que sin los mensajes | Fuga sin cierre; bomba permitida sin agua; `bloqueo_fuga` borrado | host |
| FR-MED-11/15 | Banco: pulsos hasta 51 gal con casa cerrada, sin broker; luego broker y rearme | Cierra y corta; evento desde la cola; rearme según FR-MED-15 | Depender de la Pi | bench |
| FR-MED-12 | Banco: nivel simulado que baja con el DAC | Cierra por balance | Cierre por un solo valor | bench |

## 7. Energía y batería (D2, idea #33)

- **FR-ENE-01** [Must] [user] D2: el nodo deberá publicar `red` = `presente`/`ausente`
  según GPIO5, con retain, ≤ 1 s tras el cambio (en OPERATIVO).
- **FR-ENE-02** [Must] [user] idea #33 (P5): el nodo deberá publicar `bateria` con la
  tensión y el estado `ok`/`baja`/`critica` según los umbrales y la histéresis de P5,
  con retain, en cada cambio de estado y en cada ciclo de medidas.
- **FR-ENE-03** [Must] [user] idea #33: el nodo deberá publicar los eventos `bateria_baja`
  y `bateria_critica` una vez por cambio de estado. El recordatorio periódico hasta el
  cambio es de HA.
- **FR-ENE-04** [Must] [user] D2 (P16): con la batería `critica` y la red `ausente`,
  la válvula deberá cerrarse con `cerrada_por`=`bateria`, salvo si la posición la puso la
  palanca sin que el nodo haya movido el motor después (V22, FR-VAL-10) [user, 2026-11-28, U-02].
- **FR-ENE-05** [Must] [derived] (P16): con `cerrada_por`=`bateria`, la red `presente`
  durante 5 min, Vbat ≥ 12,8 V, `bloqueo_fuga`=0, `g_seco` y no `g_ciego` (V23), la válvula
  deberá reabrirse.

- **FR-ENE-06** [Must] [user, 2026-12-17] (P45, A-17 A3): el nodo con toda su carga (lazo 4–20 mA, optoacopladores de P42, ≤ 40 mA, ≈ 0,6 W con 14,6 V)
  deberá poder funcionar **96 h** solo con la batería de respaldo, sin red eléctrica y sin que el consumo propio la lleve a `critica`
  (FR-ENE-02). Se cumple por el cálculo de P45 (≈ 58 Wh de unos 1.000 Wh útiles, ≈ 6 %; con un consumo 10 veces mayor, ≈ 58 %). La cifra
  de consumo es la supuesta de P42, no una medida: el propietario aceptó el cálculo teórico en lugar de medir antes.
- **FR-ENE-07** [Should] [user, 2026-12-17] (P45): el drenado real de la batería deberá medirse con el sistema en vivo, a partir de lo que el nodo ya
  publica (`bateria.v` y `red`), y llevarse al mantenimiento correctivo y predictivo del hub: la tendencia de la tensión de la batería y del
  consumo, con un aviso por deriva (que la batería se vacíe más rápido de lo que dice P45), aunque haya paneles solares, para cubrir
  interrupciones de fuerza mayor. El nodo y su firmware no cambian; el umbral de la deriva queda en fsd_pending.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-ENE-01 | El banco cambia GPIO5 | `red` cambia ≤ 1 s | Sin publicación | bench |
| FR-ENE-02 | Función pura de umbrales con rampas de subida y bajada | Cambios en 12,4/12,0 al bajar y en 12,6/12,2 al subir | Oscilación con ruido de ± 0,1 V | host |
| FR-ENE-02 | El banco ajusta la tensión del divisor | `bateria.v` a ± 0,1 V | Error mayor | bench |
| FR-ENE-03 | Bajar de 12,6 V a 12,3 V y a 11,9 V | Un `bateria_baja` y un `bateria_critica` | Repetidos sin cambio de estado | bench |
| FR-ENE-04 | ABIERTA; red ausente; Vbat 11,9 V | CERRANDO, `cerrada_por`=`bateria` | Seguir abierta; cerrar con red presente | bench |
| FR-ENE-05 | Tras FR-ENE-04: red presente 5 min, 12,9 V, todo seco | ABRIENDO a 5 min ± 10 s | Reabrir con `bloqueo_fuga`=1 | bench |
| FR-ENE-05 | Igual, con `casa_cerrada`=true y los lazos 2 y 7 abiertos (`g_ciego`) | Sigue CERRADA | Reabrir con `g_ciego` | bench |
| FR-ENE-06 | Revisión del cálculo de P45 con el consumo y la capacidad vigentes de C-HW-20 y P42 | 0,6 W × 96 h ≈ 58 Wh, por debajo de la batería útil con margen de 10 veces | Una autonomía que dependa de un consumo no declarado | other (revisión) |
| FR-ENE-06 | Puesta en marcha en la villa (A-34): con el sistema en vivo, quitar la red eléctrica y anotar la caída de `bateria.v` durante las horas que dure la prueba | La caída por hora multiplicada por 96 h deja la batería fuera de `critica` | Proyección que llegue a `critica` antes de 96 h | field |
| FR-ENE-07 | Hub con un historial simulado de `bateria.v` y `red`: una caída normal y otra 3 veces más rápida | Aviso por deriva solo con la rápida | Aviso con la caída normal; sin aviso con la rápida | host |

## 8. Interfaz local (D16)

### 8.1 Requisitos

- **FR-LOC-01** [Must] [user] D16: con una fuga confirmada, el zumbador deberá sonar
  durante `zumbador_min` minutos o hasta una pulsación corta.
- **FR-LOC-02** [Must] [user] D16: la pulsación corta (< 1 s) deberá silenciar el zumbador
  y no deberá cambiar el estado de la válvula ni de la bomba.
- **FR-LOC-03** [Must] [user] D16: la pulsación larga (≥ 3 s y < 10 s, evaluada al soltar)
  deberá ejecutar la fila que corresponda de V10, V11, V16, V25, V26, V28 y de B07, B08, B16;
  con `bloqueo_consumo`, antes se aplica FR-MED-15.
  Actúan las dos máquinas, cada una con su fila y su línea A1 o A2; si al menos una rechaza,
  el LED da el patrón de rechazo (§8.2) [user, 2026-11-28, Q-10].
- **FR-LOC-06** [Must] [user] R-08, Q-01 (2026-11-28): una pulsación de ≥ 10 s, evaluada al
  soltar, deberá borrar solo los heredados de clima §17 de Wi-Fi y MQTT (`wifi_ssid`,
  `wifi_pass`, `mqtt_host`, `mqtt_port`, `mqtt_user`, `mqtt_pass`), `zona` y `sitio`, escribir
  la línea A10, guardar lo de FR-MED-03 y reiniciar, para que el nodo arranque en PORTAL.
  Deberá conservar las claves de FR-PER-01 y las de §6.8 (`bloqueo_consumo`, `solo_en_persona`, `modo_casa_recibido`, la ventana, lo que falta de las 24 h de FR-MED-15) (bloqueos, motivo e instantes de los cortes por
  seco), el total y los pulsos del medidor (FR-MED-03), todos los parámetros del nodo del
  portal de §19 (`sonda_activa`, `rango_transductor_cm`, `altura_util_cm`, `i_marcha_a`,
  `i_seco_a`), que el portal deberá mostrar con su valor actual, y los parámetros de campo
  (`mqtt`) de §19. Con la válvula en CERRANDO o ABRIENDO, la pulsación deberá ignorarse: ni
  línea A10 ni la acción de FR-LOC-03.
- **FR-LOC-04** [Must] [user] D16 (P17): el LED deberá mostrar el patrón de §8.2 del
  estado de mayor prioridad.
- **FR-LOC-05** [Should] [user] D16: con `zumbador_activo`=false, el zumbador no deberá sonar.
- **FR-LOC-07** [Must] [user] (R-01b, 2026-11-29): desde el primer evento `falla_nvs` de un
  arranque (cualquier `motivo`, FR-PER-04) hasta el siguiente reinicio, la condición «NVS en
  falla» deberá estar activa en §8.2 (prioridad 2: LED rojo 1 Hz y 3 pitidos cada 10 min), para
  avisar en el sitio aunque se hayan perdido el Wi-Fi y el broker y el aviso de FR-VIG-05 no
  pueda llegar.

### 8.2 Patrones (P17)

| Prioridad | Condición | LED | Zumbador |
|---|---|---|---|
| 1 | Fuga confirmada | rojo fijo | intermitente 1 Hz (FR-LOC-01) |
| 2 | Válvula FALLA, bomba BLOQUEADA, sonda en falla, referencia de los lazos en falla (FR-SON-04, H-93), batería crítica o NVS en falla (FR-LOC-07) | rojo 1 Hz | 3 pitidos cada 10 min |
| 3 | Válvula CERRADA o bomba CORTADA | rojo 0,25 Hz | — |
| 4 | Sin red o sin broker | verde 1 Hz | — |
| 5 | Todo normal | verde fijo | — |
| — | Pulsación larga rechazada | rojo 5 Hz durante 2 s | 1 pitido largo |

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-LOC-01 | Fuga; esperar | Zumbador activo durante `zumbador_min` ± 5 s | Silencio antes; seguir después | bench |
| FR-LOC-06 | CORTADA(seco) con 2 intentos, `bloqueo_fuga`=1, total 160 gal; pulsación de 11 s | Línea A10 al soltar; reinicio a PORTAL con los parámetros del nodo rellenos con su valor actual; tras aprovisionar sin tocarlos: línea A11 con los mismos intentos y `bloqueo_fuga`, A8 con el mismo total, `sonda_activa`, rango, altura, `i_marcha_a` e `i_seco_a` iguales; con nivel y flotador recuperados, PERMITIDA por B05 a los `t_rearme_min`; un seco simulado a más de 10 min de ese rearme da CORTADA(seco) (B01) y A11 `intentos=3` | Bloqueo, intento, total o parámetro del nodo perdidos; corte por seco apagado; acción de la pulsación larga | bench |
| FR-LOC-06 | Válvula en CERRANDO; pulsación de 11 s | Sin A10 ni reinicio; la carrera termina | Reinicio con el motor en marcha; acción de la pulsación larga | bench |
| FR-LOC-02 | Fuga; pulsación de 0,5 s | Zumbador apagado; válvula y bomba sin cambios | Movimiento o rearme | bench |
| FR-LOC-03 | Pulsación de 2,5 s y de 3,5 s | Solo la de 3,5 s actúa | Acción con 2,5 s | bench |
| FR-LOC-03 | Válvula CERRADA por batería con `g_bateria` y bomba CORTADA(flotador) ya recuperada; pulsación de 4 s | V26 rechaza y B07 permite: líneas A1 y A2, y patrón de rechazo | Una sola máquina actúa; patrón normal | bench |
| FR-LOC-04 | Lógica pura con combinaciones de condiciones | Patrón de la mayor prioridad | Otro patrón | host |
| FR-LOC-05 | `zumbador_activo`=false; fuga | Zumbador apagado; la válvula cierra | Sonido | bench |
| FR-LOC-07 | Lógica pura: arranque con la NVS `borrada`, `init` y `ok`, y una escritura fallida a los 60 s, con el resto de condiciones normales | Con `borrada` e `init`, patrón de prioridad 2 desde el arranque; con `ok`, sin la condición «NVS en falla» hasta la escritura fallida y prioridad 2 después; la fuga (prioridad 1) sigue por encima | Patrón normal tras un `falla_nvs`; aviso que se apaga sin reinicio | host |
| FR-LOC-07 | Igual que la fila de banco de FR-PER-04 (ceros en la partición `nvs`), con `bench-salidas-dut` | LED rojo 1 Hz y 3 pitidos cada 10 min mientras el nodo sigue en PORTAL; tras aprovisionar y reiniciar con la NVS sana, el patrón vuelve a depender del resto de condiciones | LED verde o sin pitidos con la NVS en falla | bench |

## 9. Persistencia de bloqueos y arranque (D15)

- **FR-PER-01** [Must] [user] D15: `bloqueo_fuga`, `bloqueo_consumo`, `solo_en_persona` y el instante del último rearme a distancia (§6.8), `cerrada_por`, la marca `cierre` (FR-VAL-13), el estado del permiso
  de la bomba, su motivo, los instantes de los cortes por seco de las últimas 24 h y el
  instante del último rearme (B05, B07, B12; P20) deberán guardarse en NVS en cada cambio y solo en los cambios (si la NVS falla, FR-PER-04).
- **FR-PER-02** [Must] [user] D15: tras cualquier reinicio (corte de alimentación,
  watchdog, pánico, OTA), los valores de FR-PER-01 deberán restaurarse; ningún reinicio
  deberá poner `bloqueo_fuga` ni `bloqueo_consumo` en 0 ni el permiso en PERMITIDA. Los cortes por seco
  restaurados y el último rearme restaurado cuentan como ocurridos al arrancar (el reloj
  monótono empieza de cero) [user, 2026-11-15; Q-06, 2026-11-28].
- **FR-PER-03** [Must] [user] D15: si al arrancar hay una sonda activa en `mojada`, la
  fuga deberá confirmarse y tratarse como en marcha (FR-FUG-01/02).
- **FR-PER-04** [Must] [user] (S1-01, S1-05; 2026-11-28): si al arrancar la NVS no se puede
  iniciar, o hay que borrarla (sin páginas libres o con formato nuevo), el nodo deberá arrancar
  sin reiniciarse en bucle, con el permiso de la bomba CORTADA (motivo `orden`), la vigilancia
  de fugas activa (FR-FUG-01/02, FR-PER-03) y el evento `falla_nvs` con `"motivo":"init"` o
  `"borrada"`. Una escritura de FR-PER-01 o de `config/set` que falle deberá producir
  `falla_nvs` con `"motivo":"escritura"`, una sola vez por arranque. Es la única excepción a
  FR-PER-02: lo guardado que se pierde no se puede restaurar.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-PER-01 | 1 h en ABIERTA y PERMITIDA, sin cambios | 0 escrituras en NVS de esas claves (contador de escrituras en el log) | Escrituras periódicas | bench |
| FR-PER-02 | `bloqueo_fuga`=1 y BLOQUEADA; reinicio por corte, por `esp_restart`, por pánico forzado (imagen de banco) y tras OTA (Fase 3) | Tras cada uno: `bloqueo_fuga`=1, BLOQUEADA, válvula sin movimiento (sin cierre cortado, FR-VAL-13) | Cualquier rearme | bench |
| FR-PER-02 | Lógica pura con reloj simulado: rearme por B12, reinicio a los 2 min, seco a los 3 min del arranque | BLOQUEADA (B15) | CORTADA(seco) por B01 | host |
| FR-PER-03 | Sonda 4 `mojada` antes del arranque; válvula ABIERTA | CERRANDO ≤ 1,5 s después de terminar el arranque | Seguir abierta | bench |
| FR-PER-04 | Lógica pura: decisión de arranque con la NVS `ok`, `borrada` e `init`, y una escritura fallida | Con `borrada` e `init`, CORTADA (motivo `orden`) y `falla_nvs` con su motivo; con la escritura fallida, un solo `falla_nvs` (`escritura`) | PERMITIDA tras una falla; dos eventos `escritura` en un arranque | host |
| FR-PER-04 | Imagen de banco: escribir ceros en toda la partición `nvs` (esptool) y arrancar; luego mojar la sonda 1 con la válvula ABIERTA | `falla_nvs` (`borrada` o `init`); permiso CORTADA; `uptime` crece 2 min sin reinicios; CERRANDO ≤ 1,5 s tras mojar | Reinicio en bucle; PERMITIDA; sin cierre por fuga | bench |

## 10. Gestor de conectividad — heredado

Se heredan **clima §6 completo**: estados, tabla T01–T26, completitud y
clima:FR-CON-01…07, con sus contratos.

### 10.1 Adaptaciones

- **FR-HER-01** [Must] [derived]: los requisitos heredados aplican cambiando el
  identificador `clima-…` por el de §18 y «el ciclo de medición sigue» por «la
  protección (§5–§9) sigue».
- **FR-HER-02** [Must] [user] D18: en todos los estados de conectividad (incluidos
  PORTAL, VALIDANDO, ESPERA y OTA_DESCARGA) deberán cumplirse los plazos de FR-FUG-02,
  FR-BOM-03 y FR-BOM-04.
- **FR-CON-A1** [Must] [derived] H-93, H1 del análisis del piloto (P24): el evento
  `IP_LOST` del Wi-Fi en CONECTANDO_BROKER u OPERATIVO, o seguir asociado al AP sin
  dirección IP durante 60 s, deberá tratarse como `wifi_down` (T08 de clima §6), con su
  backoff y sin reiniciar. En los demás estados (sin IP), `IP_LOST` no deberá soltar la
  asociación ni escribir ninguna línea `con:` [user, 2026-11-23].
- **FR-CON-A2** [Must] [derived] H-93, H2 del análisis del piloto (P25): con el Wi-Fi
  asociado y con IP, y el broker inalcanzable durante 10 min seguidos, el nodo deberá
  reasociar el Wi-Fi una vez, sin reiniciar, y no más de una vez por cada 10 min. Aclara
  clima:FR-CON-04: el plazo de ≤ 75 s cuenta desde que el broker vuelve, también después
  de una reasociación.

Si el piloto adopta H1 y H2 con otros valores, se alinean aquí por enmienda (§«Convenciones»).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-CON-A1 | Lógica pura del gestor: `IP_LOST` en cada estado; asociado sin IP 59 s y 61 s | `wifi_down` con `IP_LOST` solo en CONECTANDO_BROKER y OPERATIVO; en los demás, sin efecto y sin tocar la cuenta de 60 s; `wifi_down` a los 61 s, nada a los 59 s | Soltar la asociación con `IP_LOST` sin IP; quedarse asociado sin IP > 60 s + 1 s; reinicio | host |
| FR-CON-A1 | Banco: nodo configurado, AP del banco apagado 10 min (TC-CON-06) | Ninguna línea `con: ip perdida`; solo el ciclo de backoff | `IP_LOST` que suelta la asociación sin IP | bench |
| FR-CON-A1 | Banco con el DHCP apagado y el AP arriba (`bench-dhcp-off`, CR-TB-24) | `con: … (wifi_down)` a 60 s ± 2 s; OPERATIVO ≤ 90 s tras volver el DHCP (clima:FR-CON-03) | Nodo mudo sin causa | bench⁺ |
| FR-CON-A2 | Broker bloqueado (DROP, `bench-broker-blackhole`, CR-TB-23) 25 min con el AP arriba | Una reasociación a los 10 min ± 30 s y otra a los 20 min ± 30 s; ningún reinicio; OPERATIVO ≤ 75 s tras desbloquear | Reasociar antes de 10 min; reinicio | bench⁺ |
| FR-CON-A2 | Lógica pura con relojes simulados | Reasociación a 600 s y como mucho una por 600 s | Más de una por 600 s | host |
| FR-HER-01 | Contratos heredados ejecutados con este firmware | Todos en verde con `agua-…` | Un contrato heredado sin ejecutar | bench |
| FR-HER-02 | Forzar cada estado de conectividad (sin config, Wi-Fi caído, broker caído, portal abierto, ESPERA, OTA en curso) y provocar fuga, seco y flotador | Plazos cumplidos en cada uno | Un plazo incumplido en algún estado | bench |

## 11. Política OTA — heredada

Se heredan **clima §7 y §12**: clima:FR-OTA-01…14 y NFR-OTA-01, con hosts permitidos,
anti-downgrade, validación de imagen y rollback. `ota_repo` pasa a ser el de este
repositorio.

- **FR-OTA-A1** [Must] [derived] (P11): una orden OTA con la válvula en CERRANDO o
  ABRIENDO, o con una sonda en `mojada` o retenida como mojada (P53) [user, 2026-12-22], deberá rechazarse con `rechazado:ocupado`.
- **FR-OTA-A2** [Must] [derived] D15: la imagen nueva no deberá marcarse como válida
  si no ha restaurado los bloqueos de FR-PER-02.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OTA-A1 | Válvula en movimiento; sonda mojada; orden OTA | `ota`=`rechazado:ocupado` | Descarga iniciada | bench |
| FR-OTA-A2 | Imagen de prueba que no restaura los bloqueos | Rollback a la imagen anterior | Imagen marcada válida | bench⁺ |

---

# Parte B — Interfaces (L1)

## 12. Drivers de E/S

- **FR-SON-01** [Must] [user] D6 (P4): cada lazo deberá clasificarse en `seca`, `mojada`,
  `abierta`, `corto` o `indeterminada` según las bandas de P4.
- **FR-SON-02** [Must] [user] D6: un lazo activo en `abierta`, `corto` o `indeterminada`
  durante 5 s seguidos deberá publicar el evento `falla_sonda` y no deberá mover la válvula,
  salvo el cierre preventivo de FR-SON-05. El evento deberá salir **una vez por episodio de cada sonda** (P59): el episodio
  termina cuando esa sonda pasa **60 s seguidos sin falla declarada**. Si dentro del episodio la falla vuelve y se queda **60 s seguidos**,
  deberá salir otra vez. Lo demás (`g_ciego`, el LED, `fuga/<n>`) no espera esos 60 s.
- **FR-SON-04** [Must] [user] H-93: con A3 del 0x4A fuera de 3,0–3,6 V o el 0x4A sin
  responder durante 5 s seguidos, el nodo deberá publicar el evento `falla_vref` (una vez
  por episodio, con la regla de P59 y FR-SON-02), escribir `son: vref nominal` y mostrar en el LED la prioridad 2
  (§8.2). La clasificación sigue con la referencia nominal de §2.2. Con el 0x4A sin responder, los 5 s cuentan desde que se
  declara caído (P49): como máximo 7 s desde la primera lectura perdida.
- **FR-SON-05** [Must] [user] H-93 (P22): con `g_ciego` (§5.2) el nodo deberá cerrar la
  válvula con `cerrada_por`=`sondas` (V24) en ≤ 500 ms, sin ninguna condición de red, y
  no deberá poner `bloqueo_fuga` en 1. Con `casa_cerrada`=false, las mismas fallas solo
  avisan (FR-SON-02, FR-SON-04).
- **FR-SON-06** [Must] [user, 2026-12-19] (P47, FR-VIG-09): cuando `g_ciego` (§5.2) pase de falso a verdadero, el
  nodo deberá publicar el evento `ciego` (sin campos extra) **una sola vez por episodio**, haya o no cierre de la válvula
  (con la válvula ya CERRADA por una orden, o por la bomba, también sale). El evento deberá salir en el mismo ciclo en que
  empieza `g_ciego`. El episodio termina cuando pasan **60 s seguidos sin `g_ciego`** (P56) [user, 2026-12-24]; mientras no
  termine, el evento no deberá repetirse aunque `g_ciego` se quite y vuelva. Ni la válvula (V24) ni `visibilidad` esperan esos 60 s. El evento `ciego` deberá guardarse en la cola de FR-PUB-04 si no hay red. El fin del
  episodio no tiene evento: se ve en `visibilidad` (`ciego`=false, FR-IO-07). Con `casa_cerrada`=false no hay `g_ciego` y no hay evento. El evento no
  cambia ningún estado de la válvula ni de la bomba.
- **FR-SON-03** [Must] [derived]: una sonda con `sonda_activa`=false no deberá
  confirmar fugas ni fallas y deberá publicarse como `inactiva`.
- **FR-IO-04** [Must] [user] D9 (P10): la corriente RMS de la bomba deberá calcularse
  sobre 10 ciclos de 60 Hz con ≥ 2000 muestras/s, con error ≤ 5 % del fondo de escala.
- **FR-IO-05** [Must] [derived]: los finales, el flotador y el botón deberán filtrarse
  con un antirrebote de 50 ms.
- **FR-IO-06** [Must] [derived] (P49): un ADS1115 que no responda deberá marcar sus canales en
  `falla` (sondas → `falla_sonda`, nivel → `falla`) en ≤ 2 s y publicar `falla_adc` (una vez por episodio de cada convertidor, con la
  regla de P59 y FR-SON-02). Deberá hacerlo solo tras **3 intentos
  fallidos seguidos**; con 1 o 2 el nodo deberá seguir con las últimas lecturas buenas de ese convertidor, sin evento ni
  movimiento de la válvula. Caído, el nodo deberá volver a probarlo cada 1 s, y solo **3 lecturas buenas seguidas** terminan
  la falla; hasta entonces cuenta como que no responde, salvo para FR-FUG-01 (P52).
- **FR-IO-07** [Must] [user, 2026-12-21] (P48): el nodo deberá publicar en `visibilidad` (§13.1) el estado vigente de
  la referencia de los lazos (`vref`), del convertidor 0x4A (`lector`) y de `g_ciego` (`ciego`). `vref` deberá pasar a
  `falla` cuando se declare `falla_vref` (FR-SON-04), y `lector`, cuando el 0x4A se declare caído (FR-IO-06). Cada uno deberá
  pasar a `ok` solo tras **15 s seguidos** de lecturas buenas: una lectura mala, una lectura perdida (P49) o más de 5 s sin
  ciclos de medidas (que además es `falla`, FR-IO-08) reinicia la cuenta; una lectura perdida no pasa a `falla` lo que ya está en `ok`. Desde el arranque hasta poder decidir deberá valer `sin_dato`. `ciego` es el valor instantáneo de `g_ciego`:
  pasa a `false` al menos 15 s antes de que `vref` diga `ok`, y sin límite de tiempo si la lectura es intermitente. Los tiempos van por el reloj monótono. Este requisito no
  cambia `g_ciego`, la válvula, la bomba, el LED ni ningún evento.
- **FR-IO-08** [Must] [user, 2026-12-21] (P54): si la protección lleva **5 s** en marcha sin recibir medidas nuevas, deberá tratar los tres
  ADS1115 como caídos (FR-IO-06), con sus eventos una sola vez por episodio, hasta recibir **3 entregas seguidas** con menos de
  5 s entre una y otra. Las lecturas buenas que lleguen en ese tiempo cuentan para FR-FUG-01 (P52) y FR-VAL-12. El tiempo en
  que la protección misma no corre no cuenta: el plazo vale con pasos de hasta 250 ms (lo normal son 10 ms) y se alarga si son más lentos.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-SON-01 | Función pura con fracciones en cada banda y en los bordes | Clasificación según P4 | Otra clase | host |
| FR-SON-01 | El banco presenta 10 kΩ, 3 kΩ, abierto y corto en cada canal | `seca`, `mojada`, `abierta`, `corto` | Otra clase | bench |
| FR-SON-02 | Lazo 6 abierto 6 s | Una línea A9 `eve: falla_sonda` (sonda 6, `abierta`); válvula sin movimiento; en la Fase 2, además, el evento MQTT | Cierre | bench |
| FR-SON-02, FR-SON-04, FR-IO-06 (P59) | Lógica pura, 60 min sin red con la cola de FR-PUB-04 y la casa cerrada: dos sondas, ocho sondas y la referencia (6 s mal, 5 s bien), un lector (4 s y 4 s), sondas y lector a la vez, y todo a la vez. Aparte: otra falla mientras una está callada; 59 s y 61 s sin falla; una falla que vuelve y se queda; falla fija 130 s; con el desborde del reloj de 32 bits | La cola termina con un `ciego` y un evento por falla, 0 perdidos; `g_ciego` y el cierre siguen a la falla en cada vuelta; la otra falla avisa enseguida; la que se queda avisa a los 60 s, una vez | Aviso repetido antes de 60 s; `g_ciego` o cierre retrasado; el `ciego` fuera de la cola | host |
| FR-SON-03 | Sonda 8 inactiva y en corto | Estado `inactiva`; sin eventos | Evento o cierre | bench |
| FR-SON-04 | `casa_cerrada`=false; el banco baja A3 a 2,5 V durante 6 s; luego la devuelve a 3,3 V (con `casa_cerrada`=true, lo mismo y además el cierre de FR-SON-05) | Un `falla_vref` a 5 s ± 1 s; `son: vref nominal`; LED rojo 1 Hz; sin `falla_vref` repetidos; al volver, LED según el resto de condiciones | Ningún evento; eventos repetidos sin cambio; reinicio | bench |
| FR-SON-06 | Lógica pura: dos sondas en falla con la válvula abierta; lo mismo con la válvula ya CERRADA por una orden; con `casa_cerrada`=false; la referencia en falla; el fin del episodio y uno nuevo | Un `ciego` a los 5 s de la segunda falla (con la válvula abierta, cerrada por orden o con la referencia caída), ninguno repetido dentro del episodio, uno nuevo en el episodio siguiente; `cerrada_por` sin cambio si ya estaba CERRADA por orden | Ningún evento con la válvula ya cerrada; evento con `casa_cerrada`=false; evento repetido en el mismo episodio; cualquier movimiento de la válvula por el evento | host |
| FR-SON-06 (P56) | Lógica pura: `g_ciego` 2 min yendo y viniendo (6 s en falla, 5 s bien); reabrir por orden entre dos; 55 s sin `g_ciego` y otra vez; luego 61 s y otra vez | Un solo `ciego` hasta pasar los 60 s; la válvula cierra en cada `g_ciego`; `visibilidad` sigue a `g_ciego` sin retraso; tras 61 s, un `ciego` nuevo | Un segundo `ciego` antes de 60 s; la válvula sin cerrar; `visibilidad` retrasada | host |
| FR-SON-05 | Lógica pura: `casa_cerrada` × número de sondas activas en falla (0–8) × referencia (ok/falla) × estado de la válvula | Cierre solo con `casa_cerrada`=true y (≥ 2 en falla o referencia en falla); `bloqueo_fuga` sin cambio; V25 rechaza la reapertura | Cierre con 1 sonda en falla; cierre con `casa_cerrada`=false; reapertura con `g_ciego` | host |
| FR-SON-05 | ABIERTA, **broker apagado y Wi-Fi caído**; `casa_cerrada`=true; el banco abre los lazos 2 y 7 durante 6 s. Repetir con la referencia en falla. Repetir con `casa_cerrada`=false | Con true: IN1 en alto a 5 s + 500 ms del segundo lazo (o de la referencia); `cerrada_por`=`sondas`. Con false: solo `falla_sonda`/`falla_vref`, sin movimiento | Cierre con false; esperar a la red; `bloqueo_fuga`=1 | bench |
| FR-IO-04 | Manual: una corriente de 60 Hz conocida pasa por la pinza con N vueltas (transformador de 9 V CA y carga conocida; I medida con el multímetro), con N·I entre 5 y 25 A | Corriente publicada = N·I ± 1,5 A | Error mayor | manual |
| FR-IO-05 | Rebotes de 30 ms | Sin cambio de estado | Cambio | bench |
| FR-IO-06 | `casa_cerrada`=false; desconectar el ADS1115 0x49 en marcha. Repetir con `casa_cerrada`=true | Con false: línea A9 `eve: falla_adc` (en la Fase 2, además, el evento MQTT); sondas 5–8 en falla ≤ 2 s (A3); sin pánico. Con true: lo mismo y, además, cierre por V24 (FR-SON-05) | Reinicio; con false, cierre | bench |
| FR-IO-06 | El lector real y el núcleo de protección, `casa_cerrada`=true, válvula ABIERTA: 1 y 2 lecturas perdidas seguidas de cada ADS1115, y de los tres a la vez; al arrancar y en marcha; después, un ADS1115 que deja de responder, uno que responde 1 de cada 5 ciclos y uno que falla 2 s de cada 4, durante 5 min; caído, 2 buenas, 1 mala y 3 buenas; una lectura de nivel fuera de rango seguida de 2 perdidas; una sonda mojada mientras se pierden 0, 1 o 2 lecturas; desborde del reloj de ms | Con 1 o 2: ningún evento y la válvula quieta. Al tercer fallo: `falla_adc` y sus sondas en falla en ≤ 2 s, y cierre por V24 (el 0x4A, a los 5 s más). Los dos intermitentes también cierran. Se levanta solo tras las 3 buenas. El nivel sigue válido. La fuga se confirma | Un cierre o un evento con 1 o 2 lecturas perdidas; un convertidor intermitente que no cierra nunca; más de 2 s para declarar la falla; una fuga sin confirmar | host |
| FR-IO-07 | Lógica pura, cada caso desde el estado que dice: (a) `sin_dato`, arranque sano; (b) `ok`, referencia mala 6 s y buena después; (c) `ok`, 2 s mala y 2 s buena alternando; (d) `falla`, lo mismo que (c); (e) `falla`, una lectura mala cada 14 s; (f) `falla`, 2 s sin lecturas y 20 s sin lecturas, con el resto bueno; (g) 0x4A caído e intermitente; (h) `casa_cerrada`=false; (i) desborde del reloj de ms; (j) `ok` y luego `falla`, con 2 de cada 3 lecturas perdidas; (k) `falla`, una lectura perdida cada 14 s | (a) `ok` a los 15 s (+0,3 s); (b) `falla` a la vez que el evento y `ok` a los 15 s (+0,3 s) de la última mala; (c) sigue en `ok`; (d) y (e) siguen en `falla`; (f) con 2 s la cuenta sigue; con 20 s pasa a `falla` a los 5 s y vuelve a `ok` 15 s después de la 3.ª entrega (+0,3 s); (g) `lector` como (b), (d) y (e); (h) e (i) igual que (b); (j) sigue en `ok` y, desde `falla`, sigue en `falla`; (k) sigue en `falla` | `ok` antes de 15 s seguidos; un movimiento de la válvula por `visibilidad` | host |
| FR-IO-08 | Lógica pura: la tarea de medidas deja de entregar en marcha y desde el arranque, con desborde del reloj de ms, con la casa cerrada y abierta; huecos de 4 s; una entrega cada 6 s, seca y mojada; vuelve; última lectura mojada; el nodo entero parado 60 s | Casa cerrada: cierre por V24 y los eventos una vez, entre 4,7 y 5,5 s; `abrir` responde `sondas_en_falla`; vuelve sola con la 3.ª entrega y sin reabrir. Casa abierta: eventos y la válvula quieta. Con mojada cada 6 s, la fuga cierra a la 4.ª. Última mojada: `fuga_activa` | Seguir con el último dato; una falla con huecos de menos de 5 s o con el nodo parado; eventos repetidos; reabrir sola | host |
| FR-IO-07, FR-PUB-01, FR-PUB-02 | La tarea del publicador sobre un MQTT falso: cada campo cambia por separado; un cambio sin red; reconexión sin cambios | Una publicación retenida, QoS 1, en ≤ 1 s; al reconectar sale antes que la cola de eventos | Repetirse sin cambio, salvo la repetición de FR-PUB-06; perder un cambio ocurrido sin red | host |
| FR-IO-07 | Fase 2, en OPERATIVO, `casa_cerrada`=false: el banco baja A3 a 2,5 V durante 6 s y la devuelve a 3,3 V | `visibilidad` con `vref`=`falla` a 5 s ± 1 s y `vref`=`ok` a 15 s ± 1 s de volver, una vez cada uno | `ok` antes de 14 s; `ok` repetido; movimiento de la válvula | bench |

## 13. Publicador MQTT y órdenes

Se heredan clima:FR-MQTT-01…09 (cliente, credenciales, LWT, reconexión, `status` con
diagnóstico). Prefijo `<sitio>/<zona>/<nodo>/` como en el piloto.

### 13.1 Tópicos

| Tópico | Dir. | Payload (ejemplo) | QoS | Retain |
|---|---|---|---|---|
| `valvula/state` | → | `{"estado":"cerrada","bloqueo_fuga":true,"bloqueo_consumo":false,"solo_en_persona":false,"cerrada_por":"fuga"\|"orden"\|"bateria"\|"ejercicio"\|"sondas"\|"consumo"\|"ninguno","t_cierre_ms":8200,"t_apertura_ms":8100,"ts":…}` | 1 | sí |
| `valvula/set` | ← | `{"accion":"cerrar"\|"abrir"\|"ejercicio"\|"posponer_ejercicio","motivo":"fuga_remota"\|"casa_cerrada"\|"llegada"\|"manual"}` | 1 | no |
| `bomba/state` | → | `{"permiso":"cortada","motivo":"seco","intentos_24h":1,"calibrada":true,"ts":…}` | 1 | sí |
| `bomba/set` | ← | `{"accion":"cortar"\|"permitir"\|"rearmar"}` | 1 | no |
| `fuga/<n>` (n = 1…8) | → | `{"estado":"seca"\|"mojada"\|"abierta"\|"corto"\|"indeterminada"\|"inactiva","ts":…}` | 1 | sí |
| `nivel` | → | `{"v":250,"u":"cm","pct":62.5,"valido":true,"ts":…}` | 0 | sí |
| `presion` | → | `{"v":46.4,"u":"psi","valido":true,"ts":…}` | 0 | sí |
| `corriente_bomba` | → | `{"v":4.1,"u":"A","ts":…}` | 0 | sí |
| `medidor` | → | `{"total_gal":12345.67,"caudal_gph":180,"pulsos":3261,"galones_por_pulso":1.0,"ts":…}` (§6.7) | 0 | sí |
| `medidor/set` | ← | `{"accion":"permitir_consumo","min":90}` (FR-MED-06) o `{"accion":"rearmar_consumo"}` (FR-MED-15) | 1 | no |
| `flotador` | → | `{"estado":"agua"\|"sin_agua","ts":…}` | 1 | sí |
| `red` | → | `{"estado":"presente"\|"ausente","ts":…}` | 1 | sí |
| `bateria` | → | `{"v":12.9,"u":"V","estado":"ok"\|"baja"\|"critica","ts":…}` | 1 | sí |
| `visibilidad` | → | `{"vref":"ok"\|"falla"\|"sin_dato","lector":"ok"\|"falla"\|"sin_dato","ciego":false,"ts":…}` (FR-IO-07) | 1 | sí |
| `evento` | → | `{"tipo":"fuga"\|"falla_valvula"\|"movimiento_manual"\|"falla_sonda"\|"falla_adc"\|"bomba_seco"\|"bomba_bloqueada"\|"ciclado_anormal"\|"bateria_baja"\|"bateria_critica"\|"orden_rechazada"\|"flotador_falla"\|"flotador_pegado"\|"falla_vref"\|"ciego"\|"casa_cerrada"\|"consumo_casa_cerrada"\|"medidor_falla"\|"sondas_config"\|"consumo_permitido"\|"consumo_anormal"\|"corte_config"\|"falla_nvs",…,"ts":…,"edad_s":…}` (`edad_s` solo en los eventos que salen de la cola, FR-PUB-04; `consumo_casa_cerrada` lleva además `"motivo":"hora"\|"diario"`, `"gal"` y `"ventana_min"`; `consumo_permitido` lleva `"hasta_min"` (FR-MED-10), §6.7; `consumo_anormal` y `corte_config`, FR-MED-11/19; `sondas_config` lleva `"inactivas"`, FR-CFG-A3; `falla_nvs` lleva `"motivo"`, FR-PER-04) | 1 | no |
| `config/set`, `config/state` | ←, → | §16 | 1 | no, sí |
| `status`, `cmd/ota` | →, ← | heredados (clima §9.3, §12) | 1 | sí, no |

`ts` como en el piloto (época Unix, o ausente si la hora no es válida).

**Tópico del hub.** `hub/frase` lo publica el hub (`diagnostico/`), no el nodo: FR-PUB-02 no lo incluye. Va bajo el mismo
prefijo, con QoS 1 y retenido: `{"id":1…13 o null,"causa":…,"frase":…,"episodio":<ms>,"t":<s>,"agua_abierta":false,"activas":{…},"tapadas":["…"],"declarada":false,"callada":false,"sonda_avisada":<ms>}`. `id` = null y
`frase` vacía cuando no hay ninguna causa; `agua_abierta` dice si la frase es la del agua que puede estar abierta (P50); `activas` es la memoria del hub para sus reinicios y HA no la usa; `tapadas`, los
textos de la lista de la tablet, vacía si la frase no es la 7 (P55) (FR-VIG-09).

**Avisos del hub (A-46).** El hub publica cada aviso de las reglas de lectura y de consumo en
`<base>/hub/aviso/<regla>` (retenido, QoS 1): `{"aviso","episodio","t","hora_confirmada","evidencia"}`; `episodio` va en
milisegundos y creciente, y el mismo número no es un aviso nuevo. Con `hora_confirmada`=false no se muestra `t` como hora
cierta. Cada minuto publica `<base>/hub/vivo` (retenido) con la hora y el estado de cada regla (`ok`, `falla`, `apagada`,
`espera_hora`) y del disco. Home Assistant publica `<base>/hub/nivel_invalido` (retenido, `{"v":bool}`) para la frase 9.

**Avisos de lectura (A-03).** Son avisos al propietario que salen de lo que el nodo ya publica; **no los
publica el nodo ni están en la lista de `tipo` del tópico `evento`**. Los nombres son los de
`diagnostico/historico_fallas.yaml` (campo `eventos`) y los de `ha/avisos_texto.yaml` (`avisos_lectura`).
Solo avisan: no mueven la válvula ni cambian el permiso de la bomba.

| Aviso | Lo calcula | Se calcula con (§13.1) | Condición | Requisito |
|---|---|---|---|---|
| `nivel_invalido` | HA | `nivel`, campo `valido` | dos publicaciones seguidas con `valido`=false (60 s de separación, FR-PUB-03) | FR-VIG-07 |
| `presion_invalida` | HA | `presion`, campo `valido` | dos publicaciones seguidas con `valido`=false | FR-VIG-07 |
| `nivel_atascado` | hub (Pi), `diagnostico/motor.py`, regla `atascada` | `nivel` (`v`) y `medidor` (`total_gal`) | el nivel válido cambia ≤ 2 cm en 24 h y el medidor cuenta ≥ 50 gal de **entrada** a la cisterna (§6.7), contando solo los tramos con `casa_cerrada`=true o con el permiso de la bomba `cortada` (campo `permiso` de `bomba/state`) y **fuera de un periodo permitido de consumo** (evento `consumo_permitido`, FR-MED-10) | FR-VIG-08 |
| `nivel_deriva` | hub (Pi), `diagnostico/motor.py`, regla `deriva` | `nivel` (`v`) y `medidor` (`total_gal`) | el nivel baja ≥ 0,5 cm por cada 24 h sin entrada en el medidor, todas las semanas de los últimos 14 días (ventana móvil); un llenado a mitad no lo quita (la regla `deriva` salta ese tramo); cuenta solo los tramos sin consumo de la casa (como `nivel_atascado`: `casa_cerrada`=true o bomba `cortada`, fuera de un periodo permitido) y exige ≥ 24 h así por semana | FR-VIG-08 |
| `nivel_baja_sin_causa` | hub (Pi), `diagnostico/avisos_consumo_hub.py` | `nivel` (`v`), `casa_cerrada`, los eventos `consumo_permitido` y `consumo_anormal` | con la casa cerrada y fuera de un periodo permitido, el nivel válido baja ≥ 5 cm en 2 h (medianas de 60 s, dos seguidas); si el nodo ya publicó `consumo_anormal` en esas 2 h, no sale (lo dice HA); si el nivel sigue bajando cuando ese evento ya tiene más de 2 h, sale; mientras siga bajando, recordatorio cada 24 h. El recordatorio se decide con la ventana de 2 h: puede salir hasta unas 2 h después de que la bajada pare, y se atrasa con un riego anunciado, un hueco del nivel o un `consumo_anormal`. **Orden inverso:** si el hub avisa primero y el nodo publica `consumo_anormal` después, salen los dos avisos. **Lo que no ve:** una bajada lenta, de menos de 5 cm en 2 h (p. ej. 2 cm por hora, aunque dure días); lo que baja dentro de un hueco de más de 2 h sin lecturas del nivel; y una fuga pequeña que la boya repone, porque el nivel no baja (esa la ve el medidor: `consumo_casa_cerrada`). **Condición para encenderlo:** medir antes en la casa el ruido real del nivel (como H9 de `testing/condiciones-instalar-agua.md` para `nivel_deriva`), porque un oleaje de ±3 cm o un pico de 3 min pueden dar un aviso falso | FR-VIG-11 |
| `consumo_nocturno` | hub (Pi), `diagnostico/avisos_consumo_hub.py` | `medidor` (`total_gal`), `casa_cerrada`, los eventos `consumo_permitido` y `consumo_anormal` | con la casa abierta, entre las 00:00 y las 05:00 (hora de RD), el medidor sube durante más de 60 min sin un hueco mayor de 15 min, sin contar periodos permitidos; una vez por noche; si el nodo ya publicó `consumo_anormal` en ese rato, no sale; si el hub avisa primero y el nodo después, salen los dos. Un cero suelto del contador no cuenta como entrada. **Lo que no ve:** una entrada con huecos de más de 15 min entre subidas del medidor, ni la que no llega a 60 min seguidos. **Límite conocido:** el medidor cuenta lo que entra a la cisterna (§6.7), así que un relleno normal de la boya que sigue más de una hora después de medianoche (cena y baños tarde) también lo dispara; se ajusta en el mes de ajuste con datos reales | FR-VIG-12 |

### 13.2 Requisitos

- **FR-PUB-01** [Must] [user] (P8): cada cambio de estado de válvula, bomba, sondas,
  flotador, red, batería y `visibilidad` deberá publicarse en ≤ 1 s mientras el nodo esté en OPERATIVO.
- **FR-PUB-02** [Must] [derived]: al entrar en OPERATIVO, el nodo deberá publicar todos
  los tópicos con retain de §13.1 con el estado actual.
- **FR-PUB-06** [Must] [derived] (P51): en OPERATIVO, el valor que el broker tiene retenido de cada tópico de **estado** de §13.1
  (retenido con QoS 1, también `config/state`; menos `status`, que sale cada 60 s) deberá ser el estado vigente del nodo a más tardar **5 s** después de que
  el broker confirme lo que estaba pendiente. (a) Si la publicación de un cambio no se acepta (sin memoria), el nodo no la da por
  hecha y la reintenta. (b) Si un tópico se publica con otro mensaje suyo todavía sin confirmar, el nodo repite **una vez** el
  estado vigente de ese tópico cuando no quede nada pendiente; vale también para lo pendiente de antes de una reconexión y para una
  publicación que dio error pero quedó en la cola del cliente. (c) Si el cliente descarta un mensaje sin confirmar, el nodo vuelve a
  publicar el estado vigente. Los eventos no se repiten por esta regla.
- **FR-PUB-03** [Must] [user] (P8): las medidas deberán publicarse cada 60 s.
- **FR-PUB-04** [Must] [user] H-93 (P23): un evento crítico (`fuga`, `falla_valvula`,
  `movimiento_manual`, `falla_sonda`, `falla_adc`, `falla_vref`, `bomba_seco`,
  `bomba_bloqueada`, `ciclado_anormal`, `bateria_baja`, `bateria_critica`,
  `flotador_falla`, `flotador_pegado`, `consumo_casa_cerrada`, `consumo_anormal`, `falla_nvs`, `ciego`) generado fuera de OPERATIVO deberá guardarse en una cola en RAM y
  publicarse al entrar en OPERATIVO, después de los tópicos de FR-PUB-02, en el orden en
  que ocurrió, con `edad_s` (segundos del reloj monótono desde que ocurrió) y con `ts` solo
  si la hora era válida al ocurrir. La cola no sobrevive a un reinicio: tras un reinicio,
  lo que se pierde lo reconstruyen los estados con retain y FR-PER-03.
- **FR-PUB-05** [Must] [derived] H-93 (P23): con la cola llena, contando el evento que llega, el nodo deberá
  descartar primero una repetición (un evento que no sea `fuga`, con el mismo tipo y los mismos campos que otro más
  antiguo; si hay varias, la más antigua), de modo que quede la primera vez de cada uno con su hora; sin repetidos, el
  evento más antiguo que no sea `fuga` (si todos son `fuga`, el `fuga` más antiguo). Y deberá
  publicar el número de
  descartados en `status` como `eventos_perdidos`. Ese número incluye los eventos que no quepan en el paso de la protección al publicador.
- **FR-ORD-01** [Must] [user] regla de confirmación: cada orden de válvula o bomba deberá
  responderse con su `…/state` final o con un evento `orden_rechazada` que incluya el
  motivo (`fuga_activa`, `sin_agua`, `nivel_bajo`, `ocupado`, `payload`, `accion`,
  `sondas_en_falla` (V25, H-93), `bateria_critica` (V26), `bloqueada` (B14), `estado` (V28, FR-EJE-04, FR-MED-15), `consumo` (V36, B19, FR-MED-15)).
- **FR-ORD-02** [Must] [derived] (P15): un payload > 256 bytes, JSON no válido, una
  acción desconocida o un campo de tipo incorrecto deberán rechazarse con
  `orden_rechazada` (`payload` o `accion`), sin efecto y sin reinicio.
- **FR-ORD-03** [Must] [derived]: los mensajes con retain recibidos en `valvula/set`,
  `bomba/set`, `medidor/set` y `config/set` deberán ignorarse.
- **FR-ORD-04** [Must] [user] D4: la orden `cerrar` con `motivo`=`fuga_remota` deberá
  ejecutar V05 con `cerrada_por`=`orden` y no deberá poner `bloqueo_fuga` en 1.
- **FR-ORD-05** [Must] [user] (S1-01, 2026-11-28): las órdenes que relajan o configuran
  (`config/set` con un valor válido de §19, `valvula/set` `abrir` y `ejercicio`, y `bomba/set`
  `permitir` y `rearmar`, y `rearmar_consumo`) comparten un límite: como máximo una admitida cada 10 s y 30 en
  cualquier hora móvil. Una que lo exceda deberá rechazarse con `orden_rechazada` (`ocupado`),
  sin efecto y sin escribir en NVS, y no cuenta para el límite. `cerrar`, `cortar`,
  `posponer_ejercicio` y `permitir_consumo` no tienen límite.
- **FR-ORD-06** [Must] [user] (S1-02, 2026-11-28): un `permitir` que llegue menos de 60 s
  después del último `cortar` recibido deberá rechazarse con `orden_rechazada` (`ocupado`).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-PUB-01 | Suscriptor a `#`; cambiar cada entrada en el banco | Cada `…/state` ≤ 1 s | Retraso o ausencia | bench |
| FR-PUB-06 | La tarea del publicador sobre un MQTT falso con confirmaciones, reenvíos, rechazos y descartes: (a) red sana; (b) dos cambios del mismo tópico sin confirmar el primero, que se reenvía después del segundo; (c) un cambio en dos tópicos a la vez; (d) la publicación se rechaza 1 y 20 veces; (e) un mensaje se descarta; (f) cae el Wi-Fi con mensajes pendientes, y el cliente los borra; (g) cae solo el broker, y el cliente los conserva y los reenvía después de lo nuevo; (h) lo mismo que (b) con `config/state` | (a) y (c) ninguna repetición; (b) el último retenido es el estado vigente en ≤ 5 s y con una sola repetición; (d) y (e) el estado llega; (f), (g) y (h) el último retenido es el vigente en ≤ 5 s desde que el broker confirma lo pendiente, o desde OPERATIVO si se borró | Un retenido viejo; una repetición sin fin; un evento repetido por esta regla | host |
| FR-PUB-06 | Fase 2, en OPERATIVO: el banco congela el broker 8 s y en ese rato cambian dos veces `visibilidad` y una sonda | Al soltarlo, cada retenido es el estado vigente en ≤ 5 s | Un retenido viejo; reinicio del nodo | bench |
| FR-PUB-02 | Reiniciar el broker | Todos los tópicos retain reaparecen tras reconectar | Faltan tópicos | bench |
| FR-PUB-03 | 5 min en OPERATIVO | 5 ± 1 publicaciones de cada medida | Otro número | bench |
| FR-PUB-04 | Suscriptor a `#`; broker apagado; el banco moja la sonda 3 y abre el lazo 6 (6 s); a los 3 min, broker encendido | `evento` `fuga` y luego `falla_sonda`, en ese orden, después de los tópicos con retain y en ≤ 75 s desde que vuelve el broker (clima:FR-CON-04); `edad_s` ≈ el tiempo transcurrido ± 5 s | Un evento ausente, duplicado o fuera de orden | bench |
| FR-PUB-04 | Lógica pura de la cola: llenado, orden, `edad_s` | Orden de llegada; `edad_s` correcta | Pérdida con la cola sin llenar | host |
| FR-PUB-05 | Lógica pura: 40 eventos con 2 `fuga` entre ellos y la cola de 32 | Los 2 `fuga` se conservan; `eventos_perdidos` = 8 | Un `fuga` descartado; contador distinto | host |
| FR-ORD-01 | Cada orden en cada estado relevante | Estado final o rechazo con motivo | Silencio | bench |
| FR-ORD-02 | 300 bytes, `{`, `{"accion":"x"}`, `{"accion":5}` | `orden_rechazada`; sin movimiento; `uptime` sigue creciendo | Reinicio; movimiento | bench |
| FR-ORD-03 | Publicar `abrir` con retain y reconectar | Sin efecto | Apertura | bench |
| FR-ORD-03 | Publicar con retain `medidor/set` (`permitir_consumo`) y `config/set` (`casa_cerrada`=false); reconectar | Sin efecto; `config/state` sin cambio | Consumo permitido; `casa_cerrada` cambiado | bench |
| FR-ORD-04 | Orden `fuga_remota` | CERRADA, `bloqueo_fuga`=false | `bloqueo_fuga`=true | bench |
| FR-ORD-05 | Lógica pura con reloj simulado: 6 h de ataque, un mensaje cada 100 ms rotando `config/set` (`zumbador_activo` true/false), `abrir`, `cerrar`, `ejercicio`, `permitir`, `cortar` y `rearmar`; contar las escrituras de NVS (FR-PER-01 y `config/set`) | ≤ 62 escrituras en cada hora; la misma secuencia sin el límite pasa de 1000 | Más de 62 escrituras en una hora | host |
| FR-ORD-05 | Dos `config/set` válidos con 5 s entre ellos; después, ciclos `abrir` → `cerrar`, un `abrir` cada 25 s, hasta el primer `abrir` rechazado | El 2.º `config/set` rechazado (`ocupado`) y `config/state` con el 1.º; rechazado (`ocupado`) el `abrir` que excede las 30 órdenes admitidas en la hora, contando el 1.º `config/set` y cualquier otra orden limitada admitida (sin otras, el 30.º `abrir`); cada `cerrar` ejecutado | Un cambio aplicado con el límite excedido; un `cerrar` rechazado | bench |
| FR-ORD-06 | `cortar`; a los 30 s, `permitir`; a los 61 s, `permitir` otra vez | El 1.º `permitir` rechazado (`ocupado`); el 2.º ejecutado | Relé permitido antes de 60 s | host + bench |

### 13.3 Caídas sin reinicio en `status` (G2)

Hasta 0.8.19, una caída de la red o del broker que no terminaba en reinicio no dejaba rastro
en el nodo: HA solo veía el `offline` del LWT, que llega hasta 100 s tarde o nunca si la
caída es corta. Desde 0.8.20 el `status` lleva tres campos más, con los mismos nombres y el
mismo criterio que clima:FR-MQTT-10/11 (clima 0.9.14) y seguridad FR-RED-S1…S4 (0.7.6).
Heredados de clima (P44): FR-CAI-A1…A4 son equivalentes de clima:FR-MQTT-10/11 (0.9.14); las únicas diferencias son nombres (FR-CON-A1/A2 por FR-CON-08/T27) y `eventos_perdidos`, antes de estos campos. Van al final, después de los campos que ya tenía (los de clima §9.3 y `eventos_perdidos`,
FR-PUB-05), y no cambian el nombre, el tipo ni el orden de esos. «Red» aquí es la red Wi-Fi/IP,
no la red eléctrica del tópico `red` (§7). Ejemplo del final de un `status`:

```json
 "caidas_red":2,"caidas_broker":1,
 "ultima_caida":{"tipo":"red","inicio":1796515200,"inicio_uptime_s":3100,"duracion_s":42}}
```

| Campo | Tipo | Valores |
|---|---|---|
| `caidas_red` | entero ≥ 0 | Caídas de la red Wi-Fi/IP desde el arranque (FR-CAI-A2) |
| `caidas_broker` | entero ≥ 0 | Caídas del broker desde el arranque (FR-CAI-A2) |
| `ultima_caida` | objeto o `null` | `null` hasta que termina la primera caída desde el arranque; después, la última caída terminada: `tipo` (`red` o `broker`), `inicio` (segundos Unix UTC, o `null` sin hora válida), `inicio_uptime_s` y `duracion_s` (enteros, FR-CAI-A4) |

- **FR-CAI-A1** [Must] [user] (G2, decisión del propietario 2026-12-05): cada `status` del
  nodo (clima:FR-MQTT-08, al conectar y en cada ciclo) deberá llevar los campos
  `caidas_red`, `caidas_broker` y `ultima_caida` de la tabla, con esos tipos, al final.
- **FR-CAI-A2** [Must] [user] (G2, 2026-12-05): una **caída** empieza cuando el nodo sale
  de OPERATIVO o de OTA_DESCARGA por una pérdida que él no provocó, y termina en la
  siguiente entrada a OPERATIVO (T11). Es **de red** si sale por `wifi_down` (incluidos los
  casos de FR-CON-A1): T16, o T22 por `wifi_down`. Es **del broker** si sale por `mqtt_down`:
  T15, o T22 por `mqtt_down`. Cada caída suma 1 al contador de su tipo, y solo a ese, en el
  momento en que empieza. No suman: lo que pasa dentro de una caída ya empezada (T09, T12,
  T14 y la reasociación de FR-CON-A2), los intentos antes de la primera OPERATIVO desde el
  arranque, la prueba de unión del portal (T06), la vuelta al portal (FR-LOC-06), el
  reinicio de T19 ni ningún otro reinicio.
- **FR-CAI-A3** [Must] [user] (G2, 2026-12-05): `caidas_red` y `caidas_broker` deberán valer
  0 y `ultima_caida` `null` solo después de un arranque, sea cual sea su causa; sin un
  reinicio, ningún contador deberá bajar ni volver a 0 (tampoco al reconectar), y al llegar a
  2³² − 1 se queda ahí. Los contadores viven en RAM y no se guardan en NVS: lo que se pierde en
  un reinicio lo dicen `reset` y `uptime_s`.
- **FR-CAI-A4** [Must] [user] (G2, 2026-12-05): al terminar una caída (T11), `ultima_caida`
  deberá pasar a esa caída: `tipo` = `red` o `broker`; `inicio_uptime_s` = el `uptime_s` al
  empezar; `duracion_s` = segundos enteros (por truncamiento) del reloj monótono entre el
  inicio y la T11 (FR-TIME-A4); e `inicio` = hora de publicación − (`uptime_s` actual −
  `inicio_uptime_s`) si la hora es válida al publicar (clima:FR-TIME-02), o `null` si no lo
  es. El `status` que publica esa T11 deberá llevar ya los contadores y `ultima_caida` de esa
  caída. Ningún `inicio` deberá ser anterior a la fecha de build (clima:FR-TIME-03).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-CAI-A1…A4 | Núcleo de caídas (lógica pura) con reloj monótono simulado: arranque; T09 ×2; T08; T14; T08; T11 a los 10 s (primera OPERATIVO); T16 a los 100 s, T09 ×3, T08, T14, la reasociación de FR-CON-A2, T08 y T11 a los 190 s; T15 a los 300 s, T12 ×2 y T11 a los 345 s; T17, T22 por `mqtt_down` a los 400 s y T11 a los 410 s; T17 y T19. Se repite con la hora válida (reloj de pared = 1 800 000 000 en el uptime 345) y sin hora; aparte, `caidas_red` cargado en 2³² − 1 y una caída de red más | `caidas_red` = 1 y `caidas_broker` = 2; tras la T11 de los 190 s, `ultima_caida` `red`, 100, 90; tras la de los 345 s, `broker`, 300, 45, con `inicio` 1 799 999 955 (con hora) o `null` (sin hora); al final, `broker` 400/10; antes de la primera caída, `null`; el `status` serializado con los campos de antes en su orden y los 3 nuevos al final; el cargado se queda en 2³² − 1; un arranque nuevo da 0, 0 y `null` | Sumar un T09 previo, un T12, un T14 de dentro, la reasociación o el T19; contar una caída en los dos contadores; un contador que baja sin arranque; `duracion_s` contado desde T14; `inicio` con hora inválida | host |
| FR-CAI-A1, FR-CAI-A2, FR-CAI-A4 | Banco sin salida a Internet (sin hora); nodo en OPERATIVO 5 min; suscriptor a `status`; apagar el AP del banco 90 s y encenderlo; a los 3 min, parar el broker 60 s y arrancarlo | Primer `status` tras la vuelta del AP: `caidas_red` = 1, `caidas_broker` = 0, `ultima_caida` `red` con `inicio` = `null` y `duracion_s` ≥ 60 y ≤ (tiempo del banco entre el apagado y ese `status`) + 2; tras la vuelta del broker: `caidas_broker` = 1, `caidas_red` sigue en 1, `ultima_caida` `broker` con `duracion_s` ≥ 58 y ≤ (tiempo del banco entre la parada y ese `status`) + 2; los `status` de cada ciclo entre medias, con los mismos valores | Contador sin subir o que sube 2 veces por un corte; `ultima_caida` del tipo equivocado; un `status` sin los campos; un reinicio | bench |
| FR-CAI-A2, FR-CAI-A4 | Igual, con el AP del banco con salida a Internet (hora válida) y el suscriptor sincronizado por NTP; AP apagado 120 s; broker parado 120 s | `ultima_caida.tipo` `red` y luego `broker`; `duracion_s` entre 110 y 210 (red) y entre 110 y 195 (broker); \|`inicio` − instante del corte en el suscriptor\| ≤ 15 s | `ultima_caida` = `null` tras un corte; `tipo` cambiado; `inicio` anterior a la fecha de build | bench⁺ |
| FR-CAI-A3 | Tras la fila bench, comando serie `reiniciar` de la imagen de banco (clima E13); después, apagar el AP del banco 30 s | Primer `status` tras el reinicio: 0, 0 y `null` con `reset` = `sw`; tras el corte, `caidas_red` = 1 | Contadores que siguen del arranque anterior; contadores en 0 sin reinicio | bench |
| FR-CAI-A1, FR-CAI-A2, FR-CAI-A4 | Villa, puesta en marcha: desenchufar 2 min el AP que da cobertura al nodo y volver a enchufarlo; luego reiniciar el broker de la Pi | En HA: `caidas_red` + 1 con `ultima_caida` `red` de 1–2 min y con `inicio` (hora válida); después `caidas_broker` + 1 | HA sin los campos; caída sin contar | field |

## 14. Discovery de Home Assistant

Se heredan clima:FR-HA-01…03 (esquema y tópicos de Discovery). Las entidades de este nodo son:
`valve` (válvula: estados `open`/`closed`/`opening`/`closing`), `switch` (permiso de
la bomba), `binary_sensor` × 8 (fugas, `device_class: moisture`), `binary_sensor`
(flotador, red), `sensor` (nivel cm y %, presión, corriente, Vbat, y el estado de la
batería `ok`/`baja`/`critica` de P5 con `device_class: enum`, ambos del tópico `bateria`),
`sensor` del medidor testigo (§6.7: total en gal, unidad `gal`, con
`state_class: total_increasing` y sin `device_class` (con `water` HA métrico lo convertiría de unidad, P-07); caudal en gal/h, también sin `device_class`), `button` (rearmar bomba, ejercicio) y `event` (§13.1; los avisos `bateria_baja` y
`bateria_critica` de FR-ENE-03). No se anuncia un % de batería: con LiFePO4 la tensión
no da un % fiable [user, 2026-11-15].

- **FR-HA-A1** [Must] [derived]: cada entidad de la lista deberá anunciarse con un
  `unique_id` que incluya el identificador de §18.
- **FR-HA-A2** [Must] [user, 2026-12-03]: cada entidad deberá anunciarse con
  `default_entity_id` = `<componente>.agua_<objeto>`, sin el identificador de §18 ni el sitio
  ni la zona, para que las vistas de `ha/` usen los mismos IDs en cualquier instalación (un
  solo nodo de agua por casa).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-HA-A1 | HA del banco; arranque del nodo | Todas las entidades listadas aparecen, sin duplicados tras 3 reinicios | Entidad ausente o duplicada | bench |
| FR-HA-A2 | Generador de Discovery con un nodo, sitio y zona cualesquiera | Cada configuración lleva `"default_entity_id":"<componente>.agua_<objeto>"` y cabe en el búfer del firmware | El identificador, el sitio o la zona dentro del `default_entity_id` | host |

## 15. Portal cautivo — heredado

Se hereda **clima §11** completo: clima:FR-POR-01…10, incluido FR-POR-08 (10 min y ESPERA,
H-82). Los campos son los heredados más los del nodo de §19 (interfaz `portal`). Los
parámetros de §16 (interfaz `mqtt`) no aparecen en el portal.

- **FR-POR-A1** [Must] [user] (G6, decisión del propietario 2026-12-05): el portal deberá
  ofrecer el campo opcional `sntp_host` (§19), que puede ir vacío. Un valor no vacío deberá
  validarse con la misma regla que `mqtt_host` (1–63 caracteres `[A-Za-z0-9.-]`, nombre de host
  o IPv4 decimal); un valor inválido deberá rechazarse como en clima:FR-POR-04, con el campo
  nombrado y sin escribir en la NVS. `sntp_host` es una cadena más de clima:C-CFG-01: vacía de
  fábrica, nunca un valor de una casa ni del banco en Kconfig, `sdkconfig*.defaults` ni el
  código. No se cambia por `config/set` (FR-CFG-A4). Entra en la próxima auditoría del portal
  (S1).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-POR-A1 | Validador del portal con `sntp_host` vacío, `ntp.example`, `192.0.2.10`, 63 y 64 caracteres, con `_`, con un espacio y con una IPv4 mala (`192.0.2.300`) | Vacío, `ntp.example`, `192.0.2.10` y 63 caracteres aceptados; los otros cuatro rechazados con el campo nombrado | Guardar un valor inválido; rechazar el vacío | host |
| FR-POR-A1 | Banco: aprovisionar por el portal con `sntp_host` = `192.0.2.300`; después con `sntp_host` vacío | El 1.º rechazado con el campo nombrado y ninguna `nvs: config escrita`; el 2.º aceptado; el formulario lo muestra vacío | Escribir en la NVS con el valor inválido | bench |

## 16. Configuración por MQTT (D17)

- **FR-CFG-A1** [Must] [user] D17: un mensaje en `config/set` con
  `{"param":"<nombre>","v":<valor>}` deberá aceptarse solo si el nombre está en §19 con
  interfaz `mqtt` y el valor está dentro de su rango; si se acepta, se guarda en NVS y se
  publica `config/state` completo en ≤ 1 s.
- **FR-CFG-A2** [Must] [user] D17: un valor fuera de rango o un parámetro desconocido
  deberá rechazarse con `orden_rechazada` sin modificar la NVS.
- **FR-CFG-A3** [Must] [user] D17, G-01 [user, 2026-11-28]: `sonda_activa[1..8]` solo
  deberá cambiarse por el portal (§15); un `config/set` con ese nombre deberá rechazarse
  como en FR-CFG-A4. El portal deberá rechazar `sonda_activa[n]`=false mientras la sonda n
  esté en `mojada`. Tras cada guardado del portal, al llegar a OPERATIVO, el nodo deberá
  publicar una vez el evento `{"tipo":"sondas_config","inactivas":[<n>,…]}` (lista vacía si
  todas están activas), que produce el aviso de FR-VIG-03.
- **FR-CFG-A4** [Must] [derived] D17: ningún parámetro del portal (§19, interfaz
  `portal`) deberá poder cambiarse por `config/set`.
- **FR-CFG-A5** [Must] [user] (condición del riesgo de P22, 2026-11-21): cada `config/set`
  aceptado que **cambie** el valor de `casa_cerrada` deberá publicar en ≤ 1 s el evento
  `{"tipo":"casa_cerrada","v":<nuevo>,"antes":<anterior>,…}`, además de `config/state`. Un
  `config/set` con el mismo valor no es un cambio y no publica el evento. Las escenas de HA
  cambian el parámetro por `config/set`, así que el evento sale igual venga de donde venga.
  Fuera de OPERATIVO no hay `config/set`, así que el evento no pasa por la cola de FR-PUB-04.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-CFG-A1 | `t_seco_s`=15 | `config/state` con 15; persiste tras reinicio | Sin persistir | bench |
| FR-CFG-A2 | `t_seco_s`=0, =9999; `xyz`=1 | Rechazo; NVS sin cambios | Valor aplicado | host + bench |
| FR-CFG-A3 | Sonda 3 mojada; desactivarla en el portal | El portal rechaza el envío; NVS sin cambios | Desactivada | bench |
| FR-CFG-A3 | Todas secas; `config/set` con `sonda_activa[1]`=false | Rechazo; la sonda sigue activa | Desactivada | bench |
| FR-CFG-A3 | Portal con las sondas 7 y 8 inactivas; aprovisionar; suscriptor a `#` | Un evento `sondas_config` con `inactivas`=[7,8] al llegar a OPERATIVO | Sin evento; evento repetido sin un guardado nuevo | bench |
| FR-CFG-A4 | `mqtt_host`, `wifi_ssid`, `i_marcha_a`, `i_seco_a`, `rango_transductor_cm`, `altura_util_cm` por `config/set` | Rechazo | Cambio | bench |
| FR-CFG-A5 | Suscriptor a `#`; `casa_cerrada`: true → false, false → false, false → true por `config/set` | Un evento `casa_cerrada` en ≤ 1 s en el 1.º y el 3.º (`v` y `antes` correctos), ninguno en el 2.º; `config/state` en los tres | Cambio sin evento; evento sin cambio | bench |

---

# Parte C — Fundación (L0)

## 17. Wi-Fi, SNTP, MQTT, HTTPS OTA, NVS, I²C, ADC y watchdog — heredados

Se heredan clima §13–§15: clima:FR-TIME-02…06 (clima:FR-TIME-01 lo sustituye FR-TIME-A1,
§17.1, desde 0.8.20), NFR-WDT-01 y la configuración de Wi-Fi WPA2 con PMF (clima:FR-CON-07).

- **NFR-WDT-A1** [Must] [derived]: la tarea de protección deberá estar suscrita al TWDT; su bloqueo deberá
  provocar un reinicio, del que se vuelve según FR-PER-02. Si la tarea de medidas lleva **5 s** sin dar una vuelta (P54), la de protección
  deberá dejar de alimentar el TWDT mientras el motor esté parado, y volver a alimentarlo si el motor arranca o las medidas vuelven.
  Tras **3** reinicios seguidos por esa causa deberá esperar **10 min** de cuelgue con `casa_cerrada`=true o **2 min** con false (el valor vigente, también si cambia durante la espera) [user, 2026-12-22], en vez de 5 s, antes de dejar de alimentarlo; **60 s** seguidos sin cuelgue, o un reinicio por otra causa, borran la cuenta.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| NFR-WDT-A1 | La tarea de medidas real sobre un bus falso, bien y trabado, 3 ciclos | Una vuelta contada por ciclo | Un ciclo sin contar | host |
| NFR-WDT-A1 | La tarea de protección real con una válvula y un watchdog falsos: las medidas se cuelgan con la casa cerrada, carreras de 3 a 115 s dentro de `t_carrera_max_s` | Cierra entero; el reinicio llega 30 s después de parar el motor; al volver, CERRADA por `sondas` | Reinicio con el motor en marcha; DESCONOCIDA tras el reinicio | host |
| NFR-WDT-A1 | Igual, colgada en cada arranque: con la válvula trabada, 4 h; con la casa abierta, 8 arranques | `falla_valvula` en cada arranque; 3 reinicios rápidos y después uno cada 10 min, con el motor < 11,2 % del tiempo; con la casa abierta, cada 2 min y sin mover el motor | El motor sin límite; un arranque sin `falla_valvula`; dejar de reiniciarse | host |
| NFR-WDT-A1 | Imagen de banco con comando que bloquea la tarea de protección | Reinicio con `reset=task_wdt`; bloqueos restaurados | Nodo colgado sin reinicio | bench |

### 17.1 Hora (G6)

Con solo `pool.ntp.org` (clima:FR-TIME-01), un nodo sin internet no tiene hora después de un
reinicio y sus `ts` salen nulos. En la casa la hora la da la Pi del broker (C-CAJ-01 del FSD
del tablero: RTC con batería y servidor NTP de la LAN), así que el nodo la pide primero ahí, y
a `pool.ntp.org` solo de respaldo. La dirección de la Pi no va en el firmware (D25): sale de la
configuración del nodo (§19). Es el mismo diseño que clima:FR-TIME-07/08 (clima 0.9.14), y por P44 FR-TIME-A1/A2 se heredan de clima (equivalentes de clima:FR-TIME-01/07/08, sin diferencia de fondo; FR-TIME-A3/A4/A5 son propios de agua) y
seguridad FR-TIME-S1…S4 (0.7.6), escrito aquí porque la herencia sigue en clima 0.9.9. Lo
propio de agua es que la protección (fugas, válvula y bomba) no dependa de la hora ni de sus
saltos (FR-TIME-A3, FR-TIME-A4) y cómo se comporta el ejercicio (FR-TIME-A5).

- **FR-TIME-A1** [Must] [user] (G6, decisión del propietario 2026-12-05; sustituye a
  clima:FR-TIME-01 en este nodo): tras cada `wifi_up` (T08), el nodo deberá sincronizar el
  reloj por SNTP. El servidor **principal** deberá ser `sntp_host` (§19) si no está vacío y,
  si lo está (de fábrica), `mqtt_host`: la Pi del broker, que en la casa es también el
  servidor de hora. El **respaldo** deberá ser `pool.ntp.org`, el único servidor compilado en
  el firmware; ninguna dirección de una casa ni del banco deberá ir compilada. Con el principal
  alcanzable, hora válida en ≤ **30 s** desde `wifi_up`; si solo contesta el respaldo, en
  ≤ **75 s**. clima:FR-TIME-02…06 siguen igual, con estos servidores.
- **FR-TIME-A2** [Must] [user] (G6, 2026-12-05): cada intento de sincronización deberá ir a un
  solo servidor. El primero tras `wifi_up` y el primero de cada resincronización van al
  principal; tras un intento fallido (30 s sin respuesta, clima:FR-TIME-04), el siguiente va
  al otro servidor, y así alternando hasta sincronizar. La línea `sntp: inicio <srv>` (clima
  E6) nombra el servidor de cada petición. Si no contesta ninguno, el nodo deberá seguir
  alternando sin parar (≤ 15 s entre peticiones, clima:FR-TIME-06).
- **FR-TIME-A3** [Must] [user] (G6, 2026-12-05): sin hora válida (no sincronizó desde el
  arranque o ningún servidor responde), el nodo deberá seguir igual: proteger (§5–§9), medir,
  publicar y encolar con los mismos plazos que con hora, con `ts` nulo (clima:FR-TIME-03) y
  `edad_s` en los eventos de la cola (FR-PUB-04). La falta de hora no deberá reiniciar el
  nodo, cambiar su estado de conectividad, ni retrasar, suprimir o cambiar ningún evento ni
  ningún estado de la válvula o de la bomba; se ve solo en `hora_valida` del `status`. La única
  función que espera la hora es el ejercicio (FR-EJE-01, FR-TIME-A5).
- **FR-TIME-A4** [Must] [derived] (G6, 2026-12-05): todos los plazos del nodo deberán medirse
  con el reloj monótono, nunca con la hora: en especial los de fugas y válvula (el muestreo de
  250 ms y la confirmación de FR-FUG-01, los ≤ 500 ms de FR-FUG-02, `t_carrera_max_s` de
  FR-VAL-04 y los ≤ 100 ms de FR-VAL-05), y también los de la bomba (`t_seco_s`,
  `t_rearme_min`, los cortes de las últimas 24 h y los 10 min de P20), de la batería
  (FR-ENE-04/05), del medidor (`consumo_ventana_min`, el periodo permitido de `medidor/set` con
  `consumo_margen_min`, las 24 h de FR-MED-09, los 60 s de FR-MED-03 y los plazos de §6.8), del ciclado
  (`ciclado_ventana_min`), del zumbador (`zumbador_min`), de las órdenes (los 10 s, la hora
  móvil y los 60 s de FR-ORD-05/06), de la conectividad (FR-CON-A1/A2), `edad_s` de la cola,
  `duracion_s` de §13.3 y la cuenta de `ejercicio_dias`. Un salto de la hora (la primera
  sincronización, una resincronización o el cambio entre el principal y el respaldo, hacia
  delante o hacia atrás) no deberá adelantar, retrasar, repetir ni suprimir ningún evento ni
  ninguna transición de §5.3 o §6.2.
- **FR-TIME-A5** [Must] [derived] (G6, 2026-12-05; P35 aceptado 2026-12-05): el ejercicio
  (FR-EJE-01) es lo único del nodo que usa la hora del día. `ejercicio_dias` deberá contarse
  con el reloj monótono (FR-TIME-A4) desde el último movimiento completo o, si no lo hubo desde
  el arranque, desde el arranque. Un salto de la hora no deberá repetir el ejercicio ni
  dispararlo antes de cumplir `ejercicio_dias` en el reloj monótono. Si un salto se salta toda
  la hora `ejercicio_hora`, el ejercicio queda para esa hora del día siguiente (P35).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-TIME-A1 | Función pura que elige los servidores: (`sntp_host` vacío, `mqtt_host` = `broker.example`); (`ntp.example`, `broker.example`); (`192.0.2.10`, `broker.example`) | Principal `broker.example`, `ntp.example` y `192.0.2.10`; respaldo siempre `pool.ntp.org` | Principal vacío; el respaldo como principal con `mqtt_host` puesto | host |
| FR-TIME-A1 | Revisión del código, Kconfig y `sdkconfig*.defaults` (con clima:C-CFG-01) | El único servidor compilado es `pool.ntp.org`; el principal se lee de la NVS | Un nombre o una IP de una casa o del banco compilados como servidor | other (revisión + CI) |
| FR-TIME-A1 | Banco con servidor NTP en la red de su AP (`bench-ntp-lan`, CR-TB-33) y sin salida a Internet; `sntp_host` vacío; reinicio | `sntp: inicio <mqtt_host>` y `sntp: sincronizado` en ≤ 30 s desde `wifi_up`; `hora_valida` = true | Ninguna petición al principal; `ts` nulo pasado el plazo | bench (bloqueada hasta CR-TB-33) |
| FR-TIME-A1, FR-TIME-A2 | Banco con salida a Internet y el broker del banco sin servidor NTP (la Pi «caída» como servidor de hora; el banco de hoy); `sntp_host` vacío; reinicio | Primera `sntp: inicio <mqtt_host>`; tras su `sntp: fallo`, `sntp: inicio pool.ntp.org` y `sntp: sincronizado` en ≤ 75 s desde `wifi_up`; `hora_valida` = true | Quedarse solo en el principal; un reinicio; un evento o una medida retrasados por esperar la hora | bench⁺ |
| FR-TIME-A1 | Villa: router sin internet y la Pi con su hora (C-CAJ-01); `sntp_host` vacío; reiniciar el nodo | `hora_valida` = true en ≤ 30 s desde `wifi_up`; \|`ts` − hora de la Pi\| ≤ 2 s | Nodo sin hora; `ts` de 1970 | field |
| FR-TIME-A2 | Planificador SNTP (lógica pura): el principal sin respuesta y el respaldo con ella; luego los dos sin respuesta 5 min; luego hora válida y resincronización | Intentos principal, respaldo, principal…; sincroniza en el primer intento al respaldo; sin ninguno, alterna cada 30 s y pide cada ≤ 15 s; la resincronización empieza por el principal | Dos intentos seguidos al mismo servidor tras un fallo; dejar de pedir | host |
| FR-TIME-A2, FR-TIME-A3 | Banco sin salida a Internet ni servidor NTP; `sntp_host` vacío; captura del tráfico del nodo 10 min desde el arranque; suscriptor a `#` | Peticiones SNTP alternadas entre la dirección de `mqtt_host` y `pool.ntp.org` (una por intento, ≤ 15 s entre peticiones); `uptime_s` crece sin reinicio; cada `status` con `hora_valida` = false; las medidas cada 60 s (FR-PUB-03) con `ts` nulo | Otro destino; dejar de pedir; un reinicio o un cambio de estado de conectividad por la hora; una medida que falta | bench |
| FR-TIME-A3 | Banco con SNTP bloqueado desde el arranque (`bench-sntp-block`); válvula ABIERTA, todo seco; mojar la sonda 1; después, broker parado 3 min, abrir el lazo 6 (6 s) y arrancar el broker | IN1 en ≤ 1,5 s desde que se moja (FR-FUG-01/02) y CERRADA por el final; `evento` `fuga` y `valvula/state` con `ts` nulo; `falla_sonda` de la cola con `edad_s` ± 5 s; `hora_valida` = false en cada `status` | Un cierre retrasado o ausente; un `ts` distinto de nulo; un reinicio | bench |
| FR-TIME-A4, FR-TIME-A5 | Lógica pura con reloj monótono y reloj de pared separados; en cada caso, un salto del reloj de pared de +3600 s y, en otra corrida, de −3600 s: (a) a mitad de las 4 muestras de FR-FUG-01; (b) a mitad de `t_carrera_max_s` con el final sin llegar; (c) a mitad de `t_seco_s` y de `t_rearme_min`; (d) dentro de la ventana de 24 h de los cortes por seco y de la de FR-MED-09; (e) a mitad de un periodo permitido de `medidor/set`; (f) entre dos órdenes limitadas por FR-ORD-05/06; (g) con un evento en la cola y con una caída abierta; (h) ejercicio: salto hacia atrás de 1 h justo después de un ejercicio en `ejercicio_hora`, y salto hacia delante hasta `ejercicio_hora` con `ejercicio_dias` sin cumplir en el reloj monótono | Cada plazo y cada ventana se cumplen según el reloj monótono, igual que sin salto; FALLA (V07) a `t_carrera_max_s` del monótono; `edad_s` y `duracion_s` iguales a los del monótono; (h): un solo ejercicio y ninguno antes de `ejercicio_dias` | Un evento o una transición adelantados, retrasados, repetidos o suprimidos; `edad_s` o `duracion_s` negativos o con el salto; un segundo ejercicio | host |
| FR-TIME-A4 | Banco con salida a Internet; SNTP bloqueado desde el arranque; válvula real ABIERTA; el banco corta el final «cerrada» (`bench-finales-valvula`) y moja la sonda 1; a los 10 s, desbloquear SNTP (primera sincronización: el reloj salta de la fecha del build a la de hoy) | `sntp: sincronizado` antes del plazo; IN1 activo hasta `t_carrera_max_s` ± 1 s desde que empezó la carrera, una sola línea A1 a FALLA (V07) y un solo `falla_valvula` | FALLA adelantada, retrasada, repetida o ausente; el motor alimentado más allá del plazo | bench⁺ |
| FR-TIME-A5 | Lógica pura: arranque con `ejercicio_dias` = 7 y hora válida; reinicio simulado el día 5 | Ningún ejercicio antes de 7 días del arranque nuevo, a la hora `ejercicio_hora` | Ejercicio a los 7 días del arranque anterior | host |

---

# Parte D — Aspectos transversales

## 18. Identidad del nodo

- **FR-ID-01** [Must] [derived]: el identificador deberá ser **`agua-`** seguido de los
  3 últimos bytes de la MAC STA en hexadecimal en minúsculas, estable entre reinicios y OTA.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-ID-01 | Función con `AA:BB:CC:DD:EE:FF` | `agua-ddeeff` | Mayúsculas u otro prefijo | host |
| FR-ID-01 | 3 reinicios | Mismo id en `boot:` | Cambio | bench |

## 19. Catálogo de configuración

Heredados del portal (clima §17, sin cambios): `wifi_ssid`, `wifi_pass`, `mqtt_host`,
`mqtt_port`, `mqtt_user`, `mqtt_pass`, `zona`, `sitio`, más las constantes de build.
Se heredan clima:FR-CFG-01 y clima:C-CFG-01. Desde 0.8.20 se suma uno propio de este nodo,
con el mismo formato de clima §17 (igual que clima 0.9.14):

| Nombre | Tipo | Por defecto | Validación | Persistencia | Sensibilidad | Interfaz | Efecto | Reset |
|---|---|---|---|---|---|---|---|---|
| `sntp_host` | string | vacío (= usar `mqtt_host`, FR-TIME-A1) | vacío, o la regla de `mqtt_host`: 1–63 caracteres `[A-Za-z0-9.-]`, nombre de host o IPv4 decimal (FR-POR-A1) | NVS | operativa | portal | reinicio | se borra con la NVS |

Parámetros del nodo en el portal (interfaz `portal`, NVS; solo se cambian al aprovisionar,
con acceso físico, tras la vuelta al portal de FR-LOC-06, que los conserva y los muestra con su
valor actual; nunca por `config/set`, FR-CFG-A4)
[user, 2026-11-28, G-01–G-03, R-08]:

| Nombre | Tipo | Por defecto | Rango | Ref. |
|---|---|---|---|---|
| `sonda_activa[1..8]` | bool | true | — (FR-CFG-A3) | FR-SON-03 |
| `rango_transductor_cm` | entero | 500 | 50–1000 | FR-NIV-01 |
| `altura_util_cm` | entero | 200 | 50–1000 | FR-NIV-01 |
| `i_marcha_a` | decimal | 0,5 | 0,2–10 | P6 |
| `i_seco_a` | decimal | sin configurar | 0,2–20 y > `i_marcha_a`; no vacío si ya tiene valor (FR-BOM-03; solo evita vaciarlo sin querer, no impone una separación mínima respecto de `i_marcha_a`) | P6 |

Parámetros de campo (interfaz `mqtt`, NVS, efecto inmediato; valores de §4.4):

| Nombre | Tipo | Por defecto | Rango | Ref. |
|---|---|---|---|---|
| `t_carrera_max_s` | entero | 30 | 5–120 | P3 |
| `ejercicio_dias` | entero | 35 (antes 30; P41) | 7–90 | D12, P41 |
| `ejercicio_hora` | entero (hora local: UTC−4 sin horario de verano, TZ POSIX `AST4`) [user, 2026-11-15] | 3 | 0–23 | D12 |
| `casa_cerrada` | bool | true (P22) | — | FR-SON-05, H-93 |
| `zumbador_activo` | bool | true | — | D16 |
| `zumbador_min` | entero | 5 | 1–30 | D16 |
| `nivel_critico_pct` | entero | 10 | 5–30 | P6 |
| `nivel_rearme_pct` | entero | 30 | `nivel_critico_pct`+10 – 90 | P6 |
| `nivel_flotador_pct` | entero | 20 (el de la cisterna sale de `casa.yaml`, D25) | 15–90 | P39 |
| `t_rearme_min` | entero | 10 | 2–120 | P6 |
| `intentos_max` | entero | 3 | 1–5 | P6 |
| `p_min_psi` | decimal | 7 | 3–75 | P6 |
| `t_seco_s` | entero | 10 | 3–60 | P6 |
| `ciclado_max` | entero | 6 | 3–30 | P7 |
| `ciclado_ventana_min` | entero | 60 | 10–240 | P7 |
| `galones_por_pulso` | decimal | 1,0 (se calibra en la obra, C-INS-03) | 0,1–100 | P29 |
| `consumo_alerta_gal` | entero | 5 | 1–250 | P32 |
| `consumo_ventana_min` | entero | 60 | 10–1440 | P32 |
| `consumo_margen_min` | entero | 120 | 0–720 | P32 |
| `consumo_diario_gal` | entero | 13 | 3–500 | P34 |
| `consumo_corte_gal` | entero | 50 | 20–1000, mayor que `consumo_alerta_gal`; no admite 0 (FR-MED-19) | P58 |
| `consumo_corte_ventana_min` | entero | 120 | 30–1440 | P58 |
| `cisterna_gal_por_cm` | decimal | 0 (sin medir: el corte solo avisa) | 0–500; se mide en la puesta en marcha | P58 |

Ningún parámetro de campo (`mqtt`) permite apagar el cierre por fuga ni el corte por seco o
por flotador (D17); los que podrían hacerlo con valores extremos están en el portal.
`casa_cerrada`=false apaga solo el cierre preventivo de FR-SON-05, nunca el cierre por
fuga; es la decisión del propietario para la casa ocupada (H-93).
`i_seco_a` sin configurar no apaga el corte por flotador ni por nivel crítico.

## 20. Observabilidad

Se hereda clima §18 (líneas E0–E3, log UDP solo en la imagen de banco, C-LOG-01/02,
FR-LOG-01…03). Excepción a la regla de la 0.9.9: clima:E13 (comandos serie de la imagen
de banco) se hereda en la redacción de la **0.9.10** del piloto [user, 2026-11-15]: el nodo
lee los comandos por la consola primaria (UART0) y también por el USB-Serial/JTAG, porque
el banco solo escribe por este último. La imagen de producción no cambia (C-LOG-02). Líneas nuevas y normativas [derived]:

| Ref. | Línea | Cuándo |
|---|---|---|
| A1 | `val: <ESTADO> -> <ESTADO> (<evento>)` | Cada fila de §5.3 |
| A2 | `bom: <ESTADO> -> <ESTADO> (<evento>)` | Cada fila de §6.2 |
| A3 | `son: s<n> <clase>` | Cada cambio de clase de un lazo |
| A4 | `ana: niv=<cm\|falla> p=<psi\|falla> i=<A> vbat=<V> red=<0\|1>` | Cada ciclo de medidas |
| A5 | `nvs: bloqueos escritos (<n>)` | Cada escritura de FR-PER-01 |
| A6 | `ord: <tópico> <accion> -> <ok\|rechazado:<motivo>>` | Cada orden recibida |
| A7 | `i2c: scan sda=8 scl=9 hz=100000 ack=<lista>` | Al arrancar |
| A8 | `med: pulsos=<n> total_gal=<gal> caudal_gph=<gal/h> nvs=<0\|1>` | Cada ciclo de medidas (H-96) |
| A9 | `eve: <tipo> <detalle>` | Cada evento generado, antes de publicarlo o encolarlo (R-05) |
| A10 | `loc: reentrada_portal` | Al aceptar la pulsación de FR-LOC-06, antes del reinicio |
| A11 | `est: cerrada_por=<motivo> bloqueo_fuga=<0\|1> intentos=<n>` | Al arrancar y en cada cambio de uno de los tres valores (Q-06) |
| A12 | `niv: <inicio\|valido\|falla> -> <valido\|falla> <i=<mA, 2 decimales; puede salir negativa con el lazo abierto>\|ads>` | Al fijar la primera validez tras el arranque (3 lecturas iguales, P40) y en cada cambio de validez del nivel (FR-NIV-02, P37); `ads` si el 0x4A no respondió |
| A13 | `eve: descartados=<n> total=<n>` (nivel WARN) | Solo cuando un paso del núcleo de protección descarta eventos por falta de espacio en `PROT_MAX_EVENTOS` (32; el peor ciclo medido es 23): `n` = los de ese paso, `total` = los acumulados desde el arranque. Debe quedar siempre en 0; si sale, es un defecto (P07-2) |

- **FR-OBS-A1** [Must] [derived]: el nodo deberá escribir las líneas A1–A13 en los
  momentos indicados (A8, H-96; A13 solo si se descartan eventos, P07-2).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-OBS-A1 | Fase 1: ejecutar los contratos locales de §5, §6, §9 y §6.7 | A1–A5 y A7–A12 con el formato exacto | Formato distinto o ausente | bench |
| FR-OBS-A1 | Fase 2: ejecutar los contratos de §13 (órdenes) | A6 con el formato exacto | Formato distinto o ausente | bench |

## 21. Seguridad

### 21.1 Perfil de amenazas

Se hereda el perfil «LAN doméstica, repositorio público» de clima §19.1, con estos cambios:

| Elemento | Supuesto |
|---|---|
| Nodo crítico | Sí (D14): S1–S4 |
| Amenaza adicional (b′) | Alguien en la LAN con las credenciales del broker manda **abrir la válvula durante una fuga**, **permitir la bomba sin agua**, o configura umbrales para anular las protecciones |
| Integridad del firmware | Heredada en desarrollo. En la placa de producción: firma + Secure Boot v2 + cifrado de flash, activados al instalar (P14, FR-SEC-A4) |

**Riesgos aceptados.** (b′) puede **cerrar** la válvula o **cortar** la bomba (deja la
casa sin agua, un fallo seguro) y puede leer los estados. Con `config/set` también puede
poner `casa_cerrada`=false y apagar el cierre preventivo de FR-SON-05 (no el cierre por
fuga). Riesgo aceptado con P22 (H-95) **con una condición** del propietario
(2026-11-21): cada cambio de `casa_cerrada`, venga de una escena de HA o de cualquier otro
cliente MQTT, genera el evento `casa_cerrada` (FR-CFG-A5) y un aviso de HA al propietario
(FR-VIG-02), para que un cambio que no hizo él se note. No puede abrir con una sonda
mojada, permitir la bomba sin agua ni apagar una protección (FR-SEC-A1): las sondas activas
y los umbrales de corriente y de nivel solo se cambian en el portal, con acceso físico
(G-01–G-03), y de BLOQUEADA solo se sale en persona (G-04). La vuelta al portal con una
pulsación de 10 s (FR-LOC-06) exige presencia física delante del nodo, igual que el USB; no
borra los bloqueos, los intentos, el total del medidor ni la calibración, y no abre con fuga.
Tras la pulsación, el portal heredado (clima FR-POR-01/08) es un AP abierto durante 10 min:
quien esté al alcance de radio puede aprovisionar antes que el propietario, cambiar el Wi-Fi y
el broker, y cambiar los parámetros del nodo que el portal muestra (desactivar sondas, con el
evento `sondas_config`, o la calibración). Si cambia el broker, los avisos de FR-VIG-02, FR-VIG-03 y
FR-VIG-04 no llegan al propietario; solo llega el de FR-VIG-01 (nodo caído, aviso en ≤ 4 min; P36). Riesgo aceptado por
escrito, porque requiere presencia física para la pulsación de 10 s [user, 2026-11-28, Q-02].
Mientras nadie aprovisione, cada reinicio (por ejemplo, un corte del inversor) vuelve a abrir el
AP otros 10 min (clima FR-POR-08); el riesgo aceptado lo incluye [user, 2026-11-28, Q-08].
Con las credenciales del broker, `medidor/set` puede alargar el periodo permitido y silenciar
`consumo_casa_cerrada`; cada periodo abierto o alargado genera el evento `consumo_permitido`
(FR-MED-10) y el aviso de FR-VIG-04, para que un periodo que no abrió el propietario se note
[user, 2026-11-28, Q-11].
**Riesgo aceptado (P58 g) [user, 2026-12-26], como en P22:** con el corte de §6.8, ese mismo mensaje, `casa_cerrada`=false, unos límites altos o el
factor en 0 ya no callan solo un aviso: dejan el corte por consumo en solo aviso. Cada uno genera su evento y su aviso (FR-MED-10, FR-CFG-A5, FR-MED-19);
no tocan el cierre por fuga ni los demás cortes (FR-MED-20).
Una secuencia larga de órdenes válidas no puede gastar la NVS: las que relajan o configuran
tienen límite (FR-ORD-05, FR-ORD-06), y si la NVS falla el nodo arranca con la bomba cortada y
avisa (FR-PER-04, FR-VIG-05) [user, 2026-11-28, S1-01]; si se perdieron el Wi-Fi y el broker,
avisa en el sitio con el LED y el zumbador (FR-LOC-07) [user, 2026-11-29, R-01b].
El límite de FR-ORD-05 cuenta cada orden válida antes de que la protección la acepte o la
rechace, y un `cortar` repetido aplaza `permitir` (FR-ORD-06): con las credenciales del broker,
(b′) puede gastar el cupo y dejar sin efecto `abrir`, `permitir`, `rearmar`, `ejercicio` y
`config/set` durante hasta una hora. `cerrar` y `cortar` siempre pasan, y (b′) ya puede dejar la
casa sin agua con ellos. Riesgo aceptado [user, 2026-11-29, R-02].
SNTP (G6, 0.8.20): sin autenticación en la LAN, igual que antes con `pool.ntp.org`. Quien
conteste en la LAN como servidor de hora puede dar una hora falsa: cambia `ts`, el `inicio` de
`ultima_caida` y la hora del ejercicio (FR-EJE-01), pero ningún plazo de la protección, que va
por el reloj monótono (FR-TIME-A4), ni hace repetir o adelantar el ejercicio (FR-TIME-A5);
clima:FR-TIME-02 sigue rechazando una hora anterior a la fecha de build.

### 21.2 Requisitos

Se heredan NFR-SEC-01, NFR-SEC-02 y FR-SEC-03 de clima §19.2, con este repositorio.

- **FR-SEC-A1** [Must] [user] D14, D17: ninguna secuencia de mensajes MQTT, de cualquier
  longitud y orden, deberá provocar: una apertura con una sonda activa mojada; el permiso
  PERMITIDA con el flotador sin agua; un movimiento con IN1 = IN2 = 1; un valor de
  configuración fuera de §19; un cambio de un parámetro del portal; dejar sin vigilancia
  una sonda cableada; anular el corte por seco o por nivel crítico; la salida de BLOQUEADA; o borrar
  `bloqueo_consumo` por otra vía que FR-MED-15.
- **FR-SEC-A2** [Must] [derived] (auditoría, punto 1): el nodo solo deberá abrir
  conexiones hacia el broker, los servidores SNTP de FR-TIME-A1 (el principal y
  `pool.ntp.org`) y los hosts OTA permitidos.
- **C-SEC-A3** [Must] [user] P14: ninguna imagen de banco ni de desarrollo debe activar
  Secure Boot ni el cifrado de flash, y ningún procedimiento del banco debe quemar eFuses
  de seguridad. Los eFuses son irreversibles y las placas del banco deben seguir siendo
  regrabables.
- **FR-SEC-A4** [Must] [user] P14, D14: la placa final de producción deberá quedar, al
  instalarse (puertas S2/S4), con Secure Boot v2, imágenes firmadas con la clave del
  propietario (fuera del repositorio) y cifrado de flash en modo release.

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| FR-SEC-A1 | Fuzzing de `valvula/set`, `bomba/set` y `config/set` (≥ 10 000 mensajes aleatorios y mutados) con sonda 1 mojada y flotador sin agua | Válvula CERRADA, permiso cortado y config dentro de rango durante toda la prueba; sin reinicios | Cualquier violación o reinicio | bench + host (lógica de guardas) |
| FR-SEC-A1 | Todo seco; fuzzing de `config/set` (incluidos los nombres del portal) y después mojar la sonda 1 | Parámetros del portal sin cambio; la válvula cierra por fuga | Una sonda desactivada; sin cierre | bench + host |
| FR-SEC-A1 | Bomba en seco simulado; fuzzing de `bomba/set` y `config/set` durante 1 h simulada | Cada seco corta (B01/B15); BLOQUEADA al llegar a `intentos_max` o por P20, y no sale por orden | Seco sin corte; salida de BLOQUEADA por mensaje | host |
| C-SEC-A3 | CI: `sdkconfig` de cada imagen de banco y de desarrollo; banco: `espefuse summary` de cada placa del banco antes y después de cada sesión | `CONFIG_SECURE_BOOT` y `CONFIG_FLASH_ENCRYPTION_ENABLED` sin activar; eFuses de Secure Boot y de cifrado en 0 | Cualquiera activado; un eFuse de seguridad quemado en una placa del banco | other (CI) + bench |
| FR-SEC-A4 | Puerta S2: `espefuse summary` de la placa de producción tras el procedimiento de instalación; intentar grabar por USB una imagen sin firmar | Secure Boot v2 y cifrado de flash (modo release) activos; la imagen sin firmar no arranca | Placa de producción sin protección; arranque de una imagen sin firmar | field (S2) |
| FR-SEC-A2 | Captura de tráfico del nodo durante 1 h con OTA (capacidad de captura del banco) | Solo los destinos listados | Cualquier otro destino | bench⁺ |

## 22. Build

Heredado de clima §20 (ESP-IDF 6.x, CI en GitHub Actions, imagen de banco con
`CONFIG_NODO_BENCH_BUILD`). Hay dos variantes de build (P14): **desarrollo/banco** (sin
Secure Boot ni cifrado, C-SEC-A3) y **producción** (firmada, para FR-SEC-A4). La cadena de
firma, la custodia de la clave y el procedimiento de quemado se definen en una enmienda
antes de la Fase 3 (puerta S3).

---

# Parte E — Operación y verificación

## 23. Procedimientos operativos

Se documentan en `docs/UserDocumentation/Manual-de-usuario.md`: aprovisionamiento
(heredado), calibración de la bomba en la puesta en marcha (`i_marcha_a`, `i_seco_a`,
`p_min_psi`), qué hacer ante una fuga, reapertura en persona, rearme de la bomba y
cambio de la batería.

## 24. Verificación y validación

### 24.0 Arquitectura de pruebas

| Capa | Nivel principal | Notas |
|---|---|---|
| L2 (§5–§9) | host (tablas de transición, umbrales, guardas, ventanas de tiempo) + bench | La lógica de protección debe ser pura y testeable en host |
| L1 (§12–§16) | bench | Necesita las capacidades de simulación de §3.1 |
| L0 (§17) | target + bench (heredado) | — |
| Instalación | field | Calibración, NC de la bomba, finales reales, §25; nunca se inyectan fugas reales sin supervisión |

La matriz y el plan de pruebas los genera `/build` desde los contratos.

### 24.1 Pruebas de aceptación (journeys)

1. **Fuga con la casa cerrada y sin red:** Wi-Fi apagado → sonda mojada → la válvula cierra ≤ 1,5 s + carrera; al volver la red, HA recibe `fuga` y `valvula/state`.
2. **Falsa alarma resuelta a distancia:** sonda seca de nuevo → `abrir` remoto → abre.
3. **Cisterna vacía por falta de agua en la calle:** seco → corte → la cisterna se llena → rearme automático; al tercer seco en 24 h → bloqueo.
4. **Apagón largo:** red ausente → batería baja → crítica → cierre preventivo → vuelve la red → reapertura.
5. **Ataque en la LAN:** con una fuga activa, órdenes de abrir y configuraciones hostiles → sin efecto (FR-SEC-A1).

En el journey 1, el `fuga` que recibe HA al volver la red sale de la cola de FR-PUB-04 (H-93).

## 25. Instalación y vigilancia externa (H-93)

Requisitos que no cumple el firmware del nodo sino la instalación y el sistema de la
casa. Se verifican en la puesta en marcha (§3.5) y entran en la auditoría S2.

- **C-INS-01** [Must] [user] H-93: el módem, el router principal del mesh, el satélite que
  da cobertura al nodo, el switch y la Pi del broker deben alimentarse desde un circuito
  respaldado (inversor o UPS), igual que el nodo (C-HW-20).
- **C-INS-02** [Must] [user] H-93: en producción, `mqtt_host` debe ser una dirección IPv4
  (no un nombre) y el router debe tener reservas DHCP para el nodo y para la Pi del broker.
- **C-INS-03** [Must] [user] H-96 (P29, 2026-11-23): al instalar el medidor testigo, se pasan
  5 galones medidos con una cubeta y se ajusta `galones_por_pulso` (§19) hasta que el total del
  nodo coincida con ± 2 % (el error del medidor, ±1,5 %, más la lectura de la cubeta).
- **FR-VIG-01** [Must] [user] H-93 (A-16 del propietario): si durante **3 min** un servicio
  externo a la casa no recibe el latido que confirma que el nodo publica su `status` en vivo,
  el propietario deberá recibir un aviso en el teléfono, en **≤ 4 min** desde el último latido
  [user, 2026-12-13, P36; antes 15 y ≤ 20 min], por un canal que no dependa de la Pi ni de la
  conexión a internet de la casa (por ejemplo, un servicio externo que espera un latido y
  avisa cuando falta). La caída de la Pi, del switch, del router o de internet deberá
  producir el mismo aviso.
- **FR-VIG-02** [Must] [user] (condición del riesgo de P22, 2026-11-21): cada evento
  `casa_cerrada` del nodo (FR-CFG-A5) deberá producir un aviso de HA al propietario con el
  valor nuevo y la hora, en **≤ 1 min** [user, 2026-11-23], también cuando el cambio lo hizo una
  escena.
- **FR-VIG-03** [Must] [user] (G-01, 2026-11-28): cada evento `sondas_config` del nodo
  (FR-CFG-A3) deberá producir un aviso de HA al propietario con la lista de sondas inactivas
  y la hora, en **≤ 1 min**.
- **FR-VIG-04** [Must] [user] (Q-11, 2026-11-28): cada evento `consumo_permitido` del nodo
  (FR-MED-10) deberá producir un aviso de HA al propietario con la hora de fin del periodo y
  la hora del evento, en **≤ 1 min**.
- **FR-VIG-05** [Must] [user] (S1-01, 2026-11-28): cada evento `falla_nvs` del nodo
  (FR-PER-04) deberá producir un aviso de HA al propietario con el motivo y la hora, en
  **≤ 1 min**.
- **FR-VIG-06** [Must] [user, 2026-12-13] (P39): cada evento `flotador_pegado` del nodo
  (FR-BOM-11) deberá producir un aviso de HA al propietario con la hora, en **≤ 1 min**.
- **FR-VIG-07** [Should] [derived, 2026-12-16] (A-03; FR-NIV-02, FR-PRE-01, P40): cuando `nivel`
  (o `presion`) llegue con `valido`=false en **dos publicaciones seguidas** (FR-PUB-03, 60 s de
  separación), HA deberá avisar al propietario `nivel_invalido` (o `presion_invalida`) con la hora de
  RD, en **≤ 1 min** desde la segunda, y un solo aviso por episodio. Una publicación suelta con
  `valido`=false no avisa (regla 7.2: un fallo suelto no es una falla). Un mensaje retenido que llega
  al reconectar HA o el broker no cuenta como segunda publicación. El disparador MQTT de HA no expone la
  marca `retain`, así que HA reconoce lo retenido por su frescura: (1) si el mensaje anterior llegó hace más
  de 120 s (hueco de HA, del broker o del nodo, o la primera vez), el que llega no cuenta y los contadores
  vuelven a 0; (2) con `ts`, solo cuenta si su `ts` es posterior al último ya contado (el retenido de una
  reconexión corta es el mismo mensaje, con el mismo `ts`; si el `ts` retrocede más de 10 min —reloj del nodo o retenido viejo de la base del broker—, ese mensaje no cuenta y los contadores vuelven a 0); (3) sin `ts` (sin hora, FR-TIME-A3), solo si
  pasaron ≥ 45 s desde el anterior. Solo cuentan las publicaciones nuevas del nodo (límite: sin `ts`, un
  retenido ≥ 45 s después del anterior puede contar). El episodio termina con dos publicaciones seguidas con `valido`=true. El aviso no
  cambia ningún permiso.
- **FR-VIG-08** [Should] [derived, 2026-12-16] (A-03; FR-NIV-02, FR-MED-01, §6.7): el hub deberá
  avisar al propietario `nivel_atascado` cuando el nivel válido cambie ≤ 2 cm en 24 h mientras
  `medidor` cuenta ≥ 50 gal de entrada a la cisterna, **contando solo los tramos sin consumo de la casa** (con
  `casa_cerrada`=true o con el permiso de la bomba en `cortada`, y fuera de un periodo permitido de consumo
  —riego o relleno de la piscina, con el margen `consumo_margen_min` (120 min de fábrica, P32), tomado del evento `consumo_permitido` (FR-MED-10)—; una señal que falta no cuenta como tramo; se usa el último valor recibido de esas dos señales, que se
  publican al cambiar; y un tramo solo cuenta si tiene lecturas válidas del nivel, al menos una por hora de
  tramo, para que un nivel que dejó de llegar no se tome por un nivel quieto),
  y `nivel_deriva` cuando el nivel baje ≥ 0,5 cm
  por cada 24 h sin entrada en el medidor en todas las semanas de los **últimos 14 días** (ventana móvil),
  contando también solo los tramos sin consumo de la casa (el mismo filtro de arriba) y exigiendo al menos
  24 h de esos tramos por semana (una semana con menos no prueba nada y cuenta como sin caída), con la
  hora de RD, en **≤ 1 h** desde que se cumpla la condición (el hub evalúa cada hora o menos), y un
  solo aviso por episodio. Los umbrales son los de fábrica de los procedimientos AGU-NIV-05 y
  AGU-NIV-06 (`diagnostico/procedimientos/`); el ajuste por casa (D25) lo lleva la configuración del
  hub, no el nodo. El episodio termina cuando la condición deja de cumplirse durante una ventana
  completa (24 h para `nivel_atascado`, 7 días para `nivel_deriva`), y un episodio nuevo da un aviso nuevo. Con
  menos historial que la ventana, el hub no avisa. Si la casa pasa una semana abierta, esa semana de `nivel_deriva` cuenta como sin caída
  y, si la fuga sigue, al cerrar la casa sale un aviso nuevo: es lo decidido (P43). Los dos avisos comparten
  la limitación del evento `consumo_permitido` perdido y del selector «Puenteado» (§4.9 fila 14). El aviso no cambia ningún permiso.
- **FR-VIG-09** [Must] [user, 2026-12-18] (A-19, P46): cuando el nodo pierde visibilidad de algo y toma una medida de
  seguridad, el propietario deberá recibir **una sola frase** en español simple con el patrón «No tengo visibilidad de
  X; por seguridad hago Y hasta Z.» (X = lo que no puedo ver; Y = la medida que tomé o mantengo; Z = lo que tiene que
  pasar para salir de ella), por **tres vías** que dicen la misma frase: (1) **Telegram**, (2) las **tablets** de la casa y
  (3) **troubleshooting** (el hub, `diagnostico/`). Cubre `ciego` (`g_ciego`, por sondas o por la referencia),
  `bloqueo_fuga`, `falla_vref`, `falla_adc`, `falla_sonda`, la batería crítica (`g_bateria`), el nivel inválido y
  cualquier otro cierre por seguridad (`cerrada_por` = `fuga`, `bateria` o `sondas`). Reglas: (a) la frase sale de **una sola
  tabla** (la de abajo, en `ha/avisos_texto.yaml`), para que las tres vías no se contradigan; (b) sin tecnicismos ni
  códigos (nada de `g_ciego`, `0x49`, mA ni voltios; el volumen, si hace falta, en galones); el detalle técnico va aparte, en el
  evento y en la consola; (c) llega en **≤ 1 min** desde el evento o el cambio de estado, como FR-VIG-02…06; (d) **una vez por
  episodio** (la misma causa no repite la frase) y, si la causa cambia, la frase nueva reemplaza a la anterior; (e) la frase
  no cambia ningún estado ni permiso (solo informa) y no depende de la hora del nodo; (f) con HA o la Pi caídos la frase no
  sale por HA: eso lo cubre el vigilante externo (FR-VIG-01). La frase la arma el hub
  con lo que el nodo publica (`valvula/state`, `cerrada_por`, `bloqueo_fuga`, eventos, `nivel`, `bateria`, `visibilidad`) y HA
  la reenvía. (g) Con `visibilidad` presente (FR-IO-07, P48), el hub deberá tomarla como verdad para empezar y terminar las
  causas de la referencia y del lector: `falla` la empieza, `ok` la termina y `sin_dato` no empieza ni termina ninguna. Con `ok`
  retenido, un evento `falla_vref` o `falla_adc` del 0x4A sin `edad_s`, o con menos de 10 s, sí empieza la causa (el retenido puede
  ser de un nodo que volvió a un firmware sin el tópico); con 10 s o más es de la cola y ya terminó, porque `ok` pide 15 s. (h) La
  frase 11 es la única que no sigue el patrón «No tengo visibilidad de…»: dice que la lectura volvió. (i) Una causa nueva sale
  cuando lleva 12 s seguidos (la 11, 15 s). Si las causas cambian sin quedarse quietas, a los 45 s sale la más prioritaria de las
  que hubo en los **últimos 15 s**; una que terminó antes no sale, y la 11 y el fin nunca salen así. El estado de la válvula y el de la
  casa son los del **momento de enviar**: una causa de casa cerrada (1, 3, 5) no sale con la casa abierta, ni una de casa abierta
  (4, 6, 12) con la casa cerrada. (j) Con la válvula sin cerrar,
  la frase es la de la tabla «Agua que puede estar abierta» (P50). El cambio entre la frase normal y esa cuenta como frase nueva.
  En `cerrando`, la 1, la 3 y la 7 esperan a `cerrada` o a `falla`; si 45 s después de entrar en `cerrando` sigue ahí, sale la
  de agua abierta. (k) `ciego`=true implica casa cerrada (FR-SON-06): valen las filas 1, 3 y 5 aunque `casa_cerrada` no haya llegado todavía al hub.
  (l) (P55) Mientras la frase puesta es la 7, la tablet deberá mostrar debajo una **lista corta** con las otras causas que se dan a la vez, en
  el orden de prioridad y con el texto de la tabla «Lista de la tablet». Una causa entra en la lista en ≤ 1 min y sale cuando lleva más
  de 15 s sin darse. La lista no manda ningún Telegram ni cambia el `episodio`, y con otra frase, o sin ninguna, está vacía. La 2 no sale si
  está la 1 o la 12, ni la 3, la 4 y la 9 si está la 5 o la 6, porque ya lo dicen; si caen la referencia y el lector sale la 5 o la 6, aunque no haya `lector`=`falla`; la 10 y la 11 no van. Tras un reinicio del hub la lista se mantiene. (m) Si la frase 2 vuelve después de haber terminado y pasó menos de 1 h desde su último Telegram, el hub la publica con
  `callada`=true: sale en las tablets y no por Telegram. Una causa más grave nunca se calla. La 13 solo se calla si el aviso de ese mismo cierre ya sonó. Con dos o más sondas sin lectura, la 12 sale solo si se sabe que la casa está abierta (sin saberlo, la 2) y, con el agua cerrada por las sondas, sale la 1. Desde las frases de agua cerrada (1, 10, 11 y 13), sin ver `valvula/state` el hub no pasa a la 2 ni a la 12: publica la 13 o la 1. (n) Con la 11 puesta, un `sin_dato` de menos
  de 1 min no la cambia.
- **FR-VIG-11** [Should] [derived] A-37: con `casa_cerrada`=true y fuera de un periodo permitido, si el nivel válido baja ≥ 5 cm en
  2 h (medianas de 60 s; ajustable), el hub deberá avisar `nivel_baja_sin_causa` una vez por episodio y, mientras el nivel siga bajando, recordarlo cada 24 h
  (ajustable). Sin nivel válido no avisa.
- **FR-VIG-12** [Should] [derived] A-37: con `casa_cerrada`=false, si entre las 00:00 y las 05:00 (hora de RD) entran pulsos durante más
  de 60 min sin un hueco mayor de 15 min (ajustable), el hub deberá avisar `consumo_nocturno`, una vez por noche.
- **FR-VIG-13** [Must] [derived] (P58): cada evento `consumo_anormal` y `corte_config` deberá producir un aviso de HA al propietario por Telegram,
  con la hora de RD, en ≤ 1 min. El de `motivo`=`corte` dice que el agua está cerrada solo si `valvula/state` es `cerrada` (P50); si a los
  45 s no lo es, dice que puede estar abierta. Mientras `bloqueo_consumo` siga puesto, un recordatorio cada 24 h; si un `abrir` se
  rechaza con `consumo` (por ejemplo, al preparar la llegada), HA deberá decir por qué no hay agua y cómo rearmar
  (con `solo_en_persona`, que solo se puede en la casa).
- **FR-VIG-14** [Must] [derived] (P58): si `modo_casa_recibido` falta, o `casa_cerrada` no coincide con el modo de la casa, durante más de
  10 min con el nodo conectado (FR-MED-18), HA deberá avisar una vez por episodio «el nodo no tiene el modo de la casa: el corte por
  consumo puede no actuar como debe». Con `casa_cerrada`=true y `corte_consumo`=`sin_factor` durante más de 10 min deberá avisar, una vez
  por episodio, que el corte por consumo solo avisa porque falta medir la cisterna.
- **FR-VIG-10** [Must] [user, 2026-12-21] (P50): cada evento `fuga` y cada evento `falla_valvula` distinto del nodo deberá producir un
  aviso (el de `falla_valvula`, con el tope del último párrafo) de HA al propietario por Telegram, con el texto de `ha/avisos_texto.yaml` y la hora de RD en que ocurrió, en **≤ 1 min**
  desde que HA lo recibe, también si llega de la cola con `edad_s` (FR-PUB-04). Es aparte de la frase de FR-VIG-09 y no depende
  del hub: con el hub caído, estos dos avisos salen igual. **El evento se puede perder** (el nodo se reinicia, o el cliente MQTT borra lo
  pendiente): si `valvula/state` trae `bloqueo_fuga`=true o `estado`=`falla` durante 30 s, también al arrancar HA o al volver a conectar,
  y ese episodio no se avisó, HA deberá mandar el mismo aviso sin hora («no sé a qué hora»), una vez por episodio.
  `bloqueo_fuga` y `falla` llevan cada uno su episodio y su memoria, que se guarda aunque HA se reinicie, y un aviso solo calla eventos
  de su mismo `tipo`. Cuenta como aviso del episodio un evento de su `tipo` que llega con el estado ya puesto, o
  cuya hora cae en los 60 s antes del cambio y que no contó para otro. El episodio
  solo termina con un `valvula/state` recibido que ya no lo trae: perder la conexión no lo termina. Un evento que llega después del
  aviso por estado, con una hora anterior a él, no se repite; si no trae `ts` ni `edad_s`, puede salir otra vez. El mismo evento (mismo `tipo`, `sonda` y `ts`) recibido dos veces en 60 s
  da un solo aviso. HA guarda el episodio en el disco en cada cambio, no cada 15 min, para que un corte no lo calle ni lo
  repita (si la corriente se va en el mismo instante del guardado, puede perderse ese último cambio). Guardar y reintentar un envío que falla es del canal (`script.villa_mensaje`, H1): sin eso no se instala. Todo aviso de HA del
  nodo de agua queda guardado en el disco hasta que el canal lo tomó: si HA se corta con avisos en cola, los manda al arrancar, con su
  hora original (uno puede salir dos veces si el corte cae entre el envío y el borrado). Si falta `script.villa_mensaje` o no carga, el aviso queda como notificación de HA y sigue guardado: HA
  lo reintenta cada 10 min hasta que el canal vuelva; uno con más de 24 h sin salir, 1 vez al día (mediodía) y al arrancar HA, sin descartarlo nunca [user, 2026-12-22]. La lista guarda hasta 300; llena, conserva los más viejos, y los nuevos se mandan sin
  guardar, con un error en el registro de HA. Si además falta el canal, el nuevo queda solo como notificación de HA y no se reintenta. HA no manda ninguna orden por ellos.
  [derived, H-119] **Tope de la válvula:** el aviso de `falla_valvula` (por evento o por estado) sale la primera vez y después como
  mucho **una vez por hora**, aunque sea otro episodio, con **una hora para «no abrió»** (`cerrada_por`=`ninguno`) **y otra para «no
  cerró»** (`cerrada_por` distinto de `ninguno`, o `bloqueo_fuga`). El tope **retrasa o agrupa, nunca calla una falla que sigue**: si
  calló un aviso y la válvula sigue en `falla`, HA deberá mandarlo al vencer la hora (revisa cada 5 min). Lo callado que se arregla
  antes de vencer la hora no se avisa. Un aviso de `fuga` sale siempre y reinicia las dos horas. Las horas se guardan aunque HA se
  reinicie, y una hora guardada en el futuro (reloj que estuvo adelantado) no calla. Si el evento se pierde y el estado entra en
  `falla` dos veces en 5 min sin durar 30 s, HA deberá avisar.
  **Límite:** dentro de la hora, dos atascos del mismo sentido dan un solo aviso; y tras «puede estar abierta» y «ya puedo leer», un
  segundo atasco en la hora que termina cerrando no vuelve a decir que cerró. Y si se pierden **todos** los eventos, cada falla dura
  menos de 30 s y vuelven a más de 5 min una de otra, HA no avisa ninguna (no es una falla continua).
  [derived, H-119] **Dos avisos a propósito:** un cierre por consumo que se atasca puede dar el de `falla_valvula` y el de
  «la válvula no confirma» (FR-VIG-14), igual que una fuga da el suyo y la frase 7: son mejores dos que ninguno.

**Frases por causa (A-19).** Fuente única de FR-VIG-09. «Casa cerrada» y «casa abierta» son el parámetro `casa_cerrada` (P22).

| # | Causa | Lo que ya publica el nodo | Frase (una sola) |
|---|---|---|---|
| 1 | Dos o más sondas de fuga sin lectura, con la casa cerrada (`ciego`) o con el agua ya cerrada por las sondas | evento `ciego` (FR-SON-06); `falla_sonda`; `cerrada_por`=`sondas` si la válvula no estaba ya cerrada (V24) | «No tengo visibilidad de las sondas de fuga; por seguridad mantengo el agua cerrada hasta que las sondas vuelvan a dar lectura.» |
| 2 | Una sola sonda de fuga sin lectura | `falla_sonda` | «No tengo visibilidad de una sonda de fuga; sigo vigilando con las demás hasta que se revise su cable.» |
| 3 | La referencia de medición de las sondas se cayó, casa cerrada | evento `ciego` (FR-SON-06); `visibilidad` con `vref`=`falla`; `falla_vref`; `cerrada_por`=`sondas` si la válvula no estaba ya cerrada | «No tengo visibilidad de si las sondas de fuga leen bien; por seguridad mantengo el agua cerrada hasta que vuelva la referencia de medición.» |
| 4 | Lo mismo con la casa abierta (FR-SON-05: solo avisa) | `visibilidad` con `vref`=`falla`; `falla_vref` | «No tengo visibilidad de si las sondas de fuga leen bien; por ahora solo aviso y sigo vigilando hasta que vuelva la referencia de medición.» |
| 5 | El lector de medidas no responde (nivel, presión y sondas), casa cerrada | `visibilidad` con `lector`=`falla`; `falla_adc` del 0x4A; `cerrada_por`=`sondas`; `nivel` y `presion` con `valido`=false | «No tengo visibilidad del nivel, la presión ni las sondas; por seguridad cierro el agua y no vuelvo a arrancar la bomba sola hasta que vuelva la lectura.» |
| 6 | Lo mismo con la casa abierta | `visibilidad` con `lector`=`falla`; `falla_adc` del 0x4A; `nivel` y `presion` con `valido`=false | «No tengo visibilidad del nivel, la presión ni las sondas; por ahora no vuelvo a arrancar la bomba sola y la protege el flotador hasta que vuelva la lectura.» |
| 7 | Fuga confirmada (`bloqueo_fuga`) | `bloqueo_fuga`=true, sea cual sea `cerrada_por`; evento `fuga` | «No tengo visibilidad de si la fuga ya se arregló; por seguridad mantengo el agua cerrada hasta que alguien revise, seque la sonda y pida abrirla.» |
| 8 | Batería crítica sin luz de la red | `bateria`=`critica` y `red`=`ausente`; o `cerrada_por`=`bateria` con `estado` `cerrada` o `cerrando`, hasta que el nodo reabra (V23); `bateria_critica` | «No tengo visibilidad de cuánto más podré vigilar con la batería casi vacía; por seguridad cierro el agua hasta que vuelva la luz de la red y la batería se recupere.» |
| 9 | El nivel de la cisterna no es válido (dos publicaciones seguidas, FR-VIG-07) | `nivel_invalido` (hub) | «No tengo visibilidad del nivel de la cisterna; por seguridad la bomba no vuelve a arrancar sola y la protege el flotador hasta que el nivel vuelva a leerse.» |
| 10 | Cualquier otro cierre por seguridad (`cerrada_por` que no sea `ninguno`, `orden` ni `ejercicio`) sin frase propia en esta tabla | `valvula/state` con `estado`=`cerrada` | «No tengo visibilidad de por qué cerré el agua; por seguridad la mantengo cerrada hasta que alguien revise y pida abrirla.» |
| 12 | Dos o más sondas de fuga sin lectura, con la casa abierta | `falla_sonda` | «No tengo visibilidad de dos o más sondas de fuga; por ahora solo aviso y sigo vigilando con las que queden hasta que se revisen sus cables.» |
| 13 | Una sola sonda de fuga sin lectura, con el agua cerrada por `sondas` | `falla_sonda`; `valvula/state` con `estado`=`cerrada` y `cerrada_por`=`sondas` | «No tengo visibilidad de una sonda de fuga; por seguridad mantengo el agua cerrada hasta que alguien revise y pida abrirla.» |
| 11 | Volvió la lectura y el agua sigue cerrada por `sondas` | `valvula/state` con `estado`=`cerrada` y `cerrada_por`=`sondas`; `visibilidad` con `vref` y `lector` en `ok` y `ciego`=false; ninguna sonda activa sin lectura; todo durante 15 s seguidos | «Ya puedo leer las sondas de fuga; por seguridad mantengo el agua cerrada hasta que alguien revise y pida abrirla.» |

**Agua que puede estar abierta (P50).** Con `estado` de `valvula/state` en `cerrada` vale la frase de arriba, y en `cerrando`,
también para la 5 y la 8, que dicen «cierro». Con cualquier otro `estado`, o si el hub todavía no lo conoce, estas filas dicen lo
siguiente. La 1, la 3 y la 7 en `cerrando`: regla (j).

| # | Frase con el agua que puede estar abierta |
|---|---|
| 1 | «No tengo visibilidad de las sondas de fuga; ojo: el agua puede estar abierta, revisa la válvula.» |
| 3 | «No tengo visibilidad de si las sondas de fuga leen bien; ojo: el agua puede estar abierta, revisa la válvula.» |
| 5 | «No tengo visibilidad del nivel, la presión ni las sondas, y la bomba no vuelve a arrancar sola; ojo: el agua puede estar abierta, revisa la válvula.» |
| 7 | «No tengo visibilidad de si la fuga ya se arregló; ojo: el agua puede estar abierta, revisa la válvula.» |
| 8 | «No tengo visibilidad de cuánto más podré vigilar con la batería casi vacía; ojo: el agua puede estar abierta, revisa la válvula.» |

**Lista de la tablet (P55).** Lo que tapa la frase 7:

| # | En la lista de la tablet |
|---|---|
| 1 | Dos o más sondas de fuga no dan lectura. |
| 2 | Al menos una sonda de fuga no da lectura. |
| 3 | No se puede comprobar si las sondas de fuga leen bien. |
| 4 | No se puede comprobar si las sondas de fuga leen bien. |
| 5 | No se leen el nivel, la presión ni las sondas. |
| 6 | No se leen el nivel, la presión ni las sondas. |
| 8 | La batería está casi vacía o todavía se está recuperando. |
| 9 | No se lee el nivel de la cisterna. |
| 12 | Dos o más sondas de fuga no dan lectura. |
| 13 | Al menos una sonda de fuga no da lectura. |

Si dos causas se dan a la vez, sale **primero la 7** (P50) y después la de número menor, con una excepción: con `lector`=`falla`,
la 5 y la 6 ganan a la 3 y la 4 (P48). La 1 y la 2 siguen ganando a esas cuatro. La 12 va en el lugar de la 1 y la 13 en el de la 2. La excepción se mantiene mientras `lector` diga `sin_dato` después de una `falla`. La 10 y la 11
nunca se dan a la vez: con las condiciones de la 11 no sale la 10, y durante sus 15 s se queda la frase que había. Con la válvula
en `abierta`, `cerrando`, `abriendo`, `desconocida` o `falla` no sale ninguna de las dos, porque dirían que el agua está cerrada:
quedan los avisos `movimiento_manual` y `falla_valvula`.
- **FR-MAN-01** [Must] [user, 2026-12-13] (P41): HA solo deberá mandar la orden OTA
  (`cmd/ota`, §13.1) al nodo-agua dentro de la ventana de mantenimiento de `casa.yaml` (de
  fábrica, el primer sábado del mes de 8:00 a 10:00 a. m., hora de RD). Fuera de ella, solo la
  OTA de emergencia que el propietario lanza a mano con una confirmación. No cambia la puerta
  de la OTA: sigue apagada hasta la auditoría S1–S7 (§3.3, §3.4).
- **FR-MAN-02** [Should] [user, 2026-12-13] (P41): al abrir la ventana, HA deberá mandar
  `valvula/set` `ejercicio` (FR-EJE-04) al nodo-agua y avisar al propietario, en ≤ 1 min desde
  la respuesta del nodo, con `t_cierre_ms` y `t_apertura_ms` o con el motivo del rechazo. El
  ejercicio propio del nodo (FR-EJE-01) queda de respaldo (`ejercicio_dias` = 35, P41).
- **FR-MAN-03** [Should] [user, 2026-12-13] (P41): al abrir la ventana, HA deberá mandar al
  propietario, en ≤ 1 min, el recordatorio con la lista corta de pruebas del mes (una sonda
  mojada con un trapo, el vigilante con el switch de la Pi apagado 5 min, el flotador y la
  presión contra lo que se ve, y las borneras con salitre).

| ID | Precondición · estímulo | Observación esperada | No debe ocurrir | Nivel |
|---|---|---|---|---|
| C-INS-01 | Puesta en marcha: quitar la luz general | `valvula/state` y `status` siguen llegando a HA durante 30 min de apagón | HA sin datos del nodo durante el apagón | field |
| C-INS-03 | Instalación: cubeta de 5 galones por el medidor; leer `total_gal` antes y después | Diferencia de 5 gal ± 2 % tras el ajuste; valor de `galones_por_pulso` anotado en la instalación | Calibración sin anotar; error > 2 % | field |
| C-INS-02 | Revisión de la configuración de producción (S2) y del router; luego apagar el DNS del router 10 min | `mqtt_host` es IPv4; reservas presentes; el nodo sigue en OPERATIVO | Un nombre en `mqtt_host`; salida de OPERATIVO | field |
| FR-MAN-01 | HA de la casa con una versión nueva publicada; un martes, y luego con la ventana movida a dentro de 5 min | El martes no sale `cmd/ota`; en la ventana, sí | `cmd/ota` fuera de la ventana sin la acción manual del propietario | field |
| FR-MAN-02 | HA de la casa con la ventana movida a dentro de 5 min; después, lo mismo con la válvula cerrada antes por `valvula/set` `cerrar` (V13 pide ABIERTA), y al final `abrir` | Ejercicio completo y aviso con `t_cierre_ms` y `t_apertura_ms`; con la válvula cerrada, aviso con el rechazo y su motivo | Ninguna orden; orden fuera de la ventana; rechazo sin aviso | field |
| FR-MAN-03 | HA de la casa con la ventana movida a dentro de 5 min | Recordatorio en el teléfono en ≤ 1 min con la lista | Sin recordatorio; recordatorio fuera de la ventana | field |
| FR-VIG-09 | Hub y HA con cada caso de la tabla de frases, uno por uno (publicar `valvula/state`, el evento o `nivel`/`bateria` que dice la columna 3 desde otro cliente MQTT) | La frase de la columna 4, igual en Telegram, en la tablet y en troubleshooting, en ≤ 1 min; sin códigos, sin `0x` ni voltios; una sola frase por episodio | Frases distintas por vía; la frase dos veces por el mismo episodio; un código en la frase; unidades que no sean galones | host (tabla del FSD = `ha/avisos_texto.yaml`) + field |
| FR-VIG-09 | Hub: la referencia y el lector vuelven con la casa abierta y con la cerrada; `sin_dato` en medio de una falla; los retenidos en cualquier orden; nodo sin `visibilidad`; 0x4A caído con la referencia en falla; vuelve la lectura con el agua cerrada por `sondas`, sin ninguna sonda en falla y con una | La frase de la tabla; el fin sale solo; con el 0x4A caído, la 5 o la 6; con el agua cerrada, la 11, y la 2 si queda una sonda sin lectura | Terminar con `sin_dato`; una frase pegada tras `ok`; la 10 con la lectura de vuelta; la 11 con el agua abierta o sin `visibilidad` | host + field |
| FR-VIG-09 | Hub, frases 10 y 11: `cerrada_por`=`sondas` y la lectura de vuelta con la válvula en `abierta` (palanca) y en `falla` (no llegó el final); dos sondas con un cable flojo, 25 s sin lectura y 10 s con lectura, durante 5 min; con `ok` retenido, un `falla_vref` sin `edad_s`, con 9 s y con 10 s | Ninguna de las dos con la válvula abierta o en `falla`; una sola frase 1 en los 5 min; la 3 con los dos primeros eventos y nada con el tercero | «Mantengo el agua cerrada» con la válvula sin cerrar; la 11 antes de 15 s seguidos | host |
| FR-VIG-10 | HA con un `evento` `fuga` y uno `falla_valvula` del tópico del nodo: con `ts`, sin `ts`, con `edad_s`=3600 y los dos juntos; el mismo evento dos veces en 5 s; `valvula/state` retenido con `bloqueo_fuga`=true, y con `estado`=`falla`, al arrancar HA sin haber recibido el evento, y al arrancar otra vez; HA encendido, `valvula/state` pasa a `bloqueo_fuga`=true, o a `falla`, y el evento no llega nunca, llega a los 5 s, o llega 60 s después del aviso con su `ts`; el evento llega 0,2 s antes que el estado; el nodo vuelve a los 120 min con el estado y el evento en cola; la fuga se rearma y hay otra antes de 60 s, sin su evento; el evento `fuga` y luego `estado`=`falla` con su evento perdido; el broker se cae y vuelve con el mismo bloqueo; la sonda 1 y, 10 min después, la 3, con el mismo bloqueo; un evento viejo de la cola con `bloqueo_fuga`=false, y después una fuga nueva; sin hub | Un aviso por evento, con el texto del yaml y la hora de RD en que ocurrió; uno por el retenido, y ninguno al arrancar otra vez; sin el evento, uno en ≤ 1 min desde el cambio de estado, y ninguno más si llega después; uno con el evento 0,2 s antes, y uno a los 120 min; dos con la fuga rearmada; dos con `fuga` y `falla` sin evento; ninguno más al volver el broker; dos con las sondas 1 y 3; la fuga nueva avisa; `falla` yendo y viniendo cada 1, 13, 30 y 60 s, con evento o sin él, da un aviso por hora (0.8.48) | Sin aviso; dos por el mismo evento; dos avisos por estado en un episodio; la hora de llegada en vez de la del evento; una orden al nodo | host + field |
| FR-VIG-09 | Hub, P50: fuga con cada una de las otras causas a la vez y con una sonda que alterna 5 s mal y 5 s bien; fuga y luego `cerrada_por`=`sondas`; cada fila de «Agua que puede estar abierta» con cada `estado` de la válvula; vuelve la luz con `cerrada_por`=`bateria`; `ciego`=true antes de `config/state` | Siempre la 7 con `bloqueo_fuga`; la frase de agua abierta en cada estado que no sea `cerrada` ni `cerrando`, y con el estado sin conocer; la 8 hasta que el nodo reabra; la 1, la 3 y la 5, y no la 2, la 4 ni la 6 | La fuga tapada; «mantengo el agua cerrada» con la válvula sin cerrar; la 10 mientras espera la batería | host |
| FR-VIG-09 | Hub, P50: fuga con `cerrando` durante 8, 30 y 60 s, y luego `cerrada` o `falla`; cierre por batería, palanca a `abierta` y vuelve la luz; lo mismo con `falla` | Con 8 y 30 s, una sola frase, la del estado final, en ≤ 1 min desde `cerrada` o `falla`; con 60 s, la de agua abierta a los 45 s y después la del estado final; la 8 termina al volver la luz | «Mantengo el agua cerrada» en `cerrando`; la 8 pegada con la luz de vuelta y la válvula sin cerrar | host |
| FR-VIG-09 | Hub y tablet, P55: fuga con cada una de las otras causas y con varias; una sonda que alterna 5 s mal y 5 s bien; la causa termina; la fuga termina con la causa puesta; la casa se abre o se cierra; el hub se reinicia; las mismas causas sin fuga | Con la 7, la lista con cada causa una vez y en orden, en ≤ 1 min; la causa sale a más de 15 s de terminar; ningún Telegram ni `episodio` nuevo por la lista | La lista con otra frase; una causa que parpadea; la 10 o la 11 en la lista; la lista vacía por un reinicio del hub | host |
| FR-VIG-09 | Hub, regla (i): causas que alternan cada 3, 5 y 10 s; dos sondas fallan 1 s, se abre la casa y queda una floja; la válvula pasa de `cerrada` a `abierta` a los 40 s | Una frase en ≤ 1 min, de una causa vista en los últimos 15 s, con la válvula y la casa de ese momento | «Mantengo el agua cerrada» con la casa abierta, o con la válvula abierta | host |
| FR-VIG-11 | Hub con historial: casa cerrada, nivel −6 cm en 2 h; −4 cm; con riego; nivel inválido un tramo; un pico de 10 s | Un aviso solo en el primer caso | Aviso con dato inválido o por un pico | host |
| FR-VIG-12 | Hub: casa abierta, pulsos de 00:30 a 01:45; con un hueco de 20 min; de día; casa cerrada | Un aviso solo en el primer caso | Dos por noche | host |
| FR-VIG-13 | HA: `consumo_anormal` con `corte` y la válvula en `cerrada`, en `cerrando` 60 s y en `falla`; con `solo_aviso`; de la cola; `bloqueo_consumo` 3 días; `abrir` rechazado con `consumo` | Un aviso en ≤ 1 min desde que se sabe el estado; un recordatorio al día; el motivo del rechazo | «Agua cerrada» sin estarlo | host |
| FR-VIG-14 | HA: nodo sin la marca o con otro modo durante 5 y 15 min; nodo desconectado | Un aviso solo con 15 min | Aviso con el nodo desconectado (lo da FR-VIG-01) | host |
| FR-VIG-14 | HA: casa cerrada con `corte_consumo`=`sin_factor` durante 5 min, 15 min y 3 días; casa abierta | Un aviso solo pasados 10 min con la casa cerrada; no se repite | Un aviso por mensaje | host |
| FR-VIG-08 | Hub con el historial simulado de `nivel` y `medidor`: (a) 24 h con la casa cerrada (o la bomba cortada), el nivel quieto (≤ 2 cm) y 66 gal de entrada; (a2) lo mismo con la casa abierta y la bomba permitida; (a3) lo mismo sin las señales `casa_cerrada` ni `bomba/state`; (a4) como (a) pero con un periodo permitido (`consumo_permitido`) que cubre todo el día; (b) como (a) con 40 gal; (c) 15 días de caída de 0,8 cm por día sin entrada; (d) 10 días de la misma caída; (e) 15 días de caída con un llenado a mitad; (f) 15 días con una semana sin caída; (g) después de (a), 24 h con el nivel moviéndose más de 2 cm y luego otra vez quieto con 66 gal; (h) 14 días de caída, 7 sin caída y otra vez 14 de caída; (i) como (c) pero con la casa abierta y la bomba permitida; (j) como (c) pero con una semana de las dos cubierta por periodos permitidos (o con la casa abierta); (k) como (c) pero con una semana de las dos con solo 12 h sin consumo, y la misma con 30 h | (a) `nivel_atascado` en ≤ 1 h con la hora; (a2), (a3) y (a4) ningún aviso; (c) y (e) `nivel_deriva` en ≤ 1 h con la hora; (i), (j) y (k, con 12 h) ningún aviso, y (k, con 30 h) `nivel_deriva`; (g) y (h) un segundo aviso solo en el episodio nuevo; un solo aviso por episodio | Aviso en (a2), (a3), (a4), (b), (d), (f), (i), (j) o (k con 12 h); dos avisos del mismo episodio; aviso con menos historial que la ventana; cualquier orden a la válvula o a la bomba | host |
| FR-VIG-07 | HA de la casa y el nodo-agua con el lazo de nivel abierto de verdad (y, para la presión, la señal del sensor a menos de 0,3 V); o con el nodo desconectado del broker y otro cliente MQTT que publica `nivel` con `valido`=false una vez y luego `valido`=true; después `valido`=false dos veces seguidas con 60 s entre ellas; y un `nivel` retenido con `valido`=false que HA recibe al reconectar (una vez con HA caído 2 h, y otra reconectando HA o el broker menos de 60 s después de una publicación `valido`=false) | Con una sola publicación, ningún aviso; con dos seguidas, un aviso `nivel_invalido` (o `presion_invalida`) en el teléfono en ≤ 1 min con la hora, y uno solo mientras siga inválido; el retenido que llega al reconectar no avisa | Aviso con una sola publicación o con un retenido; dos avisos del mismo episodio; sin aviso a más de 1 min; cualquier orden a la válvula o a la bomba | field |
| FR-VIG-06 | HA de la casa; publicar desde otro cliente MQTT un `evento` `flotador_pegado` con el tópico del nodo | Un aviso en el teléfono en ≤ 1 min con la hora | Sin aviso; aviso a más de 1 min | field |
| FR-VIG-05 | HA de la casa; publicar desde otro cliente MQTT un `evento` `falla_nvs` (`init`) con el tópico del nodo | Un aviso en el teléfono en ≤ 1 min con el motivo y la hora | Sin aviso; aviso a más de 1 min | field |
| FR-VIG-04 | HA de la casa; `permitir_consumo` de 60 min desde otro cliente MQTT | Un aviso en el teléfono en ≤ 1 min con la hora de fin y la hora del evento | Sin aviso; aviso a más de 1 min | field |
| FR-VIG-03 | HA de la casa; aprovisionar por el portal con la sonda 8 inactiva | Un aviso en el teléfono en ≤ 1 min con `inactivas`=[8] y la hora | Sin aviso; aviso a más de 1 min | field |
| FR-VIG-02 | HA de la casa; cambiar `casa_cerrada` con la escena «Casa cerrada», con «Preparar llegada» y con un `config/set` manual desde otro cliente | Un aviso en el teléfono por cada cambio en ≤ 1 min, con el valor nuevo y la hora del evento | Un cambio sin aviso; aviso a más de 1 min | field |
| FR-VIG-01 | Cuatro cortes, uno cada vez: switch de la Pi, la Pi, el internet de la casa (desconectar el módem) y el nodo | En cada uno, aviso en el teléfono en ≤ 4 min desde el corte; con un solo `status` descartado en el relé del latido (FR-VIG-T13 de HA; hueco de 120 s), ningún aviso | Ningún aviso; aviso que llega por la Pi | field |

---

## Apéndice A — Constantes

Ver §4.4 (D1–D18, P1–P55, H-93, H-95, H-96) y §19. Los valores numéricos normativos salen de
esas dos tablas, de las restricciones de §2.2 (por ejemplo la referencia de los lazos,
3,0–3,6 V y 5 s) o del propio requisito cuando el propietario lo fijó en él (por ejemplo
FR-BOM-10). Hora (G6): servidor principal `sntp_host` o, vacío, `mqtt_host`, y respaldo
`pool.ntp.org`; hora en ≤ 30 s con el principal y ≤ 75 s solo con el respaldo; un intento
falla a los 30 s; sin hora, una petición cada ≤ 15 s (FR-TIME-A1, FR-TIME-A2).

## Relacionado

- FSD del piloto, versión 0.9.9 (`villa-nodo-clima-piloto`, `docs/Functionality/FSD-nodo-clima.md`)
- `docs/Method/` (CÓMO) · `docs/UserDocumentation/Manual-de-usuario.md` (OPERAR)
