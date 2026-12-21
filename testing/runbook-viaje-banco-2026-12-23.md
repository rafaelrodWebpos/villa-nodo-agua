# Runbook técnico del banco para el viaje (23 al 28-dic-2026)

**Nivel de riesgo:** IMPORTANTE (el banco no es crítico por sí solo; protege lo que se prueba en él) · **Regla que lo permite:** 4.1, y 4.11 si una pieza o un cable del banco falla (un intento de 15 min y se aparca).

Este documento es solo la parte **técnica del banco**. La logística del traslado, la red del destino y el aviso a HARNESS y AGUA están en el documento del PM (P-17); no se repiten aquí.
Hechos de la red que se dan por ciertos y no se contradicen: la Pi y el Deco viajan; el Deco queda en modo router con su puerto WAN por cable al router Starlink Gen 3; sin bypass; la laptop tiene puerto Ethernet. Todo lo demás de la red es **dato pendiente de Rafael**.

**Cómo se usa:** un paso a la vez. Cada paso dice en qué dispositivo se hace, trae un solo comando en su bloque, lo que **debes ver** y qué hacer si no coincide. Todo lo físico se decide por software: el autodiagnóstico dice qué señal falta; no se piden fotos ni se etiquetan cables. La **ES32-A** (SLOT2) tiene un solo USB-C: no se mueve ningún cable USB.

**Dato pendiente de Rafael:** lista de las fuentes y cables que viajan con el banco (qué fuente alimenta qué). Mientras no esté, este documento no inventa esa lista.

## A. Antes de salir (en casa)

### PASO A1 — Llave del banco (laptop)
```
export SSH_AUTH_SOCK=~/.ssh/agent.sock; ssh-add -l
```
Debes ver: una línea con tu llave. Si no coincide (después de reiniciar la laptop el agente ya no está corriendo), escribe esto, que te pide la frase de tu llave:
```
export SSH_AUTH_SOCK=~/.ssh/agent.sock; ssh-add -l >/dev/null 2>&1; [ $? -eq 2 ] && rm -f ~/.ssh/agent.sock && ssh-agent -a ~/.ssh/agent.sock >/dev/null; ssh-add -t 8h ~/.ssh/id_ed25519_banco
```
Debes ver: «Identity added». Repite el primer comando.

### PASO A2 — Árbol al día y banco libre (laptop)
```
cd ~/villa/villa-nodo-agua && git checkout main && git pull --ff-only && git status --short --untracked-files=no | head -3; flock -n ~/villa/banco.lock true && echo "candado libre"
```
Debes ver: ninguna línea de cambios y «candado libre». Si no coincide: si el candado está tomado, otra prueba tiene el banco (regla 4.7); espera o avisa y no sigas.

### PASO A3 — Línea base: autodiagnóstico antes de apagar (laptop)
```
cd ~/villa/villa-nodo-agua && bash scripts/bench/autodiagnostico_banco.sh --rapido; echo "código: $?"
```
Debes ver: «Banco sano: bus y DAC estables (10 de 10)» y «código: 0». Si no coincide: haz solo la acción que diga la pantalla («Acción:») y repite una vez (el significado de cada código está en el cuerpo de `autodiagnostico_banco.sh`: 0 sano, 3 falla física, 4 software o reintento, 2 NO SE PUDO MEDIR). Si repite la misma señal, regla 4.11: se aparca con su motivo y el viaje sigue.

### PASO A4 — Comprobar y guardar lo de la Pi antes de apagar (laptop → Pi, solo lectura)
```
cd ~/villa/villa-nodo-agua && bash scripts/bench/preparar_viaje.sh; echo "código: $?"
```
Debes ver, según el código de la última línea:
- **código: 0** → «LISTO PARA APAGAR: candado libre, árbol limpio, nada corriendo en la Pi y su /tmp guardado aquí (N archivos)», la línea «qué quedó corrido» y la ruta «estado: test-results/banco/<fecha UTC>-estado-previo-viaje.json». Qué hacer: seguir al PASO A5.
- **código: 3** → «NO APAGAR TODAVÍA: …» con el motivo: el candado está tomado, hay cambios sin commit o hay una prueba corriendo en la Pi. Qué hacer: **no sigas al A5**. Si es el candado o la prueba, espera a que termine (o avisa al PM); si son cambios sin commit, súbelos o guárdalos y repite este paso. No hay que revisar cables.
- **código: 2** → «NO SE PUDO MEDIR: …» con lo que falta: la Pi no respondió por ssh (carga la llave con `ssh-add -t 8h` y comprueba la red), no se pudo copiar un archivo de la Pi (no se borró nada) o falta el archivo `.env`. Qué hacer: **no sigas al A5**; arregla lo que dice y repite este paso una vez. Si vuelve a dar 2: regla 4.11, un solo intento de 15 min y se avisa al PM; sin fotos.

Solo se pasa al A5, A6 y A7 si salió **código: 0**. El script solo lee en la Pi: no borra, no escribe y no apaga nada. Los resultados nuevos que quedan en la laptop sin subir al repo los cuenta la línea «qué quedó corrido»; no se borra nada y el PM decide si se suben.

### PASO A5 — Apagar el AP y el broker del banco (laptop → Pi; solo si el A4 salió con código 0)
```
cd ~/villa/villa-nodo-agua && bash scripts/bench/dejar_operativo.sh --apagar
```
Debes ver: al final, sin error, el aviso de que terminó sin fallos. Si no coincide: «NO SE LANZA: …» dice qué falta (candado, panel ocupado o banco sin responder); corrige eso y repite una vez. Si el banco no responde, sigue al paso A6.

### PASO A6 — Apagar la Pi (laptop → Pi)
```
cd ~/villa/villa-nodo-agua && bash -c 'set -a; . ./.env; set +a; H="${TESTBENCH_URL#*://}"; H="${H%%/*}"; H="${H%%:*}"; ssh -t rafael@"$H" "sudo shutdown -h now"'
```
Debes ver: que la sesión se cierre sola. Si pide contraseña de `sudo`, la escribe Rafael. Después espera 30 s antes de quitar la corriente: la luz de actividad de la Pi debe dejar de parpadear. Si no coincide: si el comando no conecta, la Pi ya está apagada o fuera de la red; espera 30 s y sigue.

### PASO A7 — Desconectar la corriente (físico, banco)
1. Con la Pi apagada (A6), desenchufa su alimentación.
2. Quita la corriente de las fuentes del banco que viajan (la lista es **dato pendiente de Rafael**).
Debes ver: ninguna luz encendida en la Pi ni en la **ES32-A**. No se desconecta ni se mueve ningún cable de datos: el protoboard viaja armado. Si algo se afloja en el viaje, lo dirá el autodiagnóstico en la llegada (paso B4).

## B. Al llegar al destino

La red (Deco, Starlink, laptop) se arma con el documento de logística del PM (P-17). Estos pasos empiezan cuando la laptop ya está en la red del Deco y la Pi ya está enchufada.

### PASO B1 — Esperar el arranque de la Pi (físico)
Enciende la alimentación de la Pi y espera 2 minutos sin tocar nada.
Debes ver: la luz de actividad de la Pi parpadeando. Si no coincide: revisa que la fuente de la Pi esté enchufada y encendida; es un solo intento de 15 min (regla 4.11); si no sale, avisa al PM.

### PASO B2 — Llave y árbol (laptop)
```
cd ~/villa/villa-nodo-agua && export SSH_AUTH_SOCK=~/.ssh/agent.sock && ssh-add -l
```
Debes ver: una línea con tu llave. Si no coincide: haz lo mismo que en el PASO A1 y repite.

### PASO B3 — ¿La laptop llega a la Pi? (laptop)
```
cd ~/villa/villa-nodo-agua && bash -c 'set -a; . ./.env; set +a; H="${TESTBENCH_URL#*://}"; H="${H%%/*}"; H="${H%%:*}"; ssh -o ConnectTimeout=8 rafael@"$H" true && echo "LLEGA A LA PI"'
```
Debes ver: «LLEGA A LA PI». Con una dirección que ssh no conocía te preguntará «yes/no»: responde «yes» una vez. Si no coincide: «timed out» o «No route to host» significa que la Pi no está en esa red o aún arranca; espera 2 minutos y repite. Si sigue igual: el Deco conserva la reserva de la dirección de la Pi (hecho dado); lo que falte de la red es **dato pendiente de Rafael** y se avisa al PM.

### PASO B4 — Autodiagnóstico después del viaje (laptop → Pi)
```
cd ~/villa/villa-nodo-agua && bash scripts/bench/autodiagnostico_banco.sh --rapido; echo "código: $?"
```
Debes ver: «Banco sano: bus y DAC estables (10 de 10)» y «código: 0». Si no coincide:
- código 3: falla física con su señal y su acción (reasentar un pin impreso del MCP4728). Haz solo esa acción y repite; si sale la misma señal otra vez, regla 4.11: se aparca con su motivo.
- código 4: no se toca ningún cable; repite una vez.
- código 2: NO SE PUDO MEDIR; vuelve al paso B3.

### PASO B5 — ¿Responde el portal del banco? (laptop)
```
cd ~/villa/villa-nodo-agua && bash -c 'set -a; . ./.env; set +a; curl -sf -m 10 -H "X-Harness-Token: $TESTBENCH_TOKEN" "$TESTBENCH_URL/api/info" >/dev/null && echo "PORTAL DEL BANCO RESPONDE"'
```
Debes ver: «PORTAL DEL BANCO RESPONDE». Si no coincide: la Pi está en la red pero su servicio del banco aún arranca; espera 2 minutos y repite. Si sigue sin responder, es un fallo de software de la Pi: se avisa al PM (no se reinstala nada en la montaña).

### PASO B6 — Banco libre antes de probar nada (laptop)
```
flock -n ~/villa/banco.lock true && echo "candado libre"
```
Debes ver: «candado libre». Si no coincide: otra sesión tiene el banco; espera su aviso.

## C. Qué queda fuera de este documento
- La ES32-A conserva su imagen y su configuración guardada; dejarla en OPERATIVO con `scripts/bench/dejar_operativo.sh` solo se hace cuando una prueba lo pida (ver el runbook del 17-dic).
- Las pruebas críticas con agua real (DAE y calibración de 1 pulso = 1 galón) se hacen en la instalación, no en el viaje.
- No se graba ni se actualiza nada en el nodo durante el viaje.
