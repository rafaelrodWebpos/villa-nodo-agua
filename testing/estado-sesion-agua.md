# Estado de la sesión AGUA (para retomar)

Al 12-dic-2026, 9:00 p. m. (hora de RD):

- main = 8244fe2. Unidos hoy: #86 (H-100, ADS1115 por bit OS + canal pedido), #87 (puesta en marcha
  canal por canal, manual §6.1), #88 (§1.6: horas de RD en la evidencia del banco y en el HA de prueba).
- ES32 del SLOT2: fw 0.0.0-h100b-bench (= firmware de main), NVS sin borrar. Rearme del protoboard PASA.
- Pendiente:
  1. Regresión corta en el banco (JRN-01.0–01.3, TC-HA-A1, TC-PRE-A2, TC-CFG-A2, TC-PUB-A2 y una prueba del
     portal para ver las horas con -04:00). **Borra la NVS** (JRN-01.0 y el portal): espera el permiso de Rafael.
  2. Tabla de cableado del banco (repo privado 09-programacion/banco-cableado-nodo-agua.md).
- Lección: protoboard.sh usa ssh ControlMaster; matar el ssh local no para la prueba en la Pi. La verdad está
  en /tmp/protoboard_agua.log de la Pi.
