# Revisión independiente — FSD 0.8.22 → 0.8.23 (13-dic-2026)

Revisor independiente (subagente, sin la conclusión del autor), solo el diff `origin/main..d53a8c0`
en `docs/` y `testing/`, contra la puerta `testing/gates/01-load-defined.md` y la plantilla de modos
de falla del propietario.

**Veredicto de la puerta 01: OPEN.** Comprobaciones mecánicas: los tres planos existen; ningún
`(propuesto`, `(assumed)` ni `{{…}}`; «129 IDs; sin contrato: []». §4.6 recorre los 20 modos con las
7 columnas. El formato de A12 coincide con `diag_nivel.c` y su prueba de host; `status` cada 60 s
(`main/main.c`, `PERIODO_CICLO_MS`) es compatible con el vigilante a 3 min. Sin MAC, IP, ID de nodo,
nombre de la villa ni secretos en el diff.

| # | Sev. | Hallazgo | Resolución (commit siguiente a d53a8c0) |
|---|---|---|---|
| 1 | alta | Contrato de FR-VIG-01 «broker parado 90 s, ningún aviso» al filo: con la reconexión de hasta 75 s, el hueco puede pasar de 180 s | Cambiado a «un solo `status` descartado en el relé del latido (hueco de 120 s)» |
| 2 | media | «3 min son 3 publicaciones perdidas» es inexacto | P36 e historial: «avisa con 2 `status` seguidos perdidos; uno suelto (120 s) no» |
| 3 | baja | Modo 2 de §4.6: lo que cuenta es el hueco entre dos `status` | Corregido |
| 4 | media | Propuesta 0.8.24: el cálculo de `ejercicio_dias` = 36 estaba mal (cae el lunes) | Corregido a 35, con el cálculo por el reloj monótono (P35) |
| 5 | media | Propuesta 0.8.24: FR-BOM-11 con `nivel_critico_pct` daría falsos avisos | Umbral propio `nivel_flotador_pct` menos un margen; fusible en el lado de 12 V; «regla 4.10 del propietario» |
| 6 | baja | A12 con corriente negativa (lazo abierto) no casaba con el regex | Fila A12 admite el signo; regex de la prueba de host con `-?` y caso nuevo |
| 7 | baja | `testing/analisis-cortes-parciales.md` seguía con T = 15 min | Anotado «desde la 0.8.23: 3 min» |
| 8 | baja | `nivel_valido` cambia con una sola medida (regla 7.2) | A `fsd_pending` (fuera del diff; firmware) |
| 9 | baja | El modo 12 no cita AGU-NIV-01…06 | Se deja para la F3 de A-34, como dice su nota en `fsd_pending` |
