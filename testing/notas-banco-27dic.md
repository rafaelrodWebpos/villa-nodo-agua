# Dos cosas que quedaron de la jornada de banco del 27-dic (propuestas, sin hacer)

## 1. El margen de la causa «batería» es corto

- **Qué pasa:** en TC-VAL-B2 (batería) la causa (`bateria`=`critica` con la red `ausente`) se vio a los **50,6 s** de la pérdida del final. El tope de la herramienta (`CAUSA_MAX_S`) es **60 s**. La causa se pone a los 10 s, así que tardó unos 40 s en verse, y **no está explicado por qué**.
- **No se puede subir a tres veces:** el cierre se exige a los 90 s de la pérdida; una causa vista cerca de los 90 s ya no demuestra nada.
- **Propuesta:** antes de tocar el tope, que la herramienta anote cuándo puso la tensión y cuándo llegó `bateria` y `red`, para saber dónde se van los 40 s. Mientras tanto el tope se queda en 60; si se pasa, la prueba dice «NO SE PUDO MEDIR» (no da un PASA falso).

## 2. Una ficha cortada a medias puede dejar puesto el flotador simulado (BCM 26 de la Pi)

- **Qué pasa:** TC-MED-C15 son dos programas. El primero deja BCM 26 en bajo («flotador con agua») para el segundo. Si la ficha se corta entre los dos, la restauración (`dac_cero`) no toca ese pin y queda puesto.
- **Riesgo:** solo en el banco. La prueba siguiente podría arrancar con el flotador «con agua».
- **Ahora, a mano:** `scripts/bench/protoboard.sh salidas` lo suelta.
- **Propuesta:** un modo `reposo` en `protoboard.sh` que solo suelte los pines, y ponerlo en la restauración de TC-MED-C15.
