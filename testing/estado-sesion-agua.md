# Estado de la sesión AGUA (para retomar)

Al 12-dic-2026, 9:00 p. m. (hora de RD):

- main = 8244fe2. Unidos hoy: #86 (H-100, ADS1115 por bit OS + canal pedido), #87 (puesta en marcha
  canal por canal, manual §6.1), #88 (§1.6: horas de RD en la evidencia del banco y en el HA de prueba).
- ES32-A (SLOT2): fw 0.0.0-h100b-bench (= firmware de main), NVS sin borrar. Rearme del protoboard PASA.
- Pendiente:
  1. Hecha (12-dic, 8:11–8:28 p. m.): regresión corta PASA 9/9 con main 2daa51a, evidencia en
     test-results/20261213T001158Z-2daa51a con horas -04:00. Falta (por PR): la etiqueta «hora del banco, UTC»
     de tests/bench/test_por.py:174 (los valores ya son de RD) y anotar las 9 filas en test-plan.yaml.
     Va mañana 13-dic junto con la tabla de cableado; bajo riesgo (§3.1): lo uno yo con la CI en verde
     tras revisar que no haya MAC, IP, ID de nodo ni nombre de la villa.
  2. Tabla de cableado del banco (repo privado 09-programacion/banco-cableado-nodo-agua.md).
- Lección: protoboard.sh usa ssh ControlMaster; matar el ssh local no para la prueba en la Pi. La verdad está
  en /tmp/protoboard_agua.log de la Pi.

## Turno de noche 12-dic-2026 (H-54)

- #89 UNIDO (90038bc): 9 filas de la regresión corta → 2daa51a, run 49043952933, evidencia
  20261213T001158Z-2daa51a; etiqueta de TC-POR-07 en hora de RD (la evidencia cruda no se tocó).
- #90 UNIDO (4ba1f8c): scripts/ci/ids_nodo.py (ID nuevo en un PR = rojo; los del árbol avisan) y
  .github/dependabot.yml solo de seguridad (limit 0). Activadas en el repo las alertas y los PR de
  seguridad de Dependabot; allow_auto_merge = false.
- separar_huecos revisado con la Pi en hora de RD: todas sus entradas son epoch de la laptop; el
  registro del banco usa UTC con desfase en ambos lados. Rehecho sobre la 24 h guardada
  (20261206T012039Z-c7c38c2) con TZ=UTC y con RD: mismo resultado que el informe. Sin cambio de código.
- IDs de nodo (Rafael, opción 1): árbol limpio (agua-xxxxxx en 357 archivos); benchlib.redactar_macs,
  protoboard.sh y diagnostico.sh los quitan al guardar la evidencia; ids_nodo.py en el árbol ya bloquea.
  El historial queda igual.

## 13-dic-2026 (mañana)

- PR #96 ABIERTO, SIN UNIR (firmware, lo autoriza Rafael): línea «autoprueba» v=1 (formato común con el
  piloto, acordado con HARNESS). Host en verde (49103340205); imagen de banco de la rama compila (49103503360).
  Tras unir: escribir y correr TC-DIAG-A2 en el banco (ES32-A, SLOT2).
- Tabla de cableado al día (villa-automatizacion d52f099): las azules están en el I²C de la ES32-A (SLOT2)
  (la Pi solo ve 0x60); niveles en reposo de IO23–IO26; /api/gpio/status no lista 23–26; IO26 en `ip pd`
  queda indefinido (pull-down de la Pi contra la pull-up del GPIO 10). Falta foto del cableado SDA/SCL/3V3/GND
  de las azules hacia la ES32.

## 13-dic, mediodía
- Unidos #96 (autoprueba), #97 (TC-DIAG-A2 + IO26 `ip pn`) y #98 (etiqueta ES32-A). Imagen de banco b2ea2e5 en `.fw-run`.
- Pendiente: correr `scripts/bench/tc_diag_a2.sh` cuando HARNESS escriba «libre» (acordado: no tomar el candado antes de ese mensaje).
- Rafael: después de TC-DIAG-A2 la ES32-A se queda en modo PORTAL (NVS borrada) hasta la próxima prueba que la configure.
- Rafael: mandará una foto de las azules desde arriba (sin bloquear nada); hasta entonces no hay pasos de cable sobre las azules.
- 8:14 a. m.: TC-MED-B1 y TC-DIAG-A2 PASAN (evidencia 20261213T121159Z-99ccd82). La primera corrida falló por la prueba (contaba dos arranques); se arregló en el #100. La ES32-A queda en PORTAL con la imagen e5e9372. Banco entregado a HARNESS para instalar el fork #12.
- Pendiente de Rafael: medir que el GPIO 18 está en 1 (multímetro), el color del cable del pin 18 y la foto de las azules (columna 28 o 29 y qué cable entra en cada pin).
- 8:26 a. m.: con la API nueva del fork (`/api/gpio/read`, de HARNESS), IO23 (IN1) está siempre en hi. Causa: los reintentos V22 y V24 desde FALLA se alternan sin fin cuando hay batería crítica y sondas ciegas a la vez. Arreglo en el PR #101 (firmware, SIN UNIR, espera a Rafael), con CI en verde y la prueba negativa en test_tablas. Número de hallazgo: H-?? (pendiente).
