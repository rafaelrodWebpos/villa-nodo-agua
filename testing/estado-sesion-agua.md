# Estado de la sesión AGUA (para retomar)

Al 12-dic-2026, 9:00 p. m. (hora de RD):

- main = 8244fe2. Unidos hoy: #86 (H-100, ADS1115 por bit OS + canal pedido), #87 (puesta en marcha
  canal por canal, manual §6.1), #88 (§1.6: horas de RD en la evidencia del banco y en el HA de prueba).
- ES32 del SLOT2: fw 0.0.0-h100b-bench (= firmware de main), NVS sin borrar. Rearme del protoboard PASA.
- Pendiente:
  1. Hecha (12-dic, 8:11–8:28 p. m.): regresión corta PASA 9/9 con main 2daa51a, evidencia en
     test-results/20261213T001158Z-2daa51a con horas -04:00. Falta (por PR): la etiqueta «hora del banco, UTC»
     de tests/bench/test_por.py:174 (los valores ya son de RD) y anotar las 9 filas en test-plan.yaml.
     Va mañana 13-dic junto con la tabla de cableado; bajo riesgo (§3.1): lo uno yo con la CI en verde
     tras revisar que no haya MAC, IP, ID de nodo ni nombre de la villa.
  2. Tabla de cableado del banco (repo privado 09-programacion/banco-cableado-nodo-agua.md).
- Lección: protoboard.sh usa ssh ControlMaster; matar el ssh local no para la prueba en la Pi. La verdad está
  en /tmp/protoboard_agua.log de la Pi.
