# Texto para el FSD: avisos del hub en Home Assistant (A-46 PR 2)

No cambia el FSD aquí.

- **[user] (27-dic-2026), aprobado tal cual:** si `hub/vivo` no cambia en 15 min, HA avisa: «Agua: los avisos del nivel y del
  consumo dejaron de vigilar hace más de 15 minutos. La protección de fugas del nodo sigue igual. Si no vuelve solo, llame.»
- **[derived], FR-VIG-09:** «La frase del nivel (causa 9) no se manda al teléfono mientras el aviso `nivel_invalido`
  (FR-VIG-07) de esa falla siga activo; la tablet la muestra.»
