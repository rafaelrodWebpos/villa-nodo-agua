#!/usr/bin/env python3
"""A-34 F1 · pruebas de banco del diagnóstico guiado: provocan cada falla de nivel del nodo-agua con
el protoboard y graban lo que el nodo publica por MQTT. ESCRITAS, TODAVÍA SIN CORRER.

Corre EN LA PI DEL BANCO, solo con la biblioteca estándar (reusa tests/bench/protoboard_agua.py:
el MCP4728 en el bus de la Pi pone la tensión del shunt de 150 Ω en A0 del 0x4A, y su cliente
MQTT mínimo). No clasifica nada: guarda el historial en JSON y la laptop lo pasa por el motor
(scripts/diagnostico/verificar_banco.py), que debe dar el código y la primera causa del
procedimiento. Todo con un comando desde la laptop: scripts/bench/diagnostico.sh <caso|todo>.

Cada grabación termina con la falla todavía presente (el motor clasifica la falla activa);
después se deja el lazo en 12 mA y se pide deshacer el paso físico, si lo hubo.

Casos (el id es el `prueba_banco.id` de cada diagnostico/procedimientos/AGU-NIV-nn.yaml):
  "TB-DIAG-NIV-01"  12 mA 60 s y luego 0 mA 120 s                         → AGU-NIV-01 (fija)
  "TB-DIAG-NIV-02"  12 mA 70 s / 0 mA 70 s, 5 veces                       → AGU-NIV-02 (intermitente)
  "TB-DIAG-NIV-03"  12 mA 60 s y luego 21 mA 120 s                        → AGU-NIV-03
  "TB-DIAG-NIV-04"  12 mA; el operador suelta el SDA de la ADS1115 0x4A    → AGU-NIV-04
  "TB-DIAG-NIV-05"  12 mA fijos 10 min; el operador sopla 5 galones de aire por el DAE → AGU-NIV-05 (a escala)
  "TB-DIAG-NIV-06"  de 12,0 a 11,6 mA en 30 min, sin consumo              → AGU-NIV-06 (a escala)
"""
import argparse
import json
import select
import sys
import time

from protoboard_agua import DAC, MCP4728_DIR, MQTT, SHUNT_OHM, BusI2C, una_sola_en_la_pi

MA_NORMAL = 12.0           # 1,8 V en el shunt: nivel válido a mitad de rango
MA_ALTO = 21.0             # 3,15 V: > 20,5 mA (FR-NIV-02)
VALIDO_S = 55.0            # A-29: el nodo publica `nivel` cada 60 s; dos válidos seguidos (con margen de reloj)
ESPERA_VALIDO_S = 600.0    # A-29: tope muy por encima de 3 periodos; si no, no se graba (no se pudo medir)


def mmss(s):
    s = int(s)
    return f"{s // 60}:{s % 60:02d}"


def v_de_ma(ma):
    return ma * SHUNT_OHM / 1000.0


class Grabacion:
    def __init__(self, mqtt, dac, base):
        self.mqtt, self.dac, self.base = mqtt, dac, base
        self.t0 = time.monotonic()
        self.notas = []

    def nota(self, texto):
        linea = f"[{time.monotonic() - self.t0:7.1f} s] {texto}"
        self.notas.append(linea)
        print(linea, flush=True)

    def lazo(self, ma):
        v = self.dac.poner(v_de_ma(ma))
        self.nota(f"lazo {ma:.2f} mA ({v:.3f} V en el shunt)")

    def esperar(self, s):
        fin = time.monotonic() + s
        while time.monotonic() < fin:
            self.mqtt.bombear(0.5)

    def hasta_evento(self, tipo, **campos):
        """Avisa que ya se puede hacer el paso y espera SIN tope el evento que lo prueba. El latido hace que el programa
        muera si se corta la conexión con la laptop."""
        print("LISTO-PARA-LAS-MANOS", flush=True)
        visto = len(self.mqtt.msgs)
        latido = time.monotonic()
        while True:
            self.mqtt.bombear(0.5)
            for m in self.mqtt.msgs[visto:]:
                if m["topic"] == self.base + "/evento":
                    try:
                        p = json.loads(m["payload"])
                    except ValueError:
                        continue
                    if p.get("tipo") == tipo and all(p.get(k) == v for k, v in campos.items()):
                        self.nota(f"detectado: {tipo}")
                        return
            visto = len(self.mqtt.msgs)
            if time.monotonic() - latido >= 5:
                latido = time.monotonic()
                print(".", flush=True)

    def guiado(self, total_s, pasos, cada_s=10):
        """A-21 §6.2: después del Enter de Rafael, durante `total_s` s: dice cada paso a su hora (`pasos` =
        [(segundo desde el Enter, texto)]) y pone en pantalla «t = mm:ss desde tu Enter» cada `cada_s` s.
        Todo se cuenta desde el Enter; el MQTT sigue vivo mientras tanto."""
        t0 = time.monotonic()
        pend = sorted(pasos, key=lambda x: x[0])
        reloj = 0
        while True:
            t = time.monotonic() - t0
            if t >= total_s:
                break
            while pend and t >= pend[0][0]:
                self.nota(pend.pop(0)[1])
            if t >= reloj:
                print(f"    t = {mmss(t)} desde tu Enter", flush=True)
                reloj += cada_s
            self.mqtt.bombear(0.5)
        for _, texto in pend:          # un paso a la hora exacta del final sale al terminar
            self.nota(texto)

    def esperar_valido(self, tope_s=ESPERA_VALIDO_S):
        """A-29: antes de grabar, espera a que `nivel` lleve VALIDO_S publicando válido (un «inválido» retenido de
        antes hacía fallar NIV-01: 22 y 23-dic). Los retenidos no cuentan para la espera. Al lograrlo, el historial
        arranca en el segundo 0 con lo último de cada tópico (sin `evento`: ya pasó). False si se agota el tope."""
        self.nota(f"esperando nivel válido estable (hasta {mmss(tope_s)})")
        fin = time.monotonic() + tope_s
        topico, visto, primero = self.base + "/nivel", 0, None
        while time.monotonic() < fin:
            self.mqtt.bombear(0.5)
            for m in self.mqtt.msgs[visto:]:
                if m["topic"] != topico or m.get("retain"):
                    continue
                try:
                    valido = json.loads(m["payload"]).get("valido") is True
                except (ValueError, AttributeError):
                    valido = False
                primero = (primero if primero is not None else m["t"]) if valido else None
                if valido and m["t"] - primero >= VALIDO_S:
                    ultimos = {x["topic"]: x for x in self.mqtt.msgs if x["topic"] != self.base + "/evento"}
                    self.t0 = time.monotonic()
                    self.mqtt.msgs[:] = [dict(x, t=self.t0) for x in ultimos.values()]
                    self.nota("nivel válido estable: empieza la grabación")
                    return True
            visto = len(self.mqtt.msgs)
        return False

    def operador(self, texto):
        """Paso físico: el operador lo hace y pulsa Enter (sesión ssh -t)."""
        self.nota(f"OPERADOR: {texto}")
        print(">>> Cuando esté hecho, pulsa Enter: ", end="", flush=True)
        # Señal de vida MQTT mientras se espera el Enter: con input() sin bombear, mosquitto corta la
        # conexión a los 90 s (keepalive 60 s) y la prueba muere con «el broker cerró la conexión».
        while True:
            self.mqtt.bombear(0.5)
            if select.select([sys.stdin], [], [], 0)[0]:
                if not sys.stdin.readline():
                    raise EOFError("la entrada se cerró antes del Enter")
                break
        self.nota("operador listo")

    def mensajes(self):
        out = []
        for m in self.mqtt.msgs:
            if not m["topic"].startswith(self.base + "/"):
                continue
            try:
                p = json.loads(m["payload"])
            except ValueError:
                continue
            out.append({"t": m["t"] - self.t0, "topic": m["topic"][len(self.base) + 1:], "payload": p})
        return out


def caso_01(g):
    g.lazo(MA_NORMAL); g.esperar(60)
    g.lazo(0.0); g.esperar(120)


def caso_02(g):
    # El nodo publica `nivel` cada 60 s y no al cambiar: cada tramo dura más que ese periodo
    # para que el corte y la vuelta queden grabados (22-dic: con cortes de 15 s se grabó 1 de 5).
    for _ in range(5):
        g.lazo(MA_NORMAL); g.esperar(70)
        g.lazo(0.0); g.esperar(70)


def caso_03(g):
    g.lazo(MA_NORMAL); g.esperar(60)
    g.lazo(MA_ALTO); g.esperar(120)


def caso_04(g):
    g.lazo(MA_NORMAL); g.esperar(60)
    g.hasta_evento("falla_adc", ads="0x4a")      # el paso lo da la ficha TC-DIAG-B1.NIV-04; aquí se detecta
    g.esperar(60)


# A-21 §6.2: una acción por número, todo contado desde el Enter de Rafael, nada de «antes de» ni condiciones sueltas.
PASO1_05 = ("PASO 1 de 5: pulsa Enter. No hay prisa: el script espera todo lo que tardes. Ese Enter es el segundo 0 "
            "y todo lo demás se cuenta desde él. Qué debes ver: «t = mm:ss desde tu Enter» cada 10 s.")
PASOS_05 = [
    (0, "PASO 2 de 5: espera 60 segundos sin tocar el medidor (cuenta hasta 60). Qué debes ver: la esfera quieta."),
    (60, "PASO 3 de 5: AHORA empieza a soplar aire por el medidor hasta que la esfera avance 5 galones. Tienes hasta "
         "el minuto 8:00 desde tu Enter. Qué debes ver: la esfera avanza 5 galones y el total del medidor sube "
         "5 galones (5 pulsos)."),
    (480, "PASO 4 de 5: suelta y no toques nada hasta el minuto 10:00. Qué debes ver: la esfera quieta."),
]


def caso_05(g):
    g.lazo(MA_NORMAL); g.esperar(30)
    g.operador(PASO1_05)
    g.guiado(600, PASOS_05)


def caso_06(g):
    pasos = 30
    for i in range(pasos + 1):                    # 12,0 → 11,6 mA en 30 min (−12,5 cm con 500 cm)
        g.lazo(MA_NORMAL - 0.4 * i / pasos)
        g.esperar(60)


CASOS = {"TB-DIAG-NIV-01": caso_01, "TB-DIAG-NIV-02": caso_02, "TB-DIAG-NIV-03": caso_03,
         "TB-DIAG-NIV-04": caso_04, "TB-DIAG-NIV-05": caso_05, "TB-DIAG-NIV-06": caso_06}
DESHACER = {"TB-DIAG-NIV-05": "PASO 5 de 5: pulsa Enter para terminar. Qué debes ver: la esfera quieta (ya pasaron los 10 minutos)."}


def correr(caso, args):
    bus = BusI2C(args.i2c)
    if not bus.responde(args.dac_addr):
        print(f"NO SE PUEDE MEDIR: el MCP4728 (0x{args.dac_addr:02x}) no responde en {args.i2c}")
        return None
    mqtt = MQTT(args.broker)
    mqtt.suscribir(f"{args.base}/#")
    g = Grabacion(mqtt, DAC(bus, args.canal_dac, args.dac_addr), args.base)
    g.nota(f"{caso}: empieza")
    g.lazo(MA_NORMAL)
    if not g.esperar_valido():
        print(f"NO SE PUEDE MEDIR: el nivel no quedó válido y estable en {mmss(ESPERA_VALIDO_S)} con {MA_NORMAL} mA")
        mqtt.cerrar()
        bus.cerrar()
        return None
    try:
        CASOS[caso](g)
        g.mqtt.bombear(1.0)
        datos = {"caso": caso, "id_corrida": args.id_corrida, "base": args.base, "mensajes": g.mensajes(), "notas": g.notas}
    finally:
        g.lazo(MA_NORMAL)
        if caso in DESHACER:
            g.operador(DESHACER[caso])
        mqtt.cerrar()
        bus.cerrar()
    g.nota(f"{caso}: {len(datos['mensajes'])} mensajes grabados")
    return datos


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("caso", choices=sorted(CASOS) + ["todo"])
    p.add_argument("--base", required=True, help="raíz MQTT del nodo (sitio/zona/nodo)")
    p.add_argument("--broker", default="127.0.0.1")
    p.add_argument("--i2c", default="/dev/i2c-1")
    p.add_argument("--dac-addr", type=lambda x: int(x, 0), default=MCP4728_DIR)
    p.add_argument("--canal-dac", default="A", help="canal del MCP4728 cableado a A0 del 0x4A")
    p.add_argument("--salida", required=True, help="archivo JSON con las grabaciones")
    p.add_argument("--id-corrida", required=True,
                   help="A-21 §6.1: id de esta corrida (hora de inicio + commit); viaja DENTRO del JSON para que la laptop rechace un archivo viejo")
    a = p.parse_args(argv)
    if not una_sola_en_la_pi():
        print("NO SE PUEDE MEDIR: otra prueba sigue corriendo en la Pi")
        return 2
    casos = sorted(CASOS) if a.caso == "todo" else [a.caso]
    out = []
    for c in casos:
        d = correr(c, a)
        if d is None:
            return 2
        out.append(d)
        with open(a.salida, "w", encoding="utf-8") as f:     # se guarda tras cada caso
            json.dump(out, f, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
