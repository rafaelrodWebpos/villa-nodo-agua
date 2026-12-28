#!/usr/bin/env python3
"""H2 · FR-VIG-09 · el proceso del hub: une `frases_visibilidad` con el broker de la casa. Corre en la Pi.

Se suscribe a lo que el nodo ya publica (FSD §13.1), calcula la frase y la publica en `<base>/hub/frase`
(retenida, QoS 1). Con el mismo proceso, `avisos_hub.py` corre las reglas de aviso y publica `<base>/hub/aviso/<regla>`
y `<base>/hub/vivo` (A-46). **No publica nada más**: no manda ninguna orden a la válvula ni a la bomba.
Los avisos van aparte: un error suyo se registra y las frases siguen.

  - Sesión persistente (`clean_session=false`, client-id fijo, QoS 1): el broker guarda los eventos mientras esté caído.
  - Al arrancar junta VENTANA_ARRANQUE_S segundos de mensajes, siembra con su propio `hub/frase` retenido y después
    aplica lo demás en el orden de llegada. Antes de eso no publica nada.
  - Llama a `evaluar` en cada mensaje y cada segundo, con `time.monotonic()` para la ventana.
  - Un solo hilo: si se cuelga, deja de avisarle a systemd (WatchdogSec) y systemd lo reinicia.
  - Al reconectar vuelve a publicar la última salida de cada nodo (broker que perdió los retenidos).
  - **Sin datos no hay buena noticia:** si tras arrancar **o reconectar** tiene una causa puesta, no la termina ni la
    baja por una menos grave hasta haber visto del nodo todos los tópicos de PRUEBA. Un retenido no vale: el broker
    puede haber vuelto atrasado (corte de luz), vacío o con la ACL incompleta. Cuentan los mensajes en vivo, o los
    retenidos pedidos otra vez REPEDIR_S después de oír al nodo (`nivel`, cada 60 s).
    **La duda solo frena las buenas noticias:** una avería más grave sale en el acto, venga de donde venga; otra menos
    grave, si ya se vieron la válvula y la casa. Si faltan datos, lo dice en el registro.
  - Para olvidar un nodo retirado: con el hub andando, borrar (publicar vacíos) sus retenidos `hub/frase`, `hub/aviso/*`
    y `hub/vivo`; con solo `hub/frase`, un aviso que quede lo vuelve a dar de alta.
  - Guarda en disco (STATE_DIRECTORY) su última salida y los eventos del arranque: un corte de luz que deje al
    broker con datos viejos no repite el aviso, y un evento ya confirmado al broker no se pierde.

La clave y la dirección del broker salen del entorno (ver diagnostico/servicio/README.md); aquí no hay ninguna.
"""
import json
import os
import signal
import socket
import sys
import time

import yaml

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diagnostico import frases_visibilidad as fv  # noqa: E402
try:
    from diagnostico import avisos_hub
except Exception as _e:             # una copia incompleta no puede dejar la casa sin las frases
    avisos_hub = None
    print(f"sin avisos de nivel y consumo: {type(_e).__name__}: {_e}", flush=True)

VENTANA_ARRANQUE_S = 10     # los retenidos llegan en menos de 1 s; con margen de sobra (regla 7.1)
TIC_S = 1                   # `evaluar` pide cada 5 s o menos
ESPERA_MAX_S = 30           # tope entre intentos de conexión
SUSCRIPCIONES = ["+/+/+/" + t for t in ("hub/frase", "fuga/+", "config/state", "valvula/state", "visibilidad",
                                        "nivel", "bateria", "red", "evento", "medidor", "bomba/state",
                                        "hub/nivel_invalido", "hub/aviso/+")]
_TEMAS = {s[len("+/+/+/"):] for s in SUSCRIPCIONES} - {"fuga/+", "hub/aviso/+"}
_SOLO_AVISOS = ("medidor", "bomba/state")      # y los `hub/aviso/<regla>` propios: las frases no los usan
NIVEL_INVALIDO = "hub/nivel_invalido"           # {"v": bool}, retenido: lo calcula HA (FR-VIG-07) y es la frase 9 (H3)
# lo que el nodo tiene retenido y hace falta haber visto para creer que una causa terminó (FR-PUB-02)
PRUEBA = frozenset(["config/state", "valvula/state", "bateria", "red"] + [f"fuga/{n}" for n in range(1, 9)])
AVISO_FALTAN_S = 60         # después de esto sin datos completos, se dice en el registro (y cada hora)
MAX_PENDIENTES = 200        # eventos del arranque que se guardan en disco
SILENCIO_S = 180            # sin `nivel` (cada 60 s) en este rato no se sabe si lee bien: los 10 min de la 11 empiezan de nuevo
REPEDIR_S = 60              # tras oír al nodo: ya volvió a publicar sus estados (FR-PUB-06 pide ≤ 5 s)
_NO_ES_AVERIA = (None, 10, 11)      # fin y avisos de «ya pasó»: no salen sin datos


def log(texto):
    print(texto, flush=True)


def partir(topico):
    """(base, tema) de un tópico de un nodo de agua, o None."""
    p = topico.split("/", 3)
    if len(p) != 4 or not p[2].startswith("agua-") or not (p[3] in _TEMAS or p[3].startswith(("fuga/", "hub/aviso/"))):
        return None
    return "/".join(p[:3]), p[3]


class Hub:
    """La lógica, sin red: recibe mensajes y relojes, y llama a `publicar(topico, texto)`."""

    def __init__(self, publicar, pared=time.time, mono=time.monotonic, disco=None, repedir=lambda: None,
                 espera_buena=fv.LECTURA_AVISO_S, avisos=None):
        self.avisos, self._dicho = avisos, {}
        self.publicar, self.pared, self.mono, self.disco, self.repedir = publicar, pared, mono, disco, repedir
        self.espera_buena = espera_buena
        self.nodos = {}             # base → {"estado", "previo", "ultima", "vistos", "por_probar", "avisar"}
        self.guardado = self._leer()
        self.pendientes = self.guardado["pendientes"]       # eventos confirmados al broker y aún sin reflejar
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
                self.publicar(base + "/hub/frase", json.dumps(n["ultima"]))
        self._aparte("reconectar")

    def _aparte(self, que, *args):
        """Llama a los avisos de nivel y consumo. Pase lo que pase ahí, las frases siguen."""
        if self.avisos is None:
            return
        try:
            getattr(self.avisos, que)(*args)
        except Exception as e:
            if self.mono() >= self._dicho.get(que, 0):          # una vez por hora
                self._dicho[que] = self.mono() + 3600
                log(f"avisos de nivel y consumo, error en {que}: {type(e).__name__}: {e}")

    def al_desconectar(self):
        if self.conectado and self.listo:       # al volver, el broker puede traer retenidos viejos
            for n in self.nodos.values():
                _sospechar(n)
        for n in self.nodos.values():
            n["oido"] = None
            if n["previo"]:
                n["previo"] = {**n["previo"], "lee_desde": None}
        self.conectado = False
        if not self.listo:
            self.fin_arranque = None            # la ventana empieza de nuevo; lo juntado se conserva

    def mensaje(self, topico, cuerpo, retenido=False):
        partes = partir(topico)
        if partes is None:
            return
        if not cuerpo and partes[1] == "hub/frase" and self.listo:
            self._olvidar(partes[0])
            return
        try:
            dato = json.loads(cuerpo.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, RecursionError):
            return                              # vacío (retenido borrado) o roto
        if not isinstance(dato, dict):
            return
        self._aparte("mensaje", *partes, dato, retenido, not self.listo)
        if partes[1] in _SOLO_AVISOS or partes[1].startswith("hub/aviso/"):
            return
        if not self.listo:
            self.espera.append((*partes, dato, retenido))
            if partes[1] == "evento":           # paho confirma al volver de aquí: antes, al disco
                self.pendientes = (self.pendientes + [[*partes, dato]])[-MAX_PENDIENTES:]
                self._guardar()
        elif partes[1] != "hub/frase":          # después del arranque, lo propio no se lee
            self._aplicar(*partes, dato, retenido)
            self._evaluar(partes[0])

    def tic(self):
        if not self.listo:
            if self.fin_arranque is None or self.mono() < self.fin_arranque:
                return
            self._arrancar()
        for n in self.nodos.values():
            if n["rancio"] and n["por_probar"] and n["vivo"] is not None and self.mono() >= n["vivo"] + REPEDIR_S:
                n["rancio"] = False             # lo retenido que llegue desde ahora es del nodo, no del disco viejo
                self.repedir()
        for base in list(self.nodos):
            self._evaluar(base)
        if self.pendientes:                     # ya evaluados: sus causas van en la frase guardada (`activas`)
            self.pendientes = []
            self._guardar()
        self._aparte("tic", self.conectado)     # al final: primero las frases

    def _nodo(self, base):
        return self.nodos.setdefault(base, {"estado": fv.vacio(), "previo": None, "ultima": None,
                                            "vistos": set(), "por_probar": False, "avisar": None,
                                            "rancio": False, "vivo": None, "oido": None})

    def _olvidar(self, base):
        self.nodos.pop(base, None)
        self.guardado["frases"].pop(base, None)
        self.pendientes = [x for x in self.pendientes if x[0] != base]
        self._guardar()
        self._aparte("olvidar", base)
        log(f"{base}: olvidado")

    def _arrancar(self):
        frases = {}                                      # base → (salida, ¿la tiene el broker?)
        for base, texto in self.guardado["frases"].items():
            frases[base] = (texto, False)
        for base, tema, dato, _ in self.espera:
            if tema == "hub/frase":
                disco = frases.get(base)
                if disco is None or _episodio(dato) >= _episodio(disco[0]):      # manda la más nueva
                    frases[base] = (dato, True)
        for base, (dato, en_broker) in frases.items():   # primero la siembra (U18-6, condición 25)
            n = self._nodo(base)
            n["estado"] = fv.estado_desde_retenido(n["estado"], dato)
            n["previo"] = fv.previo_desde_retenido(dato)
            n["ultima"] = dato
            _sospechar(n)
            if not en_broker and n["previo"]:            # el broker la perdió o nunca llegó: mismo `episodio`
                self.publicar(base + "/hub/frase", json.dumps(dato))
        cola = [(b, t, d, r) for b, t, d, r in self.espera if t != "hub/frase"]
        ya = [[b, t, d] for b, t, d, _ in cola]
        viejos = [(b, t, d, False) for b, t, d in self.pendientes if [b, t, d] not in ya]
        for base, tema, dato, retenido in _en_orden(viejos + cola):
            self._aplicar(base, tema, dato, retenido)
        self.espera, self.listo = [], True
        self._aparte("reconectar")
        log(f"hub listo: {len(self.nodos)} nodo(s) de agua")

    def _aplicar(self, base, tema, dato, retenido):
        n = self._nodo(base)
        try:
            if tema == NIVEL_INVALIDO:
                if not isinstance(dato.get("v"), bool):
                    return
                n["estado"] = fv.aplicar(n["estado"], "nivel_invalido", dato)
            else:
                n["estado"] = fv.aplicar(n["estado"], tema, dato)
            if not (retenido and n["rancio"]):
                n["vistos"].add(tema)
            if tema == "nivel" and not retenido:     # QoS 0: nunca viene de la cola
                n["oido"] = self.mono()
                n["vivo"] = n["oido"] if n["vivo"] is None else n["vivo"]
        except Exception as e:                  # un mensaje raro no puede tumbar los avisos
            log(f"mensaje ignorado en {tema}: {type(e).__name__}")

    def _evaluar(self, base):
        n = self.nodos.get(base)
        if n is None:
            return
        if n["previo"] and (n["oido"] is None or self.mono() - n["oido"] > SILENCIO_S):
            n["previo"] = {**n["previo"], "lee_desde": None}
        salida, previo = fv.evaluar(n["estado"], n["previo"], self.pared(), mono=self.mono(), espera_buena=self.espera_buena)
        if n["por_probar"]:
            pide = PRUEBA | {NIVEL_INVALIDO} if n["previo"]["id"] == 9 else PRUEBA      # la 9 solo la termina quien la dijo
            faltan = pide - n["vistos"]
            if not faltan:
                n["por_probar"] = False
            else:
                self._avisar_faltan(base, n, faltan)
                salida, previo = _sin_buena_noticia(n, salida, previo)
        n["previo"] = previo
        if salida is None:
            return
        n["ultima"] = salida
        self._guardar()
        if self.conectado:                      # sin conexión no se encola: al reconectar sale la última
            self.publicar(base + "/hub/frase", json.dumps(salida))

    def _avisar_faltan(self, base, n, faltan):
        ahora = self.mono()
        if n["avisar"] is None:
            n["avisar"] = ahora + AVISO_FALTAN_S
        elif ahora >= n["avisar"]:
            n["avisar"] = ahora + 3600
            log(f"{base}: faltan datos del nodo ({', '.join(sorted(faltan))}); mantengo la frase anterior. "
                "Revisar el broker (retenidos) y la ACL del hub")

    def _leer(self):
        nada = {"frases": {}, "pendientes": []}
        if not self.disco:
            return nada
        try:
            with open(self.disco, encoding="utf-8") as f:
                d = json.load(f)
            return {"frases": {b: x for b, x in d["frases"].items() if isinstance(x, dict)},
                    "pendientes": [x for x in d["pendientes"]
                                   if isinstance(x, list) and len(x) == 3 and isinstance(x[2], dict)
                                   and isinstance(x[0], str) and x[1] == "evento"]}
        except FileNotFoundError:
            return nada
        except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as e:
            log(f"no pude leer el estado guardado: {type(e).__name__}")
            return nada

    def _guardar(self):
        if not self.disco:
            return
        frases = {**self.guardado["frases"], **{b: n["ultima"] for b, n in self.nodos.items() if n["ultima"]}}
        try:
            with open(self.disco + ".tmp", "w", encoding="utf-8") as f:
                json.dump({"frases": frases, "pendientes": self.pendientes}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(self.disco + ".tmp", self.disco)
        except (OSError, ValueError, TypeError) as e:      # disco lleno o de solo lectura: los avisos siguen
            log(f"no pude guardar el estado: {type(e).__name__}")


def _en_orden(cola):
    """Punto 25: lo de la cola del broker que es más viejo (`ts`) que un retenido del mismo nodo se aplica antes que él,
    aunque llegue después. Lo demás, y lo que no trae hora, queda en el orden de llegada."""
    out = []
    for x in cola:
        base, _, dato, retenido = x
        i = len(out)
        if not retenido and type(dato.get("ts")) in (int, float):
            i = next((k for k, (b, _, d, r) in enumerate(out) if r and b == base and type(d.get("ts")) in (int, float)
                      and d["ts"] >= dato["ts"]), i)
        out.insert(i, x)
    return out


def _sospechar(n):
    """Tras arrancar o perder el broker: con una causa puesta o una buena noticia pendiente, lo visto y lo retenido dejan de ser prueba."""
    if n["previo"] and (n["previo"]["id"] is not None or n["previo"].get("falla_sonada")):
        n.update(por_probar=True, rancio=True, vivo=None, vistos=set())


def _sin_hora(salida):
    return {k: v for k, v in salida.items() if k != "t"}


def _episodio(dato):
    e = dato.get("episodio")
    return e if type(e) is int else -1


def _sin_buena_noticia(n, salida, previo):
    """(salida, previo) mientras faltan datos: nunca un fin ni un «ya pasó». Una avería MÁS grave sale aunque solo la
    diga un retenido (equivocarse ahí es del lado seguro); una menos grave, solo vistas la válvula y la casa."""
    viejo = n["previo"]
    if salida is None or viejo is None:
        return salida, previo
    if viejo["id"] is None and salida["id"] != 11 and not salida.get("aviso"):
        return salida, previo            # sin frase puesta no hay nada que proteger: solo espera la buena noticia (B3)
    # las frases 1, 10, 11 y 13 dicen «agua cerrada»: sin ver la válvula no se pasa a «sigo vigilando» ni a
    # «solo aviso»; la causa nueva sale con la frase de agua cerrada (13 una sonda, 1 dos o más)
    if "valvula/state" not in n["vistos"] and viejo["id"] in (1, 10, 11, 13) and salida["id"] in (2, 12):
        sal, anterior = 13 if salida["id"] == 2 else 1, n["ultima"]
        if sal == anterior["id"]:
            salida = {**anterior, "activas": salida["activas"], "tapadas": salida["tapadas"]}
            previo = {**previo, "id": sal, "abierta": False, "episodio": anterior["episodio"],
                      **{k: viejo[k] for k in ("callada", "sonda_avisada", "sonda", "otra_desde", "avisadas", "falla_sonada", "aviso",
                                               "bat_sonada", "bat_cierre_sonado",
                                               "bat_falla_sonada", "diez_sonada",
                                               "desde_frase", "sonada") if k in viejo}}
            return (salida if _sin_hora(salida) != _sin_hora(anterior) else None), previo
        x = fv.frases()[sal]
        salida = {**salida, "id": sal, "causa": x["causa"], "frase": x["frase"], "agua_abierta": False, "callada": False}
        k = "1" if sal == 1 else f"13:{salida['sonda']}" if salida.get("sonda") else None      # la que sonó es esta, no la 2 ni la 12
        avisadas = fv.anotar(viejo.get("avisadas", {}), k, salida["episodio"]) if k else viejo.get("avisadas", {})
        salida["avisadas"], salida["falla_sonada"], salida["sonada"] = avisadas, True, salida["episodio"]
        previo = {**previo, "id": sal, "abierta": False, "callada": False, "avisadas": avisadas, "falla_sonada": True,
                  "sonada": salida["episodio"]}
    nueva = salida["id"] != viejo["id"] and salida["id"] not in _NO_ES_AVERIA
    mas_grave = nueva and fv._GRAVEDAD.index(salida["id"]) < fv._GRAVEDAD.index(viejo["id"])
    # sin ver la válvula y la casa, «casa abierta» sería solo falta de datos, no una avería nueva
    sin_casa = salida["id"] in (4, 6, 12) and "config/state" not in n["vistos"]     # «solo aviso»: hay que ver la casa
    if not sin_casa and (mas_grave or (nueva and {"valvula/state", "config/state"} <= n["vistos"])):
        texto = fv.frases()[viejo["id"]]["lista"] if viejo["id"] is not None else None
        tapadas = list(dict.fromkeys([*salida["tapadas"], *([texto] if texto else [])]))     # la anterior no se olvida
        return {**salida, "tapadas": tapadas}, {**previo, "tapadas": tapadas}
    anterior = n["ultima"]
    tapadas = list(dict.fromkeys([*viejo["tapadas"], *salida["tapadas"]]))
    cambia_agua = salida["agua_abierta"] != viejo["abierta"] and "valvula/state" not in n["vistos"]
    # una buena noticia nueva por Telegram (la 11 o `aviso`): solo con todo visto
    buena = (salida["id"] == 11 or salida.get("aviso")) and not salida["callada"] and salida["episodio"] != viejo["episodio"]
    if salida["id"] == viejo["id"] and not cambia_agua and not buena:
        salida, previo = {**salida, "tapadas": tapadas}, {**previo, "tapadas": tapadas}
        return (salida if _sin_hora(salida) != _sin_hora(anterior) else None), previo      # `t` cambia cada segundo
    # la frase se queda como estaba; si hay causas nuevas en eventos, se guardan en ella (U18-4)
    activas = {k: bool(v or (anterior.get("activas") or {}).get(k)) for k, v in salida["activas"].items()}
    if activas == anterior.get("activas"):
        return None, viejo
    return {**anterior, "activas": activas}, {**viejo, "activas": activas}


def comprobar_textos(ruta=None):
    """Al arrancar: el yaml trae las 13 frases y la buena noticia; si no, el hub no arranca y dice qué falta (B4)."""
    try:
        faltan = [str(i) for i in sorted(set(range(1, 14)) - set(fv.frases(ruta)))]
    except (OSError, KeyError, TypeError, ValueError, AttributeError, yaml.YAMLError) as e:
        raise SystemExit(f"avisos_texto.yaml no se puede leer ({type(e).__name__}): copiar el de esta versión del repo")
    try:
        if not isinstance(fv.buena_noticia(ruta), str):
            faltan.append("buena_noticia")
    except (KeyError, TypeError):
        faltan.append("buena_noticia")
    if faltan:
        raise SystemExit(f"avisos_texto.yaml está viejo o incompleto, faltan: {', '.join(faltan)}. Copiar el de esta versión del repo")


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


def archivo_estado(entorno):
    carpeta = entorno.get("STATE_DIRECTORY")            # lo pone systemd (StateDirectory=)
    return entorno.get("HUB_ESTADO") or (os.path.join(carpeta, "estado.json") if carpeta else None)


def espera_buena(entorno):
    """Segundos sin falla antes de mandar la 11 por Telegram; un valor raro o fuera de 1 min a 1 h no cuenta."""
    texto = entorno.get("HUB_LECTURA_BUENA_S") or ""
    if texto.isascii() and texto.isdigit() and 60 <= int(texto) <= 3600:
        return int(texto)
    if texto:
        log(f"HUB_LECTURA_BUENA_S no vale (de 60 a 3600): uso {fv.LECTURA_AVISO_S}")
    return fv.LECTURA_AVISO_S


def reglas_apagadas(entorno):
    """HUB_<REGLA>=1 la enciende y =0 la apaga; sin variable, o con otro valor, queda como de fábrica."""
    out = []
    for regla in avisos_hub.REGLAS:
        nombre, fabrica = f"HUB_{regla.upper()}", "0" if regla in avisos_hub.APAGADAS else "1"
        valor = entorno.get(nombre) or fabrica
        if valor not in ("0", "1"):
            log(f"{nombre} no vale (0 o 1): uso {fabrica}")
            valor = fabrica
        if valor == "0":
            out.append(regla)
    return out


def crear_avisos(publicar, entorno):
    """Los avisos de nivel y consumo, o None si no se pueden montar: las frases salen igual."""
    if avisos_hub is None:
        return None
    try:
        disco = archivo_estado(entorno)
        return avisos_hub.Avisos(publicar, os.path.dirname(os.path.abspath(disco)) if disco else None,
                                 apagadas=reglas_apagadas(entorno), log=log)
    except Exception as e:
        log(f"sin avisos de nivel y consumo: {type(e).__name__}: {e}")
        return None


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
    todo = [(s, 1) for s in SUSCRIPCIONES]

    def publicar(t, m):
        c.publish(t, m, qos=1, retain=True)
    hub = hub_publicar_en(publicar, disco=archivo_estado(entorno), repedir=lambda: c.subscribe(todo),
                          espera_buena=espera_buena(entorno), avisos=crear_avisos(publicar, entorno))
    if not hub.disco:
        log("sin STATE_DIRECTORY: no se guarda nada en disco")

    def al_conectar(cl, _u, _f, rc):
        if rc != 0:
            log(f"el broker rechazó la conexión (código {rc})")
            return
        cl.subscribe(todo)

    def al_suscribir(_cl, _u, _mid, qos):
        if any(q == 128 for q in qos):
            log("el broker negó una suscripción: revisar la ACL del usuario del hub")
        hub.al_suscribir()

    def al_mensaje(_cl, _u, m):
        try:
            hub.mensaje(m.topic, m.payload, bool(m.retain))
        except Exception as e:
            log(f"error con un mensaje: {type(e).__name__}: {e}")

    c.on_connect, c.on_subscribe, c.on_message = al_conectar, al_suscribir, al_mensaje
    c.on_disconnect = lambda *_: hub.al_desconectar()
    return c, hub


def main(entorno=os.environ):
    comprobar_textos()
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
    hub._aparte("cerrar")
    cliente.disconnect()


if __name__ == "__main__":
    main()
