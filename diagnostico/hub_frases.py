#!/usr/bin/env python3
"""H2 · FR-VIG-09 · el proceso del hub: une `frases_visibilidad` con el broker de la casa. Corre en la Pi.

Se suscribe a lo que el nodo ya publica (FSD §13.1), calcula la frase y la publica en `<base>/hub/frase`
(retenida, QoS 1). **No publica nada más**: no manda ninguna orden a la válvula ni a la bomba.

  - Sesión persistente (`clean_session=false`, client-id fijo, QoS 1): el broker guarda los eventos mientras esté caído.
  - Al arrancar junta VENTANA_ARRANQUE_S segundos de mensajes, siembra con su propio `hub/frase` retenido y después
    aplica lo demás en el orden de llegada. Antes de eso no publica nada.
  - Llama a `evaluar` en cada mensaje y cada segundo, con `time.monotonic()` para la ventana.
  - Un solo hilo: si se cuelga, deja de avisarle a systemd (WatchdogSec) y systemd lo reinicia.
  - Al reconectar vuelve a publicar la última salida de cada nodo (broker que perdió los retenidos).

La clave y la dirección del broker salen del entorno (ver diagnostico/servicio/README.md); aquí no hay ninguna.
"""
import json
import os
import signal
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diagnostico import frases_visibilidad as fv  # noqa: E402

VENTANA_ARRANQUE_S = 10     # los retenidos llegan en menos de 1 s; con margen de sobra (regla 7.1)
TIC_S = 1                   # `evaluar` pide cada 5 s o menos
ESPERA_MAX_S = 30           # tope entre intentos de conexión
SUSCRIPCIONES = ["+/+/+/" + t for t in ("hub/frase", "fuga/+", "config/state", "valvula/state", "visibilidad",
                                        "nivel", "bateria", "red", "evento")]
_TEMAS = {s[len("+/+/+/"):] for s in SUSCRIPCIONES} - {"fuga/+"}


def log(texto):
    print(texto, flush=True)


def partir(topico):
    """(base, tema) de un tópico de un nodo de agua, o None."""
    p = topico.split("/", 3)
    if len(p) != 4 or not p[2].startswith("agua-") or not (p[3] in _TEMAS or p[3].startswith("fuga/")):
        return None
    return "/".join(p[:3]), p[3]


class Hub:
    """La lógica, sin red: recibe mensajes y relojes, y llama a `publicar(topico, texto)`."""

    def __init__(self, publicar, pared=time.time, mono=time.monotonic):
        self.publicar, self.pared, self.mono = publicar, pared, mono
        self.nodos = {}             # base → {"estado", "previo", "ultima"}
        self.espera = []            # mensajes juntados durante el arranque
        self.fin_arranque = None    # reloj monótono; None = todavía sin suscribir
        self.listo = False
        self.conectado = False

    def al_suscribir(self):
        self.conectado = True
        if not self.listo:
            self.fin_arranque = self.mono() + VENTANA_ARRANQUE_S
            return
        for base, n in self.nodos.items():
            if n["ultima"] is not None:
                self.publicar(base + "/hub/frase", n["ultima"])

    def al_desconectar(self):
        self.conectado = False
        if not self.listo:
            self.fin_arranque = None            # la ventana empieza de nuevo; lo juntado se conserva

    def mensaje(self, topico, cuerpo):
        partes = partir(topico)
        if partes is None:
            return
        try:
            dato = json.loads(cuerpo.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            return                              # vacío (retenido borrado) o roto
        if not isinstance(dato, dict):
            return
        if not self.listo:
            self.espera.append((*partes, dato))
        elif partes[1] != "hub/frase":          # después del arranque, lo propio no se lee
            self._aplicar(*partes, dato)
            self._evaluar(partes[0])

    def tic(self):
        if not self.listo:
            if self.fin_arranque is None or self.mono() < self.fin_arranque:
                return
            self._arrancar()
        for base in list(self.nodos):
            self._evaluar(base)

    def _nodo(self, base):
        return self.nodos.setdefault(base, {"estado": fv.vacio(), "previo": None, "ultima": None})

    def _arrancar(self):
        for base, tema, dato in self.espera:            # primero la siembra (U18-6, condición 25)
            if tema == "hub/frase":
                n = self._nodo(base)
                n["estado"] = fv.estado_desde_retenido(n["estado"], dato)
                n["previo"] = fv.previo_desde_retenido(dato)
                n["ultima"] = json.dumps(dato, ensure_ascii=False)
        for base, tema, dato in self.espera:
            if tema != "hub/frase":
                self._aplicar(base, tema, dato)
        self.espera, self.listo = [], True
        log(f"hub listo: {len(self.nodos)} nodo(s) de agua")

    def _aplicar(self, base, tema, dato):
        n = self._nodo(base)
        try:
            n["estado"] = fv.aplicar(n["estado"], tema, dato)
        except Exception as e:                  # un mensaje raro no puede tumbar los avisos
            log(f"mensaje ignorado en {tema}: {type(e).__name__}")

    def _evaluar(self, base):
        n = self.nodos.get(base)
        if n is None:
            return
        salida, n["previo"] = fv.evaluar(n["estado"], n["previo"], self.pared(), mono=self.mono())
        if salida is None:
            return
        n["ultima"] = json.dumps(salida, ensure_ascii=False)
        if self.conectado:                      # sin conexión no se encola: al reconectar sale la última
            self.publicar(base + "/hub/frase", n["ultima"])


def avisar_systemd(texto):
    destino = os.environ.get("NOTIFY_SOCKET")
    if not destino:
        return
    if destino.startswith("@"):
        destino = "\0" + destino[1:]
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as s:
            s.setblocking(False)             # si nadie lee, se pierde el aviso, no se cuelga el hub
            s.sendto(texto.encode(), destino)
    except OSError:
        pass


def cliente_mqtt(hub_publicar_en, entorno):
    """Cliente paho (1.6 o 2.x) con sesión persistente; devuelve (cliente, hub)."""
    import paho.mqtt.client as mqtt

    nombre = entorno.get("HUB_MQTT_CLIENTE") or "agua-hub-frases"
    viejo = ({"callback_api_version": mqtt.CallbackAPIVersion.VERSION1}
             if hasattr(mqtt, "CallbackAPIVersion") else {})
    c = mqtt.Client(client_id=nombre, clean_session=False, **viejo)
    if entorno.get("HUB_MQTT_USUARIO"):
        c.username_pw_set(entorno["HUB_MQTT_USUARIO"], entorno.get("HUB_MQTT_CLAVE"))
    if entorno.get("HUB_MQTT_CA"):
        c.tls_set(ca_certs=entorno["HUB_MQTT_CA"])
    hub = hub_publicar_en(lambda t, m: c.publish(t, m, qos=1, retain=True))

    def al_conectar(cl, _u, _f, rc):
        if rc != 0:
            log(f"el broker rechazó la conexión (código {rc})")
            return
        cl.subscribe([(s, 1) for s in SUSCRIPCIONES])

    def al_suscribir(_cl, _u, _mid, qos):
        if any(q == 128 for q in qos):
            log("el broker negó una suscripción: revisar la ACL del usuario del hub")
        hub.al_suscribir()

    def al_mensaje(_cl, _u, m):
        try:
            hub.mensaje(m.topic, m.payload)
        except Exception as e:
            log(f"error con un mensaje: {type(e).__name__}: {e}")

    c.on_connect, c.on_subscribe, c.on_message = al_conectar, al_suscribir, al_mensaje
    c.on_disconnect = lambda *_: hub.al_desconectar()
    return c, hub


def main(entorno=os.environ):
    cliente, hub = cliente_mqtt(Hub, entorno)
    host, puerto = entorno.get("HUB_MQTT_HOST") or "127.0.0.1", int(entorno.get("HUB_MQTT_PUERTO") or 1883)
    seguir = [True]
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: seguir.clear())
    conectado_una_vez, espera, proximo, tic = False, 1, 0.0, 0.0
    avisar_systemd("READY=1")
    while seguir:
        rc = cliente.loop(timeout=0.5) if conectado_una_vez else 1
        if rc != 0:
            hub.al_desconectar()
            if time.monotonic() >= proximo:
                proximo, espera = time.monotonic() + espera, min(espera * 2, ESPERA_MAX_S)
                try:
                    if conectado_una_vez:
                        cliente.reconnect()
                    else:
                        cliente.connect(host, puerto, keepalive=30)
                        conectado_una_vez = True
                except OSError as e:
                    log(f"sin broker: {type(e).__name__}")
            time.sleep(0.2)
        elif hub.conectado:
            espera = 1
        if time.monotonic() >= tic:
            tic = time.monotonic() + TIC_S
            try:
                hub.tic()
            except Exception as e:
                log(f"error al evaluar: {type(e).__name__}: {e}")
                raise                           # systemd lo levanta de nuevo y vuelve a sembrar
            avisar_systemd("WATCHDOG=1")
    cliente.disconnect()


if __name__ == "__main__":
    main()
