# Runbook del banco — jueves 17-dic-2026 (TC-VAL-B2, TC-DIAG-B1 y regresión corta)

Con Rafael en casa. Cada paso dice **dónde** se hace (laptop / Pi del banco / ES32-A) y **qué debe ver** si está bien.
Placa del nodo: **ES32-A** (SLOT2). Los comandos están copiados de los scripts del repo, no de memoria.
**Nivel de riesgo:** CRÍTICO (TC-VAL-B2, cierre de válvula) e IMPORTANTE (TC-DIAG-B1, regresión) · **Regla:** 4.1, y 4.11 si falla una pieza del banco (un intento de 15 min y se aparca).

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
1. **ES32-A**: con la **ES32-A** apagada o en reset, poner el puente de **G** (1.º desde el USB-C, borde «… 5V · G») a **GPIO 6**. *La posición exacta de GPIO 6 en el borde de la ES32-A está por confirmar: Rafael manda una foto del borde donde está la serigrafía «6» y escribo aquí el paso con la posición.* Debe ver: la autoprueba dice `fin=ok:abierta`.
2. **Laptop**: arranque con el puente puesto. Debe ver: la válvula ABIERTA (V01) y el estado `abierta` en el broker.
3. **Causa a los 10 s** (se decide mañana, porque cambia el montaje): (a) sondas ciegas con la casa cerrada: bajar una azul entera (la Azul-2, 4 sondas) cortando su alimentación; o (b) batería crítica sin red: tensión de batería a 11,9 V en A2 de la Azul-3, que hoy no tiene fuente (el MCP4728 solo alimenta el canal A del nivel). *Pasos físicos de la azul por confirmar con la foto del punto 4.*
4. **ES32-A**: quitar el puente de GPIO 6 (= 12 V quitado). Debe ver: `movimiento_manual` (V15) y estado DESCONOCIDA, motor parado.
5. **Laptop**: esperar. Debe ver: antes de 90 s IN1 = 0; a los 90 s ± 0,5 s IN1 = 1 y `cerrada_por` batería o sondas; a los 30 s más `falla_valvula`; un solo reintento; FALLA estable. **Eso cierra la prueba.**
6. Control (parte b del plan, la palanca real): con la causa activa y sin puente (DESCONOCIDA), poner el puente en **GPIO 6** (la palanca llega al extremo «abierta»). Debe ver: `movimiento_manual` (V15) y, por mucho que pase, V22 y V24 **no** cierran (U-02). Después quitar todo y dejar la **ES32-A** sin puentes.
- El script de la prueba (`tests/bench/…`) lo escribimos juntos mañana, adaptado a la variante B; el plan tiene TC-VAL-B2 en xfail con `impl: null` hasta entonces.

## 6. Al final
- Laptop: `git status`, evidencia a `test-results/`, nota en `testing/estado-sesion-agua.md`. Candado del banco suelto y AP y broker del banco apagados.
- La **ES32-A** queda con la imagen `0.0.0-c6aa677-bench`; PORTAL o operativa según el último paso (se anota).
