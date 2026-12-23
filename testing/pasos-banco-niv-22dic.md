# Repetir TB-DIAG-NIV-01, 02, 06 y 04, y tabla para rearmar el banco del agua

**Fecha:** 22-dic-2026. Escrito leyendo el código y los documentos del repo; **no se corrió nada en el banco**.
**Nivel de riesgo:** IMPORTANTE · **Regla que lo permite:** 4.1 (CI + prueba corta, sin 24 h) y 4.11 si falla una pieza o un cable del banco (un intento de 15 min y se aparca).
**Placa:** ES32-A (SLOT2), **sin regrabar** (nunca `--grabar`). La ES32-A tiene un solo USB-C y no se toca.

# Parte A · Pasos

**Orden: 01, 02, 06 y 04.** Los tres primeros no tienen pasos físicos. El 04 va de último: Rafael mueve un cable una sola vez, y si ese cable queda mal no daña las otras corridas. No se usa `todo`, porque incluye el 05.

**Duración (según el código):** preparar ≈ 3 min (más las comprobaciones) · 01 ≈ 3 min · 02 ≈ 11 min 40 s · 06 ≈ 31 min · 04 ≈ 2 min más lo que tarde Rafael · en total ≈ 55 min.

**Quién corre qué:** `diagnostico.sh` y `autodiagnostico_banco.sh` usan ssh y los corre **Rafael** en una ventana de terminal (no con `!`: el 04 necesita leer el Enter). Claude puede correr lo que no usa ssh a la Pi y `protoboard.sh` (lo autorizado con la llave).

Todos los comandos salen de la carpeta `~/villa/villa-nodo-agua`.

## A.1 Comprobaciones previas

| # | Dispositivo | Qué hacer | Debes ver | Si no coincide |
|---|---|---|---|---|
| 1 | Laptop (Rafael) | `export SSH_AUTH_SOCK=~/.ssh/agent.sock; ssh-add -l`. Si no está la llave: `ssh-add -t 8h ~/.ssh/id_ed25519_banco` | Una línea con la llave | Si no hay agente, usar el paso A1 de `runbook-viaje-banco-2026-12-23.md` |
| 2 | Laptop | `git switch main && git pull --ff-only && git status --short --untracked-files=no` | Ninguna línea de cambios | No seguir; `dejar_operativo.sh` no arranca con cambios sin commit |
| 3 | Laptop | `flock -n ~/villa/banco.lock true && echo "candado libre"`, y avisar a HARNESS que se toma el banco | `candado libre` | Otra sesión tiene el banco: esperar su «lo solté» |
| 4 | Laptop → Pi (Rafael) | `bash scripts/bench/autodiagnostico_banco.sh --rapido; echo "código: $?"` | `Banco sano: bus y DAC estables (10 de 10).` y `código: 0` | Código 3: hacer solo la «Acción» que diga y repetir una vez. 4: repetir una vez, sin tocar cables. 2: no se midió; revisar llave y red |
| 5 | Laptop | **Guarda de MAC** (A.2) | `ES32-A: COINCIDE` | **Parar.** No correr `dejar_operativo.sh` |
| 6 | Laptop | `scripts/bench/dejar_operativo.sh --check` | `precondiciones: OK` | `NO SE LANZA: …` dice qué falta (candado, panel ocupado, AP o broker encendidos, SLOT2 ausente u ocupado, `.env`) |

## A.2 Guarda de MAC

**Ningún script de estos casos comprueba que la placa del SLOT2 sea la ES32-A.** `dejar_operativo.sh` solo mira que el SLOT2 esté presente y libre, y **borra la NVS** de lo que haya ahí. `diagnostico.sh` usa `DUT_MAC` del `.env` solo para armar el tópico MQTT que escucha.

Se comprueba a mano, por software y sin imprimir la MAC. `chip/info` lee el chip con esptool, **reinicia la placa** y no graba nada:

```bash
( cd ~/villa/villa-nodo-agua && set -a && . ./.env && set +a &&
  printf 'X-Harness-Token: %s\n' "$TESTBENCH_TOKEN" |
  curl -sS -m 60 -H @- -H 'Content-Type: application/json' -d '{"slot":"SLOT2"}' "$TESTBENCH_URL/api/chip/info" |
  python3 -I -c 'import json,os,re,sys
d=json.load(sys.stdin)
m={x.lower() for x in re.findall("(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", d.get("output") or "")}
print("NO SE PUDO LEER" if not m else "ES32-A: COINCIDE" if os.environ["DUT_MAC"].lower() in m else "NO COINCIDE")' )
```

- `ES32-A: COINCIDE`: seguir.
- `NO COINCIDE`: en el SLOT2 hay otra placa (o `DUT_MAC` está mal). No seguir.
- `NO SE PUDO LEER` o un error: no se sabe qué placa es. No seguir.

## A.3 Dejar la ES32-A operativa

| # | Dispositivo | Qué hacer | Debes ver | Si no coincide |
|---|---|---|---|---|
| 1 | Laptop | `scripts/bench/dejar_operativo.sh` (**sin** `--grabar`). Borra la NVS, configura por el portal y enciende AP y broker | `precondiciones: OK`, `corriendo <fecha y hora>; salida en <archivo>`, `1 passed` y `ES32-A en OPERATIVO; el AP y el broker del banco quedan ENCENDIDOS. Al terminar el día: scripts/bench/dejar_operativo.sh --apagar` | Si falla, apaga solo lo que encendió. Leer el archivo de salida. Un reintento; si es el banco, regla 4.11 |

La configuración anterior de la ES32-A se pierde (queda la nueva del banco); la imagen no cambia.

Con el MCP4728 en cero en los canales que no usa esta prueba, la batería sale crítica y la válvula puede quedar en `FALLA` (`falla_valvula`). Es lo esperado en el banco en reposo (`estado-banco-2026-12-21.md`).

## A.4 Los casos

Cada comando imprime notas con el tiempo (`[   0.0 s] TB-DIAG-NIV-0N: empieza`, `lazo 12.00 mA (1.800 V en el shunt)`, …), al final `TB-DIAG-NIV-0N: <n> mensajes grabados`, luego `historial: test-results/diagnostico/…json` y el veredicto.

| # | Dispositivo | Qué hacer | Dura | Debes ver | Si no coincide |
|---|---|---|---|---|---|
| 1 | Laptop (Rafael) | `scripts/bench/diagnostico.sh TB-DIAG-NIV-01` (lazo 12 mA 60 s, 0 mA 120 s) | ≈ 3 min | `PASA TB-DIAG-NIV-01: AGU-NIV-01 falta/fija, primera causa borne_flojo` | Ver A.5 |
| 2 | Laptop (Rafael) | `scripts/bench/diagnostico.sh TB-DIAG-NIV-02` (5 veces 12 mA 70 s y 0 mA 70 s) | ≈ 11 min 40 s | `PASA TB-DIAG-NIV-02: AGU-NIV-02 falta/intermitente, primera causa borne_flojo` | Ver A.5 |
| 3 | Laptop (Rafael) | `scripts/bench/diagnostico.sh TB-DIAG-NIV-06` (31 escalones de 60 s, de 12,0 a 11,6 mA). La laptop no se duerme ni se cierra la ventana | ≈ 31 min | `PASA TB-DIAG-NIV-06: AGU-NIV-06 fuera_rango/deriva, primera causa fuga_cisterna` | Ver A.5 |
| 4 | Laptop (Rafael) | `scripts/bench/diagnostico.sh TB-DIAG-NIV-04` y esperar 60 s sin tocar nada | 60 s | `OPERADOR: Suelta SOLO el cable SDA que llega a la ADS1115 0x4A (la del nivel). …` y `>>> Cuando esté hecho, pulsa Enter:` | No tocar cables antes del aviso |
| 5 | **Protoboard, Azul-3** (Rafael) | **Suelta solo el cable SDA de la Azul-3** (detalle abajo) y **después** pulsa Enter en la laptop | a mano | `operador listo`. La ES32-A escribe `eve: falla_adc 0x4a` en ≤ 2 s; no sale en esta ventana: Claude lo mira enseguida con `scripts/bench/leer_udplog.sh` | Si aparece `falla_adc 0x48` o `0x49`: era otro cable; devolverlo enseguida |
| 6 | Laptop | Esperar | 60 s | `OPERADOR: Vuelve a poner el cable SDA de la ADS1115 0x4A. Qué debes ver: el nivel válido otra vez.` | No reponer el cable antes de este aviso |
| 7 | **Protoboard, Azul-3** | Devolver el cable al mismo hueco y **después** pulsar Enter | a mano | `operador listo`, luego el `historial:` y `PASA TB-DIAG-NIV-04: AGU-NIV-04 falta/fija, primera causa cable_i2c_suelto` | Ver A.5 |
| 8 | Laptop (Claude) | `scripts/bench/leer_udplog.sh --todo` (solo lectura) | ≈ 10 s | `eve: falla_adc 0x4a` y, después de reponer, una línea `ana:` con `niv=` numérico (sale cada 60 s) | Si sigue `niv=falla` más de 2 min: `scripts/bench/capturar_arranque.sh` (reinicia la ES32-A) debe mostrar `ack=0x48,0x49,0x4a`; si falta 0x4a, el SDA no quedó puesto |

### El cable del paso 5

| Dato | Valor | Fuente |
|---|---|---|
| Placa | **Azul-3** (la de la derecha, columnas 52–61 de la protoboard) | runbook 17-dic §5 |
| Borne | pin impreso **SDA**, 4.º contando desde VDD | runbook 17-dic §5 |
| Columna | **55** (VDD 52, GND 53, SCL 54, **SDA 55**, ADDR 56) | runbook 17-dic §5; leído de fotos, sin revalidar |
| Fila (letra o hueco exacto) | **HUECO: por llenar** | — |
| Color | **HUECO: por llenar** (el blanco documentado sale del pin «8» de la ES32-A y es el SDA **común** a las tres azules: ese **no** se suelta en la ES32-A) | procedimiento DAE §0.1 |
| Puente ADDR–SDA | La Azul-3 lleva ADDR unido a SDA (0x4A). Si hay un cable entre las columnas 55 y 56, **ese no se toca**; se suelta el que trae el SDA desde el bus | AGU-NIV-04; que haya dos cables en la 55 **no está documentado** |

**HUECO:** no está documentado si el SDA de otra azul pasa por la columna 55. La confirmación es por software: solo debe salir `falla_adc 0x4a`. Sin la 0x4A también pueden salir avisos de referencia (`falla_vref`), batería o `ciego`, porque su A3 y A2 están ahí (deducción, no probado).

## A.5 Si algo no coincide

| Lo que sale | Qué significa | Qué hacer |
|---|---|---|
| `FALLA TB-DIAG-NIV-01: … el motor dio ['AGU-NIV-02']` con un nivel inválido en el segundo 0 | Había un «inválido» retenido de antes de empezar (22 y 23-dic) | Desde A-29 el script espera solo. Si dice «el nivel no quedó válido y estable», es «no se pudo medir»: repetir **una** vez y anotar los dos intentos |
| `NO SE LANZA: el candado del banco está tomado` | Otra sesión tiene el banco | Esperar |
| `NO SE PUEDE MEDIR: el MCP4728 (0x60) no responde en /dev/i2c-1` | Falla del banco | Autodiagnóstico (A.1, paso 4); regla 4.11 |
| `NO SE PUDO MEDIR: no se trajo el historial de esta corrida …` o `NO SE PUDO MEDIR (código N)` | No hay medida; no cuenta como PASA ni como FALLA | Revisar llave y red; repetir el caso entero |
| `0 mensajes grabados` (o `el motor dio nada`) | La ES32-A no publicaba, o `DUT_MAC` no es la suya | No cuenta. Repetir A.2 y A.3 |
| `FALLA TB-DIAG-NIV-0N: se esperaba AGU-NIV-0N y el motor dio …` | Se midió y no pasó | Guardar el JSON; no ajustar nada; avisar al PM |
| La pantalla se queda pegada bastante más de lo que dura el caso | `diagnostico.sh` no tiene `ServerAliveInterval` | No dar el caso por hecho sin la línea de veredicto. El JSON puede haber quedado en `/tmp` de la Pi |

## A.6 Vuelta atrás y cierre

| Caso | Vuelta atrás |
|---|---|
| 01, 02, 06 | El script deja el lazo en **12 mA** al terminar, también si el caso falla dentro de la Pi. Si se cortó la conexión, Claude lo repone: `scripts/bench/protoboard.sh nivel_fijo` (deja 7,2 mA, nivel válido) |
| 04 | Devolver el cable SDA a la columna 55 de la Azul-3, **siempre**, pase o falle. El lazo queda en 12 mA |

| # | Dispositivo | Qué hacer | Debes ver | Si no coincide |
|---|---|---|---|---|
| 1 | Laptop (Claude, opcional) | `scripts/bench/protoboard.sh dac_cero` (los 4 canales del MCP4728 a 0 V) | `PASA` al final | Anotarlo; regla 4.11 |
| 2 | Laptop | `scripts/bench/dejar_operativo.sh --apagar` (apaga AP y broker) | `1 passed` | `NO SE LANZA: …` dice qué falta; repetir una vez |
| 3 | Laptop (Claude) | `git status --short test-results/`, anotar en `estado-sesion-agua.md` y avisar a HARNESS «lo solté» | Los JSON nuevos en `test-results/diagnostico/` | — |

TC-DIAG-B1 **sigue en xfail** aunque los cuatro pasen: NIV-03 está bloqueado (el nodo no publica la corriente del lazo, `fsd_pending`).

# Parte B · Tabla de cables para rearmar el banco del agua

Se llena por texto (una respuesta por fila) y se confirma con el autodiagnóstico y las pruebas de la última columna. «por llenar» = no hay fuente en `testing/`, los procedimientos ni los scripts. Las columnas son los números impresos en la protoboard y vienen de fotos del 17-dic: **sin revalidar**.

Orden de pines de cada azul: VDD, GND, SCL, SDA, ADDR, ALRT, A0, A1, A2, A3. Azul-1 (0x48) columnas 28–37 · Azul-2 (0x49) 40–49 · Azul-3 (0x4A) 52–61.

**Confirmaciones (abreviaturas):**
- **AD** = `autodiagnostico_banco.sh --rapido` («Banco sano», solo ve el MCP4728; no ve las azules).
- **CA** = `capturar_arranque.sh` (reinicia la ES32-A): `ack=0x48,0x49,0x4a`, sondas y referencia.
- **UDP** = `leer_udplog.sh --todo`.
- **SAL** = `protoboard.sh salidas`.

| Etiqueta | De (placa / borne / fila) | A (placa / borne / fila) | Color | Señal | Cómo se confirma por software |
|---|---|---|---|---|---|
| C01 | Pi / SDA1 (BCM 2) | roja MCP4728 / SDA / por llenar | por llenar | I²C de la Pi, SDA | AD |
| C02 | Pi / SCL1 (BCM 3) | roja MCP4728 / SCL / por llenar | por llenar | I²C de la Pi, SCL | AD |
| C03 | Pi / 3,3 V / por llenar | roja / VCC / columna 25 | amarillo | Alimentación del MCP4728 | AD |
| C04 | Pi / GND / por llenar | roja / GND / columna 20 | negro | Masa | AD |
| C05 | roja / A / columna 21 | Azul-3 / A0 / columna 58 (con 150 Ω del lazo a GND; columnas de la resistencia: por llenar) | morado (en la 21) | Lazo de nivel 4–20 mA | `protoboard.sh nivel_fijo` y en UDP `ana: niv=` numérico |
| C06 | roja / B / columna 22 | Azul-3 / A2 / columna 60 | por llenar | Batería simulada | `protoboard.sh vbat_fija --vbat-dac B` y `ana: … vbat=12.8…` |
| C07 | roja / C | 10 kΩ → MCP6002 → A3 (diseño) | por llenar | Referencia por DAC | **No funcionaba el 18-dic**; no está documentado que esté montado. A3 se alimenta con C16 |
| C08 | ES32-A / pin impreso «8» / por llenar | SDA de las azules (columnas 31, 43, 55) / recorrido: por llenar | blanco (en la ES32-A) | I²C del nodo, SDA | CA |
| C09 | ES32-A / pin impreso «9» / por llenar | SCL de las azules (30, 42, 54) / recorrido: por llenar | por llenar (en la 42: carcasa negra) | I²C del nodo, SCL | CA |
| C10 | 3,3 V (origen: por llenar) | VDD de Azul-1 / columna 28 | por llenar | Alimentación 0x48 | CA: `ack` trae 0x48 |
| C11 | 3,3 V, lado de la fuente (por llenar) | VDD de Azul-2 / columna 40 | naranja, funda negra (según foto, no firme) | Alimentación 0x49 | CA: `ack` trae 0x49 |
| C12 | 3,3 V (origen: por llenar) | VDD de Azul-3 / columna 52 | por llenar | Alimentación 0x4A | CA: `ack` trae 0x4a |
| C13 | GND (por llenar) | GND de las azules / columnas 29, 41, 53 | por llenar | Masa | CA |
| C14 | Azul-1 / ADDR / columna 32 | por llenar | por llenar | Dirección 0x48 | CA |
| C15 | Azul-2 / ADDR / columna 44 · Azul-3 / ADDR / columna 56 → SDA columna 55 | 0x49: por llenar · 0x4A: a SDA | por llenar | Dirección 0x49 y 0x4A | CA |
| C16 | Azul-3 / VDD / columna 52 | Azul-3 / A3 / columna 61 | por llenar | Referencia de los lazos | CA: `son: vref medida`, sin `falla_vref` |
| R1 | 10 kΩ / columna 61 | columna 50 (punto X) | marrón-negro-naranja | Divisor de sondas (plan del 18-dic) | CA: sondas «seca» |
| R2 | 10 kΩ / columna 50 | Azul-3 / GND / columna 53 | marrón-negro-naranja | Divisor de sondas | CA: sondas «seca» |
| S1–S4 | columna 50 | Azul-1 / A0–A3 / columnas 34, 35, 36, 37 | por llenar | Sondas s1–s4 | CA o UDP: `son: s1 seca` … `s4 seca` |
| S5–S8 | columna 50 | Azul-2 / A0–A3 / columnas 46, 47, 48, 49 | por llenar | Sondas s5–s8 | CA o UDP: `son: s5 seca` … `s8 seca` |
| C17 | Azul-3 / A1 / columna 59 | por llenar | por llenar | Presión | UDP: `ana: … p=` |
| P01 | ES32-A / GPIO 12 (IN1) / por llenar | Pi / BCM 23 | por llenar | Motor: cerrar | SAL |
| P02 | ES32-A / GPIO 13 (IN2) / por llenar | Pi / BCM 24 | por llenar | Motor: abrir | SAL (nunca los dos a la vez) |
| P03 | ES32-A / GPIO 14 (relé) / por llenar | Pi / BCM 25 | por llenar | Permiso de bomba | SAL |
| P04 | Pi / BCM 26 | ES32-A / GPIO 10 / por llenar | por llenar | Flotador simulado | SAL |
| G01 | ES32-A / pin «G» (1.º desde el USB-C, borde «… 5V · G») | riel negativo / por llenar | por llenar | Masa común | SAL y CA |
| U01 | ES32-A / único USB-C | Pi / SLOT2 | por llenar | Alimentación, consola | Guarda de MAC (A.2) |

**Montajes que no son fijos** (se ponen solo para su prueba):

| Etiqueta | De | A | Color | Señal | Cómo se confirma |
|---|---|---|---|---|---|
| T01 | ES32-A / «G» | ES32-A / GPIO 6 (6.º desde los dos 3V3, columna derecha con el USB hacia abajo) | por llenar | Final «abierta» (solo TC-VAL-B2) | Autoprueba `fin=ok:abierta` |
| D01 | ES32-A / pin «18» (12.º desde G) | columna 8, mitad de arriba | por llenar | Medidor DAE | `med: pulsos=0` en reposo |
| D02 | 10 kΩ, 100 nF, 1 kΩ y reed según `procedimiento-tc-diag-b1-dae.md` §0.1 | columna 8 y rieles | por llenar | Medidor DAE | `med: pulsos=5` con 5 galones de aire |
| D03 | Pi / BCM 6 | línea DAE (columna 8) | por llenar | Lectura de pulsos por la Pi | `protoboard.sh dae` |

La línea DAE se desmontó el 19-dic y se usó otra vez el 20-dic; **no está documentado si hoy está puesta**. El «cable morado de la columna 50» que menciona el procedimiento DAE no tiene documentado su otro extremo: por llenar.

**HUECO general:** la tabla de cableado detallada vive en el repo privado; aquí solo está lo que dice `testing/`, los procedimientos y los scripts de este repo (más las direcciones y los pines del firmware).
