# A-38 en Home Assistant: borrador de textos y alcance

Estado: borrador. Los textos los aprueba el propietario antes de congelar el PR. Cada frase sale como mucho una vez por hora;
una fuga nunca se calla. No duplicar `falla_valvula` (H-119).

## Textos

| # | Cuándo sale | Texto |
|---|---|---|
| 1 | Corte y la válvula confirma «cerrada» | Cerré el agua por consumo anormal: {gal} gal en {ventana_min} min con la casa cerrada ({hora}). La bomba quedó parada. Revise llaves, inodoros, riego y piscina. |
| 2 | Corte y a los 45 s la válvula no confirma | Consumo anormal: {gal} gal en {ventana_min} min ({hora}). Mandé cerrar el agua, pero la válvula no confirma: puede estar ABIERTA. Mire la válvula. |
| 3 | Se agrega a 1 o 2 si el nivel no era válido | El sensor de nivel no se leía: pudo ser un llenado de la cisterna. |
| 4 | Solo aviso | Consumo anormal: {gal} gal en {ventana_min} min ({hora}). El agua NO se cerró porque {razón}. |
| 5 | Recordatorio cada 24 h con el corte puesto | El agua sigue cerrada por consumo anormal. Si ya revisó y está todo bien, rearme el corte, abra el agua y rearme la bomba. |
| 6 | Igual, cuando solo se puede rearmar en la casa | El agua sigue cerrada por consumo anormal. Ahora solo se puede rearmar en la casa, con una pulsación larga del botón. |
| 7 | Piden abrir con el corte puesto | No abrí el agua: está cerrada por consumo anormal. Primero rearme el corte, después abra y rearme la bomba, con 10 segundos entre una orden y la otra. |
| 8 | Igual, solo en la casa | No abrí el agua: está cerrada por consumo anormal y solo se puede rearmar en la casa, con una pulsación larga del botón. |
| 9 | 10 min sin el modo de la casa | El nodo no tiene el modo de la casa: el corte por consumo puede no actuar como debe. |
| 10 | 10 min con casa cerrada y sin factor | El corte de agua por consumo solo avisa: falta medir la cisterna. |
| 11 | Cambió un ajuste del corte | Cambió un ajuste del corte de agua: {ajuste} pasó de {antes} a {v} ({hora}). Ahora corta a partir de {límite} gal en {ventana_min} min. |

Razones de la 4: «la casa está abierta» · «falta medir la cisterna» · «el nodo no tiene el modo de la casa» ·
«alguien rearmó en la casa hace menos de 24 h».

El corte que se conoce solo por `valvula/state` (`bloqueo_consumo`, el evento se perdió) usa la 1 o la 2 sin galones y con «no sé a
qué hora».

`{límite}` = `consumo_corte_gal` + 2 × `cisterna_gal_por_cm`, los dos de `config/state`.

## Alcance

- En este repo: FR-VIG-13 (avisos, recordatorio, orden rechazada) y la parte de FR-VIG-14 que no necesita el modo de la casa
  (falta `modo_casa_recibido`; `sin_factor`).
- Por decidir: FR-MED-18 y el «no coincide» de FR-VIG-14. El tablero ya tiene FR-PAN-T11 a T14 (manda `casa_cerrada`, reintenta y
  corrige cuando el nodo vuelve). Le faltaría reenviar al arrancar HA y mirar `modo_casa_recibido`.
- Aparte: FR-VIG-11 y FR-VIG-12 son del hub (`diagnostico/`), no de HA.
- El texto 5 y el 7 suponen que el panel tiene cómo pedir «rearmar el corte»: falta comprobarlo en el tablero.
