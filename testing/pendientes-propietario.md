# Pendientes para el propietario

## Turno de noche del 12-dic-2026 (H-54)

1. **IDs de nodo del banco en el repo público.** El ID de la ES32 del SLOT2 (`agua-` + los 3 últimos
   bytes de su MAC) está ~24 470 veces en 356 archivos: 354 en `test-results/` (evidencia desde el
   15-nov), más `tests/host/test_estabilidad.py` y `tests/host/test_consola.py` (este con un ID
   `clima-` portado del piloto). La regla §3.1 dice «sin ID de nodo» en los repos públicos. Desde el
   PR #90 la CI rechaza cualquier ID real **nuevo** en un PR y solo avisa por los viejos.
   Opciones:
   1. Redactar el árbol actual (evidencia y las 2 pruebas → `agua-xxxxxx`) en un PR y, en adelante,
      que el banco redacte el ID al escribir la evidencia (como ya hace con la MAC). El historial
      queda como está. **(recomendada)**
   2. Lo mismo y además reescribir el historial (force-push a main; borra la trazabilidad de los
      commits de evidencia).
   3. Dejarlo: es el ID del banco, no de un equipo instalado en la villa.
   Ojo: la evidencia de banco va directo a main (§3.1), sin PR; ese camino no lo cubre la revisión
   de PR, solo el aviso en el push. Con la opción 1 se arregla en la fuente.
