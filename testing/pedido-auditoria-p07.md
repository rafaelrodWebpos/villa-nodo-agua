# Pedido de auditoría reforzada — P-07 (galones) · NO LANZADO

**Estado: escrito, sin lanzar.** Una sola auditoría, **al terminar la fase 2 y el evento `ciego`**, sobre **#178 (fase 1), #182 (fase 2) y #185 (evento `ciego`) juntos**, antes de instalar en el nodo de agua (puerta del nodo crítico). #178, #182 y #185 no se unen ni se instalan hasta el «autorizo» de Rafael (19-dic) y esta auditoría. #184 es solo documento (FSD 0.8.33) y va debajo de #185; lo revisa el PM. Quien audita recibe la evidencia, no la conclusión (regla 3.7).

## Qué se audita
- **Diff:** `git diff main...contrato/p07-galones` (PR #178; 27 archivos, +223 −183). Firmware: `components/medidor/medidor.c`, `components/medidor/include/medidor.h`, `components/ha_discovery/ha_discovery.c`, `main/proteccion_tarea.c` (38 líneas). El resto: HA, diagnóstico, FSD 0.8.31, pruebas y documentos.
- **Fase 2** (PR #182, rama `contrato/p07-fase2-consumos`, apilada sobre #178; riesgo ALTO): `git diff contrato/p07-galones...contrato/p07-fase2-consumos`; `testing/p07-fase2-consumos.md` (valores en la unidad anterior y en galones, migración de la configuración guardada: `components/configuracion` `cfg_migrar_v2` y `cfg_cargar` con las versiones 1 a 3, `main/proteccion_tarea.c` con `CFG_VER 3`). Lleva además la limpieza de los restos de la unidad anterior en el FSD (solo texto).
- **Evento `ciego`** (PR #185, rama `firmware/ciego-evento`, apilada sobre #184 y por tanto sobre #182; riesgo ALTO): `git diff doc/fsd-0.8.33-a17-a19...firmware/ciego-evento` (13 archivos). Firmware: `components/proteccion/proteccion.c` y `include/proteccion.h` (`PEV_CIEGO`, `ciego_activo`: un evento por episodio de `g_ciego`, en el ciclo en que empieza), `main/proteccion_tarea.c` (publica `ciego`), `components/eventos/cola_eventos.c` (crítico). FSD 0.8.34: P47 y FR-SON-06. **No cambia ninguna fila de la válvula ni de la bomba**: el `aplicar_val(VEV_CIEGO)` (V24) queda igual.
- **Contrato:** `medidor` pasa de `total_l`/`caudal_lh` a `total_gal`/`caudal_gph`; la NVS del medidor pasa de la versión 1 (unidad anterior) a la 2 (galones).

## Riesgos que vi (y qué hice)
1. **Migración de la NVS v1→v2** (`med_total_cargar`): la v1 se divide entre 3,78541; la v2 se guarda con el siguiente pulso (si reinicia antes, vuelve a convertir igual).
2. **NVS corrupta:** se rechaza NaN, infinito, negativo, versión desconocida y totales > 1e9 (uno enorme no cabría en el JSON y dejaría mudo el tópico `medidor`). Cero se acepta. Con prueba de host.
3. **Regresión de imagen:** un nodo con la v2 que vuelva a una imagen vieja la ignora y el total arranca en 0 (se pierde el total; no es riesgo de seguridad).
4. **Alarmas:** el total y el caudal solo se publican; la fuga y el cierre no leen el medidor. Las alertas de consumo siguen en la unidad anterior hasta la fase 2 (`med_sumar` devolvía esa unidad).
5. **Pérdida de datos entre unidades:** HA, el diagnóstico (`nivel_atascado` ≥ 50 gal, antes 52,8 gal: 5 % más bajo) y los historiales viejos (el motor sigue leyendo `total_l`).
6. **Fase 2 (cuando se haga):** renombrar claves de configuración guardadas (`consumo_alerta_l`, `consumo_diario_l`) puede perder lo configurado si no se migra; los avisos `consumo_casa_cerrada` cambian el campo `l` por `gal`.
7. **Alcance:** firmware de un nodo crítico (agua). El PM pidió esta auditoría reforzada antes de instalar.

## Riesgos del evento `ciego` (#185)
8. **Seguridad de la válvula:** el evento solo se suma; la decisión de cerrar sigue en `aplicar_val(VEV_CIEGO)` con las mismas condiciones. Revisar que emitir antes no cambie el orden de las salidas del ciclo.
9. **Sin tope de re-armado:** un ciego que va y viene cada pocos segundos (falla suelta en el límite de 5 s) emitiría un evento por cada ida; la cola de FR-PUB-04 lo acota (cae el más viejo) y queda en `fsd_pending`.
10. **Cola de eventos:** `ciego` entra en la lista de críticos; comprobar que no desplaza a `fuga` (la cola descarta primero lo que no es `fuga`).
11. **Compatibilidad:** un HA o hub que no conozca `ciego` lo ignora o lo muestra sin texto; el texto de `ha/avisos_texto.yaml` ya existe, el cableado en HA y hub es otro PR.

## Lo que NO está probado
- **Imagen de banco:** solo se compiló la de producción (ESP-IDF v6.0.3, esp32s3: sin warnings; 1.050.368 bytes, 67 % libre; `build_checks.py` pasa).
- **Flasheo:** no se flasheó ningún nodo.
- **Migración real de la NVS:** solo hay prueba de host de la función pura; no se probó con un nodo que traiga la v1 guardada.
- **Pruebas de banco** (`test_med_pulsos`, `test_senales_reales`, `test_medidor_reposo`): solo compilan, no se corrieron.
- **Calibración del medidor:** supuesto de fábrica (1 pulso = 1 galón); DAE-1 pendiente de la instalación.
- **Evento `ciego`:** solo pruebas de host (el núcleo y la cola; con la emisión quitada la prueba falla) y la CI `build`; sin imagen, sin banco, sin HA/hub reales.
- **Fase 2:** imagen, flasheo, migración real de la NVS (v1/v2 → v3) y pruebas de banco solo compiladas; ver `testing/p07-fase2-consumos.md`.
- La línea DAE del protoboard está desmontada desde el 19-dic (ver `testing/procedimiento-tc-diag-b1-dae.md` §0.1).

## Qué se le pide al auditor
Cinco cosas: (a) la migración de la NVS (corrupción, cero, desborde, regresión de imagen); (b) que ninguna protección dependa de la unidad vieja; (c) que la fase 2 no pierda la configuración guardada de un nodo instalado; (c2) que el evento `ciego` no cambie ninguna decisión de la válvula ni empuje fuera de la cola un evento de `fuga`; (d) que el contrato nuevo (`total_gal`, `caudal_gph`, `gal`, `gal/h`) quede igual en el FSD, el código, HA y las pruebas.
