#!/usr/bin/env python3
"""Comprueba, una por una, las 32 resistencias de 10 kΩ a GND de las entradas de control de los CD4066
(SIP-9; llegada-piezas.md §3, paso 5). Corre en la Pi del banco, con el portal PARADO (la Pi es de
HARNESS: lo corre HARNESS o el propietario, nunca esta sesión), con el DUT APAGADO o desconectado
del banco: en una línea sin pull-down, el pull-up de la medida cierra su interruptor unos ms.

Método (sin multímetro): con el portal parado, los pines del MCP23017 son entradas. Se activa el
pull-up interno del MCP23017 (≈ 75 µA típicos a 5 V) solo en las líneas de control configuradas y se lee
el pin:
  - con la de 10 kΩ a GND, la línea queda en ≈ 0,75 V (< VIL = 1,0 V) → lee 0 → «ok»;
  - sin ella (resistencia que falta, pata al aire, SIP-9 al revés) → el pull-up la sube → lee 1 → «FALTA».
Antes, sin pull-up, todas tienen que leer 0. Si TODAS dan 1 con el pull-up, el resultado no es
concluyente (pull-up en su máximo de 115 µA × 10 kΩ = 1,15 V, por encima de VIL; o el SIP-9 sin su
común a GND): se comprueba el común y se repite. Al terminar se devuelve el pull-up a como estaba,
y cada línea sin pull-down se deja como salida en 0 (interruptor abierto), no flotando, hasta que
arranque el portal.

Uso en la Pi:  sudo systemctl stop rfc2217-portal   (o lo que HARNESS indique)
               python3 pulldown_4066.py /etc/rfc2217/stim.json
               sudo systemctl start rfc2217-portal
Sale con 0 si las 32 están, 1 si falta alguna, 2 si no se puede medir (portal en marcha, sin bus)."""
import json
import sys
import time

IODIRA, GPPUA, GPIOA, OLATA = 0x00, 0x0C, 0x12, 0x14   # IOCON.BANK = 0 (por defecto)
ROLES = {"loops": ("loop", ("series", "wet", "short")),
         "limits": ("limit", ("cut", "force")),
         "inputs": ("input", ("contact",))}


def lineas(cfg):
    """[(dirección, pin 0–15, nombre)] de cada entrada de control de un 4066 que maneja el banco."""
    out = []
    for key, (campo, roles) in ROLES.items():
        for ch in cfg.get(key, []):
            for r in roles:
                out.append((int(ch["address"]), int(ch[r]), f"{campo} {ch[campo]} {r}"))
    return out


def _leer16(bus, addr, reg):
    a, b = bus.read_i2c_block_data(addr, reg, 2)
    return a | (b << 8)


def comprobar(cfg, bus, espera_s=0.005):
    """Devuelve (resultados, motivo): resultados = [(nombre, dirección, pin, sin_pullup, con_pullup, ok)];
    motivo ≠ None si no se puede medir (y entonces no se tocó ningún registro)."""
    por_chip = {}
    for addr, pin, nombre in lineas(cfg):
        por_chip.setdefault(addr, []).append((pin, nombre))
    # 1 · nada se toca si algún pin configurado es salida: el portal sigue en marcha
    for addr, pines in por_chip.items():
        iodir = _leer16(bus, addr, IODIRA)
        salidas = [n for p, n in pines if not iodir >> p & 1]
        if salidas:
            return [], f"0x{addr:02x}: pines en salida ({', '.join(salidas[:3])}…): para el portal primero"
    res = []
    for addr, pines in sorted(por_chip.items()):
        mascara = sum(1 << p for p, _ in pines)
        gppu = _leer16(bus, addr, GPPUA)
        try:
            bus.write_i2c_block_data(addr, GPPUA, [(gppu & ~mascara) & 0xFF, ((gppu & ~mascara) >> 8) & 0xFF])
            time.sleep(espera_s)
            sin = _leer16(bus, addr, GPIOA)
            bus.write_i2c_block_data(addr, GPPUA, [(gppu | mascara) & 0xFF, ((gppu | mascara) >> 8) & 0xFF])
            time.sleep(espera_s)
            con = _leer16(bus, addr, GPIOA)
        finally:
            bus.write_i2c_block_data(addr, GPPUA, [gppu & 0xFF, gppu >> 8])
        malas = 0
        for p, nombre in sorted(pines):
            s, c = sin >> p & 1, con >> p & 1
            res.append((nombre, addr, p, s, c, s == 0 and c == 0))
            if not (s == 0 and c == 0):
                malas |= 1 << p
        if malas:     # sin pull-down quedarían flotando: salida en 0 (interruptor abierto)
            olat = _leer16(bus, addr, OLATA) & ~malas
            bus.write_i2c_block_data(addr, OLATA, [olat & 0xFF, olat >> 8])
            iodir = _leer16(bus, addr, IODIRA) & ~malas
            bus.write_i2c_block_data(addr, IODIRA, [iodir & 0xFF, iodir >> 8])
    return res, None


def informe(res):
    """(texto, código de salida)."""
    filas = [f"{'ok   ' if ok else 'FALTA'} 0x{a:02x} {'GPA' if p < 8 else 'GPB'}{p % 8}  {n}"
             f"  (sin pull-up {s}, con pull-up {c})" for n, a, p, s, c, ok in res]
    malas = [r for r in res if not r[5]]
    if res and len(malas) == len(res):
        return "\n".join(filas + ["NO CONCLUYENTE: todas leen 1. Comprobar el común de los SIP-9 a GND y repetir."]), 2
    pie = f"{len(res) - len(malas)}/{len(res)} pull-down presentes" + ("" if not malas else f"; faltan {len(malas)}")
    return "\n".join(filas + [pie]), 0 if not malas else 1


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[1], encoding="utf-8") as f:
        cfg = json.load(f)
    try:
        import smbus2  # type: ignore[import-not-found]
    except ImportError:
        print("sin smbus2: correr en la Pi del banco")
        return 2
    try:
        with smbus2.SMBus(int(cfg.get("bus", 1))) as bus:
            res, motivo = comprobar(cfg, bus)
    except OSError as exc:            # un MCP23017 que no responde: no se puede medir
        print(f"NO SE MIDE: error del bus I²C: {exc}")
        return 2
    if motivo:
        print(f"NO SE MIDE: {motivo}")
        return 2
    texto, codigo = informe(res)
    print(texto)
    return codigo


if __name__ == "__main__":
    sys.exit(main(sys.argv))
