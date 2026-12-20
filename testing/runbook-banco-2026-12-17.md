# Runbook del banco — jueves 17-dic-2026 (TC-VAL-B2, TC-DIAG-B1 y regresión corta)

> **Estado (16-dic, noche): preparado, NO se corre todavía.** HARNESS usa el banco primero. Hasta que Rafael diga **«banco libre»**, AGUA no toca el banco ni la Pi (solo lee lo que ya está en el repo). Con «banco libre» el orden es: **1)** regresión corta · **2)** `dejar_operativo.sh` · **3)** TC-DIAG-B1 (queda en xfail: falta el medidor DAE) · **4)** TC-VAL-B2 variante B · **5)** `dejar_operativo.sh --apagar`. Después, A-11.

Con Rafael en casa. Cada paso dice **dónde** se hace (laptop / Pi del banco / ES32-A) y **qué debe ver** si está bien.
Placa del nodo: **ES32-A** (SLOT2). Los comandos están copiados de los scripts del repo, no de memoria.
**Nivel de riesgo:** CRÍTICO (TC-VAL-B2, cierre de válvula) e IMPORTANTE (TC-DIAG-B1, regresión) · **Regla:** 4.1, y 4.11 si falla una pieza del banco (un intento de 15 min y se aparca).

## Estado real del banco (confirmado el 20-dic-2026; léelo antes de escribir un paso físico)
- **No hay convertidor de nivel (HiLetgo) conectado.** El MCP4728 (el módulo rojo) está en el protoboard y se alimenta del VDD de 3,3 V de la Pi; el HiLetgo y el «tramo de 5 V» (`docs/Method/project/llegada-piezas.md` §1) son un plan, no el banco de hoy.
- Pines impresos del MCP4728, tira de abajo: GND · A · B · C · D · **VCC** (se llama VCC, no VDD).
- Ninguna frase de pantalla ni de este runbook puede nombrar una pieza que el banco no tenga ni una acción que no esté definida (por ejemplo, no hay una acción de «apagar y encender» un tramo).
- Autodiagnóstico en vida real: `bash scripts/bench/autodiagnostico_banco.sh --rapido` (20-dic, 8:10 a. m.: sano, 10 de 10).

## Lo físico de un vistazo (lo que necesita a Rafael)
| # | Cuándo | Dispositivo | Qué hace Rafael | Qué debe ver |
|---|---|---|---|---|
| F1 | §1, al empezar | laptop | `ssh-add -t 8h ~/.ssh/id_ed25519_banco` y escribir la frase | `ssh-add -l` lista la llave |
| F2 | §4, antes de TB-DIAG-NIV-04 | protoboard de las azules | **Falta la foto de frente** (`compartido/fotos/2026-12-16_azules-frente.jpg`, vertical, con los números de columna legibles y la **ES32-A** con su cable blanco a la vista). Con las fotos del 17-dic (privadas): Azul-1 28–37, Azul-2 40–49, Azul-3 52–61, SDA de la Azul-3 en la columna 55 | con la foto de frente fijo la columna exacta; **sin ella NIV-04 se salta** (regla 4.11) y TC-DIAG-B1 sigue en xfail |
| F3 | §4, caso NIV-04 | **Azul-3** (0x4A) | soltar solo su SDA y, al terminar el caso, volver a ponerlo | en la consola de la **ES32-A**: `eve: falla_adc 0x4a` en ≤ 2 s; al volver a ponerlo, el escaneo I²C vuelve a ver 0x4a |
| F4 | §5, paso 1 | **ES32-A**, columna derecha con el USB hacia abajo | **Resuelto con la foto del 16-dic:** GPIO 6 (IO6) es el **6.º pin** contando desde el extremo de los dos **3V3** (el opuesto al USB): 3V3, 3V3, RST, IO4, IO5, **IO6**. Está libre (IO4, IO5 e IO7 también) | el pin IO6 queda sin cable hasta poner el puente |
| F5 | §5, paso 1 | **ES32-A** | **yo te pido el cable dupont** cuando toque (no lo busques antes): un extremo en **G** y el otro en **GPIO 6** | la autoprueba de la **ES32-A** dice `fin=ok:abierta` |
| F6 | §5, paso 3 | azules / fuente de la causa | (a) bajar la **Azul-2** entera cortando su alimentación, o (b) 11,9 V en A2 de la **Azul-3** **Sin la foto de frente (F2) no se decide por mi cuenta: se le pregunta al PM antes de pedirte nada físico** | el PM decide a o b y yo te escribo el paso con la posición |
| F7 | §5, paso 4 | **ES32-A** | quitar el cable puente de GPIO 6 | `movimiento_manual` (V15) y estado DESCONOCIDA, motor parado |
| F8 | §5, paso 6 | **ES32-A** | poner el puente en GPIO 6 otra vez y, después, quitar todo | V15; V22 y V24 **no** cierran; la **ES32-A** queda sin puentes |
La **ES32-A** tiene un solo USB-C: **no hay que desconectar ni mover ningún cable USB** en todo el runbook; los reinicios los hace la laptop.

## 0. Hecho hoy, sin banco
- Imagen de banco de `main` (incluye el #128, «final perdido no es palanca»): `gh workflow run build.yml --ref main -f version=0.0.0-c6aa677 -f variant=bench` (run 49809875496).
- Al terminar la CI, en la laptop: `gh run download 49809875496 -n firmware-v0.0.0-c6aa677-bench -D .fw-run/m-c6aa677`.
  Debe ver: `.fw-run/m-c6aa677/coldflash/flash_args` y un solo `firmware_v0.0.0-c6aa677-bench.bin`.

## 1. Preparar (laptop, Rafael)
1. Cargar la llave del banco: `ssh-add -t 8h ~/.ssh/id_ed25519_banco` (con el agente en `~/.ssh/agent.sock`; la frase la escribe Rafael). Debe ver: `ssh-add -l` lista la llave.
2. `git switch main && git pull`. Debe ver: `git status` limpio y `HEAD` igual a `origin/main` (los scripts lo exigen).
3. Solo comprobar (no toca el banco): `FW=.fw-run/m-c6aa677 FW_VIEJO=.fw-run scripts/bench/regresion_corta.sh --check`. Debe ver: `precondiciones: OK`.
   Si dice «el candado del banco está tomado» o «corre un contenedor del piloto», HARNESS lo tiene: no seguir.

## 2. Regresión corta (laptop; ~25–40 min, primer plano)
1. HA de prueba arriba: `python3 scripts/ha/ha_prueba.py up`.
2. `FW=.fw-run/m-c6aa677 FW_VIEJO=.fw-run scripts/bench/regresion_corta.sh`.
   Debe ver (al final): las 9 filas en PASSED (JRN-01.0, 01.1, 01.2, 01.3, TC-POR-07, TC-HA-A1, psi, TC-CFG-A2, TC-PUB-A2) y TC-CFG-B1 en PASSED. Evidencia en `test-results/`.
3. HA de prueba abajo: `python3 scripts/ha/ha_prueba.py down`.
4. Termina con la **ES32-A** en modo **PORTAL** y la NVS en blanco (es lo normal: TC-CFG-B1 la borra).

## 3. Dejar la ES32-A operativa (laptop; ~3 min)
TC-DIAG-B1 y TC-VAL-B2 arrancan de OPERATIVO. Las pruebas de la regresión apagan el AP y el broker y dejan la **ES32-A** en PORTAL, así que hay que dejarla lista:
1. `scripts/bench/dejar_operativo.sh --check`. Debe ver: `precondiciones: OK`.
2. `scripts/bench/dejar_operativo.sh` (con `--grabar` si la **ES32-A** no tiene todavía la imagen `c6aa677`). Debe ver al final: `1 passed` y «ES32-A en OPERATIVO; el AP y el broker del banco quedan ENCENDIDOS».
3. En la consola de la **ES32-A**: `con: CONECTANDO_BROKER -> OPERATIVO (mqtt_up)`.
4. Si falla algo, el script apaga el AP y el broker solo y lo dice. Si tras un fallo de hardware pasan 15 min sin arreglo: aparcar (regla 4.11).
Con el AP y el broker encendidos, las otras pruebas del banco no arrancan (sus precondiciones los quieren apagados): al terminar el día, `scripts/bench/dejar_operativo.sh --apagar`.

## 4. TC-DIAG-B1 (laptop; los casos cargan el MCP4728 de la Pi y graban por MQTT)
Cada caso: `scripts/bench/diagnostico.sh TB-DIAG-NIV-0N`. Pide la clave de la Pi (Rafael) y al final imprime el código del motor.

| Caso | Dura | Qué hace | Debe ver |
|---|---|---|---|
| TB-DIAG-NIV-01 | ~3 min | lazo a 0 mA | `AGU-NIV-01` y su primera causa |
| TB-DIAG-NIV-02 | ~7 min | 5 cortes de 15 s | `AGU-NIV-02` |
| TB-DIAG-NIV-03 | ~3 min | lazo a 21 mA | `AGU-NIV-03` |
| TB-DIAG-NIV-04 | ~2 min | **físico**: soltar el SDA de la Azul-3 (0x4A) | `AGU-NIV-04` y en la consola «eve: falla_adc 0x4a» en ≤ 2 s |
| TB-DIAG-NIV-06 | ~31 min | deriva de 12,0 a 11,6 mA | `AGU-NIV-06` |
| TB-DIAG-NIV-05 | — | **no se corre**: pide el medidor DAE y está en camino | xfail (TC-DIAG-B1 queda en xfail hasta tenerlo) |

- **NIV-04, antes de soltar nada:** el SDA del cable blanco (GPIO 8 de la **ES32-A**) es común a las tres azules: soltarlo apaga las tres y cerraría la válvula por V24. Hay que soltar solo el SDA de la **Azul-3**, y su columna (55 o 56) está por confirmar. **Rafael manda una foto de las azules desde arriba antes del caso**; sin ella, se salta el 04 (regla 4.11).
- Al terminar cada caso el script pide deshacer el paso físico; el lazo queda en 12 mA.

## 5. TC-VAL-B2 — final perdido: a los ~90 s cierra (laptop + ES32-A)
Qué cierra la prueba: con el final «abierta» perdido y la causa llegando a los 10 s, el motor sigue parado antes de los 90 s y a los 90 s (± 0,5 s) IN1 = 1 (A1: V22 o V24 desde DESCONOCIDA); a los 30 s `falla_valvula`, un solo reintento y queda en FALLA sin bucle (host: `test_proteccion final_perdido`).

**Pregunta abierta: ¿de dónde sale el «12 V de los optos»?** Dos variantes:

| | Variante A — quitar el 12 V de los optos de la ES32-A | Variante B — final directo, con un puente |
|---|---|---|
| Cómo | los optos de los finales (GPIO 6 y 7) con su 12 V; se quita el 12 V | un cable dupont de G a **GPIO 6** de la **ES32-A** hace de final «abierta» activo (bajo = activo, `es.h`); quitarlo = perder el final |
| ¿Se puede mañana? | **No**: en el banco no hay optos; GPIO 6 y 7 están libres (la autoprueba dice `fin=ok:ninguna`). Las piezas del opto se compran en 2027 | **Sí**, con piezas en casa |
| Qué prueba | igual de real, pero es TC-OPT-F1 (obra) | lo mismo en lo eléctrico: el opto sin 12 V deja el GPIO arriba por la pull-up, igual que sin el puente |
| Recomendada | | **Sí, la B** |

Pasos de la B (cada paso: dispositivo y «debe ver»):
1. **ES32-A** (F4 y F5): **yo te pido el cable cuando llegue este paso**. GPIO 6 es el **6.º pin de la columna derecha** de la **ES32-A** (USB hacia abajo) contando desde el extremo de los dos 3V3: 3V3, 3V3, RST, IO4, IO5, **IO6** (*posición ya resuelta con la foto del 16-dic, ver F4*). Pones un extremo del cable en **G** (1.º desde el USB-C, borde «… 5V · G») y el otro en **GPIO 6**. Luego la laptop reinicia la **ES32-A** (sin tocar ningún cable USB). Debe ver: la autoprueba dice `fin=ok:abierta`.
2. **Laptop**: con el puente puesto desde el arranque. Debe ver: la válvula ABIERTA (V01) y el estado `abierta` en el broker.
3. **Causa a los 10 s** (se decide mañana, porque cambia el montaje): (a) sondas ciegas con la casa cerrada: bajar una azul entera (la Azul-2, 4 sondas) cortando su alimentación; o (b) batería crítica sin red: tensión de batería a 11,9 V en A2 de la Azul-3, que hoy no tiene fuente (el MCP4728 solo alimenta el canal A del nivel). *Pasos físicos de la azul por confirmar con la foto del punto 4.*
4. **ES32-A**: quitar el puente de GPIO 6 (= 12 V quitado). Debe ver: `movimiento_manual` (V15) y estado DESCONOCIDA, motor parado.
5. **Laptop**: esperar. Debe ver: antes de 90 s IN1 = 0; a los 90 s ± 0,5 s IN1 = 1 y `cerrada_por` batería o sondas; a los 30 s más `falla_valvula`; un solo reintento; FALLA estable. **Eso cierra la prueba.**
6. Control (parte b del plan, la palanca real): con la causa activa y sin puente (DESCONOCIDA), poner el puente en **GPIO 6** (la palanca llega al extremo «abierta»). Debe ver: `movimiento_manual` (V15) y, por mucho que pase, V22 y V24 **no** cierran (U-02). Después quitar todo y dejar la **ES32-A** sin puentes.
- **Script listo (16-dic):** `scripts/bench/protoboard.sh final_perdido` (causa **(a)**, decidida por el PM). Imprime los pasos para Rafael y espera cada hecho por MQTT (no hay Enter): válvula «abierta» con el puente puesto → «PASO: quita el puente» (`movimiento_manual`) → «PASO: corta el VDD de la Azul-2» (`falla_adc 0x49`, tope 60 s de la pérdida) → observa 260 s y da PASA/FALLA con IN1 a 90 s ± 1 s, `falla_valvula` ×2 y FALLA final. Pone la casa cerrada y la devuelve. ~6 min.
- **Batería para la causa (a) — cálculo en papel (16-dic, decisión del PM: opción 2).**
  El nodo lee A2 de la **Azul-3** y multiplica por 6 (`es_vbat_v` = divisor 1:6 de **su** placa). Por eso en el banco **no hace falta ningún divisor**: A2 debe recibir `vbat / 6`, no 12 V.

  | Dato | Valor |
  |---|---|
  | «ok» (P5) | ≥ 12,4 V (baja < 12,4; crítica < 12,0, histéresis 0,2 V) |
  | Batería de prueba | 12,8 V → A2 = 12,8 / 6 = **2,133 V** (con 12,2 V serían 2,033 V) |
  | Margen | 0,4 V de batería = **67 mV en A2**, contra 1 mV por paso del MCP4728 (ganancia ×2; 1 paso = 6 mV de batería) |
  | Techo del canal B | ≈ 3,2 V: lo limita el VDD de 3,3 V de la Pi, **no** 4,1 V (la ganancia ×2 da 4,096 V de escala, pero la salida no pasa de VDD). Sobra: 2,133 V es el 67 % del techo |
  | Entrada del ADS1115 | 2,133 V < VDD + 0,3 V: sin riesgo para el ADS |
  | Resistencias | **ninguna**: canal B del MCP4728 (rojo) directo a A2 de la **Azul-3** |

  Software: `scripts/bench/protoboard.sh final_perdido --vbat-dac B` (con `--vbat-v 12.8` por defecto) pone el canal B, espera `bateria` «ok» (hasta 180 s, 3 ciclos de `ana:`) y sigue; al terminar deja el canal B en 0 V.
  **Paso físico (solo con el banco dado por Rafael):**
  Posiciones leídas de las fotos del 17-dic (privadas, no van al repo). Los números son los impresos en la protoboard; las tres azules ocupan **28–37 (Azul-1), 40–49 (Azul-2) y 52–61 (Azul-3)**, izquierda a derecha.
  1. **MCP4728 (rojo)**, tira de abajo rotulada GND · A · B · C · D · VCC (la que se lee derecha): ocupa las columnas **20 a 25** (GND 20, A 21, **B 22**, C 23, D 24, VCC 25). El cable que sale del pin **B** va a la **columna 22**: usa el **hueco libre justo debajo del pin B**, pegado a la placa roja (los cables que ya hay en esa fila están en 20 negro, 21 morado y 25 amarillo; el de la 22 debe estar vacío). Un extremo del dupont ahí.
  2. **Azul-3** (la de la derecha, columnas 52–61): VDD 52, GND 53, SCL 54, SDA 55, ADDR 56, ALRT 57, A0 58, A1 59, **A2 60**, A3 61. El otro extremo del dupont va a la **columna 60**: el hueco libre **justo debajo del pin A2** (9.º desde VDD; es el penúltimo pin de la derecha, antes del A3 que es el último). Debe ver: con el script en marcha, `ana: … vbat=12.8…` en la consola de la **ES32-A** y `bateria` «ok». Si en la consola la batería sigue «crítica», el cable no está en la Azul-3: revisa que sea la de la derecha y la columna 60. 2,133 V no daña ninguna entrada de ninguna azul.
  3. **Causa (a), cortar el VDD de la Azul-2** (la del centro, columnas 40–49, VDD en la **columna 40**, el primer pin de la izquierda de esa placa): el script dirá «PASO: corta el VDD de la Azul-2». Saca el cable que entra por la **columna 40** (naranja, con funda negra redonda, debajo del pin VDD; los de SCL y SDA de esa placa son los dos cables con carcasa negra en las columnas 42 y 43: **esos no se tocan**). Debe ver: en la consola de la **ES32-A** `falla_adc … 0x49` y el aviso de sondas ciegas. Las otras dos azules siguen leyendo (`vbat` sigue en 12,8). Al terminar el script, vuelve a poner el cable en la **columna 40**.
  *Lo que no es firme:* el color y la funda del cable de la columna 40 salen de una foto desde arriba. Si no lo ves claro, el que va en la columna 40 es el de VDD, venga como venga. Si al sacarlo no sale `falla_adc 0x49`, lo devuelves a su sitio y la prueba se da «NO SE PUDO MEDIR» (regla 4.11, sin más fotos).

  **Plan B (si el canal B no sirve): eliminador Steren ELI-1260 (12 V 3 A) en A2, con divisor.** 12 V directos en A2 **destruyen el ADS1115**. Divisor del kit: **47 kΩ** (de + a A2) y **10 kΩ** (de A2 a GND) = 1:5,7. Lectura del nodo = V × 6 / 5,7 = V × 1,053. Rafael **mide la salida del eliminador con el multímetro antes de conectarlo**: con ≥ 12,2 V el nodo lee ≥ 12,84 V (margen 0,44 V sobre 12,4) y A2 ve ≤ 2,46 V incluso con 14 V sin carga. Sin `--vbat-dac` el script solo comprueba que `bateria` esté «ok».
- **Aviso de precondición (sin `--vbat-dac` ni fuente):** si la batería ya está «crítica» sin red (A2 de la **Azul-3** flota, vbat ≈ 6 V), el nodo cierra por batería desde el arranque y la causa (a) no queda aislada: el script dice «NO SE PUDO MEDIR» y no toca nada. Hace falta dar ≥ 12,2 V a A2 de la **Azul-3** o presencia de red (decisión del PM).
- **Falta:** el control (b) de la palanca real (paso 6) sigue manual.

## 6. Al final (siempre, aunque algo falle)
- Laptop: `scripts/bench/dejar_operativo.sh --apagar`. Debe ver: el AP y el broker del banco apagados.
- Laptop: `git status`, evidencia a `test-results/`, nota en `testing/estado-sesion-agua.md`. Candado del banco suelto y AP y broker del banco apagados.
- La **ES32-A** queda con la imagen `0.0.0-c6aa677-bench` (el firmware no ha cambiado desde entonces: `git log c6aa677..main -- main components` vacío el 16-dic); PORTAL o operativa según el último paso (se anota).
- TC-DIAG-B1 queda en **xfail** (sin NIV-05: medidor DAE en camino) y TC-VAL-B2 pasa a PASSED solo si el script de la variante B corre; si no, queda xfail con la nota del día.
- Después del banco, sin pedir nada físico: A-11 (validar el catálogo de avisos y consolidar el histórico).

## Estado al 17-dic, 6:40 a. m. (RD): TC-VAL-B2 se hace en la tarde

**Listo:** script `scripts/bench/protoboard.sh final_perdido --vbat-dac B`; columnas: B del MCP4728 = **22**, A2 de la Azul-3 = **60**, VDD de la Azul-2 = **40**; PR #157 y #158 unidos. El banco quedó apagado y libre (`dejar_operativo.sh --apagar`, candado libre, sin procesos ni contenedores). **No se tocó ningún cable.** HARNESS avisado.

**Falta (empezar de nuevo desde el paso 1):**
1. Cargar la llave ssh (la de 8 h vence): `! SSH_AUTH_SOCK=~/.ssh/agent.sock ssh-add -t 8h ~/.ssh/id_ed25519_banco`.
2. Avisar a HARNESS al tomar el banco y esperar su «lo lancé» si lo usa; `scripts/bench/dejar_operativo.sh` (levanta AP y broker).
3. Paso 1 físico: un extremo del dupont en la columna 22 del MCP4728 (debajo del pin B). Esperar el «hecho paso 1» de Rafael.
4. Paso 2 físico: el otro extremo en la columna 60 de la Azul-3 (debajo del pin A2); ver `bateria` «ok» en la consola de la ES32-A.
5. Correr el comando; durante la prueba, el puente G→IO6 de la ES32-A y, al pedirlo el script, sacar el cable de la columna 40 (VDD de la Azul-2).
6. Al final: `dejar_operativo.sh --apagar`, canal B en 0 V (lo hace el script), cable de la 40 devuelto, dupont de B a A2 retirado, aviso a HARNESS.
