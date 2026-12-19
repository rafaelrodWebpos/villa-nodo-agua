# Nodo Agua — Manual de usuario

Cómo instalar y operar el nodo. Son procedimientos para personas, en presente.
El FSD dice qué hace el sistema; este manual, cómo hacer que lo haga.

**Estado: todavía no hay nada desplegable.** No existe firmware. Los capítulos
se llenan a medida que cada fase del FSD (§3) se completa.

## Contenido

1. Qué necesitas
2. Montaje (fuente de 12 V con batería, válvula, contactor de la bomba, sondas, caja IP65)
3. Primer flasheo
4. Aprovisionamiento por el portal
5. Ver los datos en Home Assistant
6. Puesta en marcha: calibrar la bomba y el nivel
7. Qué hacer ante una fuga (LED, zumbador, reapertura en persona)
8. Rearmar la bomba
9. Cambiar la batería
10. Actualizar por OTA
11. Solución de problemas y recuperación

## 2. Montaje — cableado del nodo (lado del dispositivo)

Qué cable y qué tubo necesita cada señal del nodo. Las rutas por la vivienda, las losas, las
zapatas y la etapa de obra **no van aquí**: el repositorio es público y describe el
dispositivo, no la vivienda (NFR-SEC-01). Están en la documentación privada del propietario.

| Señal (FSD) | Extremos | Cable | Hilos | Tubo |
|---|---|---|---|---|
| Nivel 4–20 mA (C-HW-27) | Transductor sumergido → gabinete | El del transductor, con tubo de venteo, sin empalmes | 2 + venteo | ¾", compartido con el flotador |
| Flotador de nivel mínimo (GPIO10) | Depósito → gabinete | De goma, 2 × 0,75 mm² | 2 | El del nivel |
| Presión de salida 0,5–4,5 V (C-HW-28) | Colector de salida → gabinete | Apantallado 3 × 0,34 mm² | 3 | ¾", compartido con la pinza y el permiso |
| Corriente de la bomba (C-HW-25) | Pinza en un conductor de fase, dentro de la caja del contactor → gabinete | Apantallado 2 × 0,34 mm² | 2 | El de la presión; nunca con la fuerza de la bomba |
| Permiso de la bomba, bobina de 12 V (C-HW-23) | Gabinete → contactor | 2 × 0,75 mm² | 2 | El de la presión |
| Válvula motorizada con finales (C-HW-21/22) | Gabinete → registro de la válvula | Motor 2 × 1,5 mm²; finales 3 × 0,5 mm² | 5 | ¾" |
| Sonda de fuga, lazo supervisado (C-HW-26), × 8 | Gabinete → caja baja junto al punto | Apantallado 2 × 0,34 mm², o un par de Cat6 | 2 | ½", uno por sonda, sin empalmes |
| Red presente (GPIO5) | Fuente de 12 V → nodo, dentro del gabinete | 2 × 0,34 mm² | 2 | — |
| Alimentación de la fuente de 12 V | Circuito respaldado por el inversor → gabinete | Según el electricista | — | Tubo eléctrico **separado** de la baja tensión |

Reglas: la baja tensión va siempre en tubo propio; las sondas, la válvula y los finales se
cablean sin empalmes (o con empalme en una caja seca y accesible); la entrada al depósito de
agua potable lleva un pasamuro estanco; y el venteo del transductor de nivel no se tapa.

## 6. Puesta en marcha — comprobaciones

### 6.1 Cada canal analógico, uno por uno (H-100)

Después de montar y antes de dar el nodo por instalado, se comprueba que **cada valor cae en su
canal y no en el de al lado**. Se hace con las sondas y sensores reales, un canal a la vez,
mirando en Home Assistant (o en la consola del nodo) solo ese canal. Si el cambio aparece en otro
canal, o en dos, **para**: no se instala hasta corregirlo (cableado o firmware).

| ADS1115 | Canal | Señal | Qué se hace | Qué debes ver |
|---|---|---|---|---|
| 0x48 | A0…A3 | Sondas de fuga 1–4 | Mojar una sola sonda con un trapo húmedo | Solo esa sonda pasa a *mojada*; las otras siete siguen *seca* |
| 0x49 | A0…A3 | Sondas de fuga 5–8 | Igual, una sonda a la vez | Solo esa sonda pasa a *mojada* |
| 0x4A | A0 | Nivel 4–20 mA | Comparar con la altura de agua medida con una regla | El nivel coincide (± 5 cm); la presión, la batería y la referencia no cambian al mover el nivel |
| 0x4A | A1 | Presión de salida | Abrir un grifo con la bomba en marcha y luego cerrarlo | La presión (psi) baja y sube; el nivel no se mueve |
| 0x4A | A2 | Tensión de la batería | Medir la batería con el multímetro | La tensión coincide (± 0,3 V) |
| 0x4A | A3 | Referencia de los lazos | Ver el estado de la referencia | Referencia *medida* y sin `falla_vref` |

Mojar una sonda cierra la válvula (es su trabajo): después de cada sonda, secarla y reabrir la
válvula en persona como dice la sección 7. Anotar cada fila (fecha, quién, valor visto) en el
informe de la puesta en marcha.

## 10. Actualizar por OTA

*(La OTA del nodo agua sigue apagada hasta la auditoría de seguridad S1–S7; este capítulo solo
deja escrito lo que hay que saber antes de volver a una imagen anterior.)*

### 10.1 Volver a una imagen anterior al paso de litros a galones (P-07)

La imagen que mide el agua en galones guarda la configuración y el total del medidor con un
formato nuevo (versión 3 de la configuración, versión 2 del medidor). Una imagen anterior no lo
entiende. Si hace falta volver a ella (rollback o grabarla de nuevo):

1. **La configuración se reinicia a los valores de fábrica**, no solo los consumos. Pasa si
   alguien hizo un `config/set` después de instalar la imagen en galones (ese `config/set`
   escribe el formato nuevo). Se pierde todo lo configurado: presiones, nivel crítico, tiempos,
   días del ejercicio y sondas activas. Los valores de fábrica son los seguros del FSD, así que el
   nodo sigue protegiendo; pero hay que volver a cargar la configuración de la casa. Si nadie
   hizo `config/set` desde la instalación, no se pierde nada.
2. **El total acumulado del medidor se pierde.** La imagen anterior no acepta el formato nuevo,
   arranca en 0 y, al primer pulso, escribe su formato viejo con ese total pequeño. Si después se
   vuelve a la imagen en galones, ese total se toma como galones. Solo afecta la estadística de
   consumo, no la protección.
3. **Después de cualquier rollback:** leer `config/state`, comparar con la configuración de la
   casa (`casa.yaml`) y volver a cargar lo que falte; anotar en el informe que el total del
   medidor se reinició (fecha y total anterior, si se tiene).
