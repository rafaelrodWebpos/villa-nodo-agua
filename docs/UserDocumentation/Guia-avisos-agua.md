# Avisos del agua — guía corta para el propietario

Cada aviso del nodo de agua llega a su teléfono por Telegram, desde Home Assistant. El nodo **no** manda Telegram solo: si no llega nada, también puede ser que la casa esté sin internet. Esta guía dice qué significa cada aviso, qué hacer y cuándo llamar a mantenimiento. El texto exacto puede variar un poco; el nombre de la columna «Aviso» es la palabra clave. Los textos salen de `ha/avisos_texto.yaml`.

Los avisos de «nivel inválido», «presión inválida», «nivel atascado» y «nivel con deriva» no los manda el nodo: los calcula Home Assistant o el servidor de la casa con lo que el nodo publica.

**Lo más importante:**
- **El nodo protege solo.** Si algo falla, prefiere **cerrar el agua o cortar la bomba** antes que arriesgar.
- Un aviso de falla casi nunca significa que haya que correr: significa que hay que revisar en la próxima visita, salvo los marcados con 🔴.
- **No abra el gabinete del nodo** por un aviso. Mantenimiento tiene su propia hoja de pasos para cada falla.

## Avisos que piden acción hoy (🔴)

| Aviso | Qué significa | Qué hacer | ¿Llamar a mantenimiento? |
|---|---|---|---|
| 🔴 **fuga** | Fuga: una sonda se mojó; por seguridad el nodo cierra el agua. | Entre y mire el piso donde está la sonda; seque. Con la sonda seca, pida abrir el agua desde el panel. Si no abre y también salió «falla del convertidor», el nodo no puede comprobar que la sonda está seca: abra con la palanca solo si está seguro de que no hay fuga. | Llame si ve agua saliendo de una tubería o no sabe de dónde viene. |
| 🔴 **falla de la válvula** | La válvula del agua no llegó al extremo cuando se le ordenó. | Mire si la válvula quedó abierta o cerrada. No la fuerce; el nodo reintenta una vez solo. | Llame si sigue en falla. |
| 🔴 **movimiento manual** | La válvula se movió sin orden del nodo. | Pregunte si alguien tocó la palanca. Si nadie, es un contacto con falla. | Llame si nadie la movió. |
| 🔴 **falla del convertidor** | El nodo no puede leer nivel, presión o sondas. El agua se cierra y la bomba se corta mientras dure. | No toque el gabinete. | Llame: es una falla de cableado o de placa. |
| 🔴 **falla de la referencia de medición** | La referencia de medición del nodo falló. Las lecturas no son confiables. | No toque el gabinete. Con la casa cerrada, el nodo cierra el agua por seguridad. | Llame: es una falla de placa. |
| 🔴 **sin visibilidad de las sondas (ciego)** | No tengo visibilidad de las sondas de fuga o de su referencia de medición; por seguridad el agua queda cerrada hasta que vuelvan las lecturas. | Mientras dure no se puede abrir el agua, ni por orden ni con la pulsación larga. Cuando vuelvan las lecturas, ábrala con la pulsación larga en el nodo o desde el panel. | Llame: son dos o más sondas sin lectura o la referencia de medición caída. |
| 🔴 **bomba bloqueada** | La bomba quedó bloqueada por cortes repetidos por seco. | Revise que la cisterna tenga agua. Solo se libera con la pulsación larga del botón del nodo, y con agua. | Llame si no se resuelve con agua en la cisterna. |
| 🔴 **batería crítica** | Batería crítica. Sin luz de la red, el nodo cierra el agua para no quedarse a ciegas. | Ahorre agua; se abre sola cuando vuelva la corriente. | Llame si pasa con luz de la red. |
| 🔴 **consumo con la casa cerrada** | Sale agua con la casa cerrada: los galones que dice el aviso en los minutos que dice el aviso, con el motivo que dice el aviso. | Confirme que nadie dejó una llave, la piscina o el riego en marcha. Si nadie, cierre el agua desde el panel. | Llame si sigue o se repite: puede ser una fuga lenta. |
| 🔴 **consumo de agua anormal** | Consumo de agua anormal: los galones que dice el aviso en los minutos que dice el aviso, resultado el que dice el aviso. | Si el resultado es «corte», el nodo mandó cerrar el agua y parar la bomba: mire en el panel si la válvula llegó a cerrar. Revise llaves, inodoros, riego y piscina. | Llame si no encuentra la causa o si se repite. |
| 🔴 **el nivel baja sin causa** | El nivel de la cisterna bajó con la casa cerrada, sin un riego ni un llenado de piscina anunciado. | Pida a alguien que mire la cisterna, la bomba y las llaves. Este aviso no cierra el agua ni apaga la bomba. | Llame si nadie usó agua: puede haber una fuga. |
| 🔴 **agua de madrugada** | Hace más de una hora que entra agua a la cisterna de madrugada. | Si nadie está usando agua, revise los inodoros, las llaves y la piscina. Este aviso no cierra el agua. | Llame si nadie usó agua: puede haber una fuga. |

## Avisos para la próxima visita

| Aviso | Qué significa | Qué hacer | ¿Llamar a mantenimiento? |
|---|---|---|---|
| **falla de una sonda** | Una sonda de fuga dejó de dar lectura. | Revise el cable y la bornera de esa sonda. Con la casa cerrada, dos sondas en falla cierran el agua. | Llame en la próxima visita; si son dos o más, hoy. |
| **bomba sin agua (seco)** | La bomba trabajó sin agua y se cortó. | Mire el nivel de la cisterna; si hay poca agua, llénela. La bomba se rearma sola. | Llame si se repite varias veces en el día. |
| **bomba arrancando y parando (ciclado)** | La bomba arranca y para demasiadas veces. | Busque una llave goteando o un tanque de presión sin aire. El nodo no corta nada por esto. | Llame si se repite: gasta la bomba. |
| **batería baja** | La batería de respaldo está baja. | Con luz de la red, espere a que cargue. | Llame si pasa con luz de la red: la carga está fallando. |
| **falla del flotador** | El flotador de la cisterna no responde como el nivel. La bomba queda cortada por seguridad. | Mire el flotador en la próxima visita. | Llame en la próxima visita. |
| **flotador pegado** | El flotador marca agua con el nivel bajo desde hace 10 min: puede estar pegado. | Mire si está trabado en la cisterna. | Llame en la próxima visita. |
| **medidor sin pulsos** | La cisterna se llena pero el medidor no cuenta. | Revise el cable del medidor. No afecta la protección. | Llame en la próxima visita. |
| **falla de la memoria (NVS)** | Falla de la memoria del nodo, con el motivo que dice el aviso. El nodo sigue protegiendo. | Anote la hora. | Llame en la próxima visita; si se repite, antes. |
| **nivel inválido** | El nodo no puede leer el nivel de la cisterna. | Mire también si llegó el aviso del convertidor. Si solo es el nivel, revise el cable y los bornes del sensor en la próxima visita. La bomba sigue protegida por el flotador. | Llame en la próxima visita; si el aviso sale y se quita varias veces en el día, antes. |
| **presión inválida** | El nodo no puede leer la presión del agua. | Mire también si llegó el aviso del convertidor. Si solo es la presión, revise el cable del sensor en la próxima visita. El agua y la bomba siguen protegidas por el nivel y el flotador. | Llame en la próxima visita. |
| **nivel atascado** | El nivel de la cisterna no se mueve aunque está entrando agua. | Mire el nivel de la cisterna a ojo y compárelo con el panel. No hace falta correr: la bomba sigue protegida por el flotador. | Llame en la próxima visita; el sensor de nivel puede estar fallando. |
| **nivel con deriva** | El nivel de la cisterna baja poco a poco sin que entre agua. | Revise las paredes y la tubería de la cisterna por humedad. Es un aviso de mantenimiento: no corta nada. | Llame si ve humedad o si el aviso se repite; puede ser una fuga lenta. |

## Avisos que solo informan

| Aviso | Qué significa | Qué hacer | ¿Llamar a mantenimiento? |
|---|---|---|---|
| **orden rechazada** | El nodo no hizo lo pedido. Es una protección, no una falla. | Lea el motivo del aviso (por ejemplo, batería crítica o bomba bloqueada). | No hace falta. |
| **casa cerrada activada o desactivada** | Modo «casa cerrada» ahora activado o desactivado. | Con la casa cerrada el nodo es más estricto con las fugas. Si no fue usted, revise quién lo cambió. | No hace falta. |
| **sondas de fuga inactivas** | Sondas de fuga inactivas: las que dice el aviso. | Acuérdese de reactivarlas al terminar la obra o la prueba. | No hace falta. |
| **consumo permitido** | Consumo permitido con la casa cerrada hasta la hora que dice el aviso. | Nada; pasada la hora, vuelve la vigilancia estricta. | No hace falta. |
| **ajuste del corte por consumo** | Cambió un ajuste del corte de agua por consumo: el que dice el aviso. | Si no fue usted, revise quién lo cambió. | No hace falta. |
| **ventana de mantenimiento** | El primer sábado del mes, de 8:00 a 10:00 a. m., hay pruebas del mes: mojar una sonda con un trapo, apagar 5 minutos el vigilante, comparar flotador y presión, revisar borneras con salitre. | Haga las pruebas que dice el aviso. | Llame si alguna prueba falla. |
| **ejercicio de la válvula hecho** | La válvula cerró y abrió bien, con los tiempos que dice el aviso. Si dice «RECHAZADO» o «no respondió», la válvula no hizo el ejercicio. | Si dice «RECHAZADO» o «no respondió», revise la válvula en la próxima visita. | Llame si se repite. |

## Lo que dice el sistema cuando pierde visibilidad

Cuando el sistema deja de ver algo y toma una medida de seguridad, o vuelve a verlo con el agua todavía cerrada, el mensaje es una sola frase, igual por Telegram, en las tablets y en el diagnóstico. Si hay dos causas a la vez, la fuga va siempre primero; después sale la primera de esta lista, y el lector de medidas gana a la referencia porque lo cuenta todo. Si la válvula no está cerrada, la frase lo dice: «ojo: el agua puede estar abierta, revisa la válvula».

| Cuando… | Dice |
|---|---|
| Dos o más sondas de fuga sin lectura, con la casa cerrada | «No tengo visibilidad de las sondas de fuga; por seguridad mantengo el agua cerrada hasta que las sondas vuelvan a dar lectura.» |
| Una sola sonda de fuga sin lectura | «No tengo visibilidad de una sonda de fuga; sigo vigilando con las demás hasta que se revise su cable.» |
| La referencia de medición de las sondas se cayó, casa cerrada | «No tengo visibilidad de si las sondas de fuga leen bien; por seguridad mantengo el agua cerrada hasta que vuelva la referencia de medición.» |
| La referencia de medición de las sondas se cayó, casa abierta (solo avisa) | «No tengo visibilidad de si las sondas de fuga leen bien; por ahora solo aviso y sigo vigilando hasta que vuelva la referencia de medición.» |
| El lector de medidas no responde (nivel, presión y sondas), casa cerrada | «No tengo visibilidad del nivel, la presión ni las sondas; por seguridad cierro el agua y no vuelvo a arrancar la bomba sola hasta que vuelva la lectura.» |
| El lector de medidas no responde, casa abierta | «No tengo visibilidad del nivel, la presión ni las sondas; por ahora no vuelvo a arrancar la bomba sola y la protege el flotador hasta que vuelva la lectura.» |
| Fuga confirmada | «No tengo visibilidad de si la fuga ya se arregló; por seguridad mantengo el agua cerrada hasta que alguien revise, seque la sonda y pida abrirla.» |
| Batería crítica sin luz de la red | «No tengo visibilidad de cuánto más podré vigilar con la batería casi vacía; por seguridad cierro el agua hasta que vuelva la luz de la red y la batería se recupere.» |
| El nivel de la cisterna no es válido (dos publicaciones seguidas) | «No tengo visibilidad del nivel de la cisterna; por seguridad la bomba no vuelve a arrancar sola y la protege el flotador hasta que el nivel vuelva a leerse.» |
| Cualquier otro cierre por seguridad que no sea una orden ni el ejercicio de la válvula y no tenga frase propia en esta lista | «No tengo visibilidad de por qué cerré el agua; por seguridad la mantengo cerrada hasta que alguien revise y pida abrirla.» |
| Las sondas vuelven a leer bien y el agua sigue cerrada | «Ya puedo leer las sondas de fuga; por seguridad mantengo el agua cerrada hasta que alguien revise y pida abrirla.» |
| Dos o más sondas de fuga sin lectura, con la casa abierta | «No tengo visibilidad de dos o más sondas de fuga; por ahora solo aviso y sigo vigilando con las que queden hasta que se revisen sus cables.» |
| Una sola sonda de fuga sin lectura, con el agua cerrada por las sondas | «No tengo visibilidad de una sonda de fuga; por seguridad mantengo el agua cerrada hasta que alguien revise y pida abrirla.» |
| La falla de las sondas terminó, con la casa abierta o con el agua cerrada por una orden (solo al teléfono) | «Las sondas de agua ya se leen bien.» |

Las dos buenas noticias («Ya puedo leer…» y «ya se leen bien») llegan al teléfono cuando las sondas llevan 10 minutos seguidos sin falla, y como mucho una vez por hora. Si el agua se cerró por una falla muy corta de las sondas, «Ya puedo leer…» llega enseguida.

## Si no llega ningún aviso
- Si el panel de Home Assistant no muestra el estado del agua o el nodo figura «sin conexión», es probable que haya caído la red, el servidor o la corriente. **El nodo sigue protegiendo solo** y cuando vuelva la conexión manda lo que pasó (con la hora en que ocurrió).
- Si pasan más de unas horas, llame a mantenimiento.

## Cuando llame a mantenimiento, dígale
1. El nombre del aviso y la hora en que llegó.
2. Qué vio al mirar (válvula abierta o cerrada, agua en el piso, nivel de la cisterna).
3. Si la casa estaba cerrada y si había luz de la red.
