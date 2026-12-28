# Texto propuesto para el FSD: cola de eventos (bajos de la revisión de #307)

No cambia el FSD ni el firmware. Para la próxima ronda del FSD.

1. **FR-PUB-05 y §4.20 fila 16 (AGU-MF-80), decir el límite:** añadir «La primera vez de cada evento queda mientras los
   eventos distintos que no sean repetición quepan en las 32 entradas; si son más, sale el más antiguo que no sea `fuga`.
   Se cuenta en `eventos_perdidos`».
2. **§4.18 fila 16** (hoy: «El `ciego` repetido no entra, ni desde la 0.8.46 `falla_sonda`, `falla_vref` y `falla_adc`
   (P59)»): «Una falla que vuelve antes de 60 s no da otro evento (P59). La que vuelve después sí lo da y, con la cola
   llena, sale primero la repetición (FR-PUB-05); el `ciego` repetido tampoco desplaza a la primera vez de otro».
3. **Fila de verificación de FR-PUB-05** (hoy solo «40 eventos con 2 `fuga`»): añadir «y con la cola llena de eventos con
   una repetición: sale la repetición y queda la primera vez», criterio de falla «sale un evento que no estaba repetido
   habiendo una repetición».
