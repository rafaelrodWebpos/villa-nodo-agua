#!/usr/bin/env python3
"""Pruebas del protoboard del nodo-agua (banco-cableado-nodo-agua.md, 12-dic-2026).

Corre EN LA PI DEL BANCO, solo con la biblioteca estándar de Python, `pinctrl` y /dev/i2c-1: no se
instala nada. Desde la laptop se lanza con un solo comando: scripts/bench/protoboard.sh <prueba>.

Pruebas (cada una sale con 0 = PASA, 1 = FALLA, 2 = no se pudo medir):
  salidas  IN1/IN2/RELÉ del ES32-A leídos por la Pi (BCM 23/24/25) y el flotador simulado (BCM 26 →
           GPIO10): sin agua → RELÉ alto; nunca IN1 e IN2 a la vez (C-HW-22); con agua y sin nivel
           (DAC a 0 V = 0 mA, nivel inválido) el RELÉ sigue alto (FR-BOM-05 exige nivel válido).
  rearme   Rearme del permiso (FR-BOM-05): las 3 azules en el I²C del ES32-A (GPIO 8/9) y el MCP4728
           (0x60) de la Pi pone la tensión del shunt en A0 del 0x4A. Con flotador = agua: nivel 25 %
           (debajo del rearme de 30 %) → el RELÉ sigue alto t_rearme + 30 s; nivel 41 % (1,0 V ≈ 6,7 mA)
           → el RELÉ pasa a bajo a los t_rearme (no antes); luego flotador sin agua → alto otra vez.
           Con el broker del banco se baja t_rearme_min a 2 (mínimo del catálogo) y al final se
           devuelve al valor que tenía; sin broker espera los 10 min de fábrica.
  fase2    Con 12 V: DRV8871 (OUT1/OUT2 por divisores 47k/10k a A0/A1 de un ADS1115 del bus de la Pi)
           y relé SRD-12VDC (COM a GND, NO a un GPIO libre de la Pi con pull-up). Cada muestra estable
           debe cumplir la tabla del DRV8871 y el contacto debe seguir al RELÉ (cerrado = cortado,
           C-HW-23). Con el broker mueve la válvula (cerrar/abrir) y el permiso (rearmar/cortar).
  dae      Medidor DAE AS200U-75P (H-96): la Pi lee la línea de GPIO18 del nodo (después del RC de
           C-HW-32) en un BCM libre (6 por defecto) con /dev/gpiomem y guarda los flancos. Calcula los
           pulsos con una copia de med_muestra() (FR-MED-01), los compara con `pulsos` del tópico
           `medidor` del nodo y mide el cierre y la apertura más cortos frente a los 50 ms.
           Con --galones (volumen conocido) da galones_por_pulso.
  dac_cero Antes de soltar el banco: pone los 4 canales del MCP4728 (A, B, C y D) en 0 V y los lee de vuelta;
           PASA si los 4 dan 0 V. No toca los pines de la Pi ni la EEPROM del MCP4728.
  todo     salidas + rearme (fase2 y dae aparte: necesitan la fuente de 12 V o el medidor).

Pines de la Pi que usa: 23, 24, 25 (entradas con pull-down), 26 (salida del flotador) y el del
contacto (16 por defecto). Nunca 17, 18, 22, 27 (EN/BOOT/spare del banco).
Al terminar deja 23–25 en «ip pd» y 26 en «ip pn» (documento de cableado, 13-dic) y el DAC a 0 V.
"""
import argparse
import fcntl
import itertools
import json
import os
import re
import select
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time

# --------------------------------------------------------------------------- pines
PIN_IN1, PIN_IN2, PIN_RELE, PIN_FLOT = 23, 24, 25, 26
PIN_CONTACTO = 16
PINES_PROHIBIDOS = {17, 18, 22, 27}          # EN/BOOT/spare de los slots del banco
PINES_PRUEBA = {PIN_IN1, PIN_IN2, PIN_RELE, PIN_FLOT}
REPOSO_PULL = {PIN_IN1: "pd", PIN_IN2: "pd", PIN_RELE: "pd", PIN_FLOT: "pn"}   # 13-dic: 26 sin pull

# --------------------------------------------------------------------------- nodo (FSD / firmware)
SHUNT_OHM = 150.0          # C-HW-27, es.h ES_SHUNT_OHM
RANGO_CM, UTIL_CM = 500, 200   # fábrica (proteccion.c) y casa.ejemplo.yaml
NIVEL_REARME_PCT = 30      # catálogo, CFG_NIVEL_REARME_PCT
T_REARME_FABRICA_MIN = 10  # catálogo, CFG_T_REARME_MIN (2–120)
T_REARME_PRUEBA_MIN = 2    # el mínimo del catálogo
NIVEL_PRUEBA_V = 1.0       # 1,0 V / 150 Ω = 6,67 mA → 83,3 cm de 500 → 41,7 % de 200 cm
NIVEL_DEBAJO_PCT = 25      # debajo del rearme (30 %) y encima del crítico (10 %)
VREF_FIJA_V = 3.2          # vref_fija: referencia de los lazos (A3 del 0x4A); el firmware la acepta en 3,0–3,6 V y el DAC llega a 3,2
VREF_MIN_V, VREF_MAX_V = 3.0, 3.6   # es.h ES_VREF_MIN_V / ES_VREF_MAX_V
NIVEL_FIJO_PCT = 50        # nivel_fijo: a mitad de la altura útil, lejos del crítico (10 %) y del rearme (30 %)
ORDEN_ESPACIO_S = 11       # FR-ORD-05: una orden admitida cada 10 s

# --------------------------------------------------------------------------- fase 2
DIV_ALTA, DIV_BAJA = 47_000.0, 10_000.0
ALTO_FRAC = 0.75           # OUT «alto» ≥ 75 % de la fuente
BAJO_V = 1.0               # OUT «bajo» ≤ 1 V (Hi-Z del DRV8871 cae a 0 por el divisor)
ADS_DEL_NODO = (0x49, 0x4A)   # quedan en el I²C del ES32 durante la fase 2: nunca en el bus de la Pi

# Decisión de Rafael (12-dic): Azul-1 (0x48) vuelve al bus de la Pi solo para la fase 2.
PASOS_FASE2_IDA = """\
FASE 2: mover Azul-1 (ADS1115 0x48) al bus de la Pi. Todo con la fuente de 12 V APAGADA.
 1. Protoboard, Azul-1: saca su cable SDA y su cable SCL (van al GPIO 8 = SDA y al GPIO 9 = SCL
    de la ES32-A (SLOT2, nodo-agua).
    Qué debes ver: Azul-2 y Azul-3 siguen unidas al GPIO 8/9 de la ES32-A (SLOT2). Si su cable
    pasaba por Azul-1, únelo directo a la fila del GPIO 8 (SDA) y del GPIO 9 (SCL).
 2. Azul-1: SDA al borne SDA de la Pi y SCL al borne SCL de la Pi (la misma fila que el MCP4728 rojo).
    Qué debes ver: Azul-1 queda unida solo al MCP4728 y a la Pi; ningún cable entre Azul-1 y Azul-2.
 3. Azul-1, pata A0: si todavía tiene el cable del canal A del MCP4728, quítalo.
 4. Divisores (uno por salida): OUT1 → 47 kΩ (amarillo-violeta-naranja) → A0 de Azul-1 → 10 kΩ
    (marrón-negro-naranja) → riel −. Igual OUT2 → 47 kΩ → A1 → 10 kΩ → riel −.
    Qué debes ver: la de 47 kΩ siempre del lado de OUT; al revés entrarían ~10 V al ADS1115.
 5. Enciende la fuente de 12 V.
    Qué debes ver: con el multímetro, A0 y A1 de Azul-1 por debajo de 2,5 V.
Mientras Azul-1 está en la Pi el nodo avisa falla_adc 0x48 (sondas 1–4): es lo esperado."""

PASOS_FASE2_VUELTA = """\
AL TERMINAR LA FASE 2: devolver Azul-1 al nodo.
 1. Apaga la fuente de 12 V.
 2. Azul-1: saca SDA y SCL de los bornes de la Pi y vuélvelos a la fila del GPIO 8 (SDA) y del
    GPIO 9 (SCL) de la ES32-A (SLOT2, nodo-agua), junto a Azul-2 y Azul-3.
    Qué debes ver: en el bus de la Pi solo queda el MCP4728 rojo.
 3. Reinicia la ES32-A (SLOT2) desde el portal del banco.
    Qué debes ver: la línea «i2c: scan … ack=0x48,0x49,0x4a» y sin falla_adc 0x48."""


def pin_valido(pin):
    if pin in PINES_PROHIBIDOS:
        raise ValueError(f"BCM {pin} es del banco (EN/BOOT/spare): no se usa")
    if not 2 <= pin <= 27:
        raise ValueError(f"BCM {pin} fuera de 2–27")
    return pin


# --------------------------------------------------------------------------- pinctrl
_RE_PIN = re.compile(r"^\s*(\d+):\s+(\w+)\b([^|\n]*)\|\s*(hi|lo)\b", re.M)


def parse_pinctrl(texto):
    """{pin: (modo, pull, nivel 0/1)} de la salida de `pinctrl get`.
    Ej.: « 23: ip    pd | lo // GPIO23 = input» → {23: ("ip", "pd", 0)};
    « 26: op dh pd | hi // GPIO26 = output» → {26: ("op", "pd", 1)}."""
    out = {}
    for m in _RE_PIN.finditer(texto):
        pull = next((x for x in m[3].split() if x in ("pu", "pd", "pn")), "")
        out[int(m[1])] = (m[2], pull, 1 if m[4] == "hi" else 0)
    return out


class Pines:
    def __init__(self, run=subprocess.run):
        self._run = run

    def _pinctrl(self, *args):
        r = self._run(["pinctrl", *map(str, args)], capture_output=True, text=True, timeout=5)
        if r.returncode != 0:
            raise RuntimeError(f"pinctrl {' '.join(map(str, args))}: {r.stderr.strip()}")
        return r.stdout

    def leer(self, pines):
        pines = sorted(set(pines))
        est = parse_pinctrl(self._pinctrl("get"))        # todos: no depende de la sintaxis de listas
        falta = [p for p in pines if p not in est]
        if falta:
            raise RuntimeError(f"pinctrl no devolvió los pines {falta}")
        return {p: est[p][2] for p in pines}

    def estado(self, pin):
        """(modo, pull, nivel) de un pin, sin cambiarlo."""
        return parse_pinctrl(self._pinctrl("get"))[pin]

    def entrada(self, pin, pull="pd"):
        self._pinctrl("set", pin_valido(pin), "ip", pull)

    def flotador(self, con_agua):
        """Flotador: bajo = hay agua (FSD, tabla de pines)."""
        self._pinctrl("set", PIN_FLOT, "op", "dl" if con_agua else "dh")

    def reposo(self):
        """23–25 en «ip pd» (leen las salidas push-pull del ES32-A). 26 en «ip pn» (Rafael, 13-dic):
        con «pd» la pull-down de la Pi pelea con la pull-up interna del GPIO 10 y la línea queda a
        medias; sin pull manda la pull-up de la ES32 y se lee 1 = sin agua, el lado seguro."""
        for p in sorted(PINES_PRUEBA):
            self.entrada(p, REPOSO_PULL[p])


# --------------------------------------------------------------------------- I²C (ioctl, sin smbus)
I2C_SLAVE = 0x0703


class BusI2C:
    def __init__(self, ruta="/dev/i2c-1"):
        self.ruta = ruta
        self.fd = os.open(ruta, os.O_RDWR)

    def escribir(self, addr, datos):
        fcntl.ioctl(self.fd, I2C_SLAVE, addr)
        os.write(self.fd, bytes(datos))

    def leer(self, addr, n):
        fcntl.ioctl(self.fd, I2C_SLAVE, addr)
        return os.read(self.fd, n)

    def responde(self, addr):
        try:
            self.leer(addr, 1)
            return True
        except OSError:
            return False

    def cerrar(self):
        os.close(self.fd)


MCP4728_DIR = 0x60
MCP4728_FS_V = 2.048       # referencia interna 2,048 V, ganancia ×1 (la del lazo del 12-dic)
MCP4728_MAX_V = 3.2        # con ganancia ×2 (FS 4,096 V) la salida se topa con el VDD de 3,3 V de la Pi
MCP_CANALES = "ABCD"


def mcp4728_ganancia(volts):
    """1 hasta 2,048 V (como siempre); 2 por encima (hasta MCP4728_MAX_V): el lazo de 21 mA sobre 150 Ω pide 3,15 V."""
    return 1 if volts <= MCP4728_FS_V else 2


def mcp4728_codigo(volts):
    if not 0.0 <= volts <= MCP4728_MAX_V:
        raise ValueError(f"{volts} V fuera de 0–{MCP4728_MAX_V} V del MCP4728 (ref. interna; ×2 por encima de {MCP4728_FS_V} V)")
    return min(4095, round(volts / (MCP4728_FS_V * mcp4728_ganancia(volts)) * 4096))


def mcp4728_trama(canal, volts):
    """Multi-Write (0b01000, solo registro, sin EEPROM) de un canal: VREF=1 (interna), PD=00, G=0
    (×1; G=1 (×2) solo por encima de 2,048 V), UDAC=0; con LDAC a GND la salida cambia al recibir la trama."""
    ch = MCP_CANALES.index(canal.upper()) if isinstance(canal, str) else int(canal)
    if not 0 <= ch <= 3:
        raise ValueError(f"canal {canal} del MCP4728")
    c = mcp4728_codigo(volts)
    g = 0x10 if mcp4728_ganancia(volts) == 2 else 0x00
    return bytes([0x40 | (ch << 1), 0x80 | g | (c >> 8), c & 0xFF])


class DAC:
    def __init__(self, bus, canal="A", addr=MCP4728_DIR):
        self.bus, self.canal, self.addr = bus, canal, addr

    def poner(self, volts):
        self.bus.escribir(self.addr, mcp4728_trama(self.canal, volts))
        return mcp4728_codigo(volts) * MCP4728_FS_V * mcp4728_ganancia(volts) / 4096


    def apagar(self):
        """Canal apagado (PD=11): la salida queda suelta, con 500 kΩ a masa; el divisor de las sondas no lo nota."""
        self.bus.escribir(self.addr, bytes([0x40 | (MCP_CANALES.index(self.canal) << 1), 0xE0, 0]))


ADS_FS_V = 4.096


def ads_config(canal):
    """Registro de configuración del ADS1115: un disparo (OS=1), AINx contra GND, PGA ±4,096 V,
    modo un disparo, 128 SPS, comparador apagado."""
    if not 0 <= canal <= 3:
        raise ValueError(f"canal {canal} del ADS1115")
    return 0x8000 | ((4 + canal) << 12) | (0b001 << 9) | (1 << 8) | (0b100 << 5) | 0b11


def ads_voltios(dos_bytes):
    return struct.unpack(">h", bytes(dos_bytes))[0] * ADS_FS_V / 32768


class ADS:
    def __init__(self, bus, addr):
        self.bus, self.addr = bus, addr

    def leer(self, canal):
        cfg = ads_config(canal)
        self.bus.escribir(self.addr, [0x01, cfg >> 8, cfg & 0xFF])
        time.sleep(0.009)                         # 1/128 s + margen
        self.bus.escribir(self.addr, [0x00])
        return ads_voltios(self.bus.leer(self.addr, 2))


# --------------------------------------------------------------------------- conversiones
def nivel_pct_de_v(v, rango_cm=RANGO_CM, util_cm=UTIL_CM):
    """Como bom_nivel(): V del shunt → mA → cm → % de la altura útil; None si fuera de 3,8–20,5 mA."""
    ma = v / SHUNT_OHM * 1000
    if not 3.8 <= ma <= 20.5:
        return None
    cm = min(max((ma - 4.0) / 16.0 * rango_cm, 0.0), rango_cm)
    return min(max(cm / util_cm * 100.0, 0.0), 100.0)


def v_para_nivel_pct(pct, rango_cm=RANGO_CM, util_cm=UTIL_CM):
    ma = 4.0 + 16.0 * (pct / 100.0 * util_cm) / rango_cm
    return ma / 1000 * SHUNT_OHM


def out_de_adc(v_adc):
    return v_adc * (DIV_ALTA + DIV_BAJA) / DIV_BAJA


def drv8871_esperado(in1, in2):
    """(OUT1 alto, OUT2 alto) según la tabla del DRV8871: 00 libre (Hi-Z → 0 V por el divisor),
    10 OUT1 alto, 01 OUT2 alto, 11 freno (los dos bajos)."""
    return (bool(in1 and not in2), bool(in2 and not in1))


def clase_out(v_out, v12):
    if v_out >= ALTO_FRAC * v12:
        return 1
    if v_out <= BAJO_V:
        return 0
    return None                                   # ni alto ni bajo: falla


# --------------------------------------------------------------------------- veredictos (puros)
def estables(muestras, claves):
    """Muestras cuyas `claves` valen lo mismo que en la anterior y la siguiente (descarta las
    tomadas en plena transición: los pines y el ADS no se leen en el mismo instante)."""
    out = []
    for i in range(1, len(muestras) - 1):
        a, m, b = muestras[i - 1], muestras[i], muestras[i + 1]
        if all(a[k] == m[k] == b[k] for k in claves):
            out.append(m)
    return out


def fallos_salidas(muestras, rele_esperado=None):
    """Fallos de una ventana de muestras {t, in1, in2, rele}: IN1 e IN2 a la vez (C-HW-22) y, si se
    da, RELÉ distinto de `rele_esperado`."""
    f = []
    for m in muestras:
        if m["in1"] and m["in2"]:
            f.append(f"t={m['t']:.1f} s: IN1 e IN2 en alto a la vez (C-HW-22)")
        if rele_esperado is not None and m["rele"] != rele_esperado:
            f.append(f"t={m['t']:.1f} s: RELÉ={m['rele']}, se esperaba {rele_esperado}")
    return f


def primer_cambio(muestras, clave, valor, desde=0.0):
    """t de la primera muestra (t ≥ desde) con muestras[clave] == valor, o None."""
    return next((m["t"] for m in muestras if m["t"] >= desde and m[clave] == valor), None)


def veredicto_rearme(t_bajo, t_inicio, t_rearme_s, tol_antes=2.0, tol_despues=30.0):
    """El RELÉ debe bajar entre t_rearme − tol_antes y t_rearme + tol_despues desde `t_inicio`."""
    if t_bajo is None:
        return f"el RELÉ no bajó (sin rearme) en {t_rearme_s + tol_despues:.0f} s"
    dt = t_bajo - t_inicio
    if dt < t_rearme_s - tol_antes:
        return f"el RELÉ bajó a los {dt:.1f} s, antes de t_rearme = {t_rearme_s} s"
    if dt > t_rearme_s + tol_despues:
        return f"el RELÉ bajó a los {dt:.1f} s, más de {tol_despues:.0f} s después de t_rearme = {t_rearme_s} s"
    return None


def fallos_fase2(muestras, v12, contacto_cierra_con_rele_alto=True):
    """Muestras {t, in1, in2, rele, contacto (1 = abierto, pull-up), v1, v2 (V en la salida)}.
    Devuelve (fallos, cobertura) — cobertura: qué combinaciones estables se vieron."""
    f, cob = [], set()
    for m in estables(muestras, ("in1", "in2", "rele")):
        e1, e2 = drv8871_esperado(m["in1"], m["in2"])
        c1, c2 = clase_out(m["v1"], v12), clase_out(m["v2"], v12)
        if (c1, c2) != (int(e1), int(e2)):
            f.append(f"t={m['t']:.1f} s: IN1={m['in1']} IN2={m['in2']} → OUT1={m['v1']:.2f} V "
                     f"OUT2={m['v2']:.2f} V; se esperaba OUT1 {'alto' if e1 else 'bajo'}, OUT2 {'alto' if e2 else 'bajo'}")
        cerrado = m["contacto"] == 0
        if cerrado != (bool(m["rele"]) == contacto_cierra_con_rele_alto):
            f.append(f"t={m['t']:.1f} s: RELÉ={m['rele']} y contacto {'cerrado' if cerrado else 'abierto'}")
        cob.add(("in", m["in1"], m["in2"]))
        cob.add(("rele", m["rele"]))
    return f, cob


# --------------------------------------------------------------------------- MQTT 3.1.1 mínimo
def _rem_len(n):
    out = bytearray()
    while True:
        b, n = n % 128, n // 128
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _cadena(s):
    b = s.encode()
    return struct.pack(">H", len(b)) + b


def mqtt_connect(client_id, keepalive=60):
    var = _cadena("MQTT") + bytes([4, 0x02]) + struct.pack(">H", keepalive)   # clean session
    pay = _cadena(client_id)
    return bytes([0x10]) + _rem_len(len(var) + len(pay)) + var + pay


def mqtt_subscribe(pid, filtro, qos=0):
    cuerpo = struct.pack(">H", pid) + _cadena(filtro) + bytes([qos])
    return bytes([0x82]) + _rem_len(len(cuerpo)) + cuerpo


def mqtt_publish(topic, payload, retain=False):
    cuerpo = _cadena(topic) + payload.encode()
    return bytes([0x30 | (1 if retain else 0)]) + _rem_len(len(cuerpo)) + cuerpo


def mqtt_paquetes(buf):
    """Separa los paquetes completos de `buf`: ([(tipo, flags, cuerpo)], resto)."""
    out, i = [], 0
    while i < len(buf):
        j, mult, n = i + 1, 1, 0
        while True:
            if j >= len(buf):
                return out, buf[i:]
            b = buf[j]
            n += (b & 0x7F) * mult
            mult *= 128
            j += 1
            if not b & 0x80:
                break
        if j + n > len(buf):
            return out, buf[i:]
        out.append((buf[i] >> 4, buf[i] & 0x0F, bytes(buf[j:j + n])))
        i = j + n
    return out, b""


def mqtt_decodificar_publish(flags, cuerpo):
    n = struct.unpack(">H", cuerpo[:2])[0]
    topic = cuerpo[2:2 + n].decode(errors="replace")
    k = 2 + n + (2 if (flags >> 1) & 3 else 0)
    return topic, cuerpo[k:].decode(errors="replace"), bool(flags & 1)


_CONEXIONES = itertools.count(1)


class MQTT:
    def __init__(self, host, puerto=1883):
        self.s = socket.create_connection((host, puerto), timeout=5)
        self.s.sendall(mqtt_connect(f"protoboard-{os.getpid()}-{next(_CONEXIONES)}"))   # con el mismo id el broker echa a la anterior
        self.buf, self.msgs, self.pid = b"", [], 1
        self.ping_cada = 20.0                     # keepalive 60 s / 3: sin PINGREQ mosquitto corta a los 90 s
        self.ultimo_envio = time.monotonic()
        self._esperar_tipo(2, 5)                  # CONNACK

    def _leer(self, espera):
        self.s.settimeout(espera)
        try:
            d = self.s.recv(4096)
        except (socket.timeout, BlockingIOError):   # settimeout(0) (bombear(0)) es no bloqueante: sin datos = BlockingIOError
            return []
        if not d:
            raise ConnectionError("el broker cerró la conexión")
        pq, self.buf = mqtt_paquetes(self.buf + d)
        for tipo, flags, cuerpo in pq:
            if tipo == 3:
                topic, payload, ret = mqtt_decodificar_publish(flags, cuerpo)
                self.msgs.append({"t": time.monotonic(), "topic": topic, "payload": payload, "retain": ret})
        return pq

    def _esperar_tipo(self, tipo, plazo):
        fin = time.monotonic() + plazo
        while time.monotonic() < fin:
            if any(p[0] == tipo for p in self._leer(0.2)):
                return
        raise TimeoutError(f"MQTT: sin respuesta tipo {tipo}")

    def suscribir(self, filtro):
        self.s.sendall(mqtt_subscribe(self.pid, filtro))
        self.ultimo_envio = time.monotonic()
        self.pid += 1
        self._esperar_tipo(9, 5)                  # SUBACK

    def publicar(self, topic, payload):
        self.s.sendall(mqtt_publish(topic, payload))
        self.ultimo_envio = time.monotonic()

    def bombear(self, espera=0.0):
        if time.monotonic() - self.ultimo_envio >= self.ping_cada:
            self.s.sendall(b"\xc0\x00")           # PINGREQ
            self.ultimo_envio = time.monotonic()
        self._leer(espera)

    def ultimo(self, topic, desde=0.0):
        m = [x for x in self.msgs if x["topic"] == topic and x["t"] >= desde]
        if not m:
            return None
        try:
            return json.loads(m[-1]["payload"])
        except ValueError:
            return None

    def cerrar(self):
        try:
            self.s.sendall(bytes([0xE0, 0]))
            self.s.close()
        except OSError:
            pass


# --------------------------------------------------------------------------- ejecución
class Banco:
    """Lo que la prueba toca en la Pi: pines, I²C y, si hay, el broker."""

    def __init__(self, args, pines=None, bus=None, mqtt=None):
        self.a = args
        self.pines = pines or Pines()
        self.bus = bus
        self.mqtt = mqtt
        self.t0 = time.monotonic()
        self.log = []

    def t(self):
        return time.monotonic() - self.t0

    def nota(self, texto):
        linea = f"[{self.t():7.1f} s] {texto}"
        self.log.append(linea)
        print(linea, flush=True)

    def muestra(self, con_fase2=False, ads=None):
        p = [PIN_IN1, PIN_IN2, PIN_RELE] + ([self.a.pin_contacto] if con_fase2 else [])
        v = self.pines.leer(p)
        m = {"t": self.t(), "in1": v[PIN_IN1], "in2": v[PIN_IN2], "rele": v[PIN_RELE]}
        if con_fase2:
            m["contacto"] = v[self.a.pin_contacto]
            m["v1"] = out_de_adc(ads.leer(self.a.canal_out1))
            m["v2"] = out_de_adc(ads.leer(self.a.canal_out2))
        if self.mqtt:
            self.mqtt.bombear(0)
        return m

    def observar(self, segundos, periodo=0.25, hasta=None, **kw):
        """Muestras durante `segundos` (o hasta que `hasta(m)` sea cierto)."""
        out, fin = [], self.t() + segundos
        while self.t() < fin:
            m = self.muestra(**kw)
            out.append(m)
            if hasta and hasta(m):
                break
            time.sleep(periodo)
        return out

    @property
    def base(self):
        return self.a.base

    def orden(self, sub, payload):
        if not self.mqtt:
            return False
        self.mqtt.publicar(f"{self.base}/{sub}", payload)
        self.nota(f"orden {sub} {payload}")
        time.sleep(1)
        return True


_CANDADO_PI = None
CANDADO_PI_ESPERA_S = 10


def una_sola_en_la_pi(ruta=None, espera_s=CANDADO_PI_ESPERA_S):
    """A-41: False si otra prueba sigue viva en la Pi (la laptop se cortó y ella siguió moviendo el DAC o los pines).
    El candado lo suelta el sistema al morir el proceso."""
    global _CANDADO_PI
    if _CANDADO_PI:
        return True
    f = open(ruta or os.path.join(tempfile.gettempdir(), "protoboard_agua.lock"), "a")
    fin = time.monotonic() + espera_s
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _CANDADO_PI = f
            return True
        except OSError:
            if time.monotonic() >= fin:
                f.close()
                return False
            time.sleep(0.5)


def anotar_firmware(b):
    """Deja en el registro la versión que la ES32-A dice tener (campo `fw` de su `status` retenido)."""
    if not b.mqtt:
        b.nota("firmware de la ES32-A: NO LEÍDO (sin broker)")
        return
    b.mqtt.bombear(1.0)
    st = _json((_ultimo_estado(b, "status") or (0, ""))[1])
    fw = st.get("fw") if isinstance(st, dict) else None
    b.nota(f"firmware de la ES32-A: {fw or 'NO LEÍDO (sin status retenido)'} (status: {st.get('estado', '?') if fw else '-'})")


def preparar(b):
    for p in (PIN_IN1, PIN_IN2, PIN_RELE):
        b.pines.entrada(p, "pd")


def prueba_salidas(b):
    preparar(b)
    f = []
    b.nota("flotador SIN agua (BCM 26 alto); 5 s de antirrebote")
    b.pines.flotador(False)
    time.sleep(5)
    m = b.observar(10)
    f += fallos_salidas(m, rele_esperado=1)
    b.nota(f"sin agua: {len(m)} muestras, RELÉ alto en {sum(x['rele'] for x in m)}; IN1 alto en "
           f"{sum(x['in1'] for x in m)}; IN2 alto en {sum(x['in2'] for x in m)}")
    if b.bus and b.bus.responde(b.a.dac_addr):
        DAC(b.bus, b.a.canal_dac, b.a.dac_addr).poner(0.0)
        b.nota("DAC a 0 V (0 mA: nivel inválido)")
    b.nota("flotador CON agua (BCM 26 bajo): sin nivel válido el RELÉ debe seguir alto 20 s")
    b.pines.flotador(True)
    m = b.observar(20)
    f += fallos_salidas(m, rele_esperado=1)
    b.nota(f"con agua sin nivel: RELÉ alto en {sum(x['rele'] for x in m)} de {len(m)}")
    b.pines.flotador(False)
    return f


def leer_config(b, desde):
    b.mqtt.bombear(1.0)
    return b.mqtt.ultimo(f"{b.base}/config/state", desde)


def prueba_rearme(b):
    preparar(b)
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    dac = DAC(b.bus, b.a.canal_dac, b.a.dac_addr)
    f, t_rearme_min, previo = [], T_REARME_FABRICA_MIN, None
    try:
        if b.mqtt:
            cfg = leer_config(b, 0.0)
            previo = cfg.get("t_rearme_min") if cfg else None
            if cfg and cfg.get("nivel_rearme_pct") not in (None, NIVEL_REARME_PCT):
                return None, [f"nivel_rearme_pct = {cfg['nivel_rearme_pct']} (la prueba supone 30)"]
            if previo != T_REARME_PRUEBA_MIN:
                tp = time.monotonic()
                b.orden("config/set", json.dumps({"param": "t_rearme_min", "v": T_REARME_PRUEBA_MIN}))
                cfg = leer_config(b, tp)
                if not cfg or cfg.get("t_rearme_min") != T_REARME_PRUEBA_MIN:
                    return None, [f"config/set t_rearme_min=2 sin confirmar en config/state: {cfg}"]
            t_rearme_min = T_REARME_PRUEBA_MIN
            b.nota(f"t_rearme_min = {t_rearme_min} (antes {previo})")
        else:
            t_rearme_min = b.a.t_rearme_min or t_rearme_min
            b.nota(f"sin broker: t_rearme_min = {t_rearme_min} (fábrica 10; si el nodo tiene otro valor, "
                   "pasar --t-rearme-min)")
        t_s = t_rearme_min * 60

        b.nota("flotador SIN agua y nivel 41 %: el RELÉ debe estar alto (cortado)")
        b.pines.flotador(False)
        dac.poner(NIVEL_PRUEBA_V)
        m = b.observar(6)
        if any(not x["rele"] for x in m[-8:]):
            return None, ["el RELÉ no está alto con el flotador sin agua: precondición (¿permiso cortado?)"]

        v_debajo = v_para_nivel_pct(NIVEL_DEBAJO_PCT)
        vr = dac.poner(v_debajo)
        b.nota(f"flotador CON agua y nivel {NIVEL_DEBAJO_PCT} % ({vr:.3f} V; "
               f"{nivel_pct_de_v(vr):.1f} %): {t_s + 30} s sin rearme")
        b.pines.flotador(True)
        m = b.observar(t_s + 30)
        f += fallos_salidas(m, rele_esperado=1)

        vr = dac.poner(NIVEL_PRUEBA_V)
        ti = b.t()
        b.nota(f"nivel {nivel_pct_de_v(vr):.1f} % ({vr:.3f} V = {vr / SHUNT_OHM * 1000:.2f} mA): "
               f"el RELÉ debe bajar a los {t_s} s")
        m = b.observar(t_s + 45, hasta=lambda x: not x["rele"])
        f += fallos_salidas(m)
        tb = primer_cambio(m, "rele", 0)
        e = veredicto_rearme(tb, ti, t_s)
        if e:
            f.append(e)
            if b.mqtt:
                b.nota(f"bomba/state: {b.mqtt.ultimo(f'{b.base}/bomba/state')}")
        else:
            b.nota(f"rearme a los {tb - ti:.1f} s")
            if b.mqtt:
                est = b.mqtt.ultimo(f"{b.base}/bomba/state", b.t0 + ti)
                b.nota(f"bomba/state: {est}")
                if est and est.get("permiso") != "permitida":
                    f.append(f"bomba/state no dice permitida: {est}")
            b.nota("flotador SIN agua: el RELÉ debe subir en ≤ 5 s")
            ts = b.t()
            b.pines.flotador(False)
            m = b.observar(8, hasta=lambda x: x["rele"])
            tc = primer_cambio(m, "rele", 1)
            if tc is None or tc - ts > 5:
                f.append("el RELÉ no subió en 5 s al quitar el agua (FR-BOM-04)")
        return t_rearme_min, f
    finally:
        dac.poner(0.0)
        if b.mqtt and previo not in (None, T_REARME_PRUEBA_MIN):
            time.sleep(ORDEN_ESPACIO_S)
            tp = time.monotonic()
            b.orden("config/set", json.dumps({"param": "t_rearme_min", "v": previo}))
            cfg = leer_config(b, tp)
            b.nota(f"t_rearme_min devuelto a {cfg.get('t_rearme_min') if cfg else '¿?'} (era {previo})")


def prueba_fase2(b):
    preparar(b)
    pin_valido(b.a.pin_contacto)
    if b.a.pin_contacto in PINES_PRUEBA:
        return ["el pin del contacto no puede ser 23–26"]
    if not b.bus or not b.bus.responde(b.a.ads_out):
        return [f"no hay ADS1115 en 0x{b.a.ads_out:02x} del bus de la Pi ({b.a.i2c}) para el divisor: "
                "revisar los pasos 1–2 (SDA/SCL de Azul-1 a los bornes de la Pi)"]
    unidas = [d for d in ADS_DEL_NODO if b.bus.responde(d)]
    if unidas:
        return ["el bus de la Pi ve " + ", ".join(f"0x{d:02x}" for d in unidas) + ": el I²C de la Pi y "
                "el de la ES32-A (SLOT2) están unidos (dos maestros). Separar Azul-1 de Azul-2 (paso 2)"]
    ads = ADS(b.bus, b.a.ads_out)
    b.pines.entrada(b.a.pin_contacto, "pu")
    kw = {"con_fase2": True, "ads": ads}
    todas = []
    b.nota("flotador SIN agua: RELÉ alto → contacto NO cerrado")
    b.pines.flotador(False)
    todas += b.observar(5, **kw)
    if b.mqtt:
        b.pines.flotador(True)
        time.sleep(1)
        for sub, p in (("valvula/set", '{"accion":"cerrar","motivo":"manual"}'),
                       ("valvula/set", '{"accion":"abrir","motivo":"manual"}'),
                       ("valvula/set", '{"accion":"cerrar","motivo":"manual"}'),
                       ("bomba/set", '{"accion":"rearmar"}'),
                       ("bomba/set", '{"accion":"cortar"}')):
            b.orden(sub, p)
            todas += b.observar(ORDEN_ESPACIO_S, **kw)
        b.pines.flotador(False)
    else:
        b.nota("sin broker: solo se ve el estado actual (sin mover válvula ni permiso)")
    f, cob = fallos_fase2(todas, b.a.v12, not b.a.contacto_invertido)
    b.nota(f"{len(todas)} muestras; vistas: {sorted(cob, key=str)}")
    for clave, que, obligatoria in ((("in", 1, 0), "IN1 (cerrar)", True), (("in", 0, 1), "IN2 (abrir)", False),
                                    (("rele", 1), "RELÉ alto", True), (("rele", 0), "RELÉ bajo", True)):
        if clave not in cob:
            if b.mqtt and obligatoria:
                f.append(f"con el broker no se vio {que} estable")
            else:
                b.nota(f"AVISO: no se vio {que} estable: esa fila no quedó probada")
    v = [x for x in todas if x["in1"] and not x["in2"]]
    if v:
        b.nota(f"OUT1 con IN1: {max(x['v1'] for x in v):.2f} V (fuente {b.a.v12} V)")
    return f

# --------------------------------------------------------------------------- medidor DAE (H-96, C-HW-32/33)
GPLEV0 = 0x34              # registro de niveles 0–31 en /dev/gpiomem (BCM2711)
PIN_DAE = 6                # BCM libre: lee la línea de GPIO18 del nodo (después del RC de C-HW-32)
MED_ANTIRREBOTE_MS = 50    # FR-MED-01 (P29), medidor.h
REBOTE_MS = 10             # tramos más cortos que esto se cuentan como rebote


# ------------------------------------------------------------------ TC-VAL-B2, variante B, causa (a)
# Final «abierta» perdido (se quita el puente G→GPIO 6 de la ES32-A) y, con la casa cerrada, las sondas ciegas (en corto
# por el canal D del MCP4728): V24 no puede cerrar antes de 3 × P3 (90 s) de la pérdida; a los 90 s IN1 = 1.
P3_S = 30                                 # t_carrera_max_s de fábrica
HOLD_S = 3 * P3_S                         # 90 s (FR-VAL-10)
TOL_CIERRE_S = 0.5 + 0.5                  # ±0,5 s del plan + 0,5 s de margen (MQTT, muestreo y antirrebote de 50 ms)
V15_ANTES_S = 1.0                         # un «desconocida» que llega hasta 1 s antes que movimiento_manual cuenta (se publican en el mismo instante)
CAUSA_A_S = 10                            # la causa se pone a los 10 s de la pérdida (test-plan)
FALLA_SONDA_S = 5.0                       # FR-SON-02
SONDAS_FALLA_S = 20                       # FR-SON-02: 5 s seguidos en corto; con margen ×4
CAUSA_MAX_S = 60                          # y debe verse antes de esto: si no, el 90 s no sería lo que cierra
VBAT_CRITICA_V = 11.5                     # crítica es < 12,0 V: medio voltio de margen
OBSERVAR_S = 260                          # 3 × P3 + P3 + reintento (el caso de host mira a 250 s)
PERIODO_FP_S = 0.1
PALANCA_OBSERVAR_S = HOLD_S + 10          # (b): con un final activo no vale el plazo de 3 × P3; se mira 10 s más allá
PALANCA_FIRME_S = 5.0                     # sin más movimientos a mano: el cable quedó firme
DIV_VBAT = 6.0                            # es_vbat_v(): el nodo multiplica por 6 lo que lee en A2 (divisor 1:6 de SU placa)
VBAT_PRUEBA_V = 12.8                      # «ok» es ≥ 12,4 V (P5): 0,4 V de margen = 67 mV en A2, contra 1 mV por paso del MCP4728
BAT_OK_ESPERA_S = 180                     # el nodo mide la batería cada 60 s (línea ana:): 3 ciclos


def vbat_a_volts_a2(vbat):
    """Tensión que debe haber en A2 de la Azul-3 para que el nodo lea `vbat` (sin divisor en el banco)."""
    return vbat / DIV_VBAT


def _ev_t(t_llegada, edad_s):
    """Hora (reloj de la Pi) en que ocurrió un evento: llegada menos la edad que trae (edad_s)."""
    return t_llegada - (edad_s or 0)


def veredicto_final_perdido(muestras, eventos, estados, t_perdida, t_causa, causa="sondas"):
    """Fallos de TC-VAL-B2 (a). muestras [{t, in1, in2}]; eventos [(t, tipo)]; estados [(t, estado, cerrada_por)];
    t_perdida y t_causa en el reloj de la Pi. Lista vacía = PASA."""
    f = []
    antes = [m for m in muestras if t_perdida <= m["t"] < t_perdida + HOLD_S - TOL_CIERRE_S]
    if not antes:
        return ["sin muestras entre la pérdida del final y los 90 s"]
    if any(m["in1"] and m["in2"] for m in muestras):
        f.append("IN1 e IN2 en alto a la vez (C-HW-22)")
    movidas = [m for m in antes if m["in1"] or m["in2"]]
    if movidas:
        f.append(f"el motor se movió a {movidas[0]['t'] - t_perdida:.1f} s de la pérdida (antes de los {HOLD_S} s; "
                 "un final perdido no es palanca)")
    if not any(e == "desconocida" and t_perdida - V15_ANTES_S <= t <= t_perdida + 5 for t, e, _ in estados):
        f.append("valvula/state no dijo «desconocida» en los 5 s siguientes a la pérdida (V15)")
    cierre = next((m for m in muestras if m["t"] >= t_perdida and m["in1"] and not m["in2"]), None)
    if cierre is None:
        f.append(f"IN1 no subió en {OBSERVAR_S} s: la válvula no cerró a los {HOLD_S} s (A1: V22 o V24 desde DESCONOCIDA)")
    else:
        dt = cierre["t"] - t_perdida
        if abs(dt - HOLD_S) > TOL_CIERRE_S:
            f.append(f"IN1 subió a los {dt:.1f} s de la pérdida (se esperaba {HOLD_S} s ± {TOL_CIERRE_S} s)")
        cp = [c for t, e, c in estados if t >= cierre["t"] - 1.0 and c not in (None, "ninguno")]
        if causa not in cp:
            f.append(f"cerrada_por no dijo «{causa}» tras el cierre: {sorted(set(cp)) or 'nada'}")
    fv = sorted(t for t, tipo in eventos if tipo == "falla_valvula" and t >= t_perdida)
    en_125 = [t for t in fv if t <= t_perdida + 125]
    if len(en_125) != 1:
        f.append(f"falla_valvula: {len(en_125)} aviso(s) a los 125 s de la pérdida (se esperaba 1: V07 a P3)")
    if len(fv) != 2:
        f.append(f"falla_valvula: {len(fv)} aviso(s) en total (se esperaba 2: el aviso y el único reintento; más = bucle)")
    if not estados or estados[-1][1] != "falla":
        f.append(f"estado final {estados[-1][1] if estados else 'sin estado'}: debía quedar en «falla»")
    ultimas = [m for m in muestras if m["t"] >= muestras[-1]["t"] - 8]
    if any(m["in1"] or m["in2"] for m in ultimas):
        f.append("el motor sigue moviéndose al final de la observación (¿bucle de reintentos?)")
    return f


def lineas_evidencia_fp(t0, t_perdida, muestras, eventos_llegada, estados_llegada):
    """Líneas de evidencia para el log de final_perdido (sin datos de la casa ni de la red).
    t0: arranque de la prueba (reloj de la Pi). muestras [{t,in1,in2}]; eventos_llegada [(t_llegada, tipo, edad_s)];
    estados_llegada [(t_llegada, estado, cerrada_por)]. Horas relativas a t0, en segundos."""
    r = lambda t: f"{t - t0:.3f}"
    out = [f"evidencia: t_perdida={r(t_perdida)} s (llegada de movimiento_manual menos su edad_s)"]
    for t, tipo, edad in eventos_llegada:
        out.append(f"evidencia: evento {tipo} llegó a {r(t)} s, edad_s={edad}, hora del evento={r(_ev_t(t, edad))} s")
    for t, est, cp in estados_llegada:
        out.append(f"evidencia: valvula/state {est} (cerrada_por={cp}) llegó a {r(t)} s ({t - t_perdida:+.3f} s de t_perdida)")
    prev, n = None, 0
    for m in muestras:
        par = (int(bool(m["in1"])), int(bool(m["in2"])))
        if par != prev:
            out.append(f"evidencia: IN1={par[0]} IN2={par[1]} desde {r(m['t'])} s ({m['t'] - t_perdida:+.3f} s de t_perdida)")
            prev = par
        n += 1
    out.append(f"evidencia: {n} muestras; solo se anotan los cambios de IN1/IN2")
    return out


def _ultimo_estado(b, sub, desde=0.0):
    ms = [(m["t"], m["payload"]) for m in b.mqtt.msgs if m["topic"] == f"{b.base}/{sub}" and m["t"] >= desde]
    return ms[-1] if ms else None


def _json(payload):
    try:
        return json.loads(payload)
    except (ValueError, TypeError):
        return {}


def _esperar(b, plazo_s, cond):
    fin = b.t() + plazo_s
    while b.t() < fin:
        b.mqtt.bombear(0.2)
        r = cond()
        if r is not None:
            return r
    return None


def _hasta(b, cond):
    """Espera SIN tope algo que hace la mano (lo pide la ficha, no este programa). El latido hace que el programa muera
    si se corta la conexión con la laptop, en vez de quedarse vivo en la Pi."""
    while True:
        r = _esperar(b, 5, cond)
        if r is not None:
            return r
        print(".", flush=True)


def prueba_vbat_fija(b):
    """(None, [motivo]) si no se pudo poner; (True, []) si el canal --vbat-dac quedó en la tensión de la batería de
    prueba (--vbat-v) y se DEJA puesto al salir (sin el 0 V final). Sirve para que la ES32-A arranque con la batería «ok»
    (p. ej. antes de grabarla con dejar_operativo.sh --grabar). El 0x49 está en el bus de la ES32-A, no en el de la Pi:
    esta prueba no lo escanea (se ve en el log del nodo)."""
    if not b.a.vbat_dac:
        return None, ["falta --vbat-dac (B, C o D): el canal del MCP4728 que va a A2 de la Azul-3"]
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"--vbat-dac {b.a.vbat_dac}: el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    vr = DAC(b.bus, b.a.vbat_dac, b.a.dac_addr).poner(vbat_a_volts_a2(b.a.vbat_v))
    b.nota(f"canal {b.a.vbat_dac} del MCP4728 → A2 de la Azul-3: {vr:.3f} V (el nodo lee {vr * DIV_VBAT:.2f} V de batería); "
           "QUEDA PUESTO al terminar (para quitarlo: correr otra prueba con --vbat-dac, que lo deja en 0 V)")
    return True, []


VBAT_LEIDA_MIN_V, VBAT_LEIDA_MAX_V = 12.6, 13.0      # con VBAT_PRUEBA_V = 12.8 puesto


def prueba_vbat_leida(b):
    """Antes de pedir manos: con la batería de prueba puesta, la ES32-A debe leerla (mensaje «bateria» nuevo, uno cada
    60 s). Un cable flojo suma volts y entonces «crítica» nunca llega. Deja el canal puesto, como vbat_fija.
    (None, [motivo]) si no se pudo medir; (True, fallos) si midió."""
    if not b.mqtt:
        return None, ["falta --base (el broker del banco)"]
    t, f = prueba_vbat_fija(b)
    if t is None:
        return None, f
    desde = time.monotonic() + 2.0
    def nueva():
        m = b.mqtt.ultimo(f"{b.base}/bateria", desde)
        return (m["v"],) if m and m.get("v") is not None else None
    leida = _esperar(b, BAT_OK_ESPERA_S, nueva)
    if not leida:
        return None, [f"la ES32-A no publicó «bateria» en {BAT_OK_ESPERA_S} s"]
    b.nota(f"la ES32-A lee {leida[0]:.2f} V de batería")
    if not VBAT_LEIDA_MIN_V <= leida[0] <= VBAT_LEIDA_MAX_V:
        return True, [f"la ES32-A lee {leida[0]:.2f} V y debía leer {b.a.vbat_v:.2f}: revisar la masa (columna 20) y el cable "
                      "de la columna 22 a la 60 antes de seguir"]
    return True, []


def prueba_nivel_fijo(b):
    """(None, [motivo]) si no se pudo poner; (True, []) si el canal --canal-dac (A por defecto, el lazo de nivel hacia
    A0 del 0x4A) quedó en un nivel VÁLIDO (--nivel-pct, 50 % por defecto = 7,2 mA = 1,08 V en el shunt de 150 Ω) y se
    DEJA puesto al salir (sin el 0 V final). Sirve para que el nodo no vea «niv=falla» (< 3,8 mA) cuando no se está
    probando el nivel. No toca la batería, la referencia de los lazos ni ningún pin de la Pi. Lo apaga cualquier otra
    prueba al terminar (incluida vbat_fija): si se necesitan varios canales, el orden es vbat_fija, vref_fija y nivel_fijo ÚLTIMO.
    nivel_fijo no toca la referencia (canal C) ni la batería."""
    pct = b.a.nivel_pct
    if not 5.0 <= pct <= 95.0:
        return None, [f"--nivel-pct {pct}: debe estar entre 5 y 95 (lejos del crítico y del final de escala)"]
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    v = v_para_nivel_pct(pct)
    vr = DAC(b.bus, b.a.canal_dac, b.a.dac_addr).poner(v)
    leido = nivel_pct_de_v(vr)
    if leido is None:
        return None, [f"el canal {b.a.canal_dac} quedó en {vr:.3f} V, fuera de 3,8–20,5 mA: no es un nivel válido"]
    b.nota(f"canal {b.a.canal_dac} del MCP4728 → A0 de la Azul-3 (lazo de nivel): {vr:.3f} V = {vr / SHUNT_OHM * 1000:.2f} mA "
           f"(el nodo lee nivel {leido:.1f} % de la altura útil); QUEDA PUESTO al terminar "
           "(para quitarlo: correr otra prueba, que lo deja en 0 V)")
    return True, []


def prueba_vref_fija(b):
    """(None, [motivo]) si no se pudo poner; (True, []) si el canal --canal-vref (C por defecto: seguidor MCP6002 → A3 del
    0x4A, la referencia de los lazos) quedó en --vref-v (3,2 V por defecto) y se DEJA puesto al salir (sin el 0 V final).
    Sin esa referencia (0 V tras quitar la corriente: la EEPROM del MCP4728 está en 0) el nodo declara falla_vref a los 5 s
    y la válvula cierra por «ciego» (V24). No toca el nivel (A), la batería (B) ni ningún pin de la Pi. Lo apagan las demás
    pruebas al terminar, salvo nivel_fijo: el orden es vbat_fija, vref_fija y nivel_fijo ÚLTIMO.

    Firma esperada de A3 por software (la villa no tendrá protoboard; el diagnóstico es por el log del nodo):
      · 3,0–3,6 V: referencia buena; si estaba en falla sale «son: vref sin falla» y no vuelve «eve: falla_vref».
      · a tierra, al aire o por debajo de 3,0 V: a los 5 s «eve: falla_vref»; con casa cerrada la válvula cierra («ciego»)
        y las sondas se leen con la referencia nominal de 3,3 V hasta que vuelva.
      · por encima de 3,6 V: igual que por debajo (el rango es de 3,0 a 3,6 V).
      · el 0x4A no responde: «eve: falla_adc 2» y la referencia pasa a nominal (también falla_vref a los 5 s)."""
    if b.a.canal_vref.upper() in (b.a.canal_dac.upper(), (b.a.vbat_dac or "").upper()):
        return None, [f"--canal-vref {b.a.canal_vref} choca con el canal del nivel ({b.a.canal_dac}) o el de la batería ({b.a.vbat_dac})"]
    v = b.a.vref_v
    if not VREF_MIN_V <= v <= MCP4728_MAX_V:
        return None, [f"--vref-v {v}: debe estar entre {VREF_MIN_V} V (mínimo del firmware) y {MCP4728_MAX_V} V (máximo del MCP4728)"]
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    vr = DAC(b.bus, b.a.canal_vref, b.a.dac_addr).poner(v)
    b.nota(f"canal {b.a.canal_vref} del MCP4728 → seguidor MCP6002 → A3 del 0x4A (referencia de los lazos): {vr:.3f} V; "
           f"el firmware la acepta en {VREF_MIN_V}–{VREF_MAX_V} V. QUEDA PUESTO al terminar (para quitarlo: otra prueba, salvo nivel_fijo)")
    b.nota("firma esperada de A3: dentro de 3,0–3,6 V → «son: vref sin falla» (si estaba en falla) y ningún «eve: falla_vref»; "
           "a tierra, al aire o fuera de rango → «eve: falla_vref» a los 5 s y cierre por «ciego» con la casa cerrada")
    return True, []


def mcp4728_decodificar(raw):
    """Lectura de 24 bytes del MCP4728 → [{canal, reg, eeprom}] (A–D). Por canal vienen 3 bytes del registro de entrada
    (el que da la salida con LDAC a GND) y 3 de la EEPROM (el valor con que arranca al darle corriente). De cada trío:
    byte 1 = RDY/BSY, POR, canal (2 bits), 0, A2 A1 A0; byte 2 = VREF, PD (2 bits), G, D11–D8; byte 3 = D7–D0.
    `v` es None si VREF = VDD (no se puede convertir sin conocer el VDD)."""
    raw = bytes(raw)
    if len(raw) != 24:
        raise ValueError(f"el MCP4728 devolvió {len(raw)} bytes, no 24")

    def trio(t):
        vref, pd, g = (t[1] >> 7) & 1, (t[1] >> 5) & 3, 2 if t[1] & 0x10 else 1
        cod = ((t[1] & 0x0F) << 8) | t[2]
        return {"canal_leido": (t[0] >> 4) & 3, "vref_interna": bool(vref), "pd": pd, "ganancia": g, "codigo": cod,
                "v": cod * MCP4728_FS_V * g / 4096 if vref else None}
    return [{"canal": MCP_CANALES[i], "reg": trio(raw[6 * i:6 * i + 3]), "eeprom": trio(raw[6 * i + 3:6 * i + 6])}
            for i in range(4)]


def prueba_leer_dac(b):
    """SOLO LECTURA: lee de vuelta los 4 canales del MCP4728 (registro y EEPROM) y los anota; no escribe nada y
    dejar_reposo no toca ni el DAC ni los pines. Sirve para saber en qué quedó cada canal (A: nivel, B: batería,
    C/D: p. ej. la referencia de los lazos hacia A3 del 0x4A) y con qué valor arrancaría tras quitar la corriente.
    (None, [motivo]) si el MCP4728 no responde o devuelve otra cosa que 24 bytes; (True, []) si leyó."""
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    raw = bytes(b.bus.leer(b.a.dac_addr, 24))
    try:
        canales = mcp4728_decodificar(raw)
    except ValueError as e:
        return None, [str(e), f"bytes crudos: {raw.hex(' ')}"]
    b.nota("MCP4728, SOLO LECTURA (no se escribió nada). Lo que da cada canal ahora (registro) y con lo que arranca (EEPROM):")
    for c in canales:
        for nombre, d in (("registro", c["reg"]), ("EEPROM  ", c["eeprom"])):
            v = f"{d['v']:.3f} V" if d["v"] is not None else "ref=VDD"
            raro = "" if d["canal_leido"] == MCP_CANALES.index(c["canal"]) else f" [canal en la trama: {d['canal_leido']}]"
            pd = "" if d["pd"] == 0 else f" PD={d['pd']} (apagado)"
            b.nota(f"  canal {c['canal']} {nombre}: código {d['codigo']:4d} = {v} (G×{d['ganancia']}){pd}{raro}")
    b.nota(f"  bytes crudos: {raw.hex(' ')}")
    return True, []


def prueba_dac_cero(b):
    """Pone los 4 canales del MCP4728 (A, B, C y D) en 0 V y lo comprueba leyéndolos de vuelta. Es lo que se corre antes de
    soltar el banco: deja el nivel, la batería y la referencia de los lazos en 0 V, sin importar qué prueba corrió antes.
    No toca los pines de la Pi ni la EEPROM del MCP4728 (solo el registro: tras quitar la corriente arranca con lo que
    tenga en la EEPROM; para verlo, leer_dac). (None, [motivo]) si no se pudo; (True, fallos) si escribió y leyó:
    fallos vacío = los 4 canales leídos en 0 V."""
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}: no se escribió nada"]
    for c in MCP_CANALES:
        DAC(b.bus, c, b.a.dac_addr).poner(0.0)
    time.sleep(0.05)
    raw = bytes(b.bus.leer(b.a.dac_addr, 24))
    try:
        canales = mcp4728_decodificar(raw)
    except ValueError as e:
        return None, [f"se escribió 0 V pero no se pudo leer de vuelta: {e}", f"bytes crudos: {raw.hex(' ')}"]
    fallos = []
    for c in canales:
        d = c["reg"]
        v = f"{d['v']:.3f} V" if d["v"] is not None else "ref=VDD"
        b.nota(f"  canal {c['canal']} (registro): código {d['codigo']:4d} = {v}" + ("" if d["pd"] == 0 else f" PD={d['pd']} (apagado)"))
        if d["codigo"] != 0:
            fallos.append(f"canal {c['canal']} quedó en el código {d['codigo']} ({v}) en vez de 0 V")
    if not fallos:
        b.nota("los 4 canales del MCP4728 leídos en 0 V (registro). La EEPROM no se tocó; para verla: leer_dac")
    return True, fallos


def prueba_d_apagado(b):
    """Apaga el canal D del MCP4728 y lo lee de vuelta. Se corre ANTES de poner el cable del pin D al punto común de las sondas:
    así, al conectarlo, no cambia nada. (None, [motivo]) si no se pudo."""
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    DAC(b.bus, "D", b.a.dac_addr).apagar()
    time.sleep(0.05)
    try:
        d = mcp4728_decodificar(bytes(b.bus.leer(b.a.dac_addr, 24)))[3]["reg"]
    except ValueError as e:
        return None, [str(e)]
    if d["pd"] != 3:
        return None, [f"el canal D no quedó apagado (PD={d['pd']})"]
    b.nota("canal D del MCP4728 apagado (salida suelta, 500 kΩ a masa)")
    return True, []


def _sondas_en_falla(b, desde):
    """Las sondas que desde esa hora pasaron a una clase de falla y llevan en ella los 5 s de FR-SON-02. Se mira `fuga/<n>` y no el
    evento: `falla_sonda` no se repite hasta 60 s después de la falla anterior (P59)."""
    malas = set()
    for n in range(1, 9):
        t, p = _ultimo_estado(b, f"fuga/{n}", desde) or (None, "")
        if t is not None and _json(p).get("estado") in ("abierta", "corto", "indeterminada") and time.monotonic() - t >= FALLA_SONDA_S:
            malas.add(n)
    return malas


def _todas_secas(b):
    return all(_json((_ultimo_estado(b, f"fuga/{n}") or (0, ""))[1]).get("estado") == "seca" for n in range(1, 9))


def comprobar_canal_d(b, dac_d):
    """El canal D manda sobre las sondas: en 0 V fallan dos o más y, apagado, vuelven a «seca». None si va bien; si no, el motivo.
    Con la casa cerrada esto cierra el agua: quien llama decide."""
    if not _esperar(b, 60, lambda: _todas_secas(b) or None):
        return "las 8 sondas no están «seca» antes de empezar"
    t = time.monotonic()
    dac_d.poner(0.0)
    try:
        vistas = _esperar(b, SONDAS_FALLA_S, lambda: _sondas_en_falla(b, t) if len(_sondas_en_falla(b, t)) >= 2 else None)
    finally:
        dac_d.apagar()
    if not vistas:
        return "las sondas no responden al canal D: revisar el cable de la columna 24 (MCP4728) a la 34 (Azul-1)"
    if not _esperar(b, SONDAS_FALLA_S, lambda: _todas_secas(b) or None):
        return "con el canal D apagado las sondas no volvieron a «seca»"
    b.nota(f"el canal D manda sobre las sondas: fallaron {sorted(vistas)} y volvieron a «seca»")
    return None


def _poner_casa(b, v):
    """config/set casa_cerrada; hora (reloj de la Pi) en que config/state la confirma, o None."""
    v = bool(v)                  # el nodo rechaza un número (rechazado:payload): este parámetro es true/false
    tp = time.monotonic()
    b.orden("config/set", json.dumps({"param": "casa_cerrada", "v": v}))
    return _esperar(b, 5, lambda: time.monotonic() if (b.mqtt.ultimo(f"{b.base}/config/state", tp) or {}).get("casa_cerrada") in (v, bool(v)) else None)


def prueba_final_perdido(b):
    """TC-VAL-B2 (a) con --causa bateria (V22) o sondas (V24). No pide nada: los pasos los da la ficha
    testing/pruebas-fisicas/TC-VAL-B2.*.yaml y aquí se detectan. La causa la pone el programa a los 10 s de la pérdida: batería
    crítica por --vbat-dac, o las sondas en corto por el canal D (cable de la columna 24 a la 34, el punto común de las sondas).
    (None, [motivo]) si no se pudo medir; (True, fallos) si midió."""
    preparar(b)
    a, causa = b.a, b.a.causa
    if not b.mqtt:
        return None, ["TC-VAL-B2 necesita el broker del banco (--base y mosquitto encendido)"]
    if causa not in ("bateria", "sondas") or not a.vbat_dac:
        return None, ["faltan --causa bateria|sondas y --vbat-dac"]
    if not b.bus or not b.bus.responde(a.dac_addr):
        return None, [f"el MCP4728 (0x{a.dac_addr:02x}) no responde en {a.i2c}"]
    if a.vbat_dac == "D" and causa == "sondas":
        return None, ["el canal D es el de las sondas: la batería va en otro canal"]
    dac, dac_d = DAC(b.bus, a.vbat_dac, a.dac_addr), DAC(b.bus, "D", a.dac_addr)
    bateria = lambda: _json((_ultimo_estado(b, "bateria") or (0, ""))[1]).get("estado")
    valvula = lambda: _json((_ultimo_estado(b, "valvula/state") or (0, ""))[1]).get("estado")
    vr = dac.poner(vbat_a_volts_a2(a.vbat_v))
    b.nota(f"canal {a.vbat_dac} del MCP4728 → A2 de la Azul-3: {vr:.3f} V (batería de {vr * DIV_VBAT:.2f} V)")
    if not _esperar(b, BAT_OK_ESPERA_S, lambda: True if bateria() == "ok" else None):
        return None, [f"bateria no llegó a «ok» en {BAT_OK_ESPERA_S} s"]
    cfg = leer_config(b, 0.0)
    previo = cfg.get("casa_cerrada") if cfg else None
    if previo is None:
        return None, ["sin config/state retenido con casa_cerrada: no sé qué valor devolver al terminar"]
    t_orden = -1e9
    try:
        if causa == "sondas":                 # con la casa abierta se prueba el canal D sin que cierre el agua
            for v in (0, 1):
                time.sleep(max(0.0, t_orden + ORDEN_ESPACIO_S - time.monotonic()))
                t_orden = time.monotonic()
                if not _poner_casa(b, v):
                    return None, [f"config/set casa_cerrada={v} sin confirmar"]
                mal = comprobar_canal_d(b, dac_d) if v == 0 else None
                if mal:
                    return None, [mal]
            b.nota(f"casa_cerrada = 1 (antes {previo})")
        if not _esperar(b, 60, lambda: True if valvula() == "abierta" else None):
            return None, ["valvula/state no dice «abierta»: ¿puente entre G y IO6 de la ES32-A?"]
        t_listo = time.monotonic()
        print("LISTO-PARA-LAS-MANOS", flush=True)
        # 1 · pérdida del final: la mano tarda lo que quiera
        t_perdida = _ev_t(*_hasta(b, lambda: next(((m["t"], _json(m["payload"]).get("edad_s")) for m in b.mqtt.msgs
                                                   if m["topic"] == f"{b.base}/evento" and m["t"] >= t_listo
                                                   and _json(m["payload"]).get("tipo") == "movimiento_manual"), None)))
        b.nota(f"final perdido a t={t_perdida - b.t0:.1f} s (movimiento_manual); desde aquí no hay manos")
        # 2 · la causa, por software
        muestras, t_causa, t_puesta = [], None, None
        while time.monotonic() < t_perdida + OBSERVAR_S:
            m = b.muestra()
            m["t"] = time.monotonic()
            muestras.append(m)
            if t_puesta is None and m["t"] >= t_perdida + CAUSA_A_S:
                t_puesta = m["t"]
                if causa == "bateria":
                    dac.poner(vbat_a_volts_a2(VBAT_CRITICA_V))
                else:
                    dac_d.poner(0.0)
            if t_causa is None and m["t"] > t_perdida + CAUSA_MAX_S:
                return None, [f"la causa ({causa}) no llegó en {CAUSA_MAX_S} s de la pérdida: así no se mide el cierre de los 90 s"]
            if t_causa is None and t_puesta is not None:
                red = str((_ultimo_estado(b, "red") or (0, ""))[1])
                if (bateria() == "critica" and "ausente" in red) if causa == "bateria" else \
                        len(_sondas_en_falla(b, t_puesta)) >= 2:
                    t_causa = m["t"]
                    b.nota(f"causa ({causa}) a {t_causa - t_perdida:.1f} s de la pérdida")
            b.mqtt.bombear(PERIODO_FP_S)
        b.mqtt.bombear(0.5)
        eventos = [(_ev_t(x["t"], _json(x["payload"]).get("edad_s")), _json(x["payload"]).get("tipo"))
                   for x in b.mqtt.msgs if x["topic"] == f"{b.base}/evento" and x["t"] >= t_perdida - 1]
        estados = [(x["t"], _json(x["payload"]).get("estado"), _json(x["payload"]).get("cerrada_por"))
                   for x in b.mqtt.msgs if x["topic"] == f"{b.base}/valvula/state" and x["t"] >= t_perdida - 1]
        for x in lineas_evidencia_fp(
                b.t0, t_perdida, muestras,
                [(x["t"], _json(x["payload"]).get("tipo"), _json(x["payload"]).get("edad_s")) for x in b.mqtt.msgs
                 if x["topic"] == f"{b.base}/evento" and x["t"] >= t_perdida - 5],
                [(x["t"], _json(x["payload"]).get("estado"), _json(x["payload"]).get("cerrada_por")) for x in b.mqtt.msgs
                 if x["topic"] == f"{b.base}/valvula/state" and x["t"] >= t_perdida - 5]):
            b.log.append(x)
        f = veredicto_final_perdido(muestras, eventos, estados, t_perdida, t_causa, causa)
        b.nota(f"{len(muestras)} muestras; eventos {[t for _, t in eventos]}; estados {[e for _, e, _ in estados]}")
        return True, f
    finally:
        if causa == "sondas":
            dac_d.apagar()
        time.sleep(max(0.0, t_orden + ORDEN_ESPACIO_S - time.monotonic()))
        v = 1 if previo in (True, 1) else 0
        b.nota(f"casa_cerrada devuelta a {v}" if _poner_casa(b, v) else f"AVISO: no se confirmó casa_cerrada = {v}, el valor de antes")


def prueba_palanca(b):
    """TC-VAL-B2 (b), la lógica: tras un movimiento a mano con el final «abierta» puesto, ni la batería crítica (V22) ni las sondas en
    falla (V24) mueven el motor. Aquí el cable de G a IO6, sacado y vuelto a poner, hace de palanca; la de verdad se prueba en la villa.
    Al final una orden de cerrar comprueba que la Pi sí ve el motor. (None, [motivo]) si no se pudo medir; (True, fallos) si midió."""
    preparar(b)
    a = b.a
    if not b.mqtt or not a.vbat_dac or a.vbat_dac == "D":
        return None, ["faltan --base (el broker del banco) y --vbat-dac B o C"]
    if not b.bus or not b.bus.responde(a.dac_addr):
        return None, [f"el MCP4728 (0x{a.dac_addr:02x}) no responde en {a.i2c}"]
    dac, dac_d = DAC(b.bus, a.vbat_dac, a.dac_addr), DAC(b.bus, "D", a.dac_addr)
    campo = lambda sub, c: _json((_ultimo_estado(b, sub) or (0, ""))[1]).get(c)
    mano = lambda desde: [m["t"] for m in b.mqtt.msgs if m["topic"] == f"{b.base}/evento" and m["t"] >= desde
                          and _json(m["payload"]).get("tipo") == "movimiento_manual"]
    dac.poner(vbat_a_volts_a2(a.vbat_v))
    if not _esperar(b, BAT_OK_ESPERA_S, lambda: True if campo("bateria", "estado") == "ok" else None):
        return None, [f"bateria no llegó a «ok» en {BAT_OK_ESPERA_S} s"]
    previo = (leer_config(b, 0.0) or {}).get("casa_cerrada")
    if previo is None:
        return None, ["sin config/state retenido con casa_cerrada: no sé qué valor devolver al terminar"]
    t_orden = -1e9

    def quieto(causa, puesta):
        """Observa PALANCA_OBSERVAR_S con la causa puesta. None si no llegó; si no, los fallos."""
        t, muestras, visto = time.monotonic(), [], None
        while visto is None or time.monotonic() < visto + PALANCA_OBSERVAR_S:
            muestras.append(b.muestra())
            if puesta():
                visto = visto or time.monotonic()
            elif visto is not None:
                return None
            if visto is None and time.monotonic() > t + BAT_OK_ESPERA_S:
                return None
            b.mqtt.bombear(PERIODO_FP_S)
        b.nota(f"{causa}: {len(muestras)} muestras en {time.monotonic() - t:.0f} s; válvula «{campo('valvula/state', 'estado')}»")
        f = [f"{causa}: el motor se movió después de mover la válvula a mano"] if any(m["in1"] or m["in2"] for m in muestras) else []
        if campo("valvula/state", "estado") != "abierta":
            f.append(f"{causa}: valvula/state dice «{campo('valvula/state', 'estado')}» y debía seguir «abierta»")
        return f

    try:
        for v in (0, 1):                      # con la casa abierta se prueba el canal D sin que cierre el agua
            time.sleep(max(0.0, t_orden + ORDEN_ESPACIO_S - time.monotonic()))
            t_orden = time.monotonic()
            if not _poner_casa(b, v):
                return None, [f"config/set casa_cerrada={v} sin confirmar"]
            mal = comprobar_canal_d(b, dac_d) if v == 0 else None
            if mal:
                return None, [mal]
        if not _esperar(b, 60, lambda: True if campo("valvula/state", "estado") == "abierta" else None):
            return None, ["valvula/state no dice «abierta»: ¿puente entre G y IO6 de la ES32-A?"]
        t_listo = time.monotonic()
        print("LISTO-PARA-LAS-MANOS", flush=True)
        # las manos sacan el cable de IO6 y lo vuelven a meter, sin tope: dos movimientos a mano y otra vez «abierta»
        def repuesto():
            m, est = mano(t_listo), _ultimo_estado(b, "valvula/state")
            return True if len(m) >= 2 and time.monotonic() - m[-1] >= PALANCA_FIRME_S and _json(est[1]).get("estado") == "abierta" else None
        _hasta(b, repuesto)
        b.nota("cable sacado y vuelto a poner (movimiento_manual, «abierta»); desde aquí no hay manos")
        fallos = []
        dac.poner(vbat_a_volts_a2(VBAT_CRITICA_V))
        r = quieto("batería crítica sin red eléctrica", lambda: campo("bateria", "estado") == "critica"
                   and "ausente" in str((_ultimo_estado(b, "red") or (0, ""))[1]))
        if r is None:
            return None, ["la batería crítica sin red no llegó o no se mantuvo"]
        fallos += r
        dac.poner(vbat_a_volts_a2(a.vbat_v))
        if not _esperar(b, BAT_OK_ESPERA_S, lambda: True if campo("bateria", "estado") == "ok" else None):
            return None, ["la batería no volvió a «ok»"]
        dac_d.poner(0.0)
        r = quieto("sondas en falla con la casa cerrada", lambda: campo("visibilidad", "ciego") is True)
        dac_d.apagar()
        if r is None:
            return None, ["visibilidad no llegó a «ciego: true» o no se mantuvo (¿firmware sin ese tópico?)"]
        fallos += r
        # la Pi tiene que ver el motor: si no, «no se movió» no prueba nada
        time.sleep(max(0.0, t_orden + ORDEN_ESPACIO_S - time.monotonic()))
        t_orden = time.monotonic()
        b.orden("valvula/set", '{"accion":"cerrar","motivo":"manual"}')
        fin, vio = time.monotonic() + 10, False
        while time.monotonic() < fin and not vio:
            vio = bool(b.muestra()["in1"])
            b.mqtt.bombear(PERIODO_FP_S)
        if not vio:
            return None, ["con la orden de cerrar la Pi no vio el motor (IN1): lo anterior no prueba nada"]
        b.nota("la orden de cerrar sí movió el motor: la Pi lo ve")
        return True, fallos
    finally:
        dac_d.apagar()
        time.sleep(max(0.0, t_orden + ORDEN_ESPACIO_S - time.monotonic()))
        v = 1 if previo in (True, 1) else 0
        b.nota(f"casa_cerrada devuelta a {v}" if _poner_casa(b, v) else f"AVISO: no se confirmó casa_cerrada = {v}, el valor de antes")


# ------------------------------------------------------------------ TC-PUB-A7 (FR-PUB-06): la red se frena, no se cae
# Puente temporal (decisión 1A del propietario, 26-dic-2026): la ES32-A llega al broker por este programa, que puede dejar de
# pasar bytes. Vive solo mientras corre la prueba, no instala nada, no toca el cortafuegos ni el broker y no guarda lo que pasa.
PUENTE_PUERTO = 18830                     # el que dejar_operativo.sh --puente graba en la ES32-A; debe estar libre en la Pi
AP_BANCO = "192.168.4.1"                  # la Pi en la red que ella misma levanta para las placas (la misma de operativo.py)
A7_LLEGA_S = 300                          # FR-CON-02: con el broker caído el nodo espera cada vez más entre intentos
A7_CORTO_S, A7_SUELTO_S = 10.0, 5.0       # sondas en corto (FR-SON-02: 5 s seguidos) y otra vez secas, con la red frenada: 15 s < 60 s
A7_VIGENTE_S = 5.0                        # FR-PUB-06
A7_STATUS_S = 150                         # `status` sale cada 60 s


class Puente:
    """Pasa bytes entre la ES32-A y el broker de la Pi. `congelado`: no lee ni pasa nada; lo enviado espera en los búferes y sale
    al soltar. Solo escucha en la dirección donde la ES32-A entra al banco (`host`), no en la red de la casa."""

    def __init__(self, host, destino=("127.0.0.1", 1883), puerto=PUENTE_PUERTO):
        self.destino, self.congelado, self.fin = destino, threading.Event(), threading.Event()
        self.conexiones, self.pares = 0, []
        self.srv = socket.create_server((host, puerto))       # OSError si el puerto ya es de otro
        self.srv.settimeout(0.2)
        self.puerto = self.srv.getsockname()[1]
        self.hilo = threading.Thread(target=self._aceptar, daemon=True)
        self.hilo.start()

    def _aceptar(self):
        while not self.fin.is_set():
            try:
                cli, _ = self.srv.accept()
            except OSError:                                    # el tope de 0,2 s, o cerrado
                continue
            try:
                brk = socket.create_connection(self.destino, timeout=5)
            except OSError:
                cli.close()
                continue
            self.conexiones += 1
            self.pares.append((cli, brk))
            threading.Thread(target=self._pasar, args=(cli, brk), daemon=True).start()

    def _pasar(self, a, z):
        try:
            while not self.fin.is_set():
                if self.congelado.is_set():
                    time.sleep(0.02)
                    continue
                for s in select.select([a, z], [], [], 0.05)[0]:
                    if self.congelado.is_set():
                        break
                    datos = s.recv(4096)
                    if not datos:
                        return
                    (z if s is a else a).sendall(datos)
        except (OSError, ValueError):
            pass
        finally:
            a.close()
            z.close()

    def cerrar(self):
        self.fin.set()
        self.hilo.join(6)
        self.srv.close()
        for par in self.pares:
            for s in par:
                s.close()


def puerto_libre(puerto=PUENTE_PUERTO):
    """True si nadie escucha en ese puerto de la Pi. Lo abre y lo cierra en el acto, sin aceptar a nadie."""
    try:
        socket.create_server(("", puerto)).close()
        return True
    except OSError:
        return False


def prueba_puerto_a7(b):
    if not puerto_libre():
        return None, [f"en el puerto {PUENTE_PUERTO} de la Pi escucha alguien: no se toca"]
    b.nota(f"puerto {PUENTE_PUERTO} de la Pi: cerrado, nadie escucha")
    return True, []


def retenidos_ahora(b, espera_s=1.0):
    """Lo que el broker tiene guardado en este momento: un cliente nuevo, que solo recibe los retenidos."""
    m = MQTT(b.a.broker)
    try:
        m.suscribir(f"{b.base}/#")
        fin = time.monotonic() + espera_s
        while time.monotonic() < fin:
            m.bombear(0.1)
        return {x["topic"][len(b.base) + 1:]: _json(x["payload"]) for x in m.msgs if x["retain"]}
    finally:
        m.cerrar()


def _esperar_viva(b, plazo_s, cond):
    """Como _esperar, con un latido cada 5 s: si se corta la conexión con la laptop, imprimir falla, la prueba acaba y el puente se
    cierra en segundos en vez de quedar abierto en la Pi."""
    fin = b.t() + plazo_s
    while b.t() < fin:
        r = _esperar(b, min(5.0, fin - b.t()), cond)
        if r is not None:
            return r
        print(".", end="", flush=True)
    return None


def prueba_pub_a7(b, puente=None, retenidos=retenidos_ahora):
    """TC-PUB-A7: con la red frenada las sondas y `visibilidad` cambian dos veces (canal D en corto y suelto); al soltarla, a los 5 s
    el broker guarda el estado vigente (secas, sin ciego) y la ES32-A no se reinició. Sin manos: el cable de la columna 24 a la
    34 ya está puesto y la ES32-A apunta al puente (dejar_operativo.sh --puente)."""
    if not b.mqtt:
        return None, ["TC-PUB-A7 necesita --base y el broker del banco"]
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    dac_d = DAC(b.bus, "D", b.a.dac_addr)
    if puente is None:
        try:
            puente = Puente(AP_BANCO)
        except OSError as e:
            return None, [f"no se pudo abrir el puente en el puerto {PUENTE_PUERTO} de la Pi (¿red del banco apagada o puerto ocupado?): {e.strerror}"]
    ciego = lambda: _json((_ultimo_estado(b, "visibilidad") or (0, ""))[1]).get("ciego")
    try:
        t_ini = time.monotonic()
        b.nota(f"puente abierto; esperando a la ES32-A (hasta {A7_LLEGA_S} s)")
        if not _esperar_viva(b, A7_LLEGA_S, lambda: puente.conexiones or None):
            return None, ["la ES32-A no llegó al puente: la Pi no deja entrar por ese puerto o la ES32-A no apunta a él. No se abre nada"]
        up = lambda desde: (b.mqtt.ultimo(f"{b.base}/status", desde) or {}).get("uptime_s")
        antes = _esperar_viva(b, A7_STATUS_S, lambda: up(t_ini))
        if antes is None:
            return None, ["la ES32-A llegó al puente pero su `status` no salió por el broker"]
        if not _esperar_viva(b, 60, lambda: True if ciego() is False else None):
            return None, ["visibilidad no dice «ciego: false» antes de empezar (¿firmware sin ese tópico?)"]
        if (leer_config(b, 0.0) or {}).get("casa_cerrada") not in (True, 1) and not _poner_casa(b, 1):
            return None, ["config/set casa_cerrada=1 sin confirmar: sin eso las sondas en falla no cambian «ciego»"]
        mal = comprobar_canal_d(b, dac_d)
        if mal:
            return None, [mal]
        if not _esperar_viva(b, 20, lambda: True if ciego() is False else None):
            return None, ["visibilidad no volvió a «ciego: false» después de probar el cable"]
        _esperar_viva(b, 3, lambda: None)                       # que no quede nada en camino
        n_con, t_hielo = puente.conexiones, time.monotonic()
        puente.congelado.set()
        _esperar_viva(b, 1, lambda: None)
        marca = len(b.mqtt.msgs)
        b.nota("red frenada: sondas en corto y otra vez secas")
        dac_d.poner(0.0)
        _esperar_viva(b, A7_CORTO_S, lambda: None)
        dac_d.apagar()
        _esperar_viva(b, A7_SUELTO_S, lambda: None)
        if len(b.mqtt.msgs) != marca:
            return None, ["pasaron mensajes con la red frenada: el puente no la frenó"]
        t_suelta = time.monotonic()
        puente.congelado.clear()
        b.nota(f"red suelta tras {t_suelta - t_hielo:.1f} s")
        _esperar_viva(b, A7_VIGENTE_S, lambda: None)
        ret = retenidos(b)
        vistos = [(m["topic"][len(b.base) + 1:], _json(m["payload"])) for m in b.mqtt.msgs if m["t"] >= t_suelta]
        cambiaron = {t for t, j in vistos if t.startswith("fuga/") and j.get("estado") not in (None, "seca")}
        if not cambiaron or not any(t == "visibilidad" and j.get("ciego") is True for t, j in vistos):
            return None, ["no se vio que las sondas y `visibilidad` cambiaran con la red frenada"]
        b.nota(f"cambiaron con la red frenada: {sorted(cambiaron)} y visibilidad; conexiones al puente: {puente.conexiones}"
               + (" (se reconectó)" if puente.conexiones != n_con else " (la misma)"))
        f = [f"fuga/{n} retenido dice «{ret.get(f'fuga/{n}', {}).get('estado')}» a los {A7_VIGENTE_S:.0f} s y la sonda está seca"
             for n in range(1, 9) if ret.get(f"fuga/{n}", {}).get("estado") != "seca"]
        if ret.get("visibilidad", {}).get("ciego") is not False:
            f.append(f"visibilidad retenido dice «ciego: {ret.get('visibilidad', {}).get('ciego')}» a los {A7_VIGENTE_S:.0f} s y el nodo ya ve")
        despues = _esperar_viva(b, A7_STATUS_S, lambda: up(t_suelta + 1))
        if despues is None:
            f.append(f"sin `status` de la ES32-A en los {A7_STATUS_S} s siguientes")
        elif despues < antes + (t_suelta - t_hielo):
            f.append(f"la ES32-A se reinició: uptime {antes} s antes y {despues} s después")
        return True, f
    finally:
        try:
            dac_d.apagar()
        finally:
            puente.cerrar()
            b.nota(f"puente cerrado; puerto de la Pi: {'cerrado' if puerto_libre(puente.puerto) else 'SIGUE ABIERTO'}")


# ---- A-38: corte por consumo anormal (FSD §6.8) ----
CON_PCT_ALTO, CON_PCT_BAJO = 60.0, 50.0      # con 200 cm útiles: bajan 20 cm = 200 gal con 10 gal/cm
CON_CONFIG = (("casa_cerrada", 1), ("cisterna_gal_por_cm", 10), ("consumo_corte_gal", 20))
CON_FABRICA = (("consumo_corte_gal", 50), ("cisterna_gal_por_cm", 0))
CON_ASIENTA_S = 150          # la mediana del nivel usa 60 s; se deja más del doble
CON_PICO_S = 10              # una bajada corta que no debe cortar
CON_SIN_CORTE_S = 120
CON_CORTE_S = 240            # la mediana cambia a los ~30 s; tope muy holgado
CON_ARRANQUE_S = 200


def _retenido(b, sub):
    return _json((_ultimo_estado(b, sub) or (0, ""))[1])


def _poner_config(b, param, v):
    """config/set confirmado por config/state; respeta FR-ORD-05."""
    if param == "casa_cerrada":
        v = bool(v)
    _esperar(b, ORDEN_ESPACIO_S, lambda: None)
    t = time.monotonic()
    b.orden("config/set", json.dumps({"param": param, "v": v}))
    return _esperar(b, 15, lambda: True if (b.mqtt.ultimo(f"{b.base}/config/state", t) or {}).get(param) == v else None) is True


def _rearmar_consumo(b):
    _esperar(b, ORDEN_ESPACIO_S, lambda: None)
    b.orden("medidor/set", json.dumps({"accion": "rearmar_consumo"}))
    return _esperar(b, 20, lambda: True if _retenido(b, "valvula/state").get("bloqueo_consumo") is False else None) is True


def _bomba_permitida(b):
    """Flotador simulado «con agua» y la bomba permitida (rearme a distancia, B12: sin él tardaría t_rearme_min).
    None si quedó permitida; si no, el motivo."""
    estado = lambda: _retenido(b, "bomba/state")
    permitida = lambda: True if estado().get("permiso") == "permitida" else None
    b.nota("flotador CON agua (BCM 26 bajo)")
    b.pines.flotador(True)
    if _esperar(b, ORDEN_ESPACIO_S, permitida):          # de paso cubre el antirrebote del flotador y FR-ORD-05
        return None
    b.orden("bomba/set", json.dumps({"accion": "rearmar"}))
    if _esperar(b, 20, permitida):
        return None
    return f"la bomba no quedó permitida con el flotador con agua: {estado()}"


def prueba_consumo_nivel(b):
    """FR-MED-11/12: con la casa cerrada y el factor puesto, una bajada corta del nivel simulado no corta y una sostenida sí.
    Deja el corte puesto: lo comprueba consumo_despues tras reiniciar. Sin manos. (None, [motivo]) si no se pudo medir."""
    if not b.mqtt:
        return None, ["necesita --base y el broker del banco"]
    if not b.bus or not b.bus.responde(b.a.dac_addr):
        return None, [f"el MCP4728 (0x{b.a.dac_addr:02x}) no responde en {b.a.i2c}"]
    nivel, vref = DAC(b.bus, b.a.canal_dac, b.a.dac_addr), DAC(b.bus, b.a.canal_vref, b.a.dac_addr)
    valvula = lambda: _retenido(b, "valvula/state")
    if _esperar(b, 30, lambda: valvula().get("estado")) is None or "bloqueo_consumo" not in valvula():
        return None, ["valvula/state sin `bloqueo_consumo`: el firmware de la ES32-A no trae A-38"]
    if valvula().get("bloqueo_consumo") or valvula().get("bloqueo_fuga"):
        return None, ["la ES32-A ya tiene un bloqueo puesto (consumo o fuga): no se toca"]
    vref.poner(b.a.vref_v)
    nivel.poner(v_para_nivel_pct(CON_PCT_ALTO))
    if _esperar(b, 90, lambda: True if _retenido(b, "nivel").get("valido") is True else None) is None:
        return None, ["el nodo no da el nivel por válido con el canal de nivel puesto"]
    hecho = False
    try:
        mal = _bomba_permitida(b)          # sin esto la bomba ya está cortada por flotador y el motivo nunca dirá «consumo» (B18)
        if mal:
            return None, [mal]
        for param, v in CON_CONFIG:
            if not _poner_config(b, param, v):
                return None, [f"config/set {param}={v} sin confirmar"]
        if _esperar(b, 30, lambda: True if _retenido(b, "config/state").get("corte_consumo") == "activo" else None) is None:
            return None, [f"corte_consumo={_retenido(b, 'config/state').get('corte_consumo')}: no quedó activo"]
        b.nota(f"nivel {CON_PCT_ALTO:.0f} % asentándose {CON_ASIENTA_S} s")
        _esperar_viva(b, CON_ASIENTA_S, lambda: None)
        if valvula().get("bloqueo_consumo"):
            return True, ["cortó con el nivel quieto"]
        nivel.poner(v_para_nivel_pct(CON_PCT_BAJO))
        _esperar_viva(b, CON_PICO_S, lambda: None)
        nivel.poner(v_para_nivel_pct(CON_PCT_ALTO))
        if _esperar_viva(b, CON_SIN_CORTE_S, lambda: valvula().get("bloqueo_consumo") or None):
            return True, [f"una bajada de {CON_PICO_S} s cortó: debía usar la mediana, no un solo valor"]
        b.nota("la bajada corta no cortó; ahora baja y se queda")
        t = time.monotonic()
        nivel.poner(v_para_nivel_pct(CON_PCT_BAJO))
        if _esperar_viva(b, CON_CORTE_S, lambda: valvula().get("bloqueo_consumo") or None) is None:
            return True, [f"sin corte a los {CON_CORTE_S} s de bajar el nivel"]
        b.nota(f"cortó a los {time.monotonic() - t:.0f} s")
        _esperar_viva(b, 40, lambda: None)                       # la válvula termina o da falla; el evento sale
        v, bomba = valvula(), _retenido(b, "bomba/state")
        evs = [_json(m["payload"]) for m in b.mqtt.msgs if m["topic"] == f"{b.base}/evento" and m["t"] >= t]
        f = []
        if v.get("cerrada_por") != "consumo":
            f.append(f"cerrada_por={v.get('cerrada_por')}")
        if v.get("estado") in ("abierta", "abriendo"):
            f.append(f"la válvula quedó {v.get('estado')}")
        if bomba.get("motivo") != "consumo":
            f.append(f"bomba/state no dice motivo consumo: {bomba}")
        if not any(x.get("tipo") == "consumo_anormal" and x.get("motivo") == "corte" for x in evs):
            f.append("sin evento consumo_anormal con motivo «corte»")
        hecho = not f
        return True, f
    finally:
        if not hecho:                                             # no dejar el banco cortado ni con la configuración cambiada
            b.pines.reposo()                                      # flotador en reposo; si pasa, queda «con agua» para consumo_despues
            if valvula().get("bloqueo_consumo"):
                b.nota(f"rearme de limpieza: {'hecho' if _rearmar_consumo(b) else 'NO se pudo'}")
            for param, v in CON_FABRICA:
                _poner_config(b, param, v)


def prueba_consumo_despues(b, retenidos=retenidos_ahora):
    """FR-MED-14/15 tras un reinicio de verdad (lo pide el lanzador): el corte sigue puesto, `abrir` no abre y el rearme a
    distancia lo quita. Deja la configuración de fábrica. (None, [motivo]) si no se pudo medir."""
    if not b.mqtt:
        return None, ["necesita --base y el broker del banco"]
    up = lambda: _retenido(b, "status").get("uptime_s")
    if _esperar_viva(b, CON_ARRANQUE_S, lambda: True if (up() is not None and up() < CON_ARRANQUE_S) else None) is None:
        return None, ["no se vio el arranque nuevo de la ES32-A en `status`"]
    b.pines.flotador(True)                  # sigue «con agua» tras el reinicio; el reposo final lo suelta
    _esperar_viva(b, 10, lambda: None)
    ret = retenidos(b)
    v = ret.get("valvula/state", {})
    f = []
    if v.get("bloqueo_consumo") is not True or v.get("cerrada_por") != "consumo":
        f.append(f"tras reiniciar no quedó el corte: {v}")
    if any(m["topic"] == f"{b.base}/evento" and _json(m["payload"]).get("tipo") == "consumo_anormal" for m in b.mqtt.msgs):
        f.append("tras reiniciar volvió a cortar: la marca guardada no sirvió")
    if ret.get("config/state", {}).get("cisterna_gal_por_cm") != 10:
        f.append("tras reiniciar no quedó la configuración del corte")
    b.orden("valvula/set", json.dumps({"accion": "abrir", "motivo": "manual"}))
    _esperar_viva(b, 15, lambda: None)
    if _retenido(b, "valvula/state").get("estado") in ("abriendo", "abierta"):
        f.append("`abrir` movió la válvula con el corte puesto")
    if not _rearmar_consumo(b):
        f.append("el rearme a distancia no quitó el corte (si ya hubo otro en 24 h, solo sale con la pulsación larga)")
    for param, val in CON_FABRICA:
        if not _poner_config(b, param, val):
            f.append(f"no se pudo dejar {param}={val}")
    return True, f


class MedPulso:
    """Copia de med_muestra() (components/medidor/medidor.c): un pulso por cierre ≥ 50 ms tras ≥ 50 ms abierto."""

    def __init__(self):
        self.inicio = False

    def muestra(self, t_ms, cerrado):
        if not self.inicio:
            self.inicio, self.estable, self.cand = True, cerrado, cerrado
            self.cand_desde = t_ms
            self.estable_desde = t_ms - (0 if cerrado else MED_ANTIRREBOTE_MS)
            return False
        if cerrado != self.cand:
            self.cand, self.cand_desde = cerrado, t_ms
        if self.cand == self.estable or t_ms - self.cand_desde < MED_ANTIRREBOTE_MS:
            return False
        duro = self.cand_desde - self.estable_desde
        self.estable, self.estable_desde = self.cand, self.cand_desde
        return self.estable and duro >= MED_ANTIRREBOTE_MS


def pulsos_fsd(flancos, fin_ms, paso_ms=1):
    """Pulsos que contaría el nodo con la traza `flancos` [(t_ms, cerrado)] (el primero es el estado
    inicial), muestreada cada `paso_ms` hasta `fin_ms`."""
    d, n, i, cerrado = MedPulso(), 0, 0, flancos[0][1]
    t = flancos[0][0]
    while t <= fin_ms:
        while i < len(flancos) and flancos[i][0] <= t:
            cerrado = flancos[i][1]
            i += 1
        n += d.muestra(t, cerrado)
        t += paso_ms
    return n


def tramos(flancos, fin_ms):
    """[(cerrado, duración_ms)] de cada tramo entre flancos."""
    out = []
    for (t, c), sig in zip(flancos, flancos[1:] + [(fin_ms, None)]):
        out.append((c, sig[0] - t))
    return out


def resumen_dae(flancos, fin_ms):
    """Estadística de la traza: cierres y aperturas limpias (sin contar rebotes), rebotes y el
    margen frente a los 50 ms de FR-MED-01."""
    tr = tramos(flancos, fin_ms)[1:-1]            # el primero y el último están cortados
    rebotes = [d for _, d in tr if d < REBOTE_MS]
    # se juntan los rebotes con el tramo vecino: duración de cada estado «limpio»
    limpios, actual, dur = [], None, 0.0
    for c, d in tr:
        if d < REBOTE_MS and actual is not None:
            dur += d
            continue
        if c == actual:
            dur += d
        else:
            if actual is not None:
                limpios.append((actual, dur))
            actual, dur = c, d
    if actual is not None:
        limpios.append((actual, dur))
    cierres = [d for c, d in limpios if c]
    aperturas = [d for c, d in limpios if not c]
    return {"flancos": len(flancos) - 1, "rebotes": len(rebotes),
            "cierre_min_ms": min(cierres) if cierres else None,
            "apertura_min_ms": min(aperturas) if aperturas else None,
            "cierres": len(cierres)}


def veredicto_dae(res, pulsos_pi, pulsos_nodo=None):
    """(fallos, avisos). Falla: algún cierre o apertura limpia < 50 ms (el nodo perdería pulsos:
    decisión del propietario sobre P29) o el nodo contó distinto que la copia de su regla. Aviso:
    margen < 2× (entre 50 y 100 ms)."""
    f, a = [], []
    for k, que in (("cierre_min_ms", "cierre"), ("apertura_min_ms", "apertura")):
        v = res[k]
        if v is None:
            continue
        if v < MED_ANTIRREBOTE_MS:
            f.append(f"{que} más corta: {v:.1f} ms < {MED_ANTIRREBOTE_MS} ms (FR-MED-01 perdería pulsos)")
        elif v < 2 * MED_ANTIRREBOTE_MS:
            a.append(f"{que} más corta: {v:.1f} ms, menos de 2× el antirrebote")
    if pulsos_nodo is not None and pulsos_nodo != pulsos_pi:
        f.append(f"el nodo contó {pulsos_nodo} pulsos y la regla de FR-MED-01 sobre la traza da {pulsos_pi}")
    return f, a


class LectorGPIO:
    """Niveles de BCM 0–31 leídos de /dev/gpiomem con mmap (sin root si el usuario está en «gpio»)."""

    def __init__(self, ruta="/dev/gpiomem"):
        import mmap
        self.fd = os.open(ruta, os.O_RDONLY | os.O_SYNC)
        self.m = mmap.mmap(self.fd, 4096, mmap.MAP_SHARED, mmap.PROT_READ)

    def nivel(self, pin):
        return (struct.unpack_from("<I", self.m, GPLEV0)[0] >> pin) & 1

    def cerrar(self):
        self.m.close()
        os.close(self.fd)


def capturar(lector, pin, segundos, paso_s=0.0002, reloj=None):
    """Flancos [(t_ms, cerrado)] del contacto (cerrado = nivel bajo) durante `segundos`."""
    reloj = reloj or time.monotonic
    t0 = reloj()
    c = lector.nivel(pin) == 0
    flancos = [(0.0, c)]
    while True:
        t = (reloj() - t0) * 1000
        if t >= segundos * 1000:
            return flancos, t
        n = lector.nivel(pin) == 0
        if n != c:
            c = n
            flancos.append((t, c))
        time.sleep(paso_s)


def medidor_pulsos(b, desde):
    est = b.mqtt.ultimo(f"{b.base}/medidor", desde) if b.mqtt else None
    return est.get("pulsos") if est else None


def esperar_medidor(b, desde, plazo_s=150):
    fin = time.monotonic() + plazo_s
    while time.monotonic() < fin:
        b.mqtt.bombear(1.0)
        v = medidor_pulsos(b, desde)
        if v is not None:
            return v
    return None


def prueba_dae(b, lector=None):
    pin_valido(b.a.pin_dae)
    if b.a.pin_dae in PINES_PRUEBA or b.a.pin_dae == b.a.pin_contacto:
        return ["el pin del DAE no puede ser 23–26 ni el del contacto"], []
    lector = lector or LectorGPIO()
    b.pines.entrada(b.a.pin_dae, "pn")            # sin pull: la línea ya tiene la de 10 kΩ del nodo
    antes = None
    if b.mqtt:
        b.nota("esperando una publicación de «medidor» para el conteo inicial")
        antes = esperar_medidor(b, 0.0)
        b.nota(f"pulsos del nodo al empezar: {antes}")
    b.nota(f"capturando BCM {b.a.pin_dae} durante {b.a.segundos} s: abre la llave AHORA "
           f"({b.a.caudal or 'caudal sin anotar'})")
    flancos, fin_ms = capturar(lector, b.a.pin_dae, b.a.segundos)
    b.nota("captura terminada: puedes cerrar la llave")
    pp = pulsos_fsd(flancos, fin_ms)
    res = resumen_dae(flancos, fin_ms)
    b.nota(f"traza: {res}; pulsos según FR-MED-01: {pp}")
    nodo = None
    if b.mqtt and antes is not None:
        t_fin = time.monotonic()
        despues = esperar_medidor(b, t_fin)
        nodo = despues - antes if despues is not None else None
        b.nota(f"pulsos del nodo en la ventana: {nodo}")
    f, avisos = veredicto_dae(res, pp, nodo)
    if b.a.galones:
        if pp:
            b.nota(f"calibración: {b.a.galones} gal / {pp} pulsos = {b.a.galones / pp:.3f} galones_por_pulso "
                   f"(si difiere del de la casa, el propietario decide el valor de casa.yaml)")
        else:
            f.append("sin pulsos con agua pasando: revisar el cableado del reed")
    for x in avisos:
        b.nota(f"AVISO: {x}")
    with open(b.a.salida_traza or os.devnull, "w") as fh:
        for t, c in flancos:
            fh.write(f"{t:.2f} {int(c)}\n")
    return f, res


def args_parser():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("prueba", choices=["salidas", "rearme", "fase2", "dae", "final_perdido", "palanca", "vbat_fija", "vbat_leida", "vref_fija", "nivel_fijo", "leer_dac", "dac_cero", "d_apagado", "puerto_a7", "pub_a7", "consumo_nivel", "consumo_despues", "todo"])
    p.add_argument("--base", help="raíz MQTT del nodo (sitio/zona/nodo); sin ella no se usa el broker")
    p.add_argument("--broker", default="127.0.0.1")
    p.add_argument("--i2c", default="/dev/i2c-1")
    p.add_argument("--dac-addr", type=lambda x: int(x, 0), default=MCP4728_DIR)
    p.add_argument("--canal-dac", default="A", help="canal del MCP4728 cableado a A0 del 0x4A")
    p.add_argument("--id-corrida", help="A-21 §6.1: id de esta corrida; va como primera línea del registro («id_corrida=…»)")
    p.add_argument("--vbat-dac", choices=list("BCD"),
                   help="final_perdido: canal del MCP4728 cableado a A2 del 0x4A que simula la batería; sin él, A2 debe tener su fuente")
    p.add_argument("--canal-vref", default="C", help="vref_fija: canal del MCP4728 cableado (seguidor MCP6002) a A3 del 0x4A")
    p.add_argument("--vref-v", type=float, default=VREF_FIJA_V, help="vref_fija: tensión de la referencia de los lazos (V, 3,0–3,2)")
    p.add_argument("--nivel-pct", type=float, default=NIVEL_FIJO_PCT, help="nivel_fijo: nivel simulado en el canal --canal-dac (%% de la altura útil, 5–95)")
    p.add_argument("--vbat-v", type=float, default=VBAT_PRUEBA_V, help="batería simulada con --vbat-dac (V, ≥ 12,4)")
    p.add_argument("--t-rearme-min", type=int, help="t_rearme_min del nodo cuando no hay broker")
    p.add_argument("--ads-out", type=lambda x: int(x, 0), default=0x48,
                   help="ADS1115 del bus de la Pi con el divisor de OUT1/OUT2 (fase2)")
    p.add_argument("--canal-out1", type=int, default=0)
    p.add_argument("--canal-out2", type=int, default=1)
    p.add_argument("--pin-contacto", type=int, default=PIN_CONTACTO)
    p.add_argument("--contacto-invertido", action="store_true",
                   help="el módulo SRD dispara con IN bajo (puente en L)")
    p.add_argument("--causa", choices=["bateria", "sondas"], help="final_perdido: qué pide cerrar tras la pérdida")
    p.add_argument("--cables-listos", action="store_true",
                   help="fase2: no esperar Enter tras los pasos de cableado (Azul-1 ya en la Pi)")
    p.add_argument("--v12", type=float, default=12.0, help="tensión de la fuente de 12 V medida")
    p.add_argument("--pin-dae", type=int, default=PIN_DAE, help="BCM que lee la línea de GPIO18 (dae)")
    p.add_argument("--segundos", type=float, default=120, help="duración de la captura (dae)")
    p.add_argument("--galones", type=float, help="volumen conocido que pasó en la captura (dae)")
    p.add_argument("--caudal", help="nota del caudal: «llave abierta», «goteo», «~1 GPM» (dae)")
    p.add_argument("--salida-traza", help="archivo con los flancos de la captura (dae)")
    p.add_argument("--salida", help="archivo donde guardar el registro")
    return p


def dejar_reposo(pines, bus, a):
    """Pines en reposo y DAC a 0 V, con tres excepciones que DEJAN puesto su canal: vbat_fija (batería, --vbat-dac),
    vref_fija (referencia de los lazos, --canal-vref) y nivel_fijo (nivel, --canal-dac). Cualquier otra prueba pone en 0 V
    el nivel y la referencia (y la batería si se dio --vbat-dac). Orden para dejar los tres: vbat_fija, vref_fija y
    nivel_fijo ÚLTIMO (vbat_fija apaga nivel y referencia; vref_fija apaga el nivel; nivel_fijo no apaga nada).
    leer_dac no escribe nada."""
    if a.prueba in ("vbat_leida", "leer_dac", "dac_cero", "d_apagado", "puerto_a7", "pub_a7", "consumo_nivel"):
        return   # leer_dac y puerto_a7: solo lectura; dac_cero, d_apagado, pub_a7 y consumo_nivel (su nivel sigue para consumo_despues): no tocan los pines
    pines.reposo()
    if bus and bus.responde(a.dac_addr):
        if a.prueba != "nivel_fijo":
            DAC(bus, a.canal_dac, a.dac_addr).poner(0.0)
        if a.prueba not in ("vref_fija", "nivel_fijo"):
            DAC(bus, a.canal_vref, a.dac_addr).poner(0.0)
        if a.vbat_dac and a.prueba != "vbat_fija":
            DAC(bus, a.vbat_dac, a.dac_addr).poner(0.0)


def main(argv=None):
    a = args_parser().parse_args(argv)
    if not una_sola_en_la_pi():
        print("NO SE PUEDE MEDIR: otra prueba sigue corriendo en la Pi")
        return 2
    pines = Pines()
    try:
        bus = BusI2C(a.i2c)
    except OSError as e:
        bus = None
        print(f"sin bus I²C {a.i2c}: {e}")
    mqtt = None
    if a.base:
        try:
            mqtt = MQTT(a.broker)
            mqtt.suscribir(f"{a.base}/#")
        except (OSError, TimeoutError) as e:
            print(f"sin broker en {a.broker}: {e} — se sigue sin MQTT")
            mqtt = None
    b = Banco(a, pines, bus, mqtt)
    anotar_firmware(b)
    if a.prueba == "fase2":
        print(PASOS_FASE2_IDA, flush=True)
        if not a.cables_listos and sys.stdin.isatty():
            try:
                input("Enter cuando los pasos estén hechos (Ctrl-C para no correr): ")
            except (EOFError, KeyboardInterrupt):
                print("\nno se corre la fase 2")
                return 2
    resultados = {}
    codigo = 0
    try:
        pruebas = ["salidas", "rearme"] if a.prueba == "todo" else [a.prueba]
        for pr in pruebas:
            b.nota(f"=== {pr} ===")
            if pr == "salidas":
                f = prueba_salidas(b)
            elif pr == "rearme":
                t, f = prueba_rearme(b)
                if t is None and f:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr == "dae":
                f, _ = prueba_dae(b)
            elif pr == "vbat_fija":
                t, f = prueba_vbat_fija(b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr == "leer_dac":
                t, f = prueba_leer_dac(b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr == "dac_cero":
                t, f = prueba_dac_cero(b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr in ("vbat_leida", "d_apagado", "puerto_a7", "pub_a7", "consumo_nivel", "consumo_despues"):
                t, f = {"vbat_leida": prueba_vbat_leida, "d_apagado": prueba_d_apagado, "puerto_a7": prueba_puerto_a7, "consumo_nivel": prueba_consumo_nivel, "consumo_despues": prueba_consumo_despues, "pub_a7": prueba_pub_a7}[pr](b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr == "vref_fija":
                t, f = prueba_vref_fija(b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr == "nivel_fijo":
                t, f = prueba_nivel_fijo(b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            elif pr == "palanca":
                t, f = prueba_palanca(b)
            elif pr == "final_perdido":
                t, f = prueba_final_perdido(b)
                if t is None:
                    resultados[pr] = ("NO SE PUDO MEDIR", f)
                    codigo = max(codigo, 2)
                    continue
            else:
                f = prueba_fase2(b)
            resultados[pr] = ("PASA" if not f else "FALLA", f)
            codigo = max(codigo, 0 if not f else 1)
    except Exception as e:   # noqa: BLE001 — se informa y se deja el banco en reposo
        b.nota(f"ERROR: {type(e).__name__}: {e}")
        codigo = 2
    finally:
        try:
            dejar_reposo(pines, bus, a)
        except Exception as e:   # noqa: BLE001
            b.nota(f"no se pudo dejar el banco en reposo: {e}")
        if mqtt:
            mqtt.cerrar()
    if a.prueba == "fase2":
        print(PASOS_FASE2_VUELTA, flush=True)
    b.nota("=== resultado ===")
    for pr, (r, f) in resultados.items():
        b.nota(f"{pr}: {r}")
        for x in f[:20]:
            b.nota(f"  - {x}")
        if len(f) > 20:
            b.nota(f"  … y {len(f) - 20} más")
    if a.salida:
        with open(a.salida, "w") as fh:
            if a.id_corrida:
                fh.write(f"id_corrida={a.id_corrida}\n")
            fh.write("\n".join(b.log) + "\n")
    return codigo


if __name__ == "__main__":
    sys.exit(main())
