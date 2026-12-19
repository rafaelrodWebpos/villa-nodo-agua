# Pedido de auditoría reforzada — P-07 (galones) · NO LANZADO

**Estado: escrito, sin lanzar.** Una sola auditoría, **al terminar la fase 2**, sobre **#178 y la fase 2 juntas**, antes de instalar en el nodo de agua (puerta del nodo crítico). #178 no se une hasta el «autorizo» de Rafael. Quien audita recibe la evidencia, no la conclusión (regla 3.7).

## Qué se audita
- **Diff:** `git diff main...contrato/p07-galones` (PR #178; 27 archivos, +223 −183). Firmware: `components/medidor/medidor.c`, `components/medidor/include/medidor.h`, `components/ha_discovery/ha_discovery.c`, `main/proteccion_tarea.c` (38 líneas). El resto: HA, diagnóstico, FSD 0.8.31, pruebas y documentos.
- **Fase 2** (todavía NO escrita): `testing/p07-fase2-consumos.md` (valores en litros y en galones, migración de la configuración guardada).
- **Contrato:** `medidor` pasa de `total_l`/`caudal_lh` a `total_gal`/`caudal_gph`; la NVS del medidor pasa de la versión 1 (litros) a la 2 (galones).

## Riesgos que vi (y qué hice)
1. **Migración de la NVS v1→v2** (`med_total_cargar`): la v1 se divide entre 3,78541; la v2 se guarda con el siguiente pulso (si reinicia antes, vuelve a convertir igual).
2. **NVS corrupta:** se rechaza NaN, infinito, negativo, versión desconocida y totales > 1e9 (uno enorme no cabría en el JSON y dejaría mudo el tópico `medidor`). Cero se acepta. Con prueba de host.
3. **Regresión de imagen:** un nodo con la v2 que vuelva a una imagen vieja la ignora y el total arranca en 0 (se pierde el total; no es riesgo de seguridad).
4. **Alarmas:** el total y el caudal solo se publican; la fuga y el cierre no leen el medidor. Las alertas de consumo siguen en litros hasta la fase 2 (`med_sumar` devuelve litros).
5. **Pérdida de datos entre unidades:** HA, el diagnóstico (`nivel_atascado` ≥ 50 gal, antes 200 L ≈ 52,8 gal: 5 % más bajo) y los historiales viejos (el motor sigue leyendo `total_l`).
6. **Fase 2 (cuando se haga):** renombrar claves de configuración guardadas (`consumo_alerta_l`, `consumo_diario_l`) puede perder lo configurado si no se migra; los avisos `consumo_casa_cerrada` cambian el campo `l` por `gal`.
7. **Alcance:** firmware de un nodo crítico (agua). El PM pidió esta auditoría reforzada antes de instalar.

## Lo que NO está probado
- **Imagen de banco:** solo se compiló la de producción (ESP-IDF v6.0.3, esp32s3: sin warnings; 1.050.368 bytes, 67 % libre; `build_checks.py` pasa).
- **Flasheo:** no se flasheó ningún nodo.
- **Migración real de la NVS:** solo hay prueba de host de la función pura; no se probó con un nodo que traiga la v1 guardada.
- **Pruebas de banco** (`test_med_pulsos`, `test_senales_reales`, `test_medidor_reposo`): solo compilan, no se corrieron.
- **Calibración del medidor:** supuesto de fábrica (1 pulso = 1 galón); DAE-1 pendiente de la instalación.
- La línea DAE del protoboard está desmontada desde el 19-dic (ver `testing/procedimiento-tc-diag-b1-dae.md` §0.1).

## Qué se le pide al auditor
Cuatro cosas: (a) la migración de la NVS (corrupción, cero, desborde, regresión de imagen); (b) que ninguna protección dependa de la unidad vieja; (c) que la fase 2 no pierda la configuración guardada de un nodo instalado; (d) que el contrato nuevo (`total_gal`, `caudal_gph`, `gal`, `gal/h`) quede igual en el FSD, el código, HA y las pruebas.
