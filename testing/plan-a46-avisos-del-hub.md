# A-46 · Propuesta: que los avisos del hub lleguen al teléfono

Solo propuesta. No se instala nada ni se cambia código con este documento.

## El problema
`nivel_atascado`, `nivel_deriva` (FR-VIG-08), `nivel_baja_sin_causa` y `consumo_nocturno` (FR-VIG-11/12, #287) son reglas
probadas en la laptop que nadie llama: hoy esos avisos no llegan.

## Qué es y dónde corre
El mismo servicio de la Pi que ya está escrito para las frases (`agua-hub-frases`, sin instalar), ampliado:
1. además de la frase, llama cada minuto a `avisos_lectura.evaluar` y `avisos_consumo_hub.evaluar`;
2. publica cada aviso nuevo en `<base>/hub/aviso/<regla>`, retenido, con su hora `t` y un número propio del aviso (el campo
   `episodio`: cambia en cada aviso, también en el recordatorio del mismo episodio);
3. un paquete de Home Assistant lo entrega por `script.agua_aviso`, **una vez por aviso** (ese número), no una vez por episodio:
   el recordatorio de `nivel_baja_sin_causa` es del mismo episodio y tiene que sonar. Home Assistant no decide nada.
- La regla da por avisado al devolver el aviso: el hub guarda el estado en ese momento (para no repetirlo al reiniciar) y la
  entrega que falle la reintenta. Si el estado guardado no se puede leer o está dañado, empieza vacío y lo registra.

- Un solo proceso: un usuario del broker y una vigilancia. El riesgo es que un error en una regla nueva tumbe las frases, que
  son de seguridad: cada regla se llama aparte y su error se registra sin parar el resto, con su prueba.
- Lee dos tópicos más (`medidor`, `bomba/state`) y guarda historial en disco: cada minuto los últimos 2 días y cada hora los
  últimos 15, escrito cada 5 min para cuidar la tarjeta. Si faltan datos, no avisa; nunca los rellena.
- La última muestra de `casa_cerrada` y de la bomba (todo estado que solo se publica al cambiar) no se borra al recortar, por
  vieja que sea: la casa pasa 4 días cerrada.
- La hora de las medidas es la de **llegada a la Pi**; lo que venga del futuro se descarta y un salto del reloj mueve todo junto.

## Cómo se vigila que esté vivo
- systemd lo reinicia si se cuelga (`WatchdogSec` 120, ya está).
- Publica `<base>/hub/vivo` (retenido, con la hora) cada minuto. Home Assistant avisa si pasa 15 min sin latido. Ese aviso es un
  texto nuevo, para aprobar.
- Si cae la Pi entera, avisa el vigilante externo (FR-VIG-01).

## Cómo se quita
`systemctl disable --now agua-hub-frases`, borrar los retenidos `hub/aviso/<regla>` y `hub/vivo` (y `hub/frase`) y quitar el paquete de
Home Assistant. El nodo no depende del hub: la protección del agua sigue igual.

## Lo pendiente de A-22
U18-1 a U18-6 ya están hechas y revisadas (`revision-u18-2026-12-22.md`). Antes de instalar el hub sigue abierto (tabla H de
`condiciones-instalar-agua.md`): el bloqueo 0 (`visibilidad` en el banco), H3 (`nivel_invalido` al hub), H4 (broker que guarda
retenidos y permisos, ahora también para `hub/aviso/<regla>` y `hub/vivo`), los puntos 25, 27, 28 y 29, B17 (plazo, en la casa) y H9
(medir el ruido del nivel antes de usar `nivel_deriva` o `nivel_baja_sin_causa`).

## Qué PR lleva
| PR | Qué | Dónde se prueba | Para unir |
|---|---|---|---|
| 1 | El servicio llama las reglas y guarda historial; tópicos `hub/aviso/<regla>` y `hub/vivo` en el FSD §13.1; puntos 25 y 27; la mitad del hub de H3 | laptop | revisión y «autorizo» |
| 2 | Paquete de Home Assistant que entrega y vigila el latido; textos aprobados | laptop | revisión y «autorizo» |
| 3 | Instalación en la Pi con un script que corre el propietario | Pi | auditoría de los dos anteriores y «autorizo» |

De fábrica solo queda encendido `nivel_atascado`:
- `nivel_deriva` espera a H9 (ruido del nivel medido en la casa);
- `nivel_baja_sin_causa` espera a H9 y al paquete de Home Assistant del cierre por consumo (`ha/paquetes/avisos_consumo.yaml`,
  #285) instalado;
- `consumo_nocturno` espera a ese paquete (#285): las dos se callan cuando el nodo publica `consumo_anormal`, y sin el paquete
  ese aviso no lo dice nadie.

## Lo que quedó abierto en el PR 1
- Puntos 28 y 29 de las condiciones del hub: sin hacer.
- H3: el hub ya lee `hub/nivel_invalido`; falta que Home Assistant lo publique retenido y lo repita al arrancar (PR 2). Con eso
  una misma falla daría dos mensajes (el de FR-VIG-07 y la frase 9): por decidir.
- Si la Pi arranca sin hora, `consumo_nocturno` espera hasta que se sincronice.
