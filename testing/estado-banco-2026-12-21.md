# Estado del banco, 21-dic-2026, 5:30 p. m. (hora de RD)

Medido por software y solo con lecturas del portal del banco: no se tocó ningún slot, no se reinició ni se grabó ninguna placa.

**Nivel de riesgo:** IMPORTANTE · **Regla que lo permite:** 4.1 (solo lectura).

## Salud

| Qué | Resultado |
|---|---|
| Portal y Pi | Responden; ninguna prueba en el panel, guardia de fallas en 0, candado libre |
| AP y broker | Apagados los dos |
| SLOT1 (ES32-1) | Presente y en reposo; el nodo da lecturas (`T`, `HR`) |
| SLOT2 (ES32-A, agua) | Presente y en reposo; ver abajo |
| SLOT3 | Presente y en reposo; sin salida por consola |
| SLOT4 (ES32-T) | Presente y en reposo; sin salida por consola |
| Bus I²C de la Pi | Sano: el MCP4728 (la roja, 0x60) responde; los ADS1115 (azules) no aparecen en ese bus, que es lo correcto |

SLOT3 y SLOT4 sin consola: no se sabe si es normal en su imagen. No se investigó, porque haría falta reiniciarlas.

**La Pi y las placas arrancaron hoy hacia las 5:23 p. m.** Se ve en el reloj interno de la ES32-A (6 min encendida a las 5:29 p. m.). El reloj de la Pi arrancó con la hora de anoche (8:18 p. m.) y se corrigió solo en el primer minuto; las horas de los registros de ese minuto no valen.

## ES32-A (SLOT2)

- **Firmware:** imagen vieja, anterior a los galones: la consola todavía escribe `total_l`. Concuerda con `0.0.0-c6aa677-bench`, la última anotada (20-dic). **La versión exacta no se leyó hoy:** solo sale en el arranque, ese tramo ya no estaba en el registro y verla exige reiniciar la placa. El reflasheo queda para la montaña (Rafael, 20-dic).
- **Viva y estable** en los 7,5 min que se vieron: sin reinicios en ese tramo. Busca el Wi-Fi sin parar porque el AP del banco está apagado; es lo esperado.
- **Convertidor 0x4A:** responde (da presión, 31 a 33 psi, y batería).
- **Nivel en `falla`, batería 0,05 V y red ausente:** esperado con las salidas del MCP4728 en cero (`dac_cero`, 20-dic).
- **Válvula en FALLA (`falla_valvula`):** el nodo quiere cerrar por batería crítica y ningún final confirma. Esperado con el banco en reposo; no es una avería nueva.
- **Corriente de bomba entre 1,0 y 1,7 A bajando sola, sin bomba:** anotado, sin explicar.

**No se pudo medir hoy:** el autodiagnóstico (10 lecturas seguidas del MCP4728) y lo que quede en `/tmp` de la Pi. Los dos van por ssh y el agente de llaves no está corriendo.

## Lo que falta para empacar el martes

Los pasos completos están en `testing/runbook-viaje-banco-2026-12-23.md`. En orden:

| # | Qué | Quién | Estado |
|---|---|---|---|
| 1 | Que HARNESS y AGUA avisen que soltaron el banco | PM | Pendiente |
| 2 | Cargar la llave del banco (paso A1, corregido hoy) | Rafael | Pendiente: el agente no está corriendo |
| 3 | Laptop en `main`, sin cambios a medias (A2) | AGUA la deja así | Se comprueba el martes |
| 4 | Autodiagnóstico antes de apagar (A3) | Rafael, un comando | Pendiente; el último es del 20-dic, 8:10 a. m.: sano, 10 de 10 |
| 5 | `preparar_viaje.sh`, código 0 (A4) | Rafael, un comando | Pendiente; hay un estado del 20-dic, 8:39 a. m., pero hay que repetirlo después de la última prueba |
| 6 | Apagar AP y broker (A5) | Rafael, un comando | Hoy ya están apagados; repetir si alguien los usa |
| 7 | Apagar la Pi y luego quitar la corriente (A6 y A7) | Rafael | Pendiente |
| 8 | Lista de fuentes y cables que viajan | Rafael | **Falta el dato** |
| 9 | Decidir si se sube la evidencia que solo está en la laptop (unas 110 entradas en `test-results/`) | PM | Pendiente; no frena el viaje |

**Orden importante:** el paso 4 va después de la última prueba de HARNESS; si se corre antes, no sirve de línea base.
