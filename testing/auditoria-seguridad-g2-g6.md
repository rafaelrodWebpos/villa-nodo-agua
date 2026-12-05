# Auditoría de seguridad S1 — ronda G2/G6 (FSD 0.8.20)

- **Fecha:** 2026-12-05
- **Diff revisado:** `4675057..30cde70` (components, main, sdkconfig.defaults, CMakeLists.txt, partitions.csv, scripts/ci)
- **Revisor:** sesión independiente (Opus nuevo, sin memoria ni conclusiones de la sesión que escribió el código), con la lista mínima de 8 puntos de `auditoria-seguridad.md` (H-81).
- **Evidencia que recibió:** el repo, el FSD 0.8.20, el plan, host 109/109, C-CFG-01 limpio y los runs de CI 47570242301, 47571266645, 47571837811 y 47572216840.
- **Registro:** H-99 (decisiones del PM).

## Veredicto

**OPEN.** Ningún hallazgo crítico ni alto. **Puerta trasera en el diff: no.**

## Hallazgos

| ID | Sev. | Dónde | Qué pasa | Propuesta | Decisión |
|---|---|---|---|---|---|
| S1-G-01 | baja | main/main.c:467-468 | La línea E6 `sntp: inicio <srv>` escribe ahora `sntp_host` o `mqtt_host`. Si un log de la casa se guardara como evidencia en el repo público, publicaría su IP. En el banco es 192.168.4.x (permitido). | Búsqueda en la CI de IPs fuera de 192.168.4.x en `testing/**`, o taparlas al guardar | (a) aprobada por el propietario: `scripts/ci/ips_evidencia.py` en el job config-checks (también `test-results/**`) |
| S1-G-02 | info | main.c:467-471; lwIP | NTP sin autenticación (`SNTP_CHECK_RESPONSE=0`): alguien en la LAN puede poner una hora falsa. Efecto limitado a `ts` y la hora del ejercicio; FR-TIME-A4/A5 impiden que adelante o repita nada | Riesgo conocido; opcional en `fsd_pending` | — |
| S1-G-03 | info | main.c:470 | `esp_sntp_setservername` guarda el puntero a `s_cfg`; seguro mientras `s_cfg` solo se escriba al arrancar | Comentario o copia propia si algún día se recarga la config en marcha | — |
| S1-G-04 | info | main.c:625, publicador.c | `status` en 384 bytes: el peor caso teórico (~419) no se alcanza con valores reales; si pasara, no se publica y no queda log | Subir a 512, prueba del peor caso y línea de log | — |
| S1-G-05 | info | portal_config.c, main.c | Un rollback a ≤ 0.8.19 con la NVS ya en v2 abre el portal | Para S3 | — |
| S1-G-06 | info | components/ota | Núcleos OTA compilados pero sin llamar; `CONFIG_NODO_OTA=n` | Para S3 | — |
| S1-G-07 | info | scripts/ci/c_cfg_01.py | La regla de servidores compilados es heurística | La prueba real es la captura de tráfico (CR-TB-04) | — |
| S1-G-08 | info | components/hora/hora.c:60-66 | Con hora válida, una resincronización fallida vuelve a intentarse en 1 h al principal; no prueba el respaldo | Confirmar la lectura de FR-TIME-A2 | lectura del FSD: «el primero de cada resincronización va al principal» |

## Lo que no se pudo comprobar

Tráfico real en el banco (CR-TB-04); peor caso de `status` con el `fw` de producción; migración v1→v2 en una placa real; CVE de ESP-IDF 6.0 (sin red); tiempos reales de lwIP al cambiar de servidor (≤ 30 s y ≤ 75 s, bancos TC-TIME-A3/A4).
