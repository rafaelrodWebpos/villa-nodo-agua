# Pruebas físicas: fichas y candados (A-41)

Toda prueba que pida manos se escribe como una ficha `<ID del plan>.yaml` en esta carpeta y se abre con un solo comando:

    scripts/bench/candados.py abrir <ID>

El programa comprueba la ficha, si hace falta repetirla y si el banco quedó restaurado. Solo entonces abre la ventana de Ubuntu; las
instrucciones salen nada más ahí. `scripts/bench/candados.py --help` lista las demás órdenes.

## La ficha

```yaml
id: TC-XXX-B1                     # el del plan de pruebas; CONFORT no se admite
titulo: Qué comprueba
regla: "4.1"                      # la regla que permite usar el banco: 4.1 o 4.11
descripcion:                      # se muestra entera antes de empezar
  - Se pone un puente y el nodo debe cerrar la válvula.
codigo: [components/proteccion]   # el código DEL NODO que comprueba: si no cambió desde que pasó, no se repite
piezas: [ES32-A]                  # etiquetas de config.json: si se cambió una, se repite
secuencia:
  - programa: [scripts/bench/dejar_operativo.sh]
  - firmware: true                # lee la versión del nodo; obligatorio antes del primer paso
  - paso:
      id: puente
      verbo: mete                 # uno solo: saca, mete, pulsa, gira, abre, cierra, enciende, apaga, mira
      que: la punta libre del cable amarillo
      pieza: ES32-A
      posicion: "columna derecha, 6.º agujero contando desde 3V3"
      debes_ver: la punta queda dentro del agujero 6
      comprobar: {programa: [...], espera: "texto que debe salir"}    # opcional; si no se detecta, se repite una vez y se para
      deshacer: {verbo: saca, que: ..., pieza: ..., posicion: ..., debes_ver: ...}    # o «sin_deshacer: por qué»
  - programa: [scripts/bench/protoboard.sh, salidas]
    espera: "salidas: PASA"
```

El paso no admite tope de tiempo. Los programas corren sin teclado: no pueden pedir nada. Lo que tenga que pasar a la vez se monta
antes o se hace por software.

Un paso con `verbo: mira` no mueve nada. Si lo que se ve no coincide, se escribe N y Enter: la prueba para y no se pide ningún paso más.

Si hay que medir mientras se hace el paso, el programa va de fondo. El paso sale cuando el programa imprime `LISTO-PARA-LAS-MANOS`, y es
el programa el que detecta lo que hizo la mano. `tope_min` cuenta solo cuando ya no hay más pasos:

```yaml
  - fondo: {programa: [scripts/bench/protoboard.sh, final_perdido, ...], espera: "final_perdido: PASA"}
  - paso: {id: quita, verbo: saca, ..., deshace: puente}     # «deshace»: devuelve lo del paso «puente», que ya no se pide al final
  - fin_fondo: {tope_min: 10}
```

Una prueba del plan que tenga partes independientes lleva una ficha por parte: `id: <ID del plan>.<parte>` y `prueba: <ID del plan>`. El
`successful` del plan no vale para una parte. Si la parte pasó antes de tener ficha, se dice con
`ultima_pasada: {commit: <el del firmware>, fecha: "AAAA-MM-DD", fuente: <archivo de evidencia>}`.

Una ficha sin pasos a mano no pide ningún Enter. Antes del primer Enter se comprueba que el banco esté libre (`config.json`, `antes`:
sin prueba abierta en el panel, el SLOT2 sin uso y sin contenedores del piloto). Si está ocupado, se espera hasta 10 min; si sigue
ocupado, el resultado es `NO SE PUDO MEDIR` y no se toca nada.

## Qué hace cada candado

- **Pasos claros.** La CI (`candados.py comprobar`) rechaza una ficha incompleta, cualquier código del banco que pida manos fuera de una
  ficha y todo lanzador que no pase por aquí. Los pasos de antes de A-41 están en `config.json`, `viejos`, y no arrancan hasta
  pasarlos a una ficha (`candados.py viejos` los lista). El texto se revisa con una lista de palabras: ayuda, pero no sustituye leer la ficha.
- **No repetir.** Mira `test-results/fisicas/` (un archivo por corrida) y, si no hay nada, el plan. Compara el código de `codigo` con el commit del
  firmware que pasó, y las piezas por su fecha `desde` en `config.json` (el día en que se puso o se cambió; `null` = no consta, y `consta` dice
  qué hay en los registros y dónde). Si no
  puede saberlo, avisa, no la da por pasada y la abre. La repetición que pide el propietario va con
  `--pedida-por-propietario "motivo"` y queda en el historial.
- **Banco restaurado.** Al terminar, fallar o cortarse, corre `restaurar`, pide deshacer lo que se tocó y corre `comprobar`. El estado
  vive en `~/villa/banco-restauracion.json`, junto al candado del banco, porque el banco es uno para todos los nodos. Si no quedó
  restaurado, nada más arranca hasta que `scripts/bench/candados.py restaurar` termine bien.

## Otro nodo

No se copia `candados.py`: el otro repo pone su propio `testing/pruebas-fisicas/config.json` y sus fichas, y lo llama con `--raiz <su repo>`.
En su CI se baja este repo en un commit fijo.
