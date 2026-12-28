# b2: los bloqueos guardados existen y no se pueden leer

Rama `agua/b2-nvs-estado`. Decisión del propietario del 27-dic-2026: si `estado` existe y no se puede leer o no se entiende, el nodo
**corta la bomba, deja la válvula como está y avisa**; no abre nada hasta que alguien lo confirme en persona.

**Nivel de riesgo:** CRÍTICO · **Regla que lo permite:** 4.1. Hecho sin banco: solo pruebas de host y compilación.

## Qué pasaba

`nvs_leer()` trataba igual «no existe» y «no se pudo leer»: arrancaba sin `bloqueo_fuga` y con la bomba PERMITIDA. Pasaba sin OTA.

## Qué hace ahora

### Cuándo se declara

Lee hasta 5 veces, con 0,1 s entre lecturas (0,4 s en total). Una lectura buena basta y se usa lo guardado.

| Lo que encuentra | Resultado |
|---|---|
| El espacio no existe, o no hay `estado` ni `cierre`, `consumo` o `rearme_rem` | Nodo nuevo: sin bloqueo, como antes |
| `estado` se lee y se entiende (versión 1 o 2) | Como antes |
| `nvs_open` falla con otro error | **Dudoso** |
| `estado` da error, o tiene otro tamaño, otra versión o un valor fuera de rango | **Dudoso**; se conserva lo que sí se entendió (por ejemplo, `bloqueo_fuga`=1) |
| `estado` no está, pero sí `cierre`, `consumo` o `rearme_rem` | **Dudoso**: se perdió. ESP-IDF puede borrar un dato al que le falta un trozo y luego dice «no existe» |
| Está la marca `dudoso` de un arranque anterior | **Dudoso**, aunque `estado` ya se lea |

### Mientras dura

- **Bomba:** CORTADA (`orden`). Si lo leído decía BLOQUEADA, sigue BLOQUEADA. `permitir`, `rearmar` y el rearme automático no la devuelven (B20).
- **Válvula:** el nodo no la mueve por esto y no pone `bloqueo_fuga`. No abren: la orden `abrir`, el ejercicio, la vuelta de la batería
  (V23) ni la reapertura tras un ejercicio (V14, V30). `abrir` se rechaza con `estado` (V37).
- **Cierran igual que siempre:** agua en una sonda, batería crítica, sondas ciegas, corte por consumo y la orden `cerrar`.
- **Aviso:** evento `falla_nvs` con `"motivo":"ilegible"` en cada arranque, `bomba/state` cortada y el patrón de falla de NVS en LED y
  zumbador (FR-LOC-07). No cambia ningún tópico ni formato.
- **NVS:** no se escriben `estado`, `consumo` ni `rearme_rem`. Solo la clave nueva `dudoso` (u8) y `cierre` si cambia de verdad (es una clave
  aparte y sin ella el cierre a medias se repetiría sin fin). La ventana del consumo sigue guardándose.
- **`rearmar_consumo`** a distancia se rechaza con `estado` y no gasta el rearme de 24 h.

**Por qué una marca que dura entre reinicios:** si `estado` vuelve a leerse en otro arranque, es de antes de lo ocurrido mientras tanto. Sin la
marca, un reinicio borraría una fuga detectada en ese rato, o contaría como la confirmación que nadie hizo.

### Confirmar en persona

El gesto que ya existe: **pulsación larga del botón del nodo, de 3 s a menos de 10 s**. Lleva las mismas guardas que FR-MED-15: sondas ya
leídas y secas, no ciego y batería no crítica. Si alguna falla, no confirma. La de 10 s (portal) y la corta tampoco confirman.

Después la pulsación hace lo de siempre: con la válvula CERRADA la **abre**; con agua en la cisterna permite la bomba. A medio recorrido
queda confirmado pero V28 no la abre: primero se manda `cerrar`. Al confirmar se escribe todo y, al final, se borra `dudoso`.

**Si la escritura falla después de confirmar:** la confirmación vale en ese arranque, sale `falla_nvs` `escritura` y se reintenta cada 60 s.
Si el nodo se reinicia antes de lograrlo, vuelve a pedir la confirmación.

### Válvula a medio recorrido (reinicio en plena carrera)

| Caso | Qué hace |
|---|---|
| `cierre` se lee y dice que había un cierre mandado | **Lo termina** (V31, decisión del 22-dic), con sus reintentos contados (V32). No es una decisión nueva: ya estaba mandado |
| `cierre` está en 0 o no existe (por ejemplo, estaba abriendo) | **No se mueve.** Queda DESCONOCIDA; no se puede abrir; `cerrar` y las protecciones sí la cierran |
| `cierre` tampoco se puede leer | **No se mueve**, igual que el caso anterior, y no se pisa `cierre`. Ver la pregunta 1 |

## Preguntas para el propietario

1. Válvula a medio recorrido y `cierre` tampoco se lee: puede quedar medio abierta tras una fuga que ya se secó.
   1. Dejarla quieta y avisar. Es lo programado: la letra de la decisión.
   2. **(Recomendada)** Cerrarla solo si ningún final está activo. La bomba ya está cortada y alguien tiene que ir de todos modos. En
      contra: si lo que falla es el cable de los finales, cerraría una válvula abierta.
   3. Cerrarla siempre que `cierre` no se lea.

## Texto propuesto para el FSD (no aplicado)

- **FR-PER-05** [Must] [user, 2026-12-27]: si al arrancar los valores de FR-PER-01 existen y, tras 5 lecturas separadas 100 ms, no se pueden
  leer o no se entienden (error, tamaño, versión o valor fuera de rango; o falta `estado` y está `cierre`, `consumo` o `rearme_rem`), el nodo
  deberá arrancar con `bloqueos_dudosos`=1: permiso CORTADA (`orden`) salvo BLOQUEADA, sin mover la válvula por esta causa (FR-VAL-13 sigue) y
  con `falla_nvs` `"motivo":"ilegible"` en cada arranque. No deberá escribir `estado`, `consumo` ni `rearme_rem`. `bloqueos_dudosos` deberá
  guardarse en su propia clave y solo lo borra una pulsación larga con las guardas de FR-MED-15. Que no exista ninguna de esas claves es un nodo nuevo.
- **§5.3, V37:** CERRADA o FALLA · orden `abrir` o pulsación larga · `g_dudoso`, y no aplica antes V08, V10, V25 ni V26 · sin cambio ·
  rechazar `estado`. Va antes que V36. V13, V14, V23 y V30 llevan además la guarda `g_dudoso`=0.
- **Tabla de la bomba, B20:** CORTADA o BLOQUEADA · `permitir`, `rearmar`, rearme cumplido o pulsación que no confirmó · `g_dudoso` · sin cambio ·
  rechazar `estado`. Va antes que B19.
- **FR-MED-15:** el rearme a distancia se rechaza con `estado` mientras `g_dudoso`.
- **§ del evento `falla_nvs`:** agregar el motivo `ilegible`.

**Texto de Home Assistant (no tocado):** hoy dice «El nodo sigue protegiendo» y «Llame en la próxima visita». Para `ilegible` se queda corto.
Propuesto: «El nodo del agua no pudo leer sus bloqueos guardados. La bomba está cortada y la válvula no se abre a distancia. Vaya a la casa,
revise que no haya agua y mantenga el botón del nodo unos 5 segundos.»

## Pruebas

- **Host:** TC-PER-A6 (`test_proteccion estado_dudoso`, también con saltos de hora; `test_foto`, la tarea real sobre una NVS falsa) y V37/B20 en
  `test_tablas`.
- **Con manos, a repetir UNA vez con el firmware candidato (no corridas):** TC-VAL-B2 (batería, sondas y palanca) y TC-DIAG-B1.NIV-04. Cambió
  el código que prueban.

### Resultado (28-dic-2026, 12:01 a. m., hora de RD)

| Qué | Resultado |
|---|---|
| Pruebas de host (`ctest`) | 158 de 158 |
| Mutantes del código nuevo | 52 de 52 detectados (cada comprobación nueva falla sin su parte del cambio) |
| Comandos de Python de `ci.yml` | 54 de 54 |
| `tests/ha` | 287 de 287 |
| Firmware de producción y de banco (ESP-IDF v6.0.3), con `build_checks.py` y `ota_candados.py` | Compilan y pasan |
| gitleaks y la lista privada de la villa (`NODO_DENYLIST`) | **No corridos aquí**: los corre la CI al subir |

## Lo que NO se probó

- Nada en la placa: ni una NVS dañada de verdad en la ES32-A, ni el botón, el LED o el zumbador en este estado.
- La NVS de las pruebas es falsa. Que ESP-IDF borre un dato incompleto al leerlo se vio en su código fuente (v6.0.3), no se provocó.
- El aviso de punta a punta hasta el teléfono con el motivo `ilegible`.
- Pasar a un firmware anterior y volver con la marca `dudoso` puesta. El anterior no la conoce: arranca como arrancaba antes.

## Límites conocidos

- Si se pierde el espacio `proteccion` entero, no se distingue de un nodo nuevo.
- `consumo` o `rearme_rem` ilegibles con `estado` sano siguen como antes (corte puesto, solo en persona). `cierre` ilegible con `estado` sano,
  también: cuenta como 0. `cierre` leído pero fuera de rango cuenta como un cierre a medias (S1-04) y cierra.
- NVS `borrada`: FR-PER-04 no cambia (bomba cortada; la válvula se puede abrir a distancia). NVS que no inicia (`init`): el motivo sigue siendo
  `init`, pero ahora también es dudoso (la lectura falla): no abre a distancia, y como no se puede guardar, lo vuelve a pedir en cada arranque.
- Con un ADS1115 muerto las sondas no se pueden leer y no se puede confirmar hasta repararlo o desactivar esas sondas.
