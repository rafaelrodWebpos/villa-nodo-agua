# Bajos de la revisión de #321

- **B7, corregido:** la prueba exige `max: 100` en la automatización de eventos.
- **B5, aceptado:** «se abre sola cuando vuelva la corriente» no es cierto si el agua ya estaba cerrada por una fuga. Es el
  texto aprobado; propuesto y sin aprobar: «Ahorre agua; si la cerró la batería, se abre sola cuando vuelva la corriente.»
- **B6, aceptado:** una reentrega QoS 1 da el mensaje dos veces (molesta, no calla nada); un filtro de repetidos puede callar un
  aviso real. Con HA apagado el evento se puede perder; un respaldo por estado para `bomba_bloqueada` (como el de fuga) es una
  tarea aparte, con su prueba, antes de instalar.
