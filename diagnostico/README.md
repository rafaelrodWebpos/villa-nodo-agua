# Diagnóstico guiado A-34 — nodo-agua (fase F1, sin hardware)

El sistema detecta qué señal **falta**, **sobra**, está **fuera de rango** o **atascada**, si la
falla es **fija**, **intermitente** o una **deriva** lenta, y guía paso a paso (Sí/No, con «qué debes
ver») hasta la pieza. Por ahora vive aquí; más adelante se muda al repo del hub.

| Archivo | Qué es |
|---|---|
| `procedimientos/AGU-NIV-01…06.yaml` | Los 6 procedimientos del nivel de la cisterna (formato 1) |
| `sintomas.yaml` | Base de síntomas con los campos de HARNESS (`villa-nodo-clima-piloto` testing/sintomas.md: código, firma, causa probable, primer paso físico = foto o mirar, prueba; más `siguiente_paso` con el multímetro): AGU-SIN-01…07, cable cortado, sulfatado o en otro pin. La valida `../scripts/ci/sintomas_check.py` (CI) |
| `esquema.py` | El formato 1 (descrito arriba del archivo) y su validador; `cargar()` lee y valida todos |
| `motor.py` | Motor de reglas: `diagnosticar(historial, procedimientos)`, `desde_mqtt(...)` y `Guia` (paso a paso). Solo biblioteca estándar, local, sin internet |
| `revisiones.py` | Motor de revisiones sugeridas: `sugerir(aviso, lecturas)` da las fallas probables de `historico_fallas.yaml` ordenadas, o «no sé». Solo host, sin conectar a nada; pruebas en `../tests/host/test_revisiones.py` |
| `avisos_lectura.py` | Avisos de lectura del hub (`nivel_atascado` solo con tramos sin consumo —casa cerrada o bomba cortada—, y `nivel_deriva` con ventana móvil de 14 días): `evaluar(historial, ahora, estado)` da los avisos nuevos, uno por episodio. Solo host, sin conectar. Pruebas: `../tests/host/test_avisos_lectura.py` |
| `avisos_consumo_hub.py` | Avisos del hub del cierre por consumo (FR-VIG-11 `nivel_baja_sin_causa`, FR-VIG-12 `consumo_nocturno`): `evaluar(historial, ahora, estado)`. Solo host, sin conectar. **No se encienden sin el paquete de Home Assistant `ha/paquetes/avisos_consumo.yaml` (PR #285) instalado:** se callan cuando el nodo publica `consumo_anormal`, y ese aviso lo dice ese paquete; sin él no lo diría nadie. Qué historial hay que conservar: arriba del archivo. Pruebas: `../tests/host/test_avisos_consumo_hub.py` |
| `lecturas_motor.yaml` | De dónde sale cada lectura del motor de revisiones: publicada (tópico del FSD §13.1), derivada por el hub o pendiente (el nodo todavía no la publica: `nivel_ma`, `adc_0x4a`, …). Comprobada en CI por `../tests/host/test_lecturas_motor.py` |
| `textos_fallas.yaml` | Para cada una de las 12 fallas: texto del propietario (2 líneas, sin jerga) y del técnico (pasos, herramienta, tiempo). Exigido por `../scripts/ci/textos_fallas_check.py` (CI) |
| `../scripts/ci/diagnostico_check.py` | CI: formato válido y cada procedimiento con su prueba de banco escrita |
| `../tests/host/test_diagnostico.py` | Pruebas de host con historiales simulados para cada código |
| `../tests/bench/diagnostico_banco.py` | Prueba de banco que provoca cada falla con el protoboard (escrita, sin correr) |
| `../scripts/bench/diagnostico.sh` | La prueba de banco con un comando; `../scripts/diagnostico/verificar_banco.py` la juzga |

## Códigos

| Código | Lo que ve el sistema | Tipo / patrón | Regla |
|---|---|---|---|
| AGU-NIV-01 | Lazo en 0 mA (< 3,8 mA ≥ 10 s) | falta / fija | `umbral` sobre `nivel_ma` |
| AGU-NIV-02 | Va y viene entre válido y 0 mA (> 3 cambios en una hora o ≥ 2 episodios en 24 h) | falta / intermitente | la misma; el motor reparte por patrón |
| AGU-NIV-03 | > 20,5 mA ≥ 10 s | fuera_rango / fija | `umbral` |
| AGU-NIV-04 | `falla_adc` del 0x4A | falta / fija | `estado` sobre `adc_0x4a`; prevalece sobre 01–03 |
| AGU-NIV-05 | El nivel no cambia más de 2 cm en 24 h y el DAE contó ≥ 50 gal | atascada / fija | `atascada` |
| AGU-NIV-06 | Baja ≥ 0,5 cm por cada 24 h sin consumo, todas las semanas, ≥ 14 días | fuera_rango / deriva (preventivo) | `deriva` |

Los umbrales salen de los YAML (una sola fuente) y del FSD (FR-NIV-02, C-HW-27, C-HW-31).

## Comandos

```bash
python3 scripts/ci/diagnostico_check.py          # formato (CI)
python3 tests/host/test_diagnostico.py           # motor con historiales simulados (CI)
scripts/bench/diagnostico.sh TB-DIAG-NIV-01      # banco: provoca la falla y verifica (todavía sin correr)
```

## Límite conocido

Con el tópico `nivel` de hoy, una lectura inválida no dice si la corriente quedó baja o alta: el
motor da AGU-NIV-01 (lo más común) con AGU-NIV-03 de alternativa. Para distinguirlos, el nodo tiene
que publicar `ma` (anotado en `fsd_pending` de `testing/test-plan.yaml`).
