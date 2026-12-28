# Propuesta (sin programar): que la fuga no haga fila detrás de avisos que pueden venir en ráfaga

Sale de la revisión de #322 (A1). El tope de la palanca quita esa ráfaga, pero otro aviso nuevo sin tope volvería a retrasar la fuga.

**Hoy:** todos los avisos, también `fuga` y `falla_valvula`, entran en una sola lista (300) y los manda `script.agua_aviso_envio`
de uno en uno (`ha/paquetes/mantenimiento_agua.yaml`).

**Propuesta:** dos carriles.
1. **Urgente** (`fuga`, `falla_valvula`): su propio script de envío (`agua_aviso_envio_urgente`) y sus propios puestos en la lista,
   que un aviso común no puede llenar (por ejemplo, 20 reservados de 300).
2. **Común** (todo lo demás): el de hoy.

**Orden:** un mensaje de «terminó» de la urgencia (hoy no hay ninguno) iría por el carril urgente, detrás de su alarma, con el número
de episodio; si al ir a mandarlo ya hay un episodio más nuevo, no se manda. Así nunca sale un «terminó» después de una fuga nueva.

**Regla para avisos nuevos:** todo evento que el nodo pueda repetir sin límite lleva tope antes de entrar en la lista, con una prueba
de ráfaga y una fuga en medio. La CI puede comprobar que cada `script.agua_aviso` nuevo tiene la suya solo por revisión, no sola.

**Qué costaría:** cambia `mantenimiento_agua.yaml` y sus pruebas (`test_avisos_pendientes.py`). No cambia el nodo.
