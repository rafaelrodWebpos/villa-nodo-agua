# Bloques de activación de las piezas del banco

El fork del banco (build `3dded9e`, instalado el 2026-12-04) ya trae el DAC (CR-TB-20), los
estímulos (CR-TB-16/17/18 y el medidor CR-TB-27) y las salidas del DUT (CR-TB-22). Los tres JSON
están en `/etc/rfc2217/` **desactivados** (`"enabled": false`). Al montar cada pieza (ver
`llegada-piezas.md`), Rafael corre su bloque en la Pi, un paso a la vez. En cuanto termina, esta
sesión corre la prueba de montaje (decisión del PM del 2026-12-04).

Reglas:
- **Nunca mientras corre una prueba larga en el banco** (por ejemplo, una 24 h en el SLOT2). Cada
  activación reinicia el portal.
- **Con todo apagado al cablear.** El bloque se corre después, con la pieza ya montada.
- Si un paso no da lo esperado, se para y se avisa. No se sigue con el siguiente.
- Ningún paso escribe la IP de la Pi, el token ni la contraseña en el repo ni en el chat.

## Paso común: activar un JSON

`<X>` es `dac`, `stim` o `dut_outputs`.

**A. Copia de seguridad**
```bash
sudo cp -n /etc/rfc2217/<X>.json /etc/rfc2217/<X>.json.antes && ls -l /etc/rfc2217/<X>.json*
```
Debe ver: dos archivos, `<X>.json` y `<X>.json.antes`.

**B. Activar**
```bash
sudo python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["enabled"]=True; json.dump(d,open(p,"w"),indent=2)' /etc/rfc2217/<X>.json && grep -n '"enabled"' /etc/rfc2217/<X>.json
```
Debe ver: `"enabled": true`.

**C. Reiniciar el portal y mirar el arranque**
```bash
sudo systemctl restart rfc2217-portal && sleep 3 && systemctl is-active rfc2217-portal && journalctl -u rfc2217-portal -n 60 --no-pager | grep -E "DAC|DUT outputs|stimulus|I2C"
```
Debe ver: `active`, y **ninguna** línea con `unavailable`. Si aparece `unavailable` (por
ejemplo `no answer`, `I2C bus … is also used by …` o `nack`), se copia esa línea y se para.

**D. Comprobación desde la laptop (la hace esta sesión).** `GET /api/info` debe listar las
capacidades nuevas de la pieza (tabla de abajo), y su ruta de estado debe responder 200.

**Vuelta atrás de una pieza** (si algo sale mal):
```bash
sudo cp /etc/rfc2217/<X>.json.antes /etc/rfc2217/<X>.json && sudo systemctl restart rfc2217-portal
```

## Por pieza

| Pieza (`llegada-piezas.md`) | JSON | Antes de activar | Capacidades nuevas | Ruta de estado | Prueba de montaje (esta sesión) |
|---|---|---|---|---|---|
| §1 DAC MCP4728 + §2 seguidor MCP6002 | `dac` | Medir VDD del DAC (5 V ± 0,25 V). La resistencia de 10 kΩ en serie en el pin 3 del MCP6002. | `bench-dac` | `GET /api/dac/status`: canal 2 «vref lazos», `max_v` 3,3 | `tests/bench/test_montaje.py::test_montaje_mcp6002_seguidor` |
| §3 CD4066 + MCP23017 0x20, 0x21 y 0x23 (lazos, finales, flotador, red, botón y medidor) | `stim` | **Primero el comprobador de las 32 pull-down**, con el portal parado (bloque de abajo). | `bench-lazos-fuga`, `bench-finales-valvula`, `bench-entradas-digitales`, `bench-pulsos-medidor` | `GET /api/stim/loops` (los 8 lazos en `seca`), `GET /api/stim/meter` (`running: false`) | `tests/bench/test_montaje.py::test_montaje_medidor_pulsos`. Después, las xfail de esas capacidades. |
| MCP23017 0x22 de las salidas del DUT (CR-TB-22, lado de 3,3 V) | `dut_outputs` | Que el 0x22 esté en el lado de 3,3 V (A2..A0 = 010). | `bench-salidas-dut` | `GET /api/dut_outputs/state` | Las xfail de `bench-salidas-dut` |

### §3: comprobador de las pull-down (antes de activar `stim`)

**1. Copiar el comprobador a la Pi** (desde la laptop, en la raíz de este repo):
```bash
scp scripts/bench/pulldown_4066.py <usuario-pi>@<pi>:/tmp/
```
Debe ver: la línea de copia al 100 %.

**2. En la Pi: portal parado, comprobador, portal arrancado**
```bash
sudo systemctl stop rfc2217-portal && sudo python3 /tmp/pulldown_4066.py /etc/rfc2217/stim.json; echo "salida=$?"; sudo systemctl start rfc2217-portal
```
Debe ver: las 32 líneas en `ok` y `salida=0`. Con `salida=1` falta alguna resistencia: se anota
cuál y no se activa `stim`. Con `salida=2` no se pudo medir: se copia el mensaje.
El comprobador funciona con el `stim.json` desactivado.

**3.** `rm /tmp/pulldown_4066.py` y después el paso común con `<X>` = `stim`.
