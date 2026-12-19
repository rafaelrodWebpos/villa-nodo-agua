# P-07 fase 2 — consumos de la casa cerrada en galones (HECHA en el PR de la rama `contrato/p07-fase2-consumos`, apilado sobre #178; FSD 0.8.32)

Regla del propietario: nunca litros, solo galones. La fase 1 (#178) pasó el contrato `medidor`, HA y el diagnóstico. Esta fase pasa lo que sigue en litros. **Hecha el 19-dic-2026; sin unir, sin flashear, sin banco.** Es cambio de firmware de un nodo crítico (agua): necesita la autorización de Rafael para ese PR y la auditoría reforzada de la puerta del nodo crítico antes de instalar.

| Qué | Valor de hoy (litros) | Valor nuevo (galones) | Rango de hoy → nuevo |
|---|---|---|---|
| `consumo_alerta_l` → `consumo_alerta_gal` (alerta por hora con `casa_cerrada`, P32) | 20 L en la ventana | **5 gal** (20 L = 5,28) | 5–1000 L → **1–250 gal** |
| `consumo_diario_l` → `consumo_diario_gal` (umbral diario, P34) | 50 L en 24 h | **13 gal** (50 L = 13,2) | 10–2000 L → **3–500 gal** |
| Aviso `consumo_casa_cerrada`, campo `l` (motivo `hora` y `diario`) | `l`: litros | `gal`: galones | — |
| Líneas de consola `eve: consumo_casa_cerrada … l=` | litros | `gal=` | — |
| Banco: `test_med_pulsos` (TC-MED-A5…A8: 25 L, 26,5 L, 11,4 L, `consumo_alerta_l`=1000, `consumo_diario_l`=10) | litros | galones (p. ej. 6,6 gal, 7 gal, 3 gal, alerta 250, diario 3) | — |

Qué hay que hacer en esa fase:
- `components/configuracion` (`configuracion.c`, claves y rangos), `components/medidor` (la evaluación sigue con los litros que devuelve `med_sumar`, hay que pasarla a galones o convertir en un solo lugar), `main/proteccion_tarea.c` (`s_mcfg.alerta_l`/`diario_l`, los `ESP_LOGW` y el JSON del aviso).
- **Migración de la configuración guardada:** las claves `consumo_alerta_l` y `consumo_diario_l` que ya estén en la NVS de un nodo se convierten a galones (÷ 3,78541, redondeando y dentro del rango nuevo); si no, un nodo instalado perdería lo que el propietario configuró. Prueba de banco `test_conserva_config.py` (hoy usa `consumo_diario_l`=80).
- FSD: P32, P34, FR-MED-05, FR-MED-09, §14 (catálogo de configuración) y el contrato de eventos; `fsd_version` nueva.
- HA y la guía de avisos: textos del aviso `consumo_casa_cerrada`.
- Un historial o un hub que lea el campo `l` de los avisos viejos debe seguir entendiéndolo (o se avisa que cambió).
