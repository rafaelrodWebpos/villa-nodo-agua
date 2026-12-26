# Procedimiento de TC-DIAG-B1 con el medidor DAE (caso TB-DIAG-NIV-05) — A-04

**Estado (22-dic-2026): CORRIDO con aire y PASA** (18-dic y 20-dic; §0 y el estado por caso en `testing/test-plan.yaml`). El medidor DAE AS200U-75P (1 pulso por galón) está en casa. La variante con agua (cubeta) no se ha corrido: va en la instalación. Antes de repetir, rearmar la línea (§0.1) y que Rafael diga «banco libre».
**Nivel de riesgo:** IMPORTANTE (diagnóstico, no corta nada) · **Regla que lo permite:** 4.1 (CI + prueba corta de banco; sin 24 h).
Relacionado: `testing/runbook-banco-2026-12-17.md` §4 (los otros cinco casos), `testing/plan-medidor-dae.md` (DAE-1…4), `tests/bench/diagnostico_banco.py` (`caso_05`), `diagnostico/procedimientos/AGU-NIV-05.yaml` (`prueba_banco`).

## 0. Variante con aire (18-dic-2026, decisión de Rafael) — es la que se corrió

Rafael sopla aire por el medidor, sin cubeta, manguera ni llave, hasta que la esfera avance **5 galones** (5 pulsos del reed). Las cuentas van en **galones**.
- **Qué prueba:** la ruta del pulso (reed → 1 kΩ → línea DAE → GPIO 18 → contador del nodo → MQTT → motor). Resultado del 18-dic: **PASA** (10 galones contados, 8 dentro de la ventana; primera causa `venteo_tapado`).
- **Calibración: supuesto de fábrica** (1 pulso = 1 galón; decisión de Rafael). No se mide. **DAE-1 (agua real) queda pendiente de la instalación** y no bloquea. El ±10 % de la cubeta (§4.2) queda fuera de esta variante.
- **Pasos de Rafael con aire:** (1) pulsa Enter en cuanto salga el aviso, **antes de soplar** y en menos de 60 s; (2) espera 1 min sin tocar el medidor; (3) sopla hasta 5 galones, antes de los 8 min desde el Enter (5 pulsos = 5 galones; 4 quedan justos y 6 también pasan); (4) no toca nada hasta el final de los 10 min; (5) al aviso final pulsa Enter.
- Los pulsos soplados **antes** del minuto de espera no cuentan como la tanda de la prueba.
- Las secciones de abajo (cubeta, manguera, llave, galones) son de la variante con agua, que se hace en la instalación.

## 0.1 Paso previo: rearmar la línea DAE (columna 8). **Desmontada desde el 19-dic-2026, ~7:10 a. m.**

Rafael desmontó la línea del medidor DAE para evitar ruido durante las etapas críticas de HARNESS. **No es una falla**: sin esa línea el nodo lee `pulsos=0` y no hay que diagnosticar GPIO 18 ni pulsos como defecto. Para repetir TB-DIAG-NIV-05 o `protoboard.sh dae`, primero se rearma, **de uno en uno, con parada y multímetro** (3,3 V en la col 8 de arriba tras cada paso), con la **ES32-A** sin reiniciar (el reinicio formal va después del montaje):

| Paso | Dispositivo | Qué se monta | Qué debe ver Rafael |
|---|---|---|---|
| A | Protoboard (Steren 830) | Mirar: columna **8** vacía arriba y abajo, vecinas libres, rieles + y − a la vista; el cable **morado** sigue en la **col 50** (no se saca) y el divisor R1/R2 y los ADS siguen puestos | Nada nuevo; 8 sondas secas |
| B | Protoboard | **10 kΩ**: col 8 mitad de arriba ↔ riel de **positivo** (3,3 V) | 3,3 V en la col 8 de arriba |
| C | Protoboard | **100 nF**: col 8 mitad de arriba ↔ riel de **negativo** (conectado a G de la ES32-A) | Sigue 3,3 V |
| D | Protoboard | **1 kΩ** cruzando el canal central: col 8 arriba ↔ col 8 abajo | Sigue 3,3 V |
| E | Protoboard | **Reed** del medidor (2 hilos): hilo 1 al riel de **negativo** (firme, tirón suave), hilo 2 a la col 8 **abajo** | 3,3 V en la col 8; sin cambio de las sondas |
| F | **ES32-A** (SLOT2) — **paso delicado** | Dupont hembra–macho: hembra en el pin serigrafiado **«18»** (12.º desde G con el USB-C hacia abajo, 11.º desde los dos 3V3, justo después del pin «8»); macho en la col 8 mitad de arriba. **No rozar el cable blanco del pin «8»** (SDA común de las tres azules: tocarlo deja ciegas las 3 y cierra la válvula) | Sin reinicio de la ES32-A, sin `falla_adc` ni `falla_sonda`, `med: pulsos=0` |

Comprobación antes de lanzar (solo software, la hago yo): `med: pulsos=0` sin eventos nuevos y, al soplar aire hasta 5 galones, `med: pulsos=5 total_gal=5.00` en la siguiente línea (sale cada 60 s). Un hilo de negativo desconectado da `pulsos=0` aunque la esfera avance (pasó el 18-dic). Si una resistencia se suelta, las 8 sondas pasan a «abierta» (ciego); se asienta con el dedo y se espera a que vuelvan a «seca» antes de seguir.

## 0.2 Propuesta (26-dic-2026, A-42, sin decidir): NIV-05 sin soplar y sin tiempo

El código que comprueba cambió desde el firmware con que pasó (`git diff c6aa677 6f044b8 -- components/medidor main/proteccion_tarea.c`:
el total y el caudal pasaron a galones), así que NIV-05 no se da por pasada con el firmware nuevo. La señal real del medidor ya pasó el 18 y
el 20-dic, y su parte eléctrica no cambió: falta ver que el nodo nuevo cuente galones y que el diagnóstico los reconozca.

- **Cómo:** la Pi hace de contacto del medidor en el GPIO 18 de la ES32-A (tira a masa o suelta, nunca pone 3,3 V). El programa deja el nivel quieto
  con el DAC, manda 5 pulsos en 10 minutos y graba. Nadie sopla ni mira un reloj.
- **Manos:** un cable y la resistencia de 10 kΩ del GPIO 18 (C-HW-32), puestos antes de empezar y quitados al final.
- **No consta:** en qué agujero está BCM 6 en el banco ni si quedan huecos en la columna 8. Irían como pasos «mira» antes de mover nada.
- **Regla 4.10:** los simuladores nuevos están pausados. Hace falta que el propietario diga si este cable cuenta como uno. Si no se hace, NIV-05
  se cubre en la puesta en marcha de la villa con agua real (DAE-1).

## 1. Qué prueba
Nivel de cisterna **fijo** (el lazo 4–20 mA se deja en 12 mA con el MCP4728 de la Pi) mientras el medidor **real** cuenta consumo. El motor de diagnóstico, pasado por el historial grabado en MQTT, debe dar **AGU-NIV-05** («nivel atascado con consumo») y su **primera causa**: `venteo_tapado`.
Es a escala del banco: la ventana de 24 h pasa a 0,15 h (9 min) y los 50 gal a 4 gal (`ajustes` de `prueba_banco`, `consumo_min_gal`). Los 5 gal dejan un margen de 1 gal (25 %) sobre el umbral; 4 pulsos quedan justos.

## 2. Antes de empezar (todo debe cumplirse; si no, no se lanza)
| # | Condición | Cómo se comprueba |
|---|---|---|
| 1 | El medidor DAE está montado según `plan-medidor-dae.md` DAE-2 (horizontal, esfera arriba; reed → 1 kΩ → línea DAE con 10 kΩ a 3V3 y 100 nF a GND → GPIO 18 de la **ES32-A**) | DAE-1 y DAE-2 pasados; con el reed en reposo la línea DAE marca ≈ 3,3 V |
| 2 | `galones_por_pulso` de la **ES32-A** = el de la etiqueta del medidor (DAE-1) | si no, el total sale mal y el caso falla por una causa falsa |
| 3 | La **ES32-A** (SLOT2) en OPERATIVO, con el AP y el broker del banco encendidos | `scripts/bench/dejar_operativo.sh`; en su consola: `con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)` |
| 4 | Laptop con la llave ssh cargada por Rafael (`ssh-add -t 8h`); HARNESS avisado de que se toma el banco | `ssh-add -l` lista la llave; HARNESS responde «recibido» |
| 5 | Cubeta con la marca de **5 galones** y una manguera del medidor a la cubeta, llave cerrada | a la vista, antes de lanzar |

Si falta 1 o 2, **NIV-05 no se corre** y TC-DIAG-B1 queda en xfail con ese motivo.

## 3. Pasos (cada uno dice el dispositivo y qué debes ver)
Los pasos de cable de DAE-2 llevan su ubicación física (placa, fila, posición, color); si no se conoce, no se da el paso (regla 4.9); la de la línea DAE está en §0.1. Aquí solo se opera el agua.

| # | Dispositivo | Qué haces | Qué debes ver |
|---|---|---|---|
| 1 | Laptop | `scripts/bench/diagnostico.sh TB-DIAG-NIV-05` | El script copia los archivos a la Pi, deja el lazo en 12 mA y escribe «lazo 12.00 mA (1.800 V en el shunt)» |
| 2 | Laptop, ~30 s después | Espera el aviso «OPERADOR: Abre la llave y pasa la cubeta de 5 gal…». **No pulses Enter todavía** | Ese aviso; el nodo ya publicó nivel válido |
| 3 | Llave del medidor DAE | Abre la llave a tope **y** pulsa Enter en la laptop a la vez | La esfera del medidor gira y el agua cae en la cubeta |
| 4 | Cubeta | Al llegar el agua a la marca de **5 gal**, cierra la llave (en menos de 10 min) | El agua llega a la marca; la esfera se detiene. Si lo medido se aparta de 5 gal en más de ±0,5 gal, anótalo: cuenta en el margen de §4 |
| 5 | Laptop | Espera. El script graba 10 min en total desde el Enter y no pide nada más hasta el cierre | Notas con la hora; ningún error de MQTT |
| 6 | Laptop, al final | Cuando pida «Cierra la llave del medidor DAE», comprueba que está cerrada y pulsa Enter | Llave cerrada, sin goteo; el lazo vuelve a 12 mA |
| 7 | Laptop | Lee la última línea del script (`verificar_banco.py`) | **PASA:** `TB-DIAG-NIV-05: AGU-NIV-05 atascada/fija, primera causa {'id': 'venteo_tapado', …}` |

Nota: el banco no tiene panel de HA, así que el «total del medidor sube 5 galones» que dice el aviso del script no se ve en vivo. Lo que se ve en el momento es la esfera girando y la cubeta; el total se comprueba después en el historial grabado (§4).

## 4. Qué cuenta como pasado
1. `verificar_banco.py` dice PASA con **AGU-NIV-05** y la primera causa `venteo_tapado`.
2. En el JSON grabado (`test-results/diagnostico/<hora>-TB-DIAG-NIV-05-<commit>.json`), el último mensaje `medidor` menos el primero da `total_gal` ≈ 5 gal (≥ 4 gal, que es el umbral; ± 10 % de la marca de la cubeta, solo en la variante con agua) y `pulsos` = galones ÷ `galones_por_pulso`.
3. El nivel casi no cambia en la ventana (≤ 2 cm; el lazo estuvo fijo).
4. La **ES32-A** no se reinició y no hubo `task_wdt` durante el caso.

## 5. Si algo falla
| Síntoma | Qué significa | Qué hacer |
|---|---|---|
| El script dice «NO SE PUEDE MEDIR: el MCP4728 no responde» | Falla del banco, no del nodo | Un solo intento de hasta 15 min (reasentar el cable o la pieza); si no, aparcar con la regla 4.11 |
| El motor da otro código o ninguno | O el consumo no llegó a 4 gal, o el medidor no contó | Mira `total_gal`: si < 4 gal, repite con 5 gal completos y la llave abierta a tope; si el medidor no cuenta, es DAE-3 (`protoboard.sh dae`), no este caso |
| `total_gal` ≠ lo esperado por `galones_por_pulso` | Valor de fábrica distinto del de la etiqueta | Corrige el valor (decide Rafael) y repite |
| Cierres del reed < 50 ms | Cambio de P29/FR-MED-01 | **Parar**; lo decide Rafael (como DAE-3) |
| Rafael abre la llave pero no pulsa Enter, o al revés | Se pierde la ventana | Repetir el caso: dura ≈ 11 min |

Evidencia: el JSON de arriba va directo a `main` (regla 3.1) tras `scripts/ci/ids_nodo.py --redactar` (lo hace el script).

## 6. Después
- Marcar TC-DIAG-B1 como pasado **solo si corren los seis casos** (NIV-01…06); NIV-05 ya pasó con aire; TC-DIAG-B1 sigue en xfail por los casos que faltan (ver su estado en el plan).
- `scripts/bench/dejar_operativo.sh --apagar` al terminar el día; avisar a HARNESS «lo solté».
- Hallazgo menor a pasar al plan: el aviso del script habla de «panel»; en el banco debería decir «la esfera del medidor» y dejar el total para la verificación posterior (cambio de `tests/bench/diagnostico_banco.py`, otro PR; no se toca aquí).
