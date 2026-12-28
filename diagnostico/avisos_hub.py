"""A-46 · el hub llama a las reglas de aviso y guarda su historial (FR-VIG-08, FR-VIG-11, FR-VIG-12). Corre en la Pi.

Lo usa hub_frases.py, en el mismo proceso. Aquí no hay red: recibe mensajes y relojes y llama a `publicar`. No manda
ninguna orden a la válvula ni a la bomba. **Publica, retenido y con QoS 1:**

  <base>/hub/aviso/<regla>  {"aviso", "episodio", "t", "hora_confirmada", "evidencia"}: el último aviso de ESA regla. Cada
                            regla tiene su tópico: dos avisos seguidos, o Home Assistant apagado, no se borran entre sí.
                            `episodio` (ms) es creciente y no se repite; volver a publicar el mismo no es un aviso nuevo.
  <base>/hub/vivo           {"t", "hora_confirmada", "reglas", "disco"} cada minuto. Regla: ok | falla | apagada | espera_hora.

La hora. La Pi puede arrancar sin hora y saltar después, así que cada muestra de este arranque se guarda con el reloj
monótono (`time.monotonic`, que sigue igual entre reinicios del servicio) y se pasa a epoch solo al evaluar: un salto
hacia delante o hacia atrás mueve todas las muestras juntas. «Hora confirmada» = el kernel dice que está sincronizada
(adjtimex); vale hasta el próximo salto. Sin hora confirmada:
  - no se usa lo guardado de arranques anteriores (no se sabe cuánto tiempo pasó con la Pi apagada), salvo lo que
    quedaba de un riego permitido; las reglas de duración siguen con lo recibido desde que arrancó;
  - `consumo_nocturno` espera, porque no se sabe si es de madrugada.

El historial. Medidas y estados llevan la hora de llegada a la Pi, nunca la del nodo; un evento, la de llegada menos lo que
esperó en una cola (`edad_s` o `ts`). Nada con hora futura cuenta. `nivel` y `medidor` solo valen en vivo: un retenido no
es una medida nueva. La última muestra de la casa y de la bomba se conserva siempre, por vieja que sea: solo se publican al
cambiar. Por minuto los últimos 2 días
y por hora los últimos 15, en disco cada 5 min. Lo que se perdería y no vuelve (episodios, riego permitido, casa y bomba)
se guarda en el acto, en otro archivo y ANTES de publicar: si el proceso muere en medio, al volver publica el aviso con el
mismo `episodio`. Lo que falta no se rellena.

Cada regla corre aparte: si una revienta se dice en el registro y en `hub/vivo`, y las demás y las frases siguen.
"""
import ctypes
import functools
import importlib
import json
import math
import os
import statistics
import time

REGLAS = ("nivel_atascado", "nivel_deriva", "nivel_baja_sin_causa", "consumo_nocturno")
PIDEN_HORA = ("consumo_nocturno",)
CADA_S = 60
GUARDAR_S = 300
MIN, H, DIA = 60, 3600, 86400
POR_MINUTO_S = 2 * DIA
POR_HORA_S = 15 * DIA
SALTO_S = 60                # el reloj de pared se movió contra el monótono: ya no vale la confirmación anterior
FALLAS_SEGUIDAS = 3         # una falla suelta de una regla no se da por falla en `hub/vivo`
EPISODIO_MAX = 9_999_999_000_000        # como en frases_visibilidad: lo que cabe en un ayudante de HA
FIN_S = {"nivel_atascado": DIA, "nivel_deriva": 7 * DIA, "nivel_baja_sin_causa": DIA}      # lo mínimo que dura un episodio
# De fábrica apagadas: `nivel_deriva` hasta medir el ruido del nivel (H9); las dos de consumo, hasta que esté instalado el
# paquete de Home Assistant del cierre por consumo (#285). Se encienden con una variable del servicio (hub_frases.py).
APAGADAS = ("nivel_deriva", "nivel_baja_sin_causa", "consumo_nocturno")
MEDIDAS = ("nivel_cm", "medidor_gal")
ESTADOS = {"casa_cerrada": (True, False), "bomba_permiso": ("cortada", "permitida")}
PERMISO = "consumo_permitido_hasta"
_EVENTOS = ("consumo_anormal",)


def _num(v):
    try:
        return type(v) in (int, float) and math.isfinite(v)
    except OverflowError:                       # un entero de cientos de cifras no cabe en un float
        return False


def reloj_sincronizado():
    """¿El kernel dice que la hora está sincronizada? Sirve con systemd-timesyncd y con chrony; no pide permisos."""
    try:
        r = ctypes.CDLL(None).adjtimex(ctypes.create_string_buffer(1024))       # en ceros: solo lee
    except (OSError, AttributeError):
        return False
    return 0 <= r < 5                       # 5 = TIME_ERROR (sin sincronizar); -1 = no se pudo leer


def id_arranque():
    """Cambia en cada arranque de la Pi: dice si el reloj monótono guardado sigue siendo el mismo."""
    try:
        with open("/proc/sys/kernel/random/boot_id", encoding="ascii") as f:
            return f.read().strip()
    except (OSError, ValueError):
        return ""


def cargar_reglas():
    """{regla: función(historial, ahora, estado) → (avisos, estado)}. La que no se puede cargar vale la excepción."""
    out, procs = {}, []

    def lectura(al, regla, historial, ahora, estado):
        if not procs:
            procs.append(al.cargar()[0])                 # los procedimientos se leen una sola vez
        return al.evaluar(historial, ahora, estado, procs[0], solo=regla)

    def consumo(ac, regla, historial, ahora, estado):
        return ac.evaluar(historial, ahora, estado, solo=regla)

    for modulo, funcion, suyas in (("avisos_lectura", lectura, REGLAS[:2]), ("avisos_consumo_hub", consumo, REGLAS[2:])):
        try:
            m = importlib.import_module("diagnostico." + modulo)
            out.update({r: functools.partial(funcion, m, r) for r in suyas})
        except Exception as e:
            out.update({r: e for r in suyas})
    return out


class Avisos:
    def __init__(self, publicar, carpeta=None, pared=time.time, mono=time.monotonic, hora_ok=reloj_sincronizado,
                 arranque=None, apagadas=APAGADAS, log=print, reglas=None):
        self.publicar, self.pared, self.mono, self.hora_ok, self.log = publicar, pared, mono, hora_ok, log
        self.arranque = id_arranque() if arranque is None else arranque
        self.apagadas = set(apagadas)
        self.reglas = cargar_reglas() if reglas is None else reglas
        self.f_estado = os.path.join(carpeta, "avisos_estado.json") if carpeta else None
        self.f_historial = os.path.join(carpeta, "avisos_historial.json") if carpeta else None
        self.nodos = {}
        self.fallas = {}            # (base, regla) → seguidas
        self.dicho = {}             # qué → cuándo se dijo en el registro (una vez por hora)
        self.disco_mal = set()
        self.desfase, self.confirmada = self.pared() - self.mono(), False
        self.proximo, self.guardar = -math.inf, self.mono() + GUARDAR_S
        self._abrir()
        self._reloj()

    # ------------------------------------------------------------------ hora
    def _reloj(self):
        """Epoch menos monótono, ahora. Al pasar a epoch una muestra de este arranque se le suma esto."""
        desfase = self.pared() - self.mono()
        if abs(desfase - self.desfase) > SALTO_S:
            self.log(f"la hora de la Pi saltó {round(desfase - self.desfase)} s")
            self.confirmada = False
        self.desfase = desfase
        self.confirmada = self.confirmada or bool(self.hora_ok())
        return desfase

    def _cuando(self, dato, atrasado):
        """Cuándo pasó un evento, en reloj monótono; nunca en el futuro. `atrasado`: de la cola del broker o retenido, así que se mira su `ts`."""
        ahora, desfase = self.mono(), self._reloj()
        edad, ts = dato.get("edad_s"), dato.get("ts")
        if atrasado and self.confirmada and _num(ts) and 0 <= ahora + desfase - ts <= POR_HORA_S:
            return ts - desfase
        return ahora - edad if _num(edad) and 0 <= edad <= POR_HORA_S else ahora

    # ------------------------------------------------------------------ mensajes
    def _nodo(self, base):
        return self.nodos.setdefault(base, {"viejas": [], "propias": [], "episodios": {}, "numero": {}, "ultimos": {},
                                            "permiso": None, "ts_estado": {}})

    def mensaje(self, base, tema, dato, retenido=False, arrancando=False):
        """Un mensaje ya leído. `arrancando`: el hub todavía junta retenidos y la cola que le guardó el broker."""
        if tema.startswith("hub/aviso/"):
            if arrancando:
                self._sembrar(base, tema[len("hub/aviso/"):], dato)
            return
        n = self._nodo(base)
        atrasado = retenido or arrancando
        if tema in ("nivel", "medidor"):
            if retenido:
                return                                   # no es una medida nueva; la próxima llega en 60 s
            if tema == "medidor":
                senal, v = "medidor_gal", dato.get("total_gal")
            else:
                senal, v = "nivel_cm", dato.get("v") if dato.get("valido") is True and dato.get("u", "cm") == "cm" else None
            if _num(v):
                n["propias"].append((self.mono(), senal, float(v)))
        elif tema == "config/state":
            self._estado(n, "casa_cerrada", dato.get("casa_cerrada"), dato, retenido)
        elif tema == "bomba/state":
            self._estado(n, "bomba_permiso", dato.get("permiso"), dato, retenido)
        elif tema == "evento" and dato.get("tipo") == "consumo_permitido":
            minutos = dato.get("hasta_min")
            if _num(minutos) and 0 <= minutos <= 3 * DIA / MIN:      # los mismos límites que muestra_consumo_permitido
                m = self._cuando(dato, atrasado)
                n["propias"].append((m, PERMISO, m + minutos * MIN))
                self._guardar_estado()
        elif tema == "evento" and dato.get("tipo") in _EVENTOS:
            n["propias"].append((self._cuando(dato, atrasado), "evento", dato["tipo"]))
            self._guardar_estado()

    def _estado(self, n, senal, valor, dato, retenido):
        if not (isinstance(valor, (bool, str)) and valor in ESTADOS[senal]):
            return
        self._reloj()
        previo = next((x for x in reversed(n["propias"]) if x[1] == senal), None)
        ts, visto = dato.get("ts"), n["ts_estado"].get(senal)
        if previo is not None:
            # se compara con la hora que traía el estado ya visto, no con la de su llegada: lo de la cola llega tarde
            if (retenido and previo[2] != valor and self.confirmada and _num(ts) and _num(visto)
                    and ts < visto - SALTO_S and visto <= self.mono() + self.desfase + SALTO_S):
                return                                   # el broker volvió con un retenido más viejo que lo ya visto
        if _num(ts):
            n["ts_estado"][senal] = ts
        else:
            n["ts_estado"].pop(senal, None)
        if previo is not None and previo[2] == valor:
            return
        n["propias"].append((self.mono(), senal, valor))
        self._guardar_estado()

    def _sembrar(self, base, regla, dato):
        """Su propio aviso retenido: si el disco se perdió o se quedó atrás, el número sigue creciendo."""
        e = dato.get("episodio")
        # un retenido anidado sin fin no se podría volver a escribir en JSON y dejaría mudas las reglas
        dato = {k: v for k, v in dato.items() if _poco_hondo(v)}
        if regla in REGLAS and type(e) is int and 0 < e < EPISODIO_MAX:
            n = self._nodo(base)
            if e > n["numero"].get(regla, 0):
                n["numero"][regla], n["ultimos"][regla] = e, dato
            if n["episodios"].get(regla) is None and self.confirmada and _num(dato.get("t")):
                # el disco perdió el episodio: si el aviso es más nuevo que lo que tarda en terminar uno, sigue abierto
                if regla == "consumo_nocturno":
                    noche = _dic(dato.get("evidencia")).get("noche")
                    n["episodios"][regla] = {"noche": noche if isinstance(noche, str) else None}
                elif 0 <= self.pared() - dato["t"] < FIN_S[regla]:
                    n["episodios"][regla] = {"activo": True, "libre_desde": None, "avisado": dato["t"] - self.desfase}
                    if dato.get("hora_confirmada") is True:
                        n["episodios"][regla]["avisado_real"] = dato["t"]

    def olvidar(self, base):
        if self.nodos.pop(base, None) is not None:
            self._guardar_estado()
            self._guardar_historial()

    # ------------------------------------------------------------------ cada minuto
    def reconectar(self):
        """El broker pudo perder los retenidos: salen otra vez con el mismo `episodio`."""
        for base, n in self.nodos.items():
            for regla, dato in n["ultimos"].items():
                self.publicar(f"{base}/hub/aviso/{regla}", json.dumps(dato))

    def tic(self, conectado=True):
        if self.mono() < self.proximo:
            return
        self.proximo = self.mono() + CADA_S
        self._reloj()
        nuevos, cambio = [], False
        ahora = self.mono() + self.desfase
        for base, n in self.nodos.items():
            historial = self.historial(n, ahora)
            for regla in REGLAS:
                if self._toca(regla) != "ok":
                    continue
                try:
                    avisos, distinto = self._evaluar(n, regla, historial, ahora)
                    self.fallas.pop((base, regla), None)
                except Exception as e:
                    self.fallas[(base, regla)] = self.fallas.get((base, regla), 0) + 1
                    self._decir(f"{base}: la regla {regla} falló: {type(e).__name__}: {e}", (base, regla))
                    continue
                cambio = cambio or distinto
                nuevos += [(f"{base}/hub/aviso/{regla}", a) for a in avisos]
        if cambio:
            self._guardar_estado()                       # antes de publicar: un corte aquí no lo pierde ni lo repite
        for topico, dato in nuevos:
            self.log(f"{topico}: aviso nuevo, episodio {dato['episodio']}")
            if conectado:                                # sin conexión sale en `reconectar`
                self.publicar(topico, json.dumps(dato))
        if self.mono() >= self.guardar:
            self.guardar = self.mono() + GUARDAR_S
            self.compactar()
            self._guardar_historial()
            self._guardar_estado()
        if conectado:
            for base in self.nodos:
                self.publicar(f"{base}/hub/vivo", json.dumps({
                    "t": int(self.pared()), "hora_confirmada": self.confirmada,
                    "reglas": {r: self._como_va(base, r) for r in REGLAS}, "disco": "falla" if self.disco_mal else "ok"}))

    def _toca(self, regla):
        if regla in self.apagadas:
            return "apagada"
        return "espera_hora" if regla in PIDEN_HORA and not self.confirmada else "ok"

    def _como_va(self, base, regla):
        como = self._toca(regla)
        return "falla" if como == "ok" and self.fallas.get((base, regla), 0) >= FALLAS_SEGUIDAS else como

    def historial(self, n, ahora):
        """Lo que se sabe hasta `ahora` (epoch), como lo piden las reglas."""
        d = self.desfase
        filas = list(n["viejas"]) if self.confirmada else []
        propias = n["propias"] + ([n["permiso"]] if n["permiso"] and not self.confirmada else [])
        filas += [(m + d, s, v + d if s == PERMISO else v) for m, s, v in propias]
        return [{"t": t, "senal": s, "valor": v} for t, s, v in filas if t <= ahora]

    def _evaluar(self, n, regla, historial, ahora):
        """([aviso listo para publicar], ¿cambió algo que guardar?)"""
        f = self.reglas[regla]
        if isinstance(f, Exception):
            raise f
        d = self.desfase
        antes = n["episodios"].get(regla)
        entra = _mover(antes, d)
        if entra and self.confirmada and _num(entra.get("avisado_real")):
            # el recordatorio cuenta también el tiempo que la Pi estuvo apagada: la hora de verdad del último aviso
            entra = {**entra, "avisado": entra["avisado_real"]}
        avisos, estado = f(historial, ahora, {regla: entra} if antes else {})
        n["episodios"][regla] = ep = _mover(estado[regla], -d)
        if avisos and "avisado" in ep:
            if self.confirmada:
                ep["avisado_real"] = int(ahora)
            else:
                ep.pop("avisado_real", None)
        listos = []
        for a in avisos:
            ultimo = n["numero"].get(regla, 0)
            numero = max(int(ahora * 1000), ultimo + 1)
            dato = {"aviso": regla, "episodio": numero, "t": int(ahora), "hora_confirmada": self.confirmada,
                    "evidencia": a["evidencia"]}
            n["numero"][regla], n["ultimos"][regla] = numero, dato
            listos.append(dato)
        return listos, bool(listos) or _sin_reloj(antes) != _sin_reloj(ep)

    def compactar(self):
        ahora = self.mono()
        for n in self.nodos.values():
            n["propias"] = _compactar(n["propias"], ahora)
            if self.confirmada:                          # sin hora no se sabe qué edad tienen
                n["permiso"] = None
                n["viejas"] = _compactar([x for x in n["viejas"] if x[0] <= ahora + self.desfase + SALTO_S],
                                         ahora + self.desfase)

    # ------------------------------------------------------------------ registro y disco
    def _decir(self, texto, clave):
        if self.mono() - self.dicho.get(clave, -math.inf) >= H:
            self.dicho[clave] = self.mono()
            self.log(texto)

    def cerrar(self):
        self._guardar_historial()
        self._guardar_estado()

    def _guardar_estado(self):
        self._escribir(self.f_estado, {b: {
            **{k: n[k] for k in ("episodios", "numero", "ultimos", "permiso", "ts_estado")},
            **{k: [x for x in n[k] if x[1] not in MEDIDAS] for k in ("viejas", "propias")}} for b, n in self.nodos.items()})

    def _guardar_historial(self):
        self._escribir(self.f_historial, {b: {k: n[k] for k in ("viejas", "propias")} for b, n in self.nodos.items()})

    def _escribir(self, ruta, nodos):
        if not ruta:
            return
        todo = {"arranque": self.arranque, "mono": self.mono(), "desfase": self.pared() - self.mono(),
                "confirmada": self.confirmada, "nodos": nodos}
        try:
            with open(ruta + ".tmp", "w", encoding="utf-8") as f:
                json.dump(todo, f, separators=(",", ":"))
                f.flush()
                os.fsync(f.fileno())
            os.replace(ruta + ".tmp", ruta)
            self.disco_mal.discard(ruta)
        except (OSError, ValueError, TypeError) as e:    # disco lleno o de solo lectura: los avisos siguen
            self.disco_mal.add(ruta)
            self._decir(f"no pude guardar {os.path.basename(ruta)}: {type(e).__name__}", ruta)

    def _abrir(self):
        for ruta in (self.f_historial, self.f_estado):
            if not ruta:
                continue
            try:
                with open(ruta, encoding="utf-8") as f:
                    d = json.load(f)
                if not (isinstance(d["arranque"], str) and _num(d["mono"]) and _num(d["desfase"])):
                    raise ValueError
                nodos = {b: x for b, x in d["nodos"].items() if isinstance(x, dict)}
            except FileNotFoundError:
                continue
            except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError) as e:
                self.log(f"{os.path.basename(ruta)} está dañado ({type(e).__name__}): empiezo sin él")
                continue
            mismo = bool(self.arranque) and d["arranque"] == self.arranque and d["mono"] <= self.mono()
            if mismo and d.get("confirmada") is True and abs(d["desfase"] - self.desfase) <= SALTO_S:
                self.confirmada = True
            for base, x in nodos.items():
                self._traer(self._nodo(base), x, d, mismo)

    def _traer(self, n, x, d, mismo):
        """Suma lo guardado, fila por fila (una dañada se salta), pasado a los relojes de este arranque."""
        viejas = _filas(x.get("viejas"))
        propias = [f for f in _filas(x.get("propias")) if f[0] <= d["mono"]]       # nada de después de guardar
        permiso = (_filas([x.get("permiso")]) or [None])[0]
        if not mismo:
            fines = [v - d["mono"] for _, s, v in propias + ([permiso] if permiso else []) if s == PERMISO]
            fines += [v - d["mono"] - d["desfase"] for _, s, v in viejas if s == PERMISO and d.get("confirmada") is True]
            queda = max(fines, default=0)                # lo que faltaba de un riego; con la hora confirmada no se usa
            permiso = (self.mono(), PERMISO, self.mono() + queda) if queda > 0 else None
            if d.get("confirmada") is True:
                viejas += [(m + d["desfase"], s, v + d["desfase"] if s == PERMISO else v) for m, s, v in propias]
            propias = []                                 # con una hora que nunca se confirmó no se sabe de cuándo son
        n["viejas"] = sorted({*n["viejas"], *viejas}, key=lambda f: f[0])
        n["propias"] = sorted({*n["propias"], *propias}, key=lambda f: f[0])
        if permiso and (n["permiso"] is None or permiso[2] > n["permiso"][2]):
            n["permiso"] = permiso
        for senal, ts in _dic(x.get("ts_estado")).items():
            if senal in ESTADOS and _num(ts):
                n["ts_estado"][senal] = ts
        for regla in REGLAS:
            ep = _dic(x.get("episodios")).get(regla)
            if _ep_vale(regla, ep):
                # lo que la condición llevaba faltando se conserva; el tiempo apagado no se cuenta: nadie miraba
                n["episodios"][regla] = ep if mismo else _mover(ep, self.mono() - d["mono"])
            numero, ultimo = _dic(x.get("numero")).get(regla), _dic(x.get("ultimos")).get(regla)
            if type(numero) is int and 0 < numero < EPISODIO_MAX:
                n["numero"][regla] = numero
                if isinstance(ultimo, dict) and ultimo.get("episodio") == numero:
                    n["ultimos"][regla] = ultimo


def _dic(x):
    return x if isinstance(x, dict) else {}


def _poco_hondo(x, queda=6):
    if isinstance(x, dict):
        x = x.values()
    elif not isinstance(x, list):
        return True
    return queda > 0 and all(_poco_hondo(v, queda - 1) for v in x)


_HORAS = ("libre_desde", "avisado")     # las horas guardadas en un episodio


def _mover(ep, segundos):
    """El episodio con sus horas en otro reloj."""
    if not ep:
        return ep
    return {**ep, **{k: ep[k] + segundos for k in _HORAS if ep.get(k) is not None}}


def _sin_reloj(ep):
    """Para saber si cambió: ir y volver de un reloj a otro mueve `libre_desde` unas millonésimas."""
    return {k: v is not None if k in _HORAS else v for k, v in ep.items()} if ep else None


def _ep_vale(regla, ep):
    if not isinstance(ep, dict):
        return False
    if regla == "consumo_nocturno":
        return "noche" in ep and (ep["noche"] is None or isinstance(ep["noche"], str))
    return ({"activo", "libre_desde"} <= set(ep) and isinstance(ep["activo"], bool)
            and all(ep.get(k) is None or _num(ep[k]) for k in (*_HORAS, "avisado_real")))


def _filas(lista):
    out = []
    for x in lista if isinstance(lista, list) else []:
        if not (isinstance(x, list) and len(x) == 3 and _num(x[0]) and isinstance(x[1], str)):
            continue
        t, s, v = x
        if (_num(v) if s in MEDIDAS or s == PERMISO else isinstance(v, (bool, str)) and v in ESTADOS.get(s, _EVENTOS)
                if s in ESTADOS or s == "evento" else False):
            out.append((t, s, v))
    return out


def _compactar(filas, ahora):
    """Por minuto hasta 2 días (la mediana del nivel, la última del medidor) y por hora hasta 15 (la última del nivel y la
    del medidor de ese momento). De la casa y la bomba, los cambios y el valor con que empieza la ventana."""
    filas = sorted(filas, key=lambda f: f[0])
    out, minutos, horas, ultimo = [], {}, {}, {}
    for f in filas:
        t, s, v = f
        if s in MEDIDAS:
            if ahora - t > POR_HORA_S:
                continue
            hora, minuto = t // H, t // MIN
            if (hora + 1) * H <= ahora - POR_MINUTO_S:
                horas.setdefault(hora, []).append(f)
            elif (minuto + 1) * MIN <= ahora - MIN:
                minutos.setdefault((s, minuto), []).append(f)
            else:
                out.append(f)
        elif s in ESTADOS:
            if s in ultimo and ultimo[s][2] == v:
                continue
            if s in ultimo and ahora - t > POR_HORA_S:
                out.remove(ultimo[s])                    # ya hay otro más nuevo que cubre el inicio de la ventana
            ultimo[s] = f
            out.append(f)
        elif ahora - t <= (POR_HORA_S if s == PERMISO else POR_MINUTO_S):
            out.append(f)
    for (s, _), g in minutos.items():
        out.append((g[-1][0], s, statistics.median(x[2] for x in g) if s == "nivel_cm" else g[-1][2]))
    for g in horas.values():
        nivel = next((x for x in reversed(g) if x[1] == "nivel_cm"), None)
        med = [x for x in g if x[1] == "medidor_gal"]
        a_la_par = [x for x in med if nivel is None or x[0] <= nivel[0]] or med[:1]
        out += [x for x in (nivel, a_la_par[-1] if a_la_par else None) if x]
    return sorted(out, key=lambda f: f[0])
