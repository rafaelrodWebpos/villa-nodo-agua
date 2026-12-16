# Avisos del agua — guía corta para el propietario

Cada aviso del nodo de agua llega a su teléfono por Telegram, desde Home Assistant. El nodo **no** manda Telegram solo: si no llega nada, también puede ser que la casa esté sin internet. Esta guía dice qué significa cada aviso, qué hacer y cuándo llamar a mantenimiento. El texto exacto del aviso puede variar un poco; el nombre de la columna «Aviso» es la palabra clave.

Los avisos de «nivel inválido», «presión inválida», «nivel atascado» y «nivel con deriva» no los manda el nodo: los calcula Home Assistant o el servidor de la casa con lo que el nodo publica.

**Lo más importante:** el nodo protege solo. Si algo falla, prefiere **cerrar el agua o cortar la bomba** antes que arriesgar. Un aviso de falla casi nunca significa que haya que correr: significa que hay que revisar en la próxima visita, salvo los marcados con 🔴.

## Avisos que piden acción (🔴 = hoy mismo)

| Aviso | Qué significa | Qué hacer | ¿Llamar a mantenimiento? |
|---|---|---|---|
| 🔴 **fuga** | Una sonda de fuga se mojó. El nodo cerró el agua. | Entre a la casa, mire el piso donde está la sonda y seque. Con el piso seco y la sonda seca, pida abrir el agua desde el panel de Home Assistant (el nodo pide confirmación). | Sí, si ve agua que sale de una tubería o no sabe de dónde viene. |
| 🔴 **consumo con la casa cerrada** | Sale agua cuando nadie debería gastarla (con la casa cerrada). | Confirme que nadie dejó una llave, la piscina o el riego en marcha. Si nadie estaba, cierre el agua desde el panel. | Sí, si el consumo sigue o se repite (puede ser una fuga lenta). |
| 🔴 **falla de la válvula** | La válvula no llegó al extremo cuando se le ordenó. | Mire la válvula: ¿está abierta o cerrada de verdad? No la fuerce. | Sí. El nodo reintenta una vez solo; si sigue en falla, llame. |
| 🔴 **movimiento manual** | La válvula se movió sin orden del nodo (alguien movió la palanca, o falló un final de carrera). | Pregunte en casa si alguien la tocó. Si nadie, es una falla del contacto. | Si nadie la movió, sí. Pasados 90 s el nodo cierra solo si hay otra causa de cierre. |
| **bomba sin agua (seco)** | La bomba trabajó sin agua y el nodo la cortó. | Mire el nivel de la cisterna. Si hay poca agua, llénela. La bomba se rearma sola. | Si pasa varias veces en el día, sí. |
| 🔴 **bomba bloqueada** | La bomba se cortó por seco varias veces seguidas y quedó bloqueada. | No la fuerce. Revise que la cisterna tenga agua. Solo se libera con la pulsación larga del botón del nodo (el panel no puede), y únicamente cuando ya haya agua. | Sí, si no se resuelve con agua en la cisterna. |
| **bomba arrancando y parando (ciclado)** | La bomba arranca y para demasiadas veces. | Revise si hay una llave goteando o un tanque de presión sin aire. No hace falta correr: el nodo no corta nada por esto. | Sí, si se repite. Gasta la bomba. |
| **batería baja / batería crítica** | La batería de respaldo está baja. Con «crítica» y sin luz de la red, el nodo cierra el agua para no quedarse a ciegas. | Con luz de la red, espere a que cargue. Sin luz, ahorre; el agua se abre sola cuando vuelva la corriente. | Sí, si pasa con luz de la red (la carga está fallando). |
| **falla de una sonda** | Una sonda de fuga dejó de dar lectura (cable cortado o sucio). | Mire el cable y la bornera de esa sonda. Con la casa cerrada, **dos** sondas en falla hacen que el nodo cierre el agua. | Sí, en la próxima visita. Si son dos o más, hoy. |
| **falla del convertidor (falla_adc) / falla de referencia** | El nodo no puede leer nivel, presión o sondas a la vez. | Es una falla del cableado o de la placa. No toque nada en el gabinete. | Sí. El nodo cierra el agua y corta la bomba mientras dure. |
| **falla del flotador** | El flotador de la cisterna no responde, o responde distinto al nivel. | La bomba queda cortada por seguridad. Mire el flotador en la próxima visita. | Sí, en la próxima visita. |
| **flotador pegado** | El flotador dice «hay agua» con el nivel bajo desde hace 10 minutos. | Mire si el flotador está trabado en la cisterna. | Sí, en la próxima visita. |
| **nivel inválido** | El nodo no puede leer el nivel de la cisterna en dos lecturas seguidas (más de un minuto). | Mire si llegó también el aviso del convertidor. Si solo es el nivel, revise el cable y los bornes del sensor. La bomba sigue protegida por el flotador. | Sí, en la próxima visita; si sale y se quita varias veces en el día, antes. |
| **presión inválida** | El nodo no puede leer la presión del agua en dos lecturas seguidas (más de un minuto). | Mire si llegó también el aviso del convertidor. Si solo es la presión, revise el cable del sensor. | Sí, en la próxima visita. |
| **nivel atascado** | El nivel de la cisterna no se mueve aunque entran 200 litros o más a la cisterna en un día con la casa cerrada o la bomba cortada. | Mire el nivel a ojo y compárelo con el panel. No hace falta correr. | Sí, en la próxima visita; el sensor de nivel puede estar fallando. |
| **nivel con deriva** | El nivel baja poco a poco, semana tras semana, sin que entre agua. Es un aviso de mantenimiento: no corta nada. | Revise las paredes y la tubería de la cisterna por humedad. | Sí, si ve humedad o el aviso se repite (puede ser una fuga lenta). |
| **medidor sin pulsos** | La cisterna se llena pero el medidor no cuenta. | Revise el cable del medidor. No afecta la protección. | Sí, en la próxima visita. |
| **falla de la memoria (NVS)** | La memoria del nodo dio error al guardar la configuración. | Anote la hora. El nodo sigue protegiendo. | Sí, en la próxima visita (si se repite, antes). |
| **orden rechazada** | El nodo no hizo lo que se pidió (por ejemplo, abrir con la batería crítica o la bomba bloqueada). | Lea el motivo en el aviso. Es una protección, no una falla. | No. |

## Avisos de información (no piden acción)

| Aviso | Qué significa |
|---|---|
| **casa cerrada ACTIVADA / DESACTIVADA** | Se cambió el modo «casa cerrada». Con la casa cerrada el nodo es más estricto con las fugas. Si no fue usted, revise quién lo cambió. |
| **sondas de fuga inactivas** | Se apagaron sondas en la configuración (por ejemplo, durante una obra). Acuérdese de reactivarlas. |
| **consumo permitido hasta las H** | Se permitió gastar agua con la casa cerrada (riego, llenado) hasta esa hora. |
| **ventana de mantenimiento** | El primer sábado del mes, de 8:00 a 10:00 a. m., hay pruebas del mes: mojar una sonda con un trapo, apagar 5 minutos el vigilante, comparar flotador y presión, revisar borneras con salitre. |
| **ejercicio de la válvula hecho** | La válvula cerró y abrió bien, con los tiempos que dice el aviso. Si dice «RECHAZADO» o «no respondió», revise la válvula en la próxima visita. |

## Si no llega ningún aviso
- Si el panel de Home Assistant no muestra el estado del agua o el nodo figura «sin conexión», es probable que haya caído la red, el servidor o la corriente. **El nodo sigue protegiendo solo** y cuando vuelva la conexión manda lo que pasó (con la hora en que ocurrió).
- Si pasan más de unas horas, llame a mantenimiento.

## Cuando llame a mantenimiento, dígale
1. El nombre del aviso y la hora en que llegó.
2. Qué vio al mirar (válvula abierta o cerrada, agua en el piso, nivel de la cisterna).
3. Si la casa estaba cerrada y si había luz de la red.

Mantenimiento tiene su propia hoja de pasos para cada falla (con fotos y medidas); usted no necesita abrir el gabinete.
