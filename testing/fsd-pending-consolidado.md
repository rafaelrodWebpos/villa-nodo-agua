# `fsd_pending` consolidado para la próxima ronda del FSD (nodo-agua)

**Base:** `testing/test-plan.yaml` (bloque `fsd_pending`, 16 entradas) y FSD **0.8.30**, commit `9a83fd2` de `main`, 17-dic-2026. Documento de trabajo: **no cambia el FSD ni el plan**; el bloque `fsd_pending` queda como está hasta que la ronda lo consuma.
**Nivel de riesgo:** BAJO (documento) · **Regla que lo permite:** 4.1.
Cómo se comprobó «resuelto»: contra el texto del FSD 0.8.30, el código y los PR unidos que se citan; lo que no se pudo confirmar así queda como pendiente.

## Resumen
| Grupo | Entradas | Quién lo cierra |
|---|---|---|
| A. Decisión del propietario | 3 | Rafael |
| B. Requisito o texto nuevo del FSD | 5 | el FSD de la próxima ronda (revisor independiente, solo el diff) |
| C. Cambio de código, CI o plan (no es FSD) | 3 | PR aparte |
| D. Ya resueltas (se pueden quitar del bloque) | 6 | nadie; solo limpiar |

## A. Decisión del propietario (siguen abiertas)
| # | Tema | Qué falta decidir | Entrada (fecha · origen) |
|---|---|---|---|
| A1 | Casa abierta una semana y `nivel_deriva` | Esa semana cuenta como «sin caída»; tras 7 días el episodio termina y, si la fuga sigue, al cerrar la casa sale un aviso nuevo. Se acepta como recordatorio: ¿lo prefiere distinto? Si no, anotar en el FSD que es lo decidido | 16-dic · A-08, revisión independiente |
| A2 | Herencia de FR-CAI-A1…A4 y FR-TIME-A1/A2 | ¿Pasan a heredarse de clima (clima:FR-MQTT-10/11, clima:FR-TIME-07/08) o se quedan propios? Hoy son propios (FR-CON-A2 en vez de T27/FR-CON-09 y `eventos_perdidos` en el status) | 5-dic · FSD 0.8.20 (G2/G6) |
| A3 | Presupuesto de batería (C-HW-20) | Sumar el consumo del nodo, el lazo 4–20 mA y los optos (≤ 40 mA, ≈ 0,6 W con 14,6 V) y fijar la **autonomía pedida**. Es una cifra del propietario; sin ella no se puede escribir el requisito | 13-dic · FSD 0.8.25, P42 (hallazgo 7) |

## B. Requisito o texto nuevo del FSD
| # | Tema | Qué escribir | Pruebas relacionadas | Entrada |
|---|---|---|---|---|
| B1 | Línea «autoprueba» de la consola (§18) | Requisito nuevo: `v=1, motivo=arranque\|hora, res=ok\|falla, pieza=ok\|falla\|na[:detalle]`; piezas ads48/ads49/ads4a (falla tras 3 intentos seguidos), flotador (`falla:incoherente`, FR-BOM-10) y fin (`falla:ambas`); al arrancar (tope 60 s) y cada hora; sin ID de nodo, MAC, IP ni SSID. El FSD 0.8.30 no dice «autoprueba» en ninguna parte | TC-DIAG-A1 (host), TC-DIAG-A2 (banco); hoy con `verifies: []` | 13-dic · decisión de Rafael, punto 11 del «revisa todo» |
| B2 | `ma` en el tópico `nivel` | Agregar la corriente medida (`ma`) al payload cuando `valido=false`, para que el motor distinga AGU-NIV-01 (< 3,8 mA) de AGU-NIV-03 (> 20,5 mA). Comprobado: `pub_medida_json` no la publica. Mientras tanto TB-DIAG-NIV-03 sale **BLOQUEADO** | TC-DIAG-B1 (NIV-03) | 12-dic · A-34 F1 |
| B3 | Fila de puesta en marcha por canal analógico | En §3.5, fila `field`: «cada canal analógico uno por uno (8 sondas, nivel, presión, Vbat, Vref): el valor cae en su canal y no en el siguiente»; el procedimiento ya está en Manual-de-usuario §6.1 y en el modo Instalación de A-34. Comprobado: el FSD no tiene esa fila | ninguna; es prueba de villa (A-34, regla 4.10) | 12-dic · H-100, decisión del propietario |
| B4 | Medidor DAE: dos pruebas de banco | Declarar TC-MED-A13 (DAE-3, caudal alto con volumen conocido: pulsos = regla FR-MED-01 sobre la traza, cierre y apertura ≥ 50 ms, `galones_por_pulso` ± 5 %) y TC-MED-A14 (DAE-4, caudal bajo). Comprobado: no están en el plan. Es del **plan**, no del texto del FSD, pero viaja en la misma ronda | `tests/bench/protoboard_agua.py dae`; IMPORTANTE | 12-dic · `plan-medidor-dae.md` |
| B5 | Avisos de lectura: dos cosas sin texto | (a) Los ayudantes de `ha/paquetes/avisos_lectura.yaml` son únicos para todos los nodos `agua-*`: con dos nodos de agua en una casa (D25) se mezclarían; separarlos por nodo si la casa llega a tener más de uno. (b) El FSD no dice que el `ts` de un retroceso (de más de 10 min) pasa a ser el punto de partida y reinicia los contadores: hoy solo lo dice el comentario del paquete (grep «retroceso» en el FSD: 0 resultados) | TC-VIG-A4 | 16-dic · A-09, revisión independiente |

## C. Cambio de código, CI o plan (no tocan el texto del FSD)
| # | Tema | Qué hacer | Riesgo del PR | Entrada |
|---|---|---|---|---|
| C1 | Comentario de `ES_GPIO_MEDIDOR` | En `components/es/include/es.h:26` dice «reed del medidor a GND»; pasa a «salida del opto a GND (C-HW-32, C-HW-35)». Solo comentario, comprobado que sigue con el texto viejo. Va en el próximo PR de firmware | ALTO (firmware a un nodo: autoriza Rafael) | 13-dic · FSD 0.8.25, P42 |
| C2 | Filtro `subida_max_cm` de la regla de deriva | El filtro (1 cm) descarta las subidas grandes pero deja pasar las bajadas iguales; con ruido de 0,3 cm, ≈ 20 % de falsos positivos (simulado), con 0,5 cm casi todos. **Antes de conectar `nivel_deriva` al hub real:** medir el ruido real de la sonda en la puesta en marcha, o hacer el filtro simétrico o por tramo | por decidir; el motor es `diagnostico/motor.py` | 16-dic · A-08, revisión independiente |
| C3 | Bloque `verifies: []` del plan que dice «requisito en fsd_pending» | Cuando B1 y B2 entren al FSD, poner su ID en `verifies` de TC-DIAG-A1/A2 y TC-DIAG-B1 (líneas 694, 714, 740, 774 del plan; las puertas no se tocan) | BAJO | consecuencia de B1/B2 |

## D. Ya resueltas (limpiar del bloque en la ronda)
| # | Tema | Cómo se resolvió |
|---|---|---|
| D1 | Telegram por falta de hora y caídas (FSD 0.8.20, modos 9, 19, 20) | **Decidido** por el propietario el 5-dic-2026: sin aviso por Telegram por ahora; solo se ve en HA. La propia entrada lo dice |
| D2 | `sntp_host` en `scripts/ci/c_cfg_01.py` | Resuelto: la lista de campos de cadena (`CAMPOS`) incluye `NTP` (case-insensitive), que cubre `sntp_host`; commit `813643a` (G6) |
| D3 | Pinza SCT-013 de 100 A contra C-HW-25 | **Resuelto** el 13-dic (Rafael, opción a): la de 100 A queda para el nodo de energía y se compra la SCT-013-030; C-HW-25 no cambia (FSD 0.8.30 sigue con la 030) |
| D4 | Párrafo «Finales» de §5.3 frente al firmware | Resuelto en #127 («Finales» dice lo del firmware, decisión 1-1) |
| D5 | Final perdido ≠ palanca (V22/V24) | Resuelto: decisión del propietario 2-1 del 16-dic, texto en el FSD («Final perdido ≠ palanca» [user, 2026-12-16]) y firmware en #128 |
| D6 | A-34: citar AGU-NIV-01…06 en los modos de falla y declarar TB-DIAG-NIV-01…06 | Resuelto: columna «Procedimiento A-34» en §4.5–§4.8 (#126) y TC-DIAG-B1 declarada en el plan con los seis casos (#129) |

## Orden sugerido para la ronda
1. **Primero A1–A3** con Rafael (A3 pide una cifra y A1 un sí/no): sin ellas, B no se puede cerrar.
2. **Un solo FSD 0.8.31** con B1, B2, B3 y B5 (una sola versión por ronda, regla 3.6) y modos de falla completos (sección 7 de las reglas); B4 va en el plan en el mismo PR.
3. **C1 en el próximo PR de firmware** (necesita autorización de Rafael); C2 cuando haya medida de ruido real en la villa; C3 después de B1/B2.
4. **Quitar D1–D6 del bloque** `fsd_pending` en ese mismo PR del plan (con `yaml.safe_load` antes de agregarlo).

## Observaciones
- El plan dice «11 menciones de `fsd_pending`», pero hay **16 entradas** en el bloque; el conteo que se ve con `grep` mezcla comentarios con entradas.
- El ID de B1 («H-??») no existe todavía: pedirlo al PM, no se inventa (regla 2.3).
