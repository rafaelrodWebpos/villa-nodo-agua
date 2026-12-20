# Brief del auditor — U-09 (auditoría de P07-4: hub y HA de la frase de visibilidad) · NO LANZADO

Para el revisor independiente (Opus) que abre Rafael. Recibe la evidencia, no una conclusión: revise el diff por su cuenta. **Estado: escrito, sin lanzar.** Riesgo ALTO por procedimiento: es la vía de aviso de una función de seguridad. No se une ni se instala sin el «autorizo» de Rafael para ese PR.

## Qué se audita
- **PR #215**, rama `agua/p07-4-frases-visibilidad`, **SHA congelado `6ff1fdd3a5bc37845a2f7f766c3f7650551923eb`** (el PM lo reverifica con `git rev-parse` antes de lanzar). Diff: `git diff main...6ff1fdd`; 9 archivos, +541 −7.
- Archivos de fondo: `diagnostico/frases_visibilidad.py` (el hub), `ha/paquetes/frases_visibilidad.yaml` (reenvío), `ha/vistas/agua.yaml` (una tarjeta), `ha/avisos_texto.yaml` (solo un comentario), `tests/host/test_frases_visibilidad.py`, `tests/ha/test_frases_visibilidad.py`, `.github/workflows/ci.yml` (una línea), `testing/test-plan.yaml` (TC-VIG-A8 a implemented y 2 entradas de `fsd_pending`), `ha/README.md`.
- **Requisito:** FR-VIG-09 y su tabla de 10 frases (FSD, «Frases por causa (A-19)»); FR-SON-06 (evento `ciego`); §13.1 (tópicos).
- **Decisiones del propietario (20-dic):** A = 1 (el hub calcula la frase y HA solo la reenvía), B = el hub infiere el fin de `ciego` cuando las sondas vuelven a dar lectura (el nodo no lo publica), C = tablet y Telegram juntos (Telegram se prueba con un sustituto de `script.villa_mensaje`).

## Qué se pide comprobar
1. **Solo informa.** Ni el hub ni el paquete de HA pueden mover la válvula, la bomba ni cambiar un permiso o parámetro. Revise que no haya ninguna ruta, aunque sea indirecta.
2. **Elección de la fila** (`causa`): una sola frase, gana el número menor, cada fila con la condición que dice la tabla (casa cerrada o abierta, una o dos sondas, referencia, lector, fuga, batería crítica sin luz de la red, nivel inválido, otro cierre por seguridad). ¿Hay algún caso en que quede callado ante una pérdida de visibilidad real, o en que diga la frase de otra causa?
3. **Episodios** (`evaluar`): una vez por episodio; la causa nueva reemplaza; el fin se publica con frase vacía; el episodio siguiente avisa de nuevo. Revise la reentrega del mensaje retenido (reinicio del broker, del hub o de HA): ¿repite o pierde una frase?
4. **Fin inferido** (decisión B): reglas en `aplicar`. ¿Puede apagar una causa que sigue activa (aviso que se borra de más) o dejarla pegada (aviso que no se borra)?
5. **HA** (`frases_visibilidad.yaml`): condición, ayudante `agua_frase_episodio` (sobrevive al reinicio de HA), un solo aviso por `episodio`, qué pasa si el payload viene mal formado o de otro nodo.
6. **Lo de siempre:** sin datos de la casa (repo público), unidades en galones, sin códigos ni voltios en la frase, textos solo de `ha/avisos_texto.yaml`.

## Los dos puntos de `fsd_pending` (decididos para que el auditor los juzgue, no para que los cierre)
1. **Tópico nuevo `<base>/hub/frase`** (retenido; campos `id`, `causa`, `frase`, `episodio`, `t`): no está en la tabla de §13.1. Hay que anotarlo en la próxima ronda del FSD. Juzgue si el formato (en especial `episodio` = hora de llegada en segundos y la frase vacía al terminar) es suficiente.
2. **Falta una frase para dos o más sondas sin lectura con la casa ABIERTA.** La fila 1 es solo con la casa cerrada y la fila 2 dice «una sonda». El hub usa la fila 2 en ese caso para no quedar callado (con la casa abierta el nodo solo avisa). Juzgue si es aceptable o si la tabla debe ganar una fila antes de instalar. No se cambió la tabla ni el FSD.

## Supuestos sin medir (se prueban en la puesta en marcha, TC-VIG-A7)
- El fin de la referencia y de `ciego` se infiere con los estados `fuga/<n>` retenidos (`seca` o `mojada` = con lectura). No se ha medido qué publica el nodo en cada sonda cuando la referencia cae ni cuando vuelve.
- El fin del lector se infiere con `nivel` con `valido`=true.
- El plazo de ≤ 1 minuto y el mensaje real en el teléfono y en la tablet.
- Con A = 1 el hub **debe correr en la Pi antes de instalar** en el apartamento. Hoy `diagnostico/` es Python de host y no está conectado a la Pi: sin hub no sale ninguna frase (el vigilante externo, FR-VIG-01, cubre la Pi caída).

## Qué NO cubre esta auditoría
- Firmware del nodo: no cambia (el evento `ciego` ya está en main, #185).
- El FSD y la tabla de frases: no se tocan; la tabla se compara con `ha/avisos_texto.yaml` en la CI desde antes.
- El cableado del hub a la Pi y a MQTT (qué proceso lo corre, quién publica `hub/frase`): es de la instalación, no de este PR.
- La OTA del nodo de agua: sigue apagada hasta la auditoría S1–S7.
- La lista de código de P-07 en la unidad anterior: cerrada como compatibilidad permanente (#214).
- Clima 0.9.14, la enmienda de la puerta 02 y FR-POR-10: fuera de alcance.

## Evidencia que se entrega
La CI del SHA (host tests + secret scan, verde); las pruebas `tests/host/test_frases_visibilidad.py` (18) y `tests/ha/test_frases_visibilidad.py` (13); la lista de mutaciones probadas (quitar «casa cerrada» de la fila 1, quitar la regla de no repetir, quitar el fin inferido de `ciego`, quitar «sin luz de la red» de la fila 8, quitar la distinción casa abierta/cerrada de la referencia, quitar el fin del lector, quitar la comprobación del episodio en HA: cada una hace fallar al menos una prueba). El auditor puede repetirlas.
