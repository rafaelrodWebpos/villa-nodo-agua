# Texto para el FSD: avisos del hub en Home Assistant (A-46 PR 2)

No cambia el FSD aquí.

- **[user] (27-dic-2026), aprobado tal cual:** si `hub/vivo` no cambia en 15 min, HA avisa: «Agua: los avisos del nivel y del
  consumo dejaron de vigilar hace más de 15 minutos. La protección de fugas del nodo sigue igual. Si no vuelve solo, llame.»
- **[derived], FR-VIG-09:** «La frase del nivel (causa 9) no se manda al teléfono mientras el aviso `nivel_invalido`
  (FR-VIG-07) de esa falla siga activo; la tablet la muestra.»

## Sin aprobar

- Texto de vuelta del latido (propuesto, no se manda): «Agua: los avisos del nivel y del consumo volvieron a vigilar.»

## Bajos de la revisión aceptados, con su motivo

- B1: un retenido viejo al volver el broker puede dar avisos de más. Comparar con «mayor que» dejaría mudo el latido si el reloj del hub se corrige hacia atrás.
- B2: el campo `disco` del latido no da aviso: haría falta un texto nuevo, sin aprobar.
- B3: si cae el broker o la conexión de HA sale el mismo texto, y en ese momento tampoco llegaría un aviso de fuga. El texto está aprobado; que el propietario lo sepa. De fábrica 3 de las 4 reglas están apagadas.
