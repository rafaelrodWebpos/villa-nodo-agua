#!/usr/bin/env python3
"""A-41 · candados de las pruebas físicas: pasos claros, no repetir sin motivo y banco restaurado.

Sirve a cualquier nodo sin copiar este archivo: `--raiz <repo del nodo>`. Cada repo pone solo sus datos en
testing/pruebas-fisicas/: config.json y una ficha <ID del plan>.yaml por prueba (formato: LEEME.md de esa carpeta).

  candados.py comprobar                 CI: fichas, pasos viejos y lanzadores
  candados.py viejos                    lista los pasos viejos bloqueados
  candados.py repetir <ID>              dice si hace falta (0 = sí · 4 = no hace falta · 5 = no se sabe)
  candados.py abrir <ID>                comprueba todo y abre la ventana de Ubuntu
  candados.py correr <ID>               lo que corre dentro de la ventana
      --pedida-por-propietario "motivo" repetición pedida por el propietario: se permite y queda anotada
  candados.py restaurar                 termina de restaurar lo que dejó una prueba cortada
  candados.py estado                    dice si el banco quedó restaurado
Para los lanzadores (scripts/bench/*.sh):
  candados.py candado <lanzador> [caso]             imprime el archivo del candado que toca, o se niega
  candados.py envolver <lanzador> [caso] -- orden…  corre la orden; si muere o sale mal, el banco queda «sin restaurar»

Códigos: 0 bien · 1 falla · 2 no se pudo medir o no se lanza · 3 el banco no quedó restaurado · 4 y 5 ver `repetir`."""
import argparse
import ast
import datetime
import fcntl
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import threading
import time

VERBOS = ("saca", "mete", "pulsa", "gira", "abre", "cierra", "enciende", "apaga", "mira")
CAMPOS_PASO = {"id", "verbo", "que", "pieza", "posicion", "debes_ver", "comprobar", "deshacer", "sin_deshacer", "deshace"}
CAMPOS_DESHACER = {"verbo", "que", "pieza", "posicion", "debes_ver"}
CAMPOS_PROGRAMA = {"programa", "espera", "puede_fallar"}
CAMPOS_FICHA = {"id", "titulo", "regla", "descripcion", "codigo", "piezas", "secuencia", "restaurar", "comprobar", "prueba", "ultima_pasada"}
OBLIGATORIOS = CAMPOS_FICHA - {"restaurar", "comprobar", "prueba", "ultima_pasada"}
LISTO = "LISTO-PARA-LAS-MANOS"          # lo imprime un programa de fondo cuando ya se puede hacer el paso siguiente
LISTO_TOPE_S = 900
ANTES_TOPE_S, ANTES_CADA_S = 600, 15        # cuánto se espera a que el banco quede libre, y cada cuánto se mira
# La estructura ya obliga a una acción por paso; esto caza lo que se cuele en el texto
DOS_COSAS = re.compile(r"\bmientras\b|sin soltar|\bmant[eé]n|\bsujeta|\bsost[eé]n|a la vez|al mismo tiempo|\bluego\b|\bdespu[eé]s\b|;|"
                       r"\b[ye],? (sin |se )?(saca|mete|pulsa|gira|abre|cierra|enciende|apaga|mira|quita|pon|conecta|"
                       r"desconecta|suelta|espera|vuelve)\b", re.I)
CON_TOPE = re.compile(r"\b\d+ ?(s|seg|segundos?|min|minutos?)\b", re.I)
VEDADO = re.compile(r"\bUSB\b|\bfotos?\b", re.I)
LLAMADAS_A_MANO = {"input", "human_interaction", "operador", "_operador", "_confirmar"}
INTENTOS_PASO = 2           # regla 4.11: una corrección; a la segunda se para


class Cortado(Exception):
    pass


class NoCoincide(Exception):
    """En un paso «mira» no se vio lo que la ficha dice: se para antes de mover nada más."""


class Error(Exception):
    pass


class Ocupado(Exception):
    pass


def ahora():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def hora_visible():
    rd = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-4)))     # RD: UTC−4 todo el año
    return rd.strftime("%I:%M %p").lstrip("0").replace("AM", "a. m.").replace("PM", "p. m.")


# ------------------------------------------------------------------ datos del repo del nodo
class Repo:
    def __init__(self, raiz):
        self.raiz = pathlib.Path(raiz).resolve()
        self.dir = self.raiz / "testing/pruebas-fisicas"
        try:
            self.config = json.loads((self.dir / "config.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise Error(f"no se pudo leer testing/pruebas-fisicas/config.json: {e}")
        self.historial = self.raiz / "test-results/fisicas"

    def yaml(self, ruta):
        import yaml             # solo hace falta para las fichas y el plan
        with open(ruta, encoding="utf-8") as f:
            return yaml.safe_load(f)

    def prueba_del_plan(self, id_):
        plan = self.yaml(self.raiz / self.config.get("plan", "testing/test-plan.yaml"))
        return next((t for t in plan["tests"] if t["id"] == id_), None)

    def ficha(self, id_):
        ruta = self.dir / f"{id_}.yaml"
        if not re.fullmatch(r"[A-Za-z0-9.-]+", id_) or not ruta.is_file():
            raise Error(f"no hay ficha de {id_}: sin sus pasos escritos en testing/pruebas-fisicas/ no se abre la ventana")
        f = self.yaml(ruta)
        malos = revisar_ficha(self, f, ruta.stem)
        if malos:
            raise Error(f"la ficha de {id_} no cumple:\n  - " + "\n  - ".join(malos))
        return f

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.raiz), *a], capture_output=True, text=True)

    def commit(self):
        return self.git("rev-parse", "HEAD").stdout.strip()


# ------------------------------------------------------------------ 1 · pasos claros
def _texto(x, minimo):
    return isinstance(x, str) and len(x.strip()) >= minimo


def revisar_paso(repo, p, donde, deshacer=False):
    if not isinstance(p, dict):
        return [f"{donde}: el paso no tiene campos"]
    malos = []
    campos = CAMPOS_DESHACER if deshacer else CAMPOS_PASO
    for k in sorted(set(p) - campos):
        malos.append(f"{donde}: campo «{k}» no admitido" + (" (el Enter no lleva tope)" if "tope" in k or "tiempo" in k else ""))
    if p.get("verbo") not in VERBOS:
        malos.append(f"{donde}: «verbo» debe ser uno solo de: {', '.join(VERBOS)}")
    for k, m, que in (("que", 5, "qué se mueve"), ("posicion", 10, "la posición exacta"), ("debes_ver", 8, "el «Debes ver»")):
        if not _texto(p.get(k), m):
            malos.append(f"{donde}: falta «{k}» ({que})")
            continue
        if DOS_COSAS.search(p[k]) and k != "debes_ver":
            malos.append(f"{donde}: «{k}» pide más de una cosa o mantener algo: «{DOS_COSAS.search(p[k])[0]}»")
        if CON_TOPE.search(p[k]) and k != "debes_ver":
            malos.append(f"{donde}: «{k}» pone un tiempo: «{CON_TOPE.search(p[k])[0]}»")
    if isinstance(p.get("que"), str) and VEDADO.search(p["que"]):
        malos.append(f"{donde}: no se pide mover un USB ni una foto")
    if p.get("pieza") not in repo.config["piezas"]:
        malos.append(f"{donde}: «pieza» debe ser una etiqueta de config.json: {', '.join(repo.config['piezas'])}")
    if deshacer:
        return malos
    if not _texto(p.get("id"), 1):
        malos.append(f"{donde}: falta «id»")
    if p.get("verbo") != "mira" and len({"deshacer", "sin_deshacer", "deshace"} & set(p)) != 1:
        malos.append(f"{donde}: pon «deshacer» (el paso contrario), «deshace» (el id del paso anterior que este devuelve) o "
                     "«sin_deshacer» (por qué no hace falta), uno solo")
    if "deshacer" in p:
        malos += revisar_paso(repo, p["deshacer"], f"{donde}, deshacer", True)
    if "sin_deshacer" in p and not _texto(p["sin_deshacer"], 10):
        malos.append(f"{donde}: «sin_deshacer» necesita el motivo")
    if "comprobar" in p:
        malos += revisar_programa(repo, p["comprobar"], f"{donde}, comprobar")
    return malos


def revisar_programa(repo, p, donde):
    if not isinstance(p, dict) or not isinstance(p.get("programa"), list) or not p["programa"] \
            or not all(isinstance(x, str) for x in p["programa"]):
        return [f"{donde}: «programa» debe ser una lista de textos"]
    malos = [f"{donde}: campo «{k}» no admitido" for k in sorted(set(p) - CAMPOS_PROGRAMA)]
    a = p["programa"]
    guion = a[1] if a[0] == "python3" and len(a) > 1 else a[0]
    if not (repo.raiz / guion).is_file():
        malos.append(f"{donde}: no existe {guion}")
    elif viejo(repo, guion, a[1:]):
        malos.append(f"{donde}: usa pasos viejos bloqueados: {viejo(repo, guion, a[1:])}")
    try:
        re.compile(p.get("espera", ""))
    except re.error as e:
        malos.append(f"{donde}: «espera» no es una expresión válida: {e}")
    return malos


def revisar_ficha(repo, f, nombre):
    if not isinstance(f, dict):
        return ["la ficha está vacía"]
    malos = [f"falta «{k}»" for k in sorted(OBLIGATORIOS - set(f))] + [f"campo «{k}» no admitido" for k in sorted(set(f) - CAMPOS_FICHA)]
    if malos:
        return malos
    if f["id"] != nombre:
        malos.append(f"el id «{f['id']}» no es el nombre del archivo")
    t = repo.prueba_del_plan(f.get("prueba", f["id"]))
    if not t:
        malos.append(f"{f.get('prueba', f['id'])} no está en el plan de pruebas")
    elif t.get("nivel") not in ("critico", "importante"):
        malos.append("una prueba CONFORT no usa el banco (regla 4.12)")
    if "prueba" in f and not str(f["id"]).startswith(f"{f['prueba']}."):
        malos.append("el id de una parte de una prueba es «<ID del plan>.<parte>»")
    u = f.get("ultima_pasada")
    if u is not None and not (isinstance(u, dict) and set(u) == {"commit", "fecha", "fuente"} and all(_texto(v, 7) for v in u.values())
                              and (repo.raiz / u["fuente"]).is_file()):
        malos.append("«ultima_pasada» lleva commit (el del firmware), fecha y fuente (un archivo de evidencia que exista), entre comillas")
    if str(f["regla"]) not in ("4.1", "4.11"):
        malos.append("«regla» debe ser 4.1 o 4.11")
    if not isinstance(f["descripcion"], list) or not f["descripcion"] or not all(_texto(x, 10) for x in f["descripcion"]):
        malos.append("«descripcion» debe ser una lista de frases")
    if not isinstance(f["codigo"], list) or not f["codigo"]:
        malos.append("«codigo» debe listar los archivos del nodo que la prueba comprueba")
    else:
        malos += [f"«codigo»: no existe {c}" for c in f["codigo"] if not (repo.raiz / str(c)).exists()]
    if not isinstance(f["piezas"], list) or not f["piezas"]:
        malos.append("«piezas» debe listar las piezas que la prueba comprueba")
    else:
        malos += [f"«piezas»: {p} no está en config.json" for p in f["piezas"] if p not in repo.config["piezas"]]
    sec = f["secuencia"]
    if not isinstance(sec, list) or not sec:
        return malos + ["«secuencia» está vacía"]
    ids, firmware, fondo = [], 0, False
    for i, x in enumerate(sec, 1):
        donde = f"secuencia {i}"
        if not isinstance(x, dict):
            malos.append(f"{donde}: no se entiende")
        elif "paso" in x:
            if set(x) != {"paso"}:
                malos.append(f"{donde}: un paso va solo")
            if not firmware:
                malos.append(f"{donde}: la versión del firmware se lee antes del primer paso ({{firmware: true}})")
            malos += revisar_paso(repo, x["paso"], donde)
            p = x["paso"] if isinstance(x["paso"], dict) else {}
            if "deshace" in p and p["deshace"] not in ids:
                malos.append(f"{donde}: «deshace» debe ser el id de un paso anterior")
            if fondo and "comprobar" in p:
                malos.append(f"{donde}: con un programa de fondo no hay «comprobar»: el paso lo detecta ese programa")
            ids.append(p.get("id"))
        elif "fin_fondo" in x:
            tope = x["fin_fondo"].get("tope_min") if isinstance(x["fin_fondo"], dict) and set(x) == {"fin_fondo"} else None
            if not fondo:
                malos.append(f"{donde}: «fin_fondo» sin un «fondo» antes")
            if isinstance(tope, bool) or not isinstance(tope, int) or not 1 <= tope <= 120:
                malos.append(f"{donde}: «fin_fondo» lleva «tope_min» (minutos que se espera al programa, ya sin manos)")
            fondo = False
        elif fondo:
            malos.append(f"{donde}: con un programa de fondo solo van pasos hasta «fin_fondo»")
        elif "fondo" in x:
            malos += revisar_programa(repo, x["fondo"], donde) if set(x) == {"fondo"} else [f"{donde}: «fondo» va solo"]
            fondo = True
        elif x == {"firmware": True}:
            firmware += 1
        elif "programa" in x:
            malos += revisar_programa(repo, x, donde)
        else:
            malos.append(f"{donde}: debe ser «paso», «programa», «fondo», «fin_fondo» o «firmware: true»")
    if fondo:
        malos.append("falta «fin_fondo»")
    if firmware != 1:
        malos.append("la secuencia debe leer el firmware del nodo una vez: {firmware: true}")
    if len(ids) != len(set(ids)):
        malos.append("hay dos pasos con el mismo id")
    for k in ("restaurar", "comprobar"):
        if not isinstance(f.get(k, []), list):
            malos.append(f"«{k}» debe ser una lista")
            continue
        for i, x in enumerate(f.get(k, []), 1):
            malos += revisar_programa(repo, x, f"{k} {i}")
    return malos


# ------------------------------------------------------------------ pasos viejos
def viejo(repo, archivo, casos=()):
    """Motivo si ese lanzador (con ese caso) o esa función de prueba está en la lista de viejos; None si no."""
    for v in repo.config["viejos"]:
        if archivo == v.get("lanzador") and ("*" in v["casos"] or set(v["casos"]) & set(casos)):
            return v["falta"]
        if archivo == v["archivo"] and set(v["pruebas"]) & set(casos):
            return v["falta"]
    return None


def funciones_a_mano(ruta):
    """Funciones de un .py que piden manos, directa o indirectamente (solo dentro del mismo archivo)."""
    arbol = ast.parse(pathlib.Path(ruta).read_text(encoding="utf-8"))
    llama = {}
    for n in ast.walk(arbol):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            nombres = {(c.func.id if isinstance(c.func, ast.Name) else getattr(c.func, "attr", "")) for c in ast.walk(n) if isinstance(c, ast.Call)}
            llama.setdefault(n.name, set()).update(nombres)
    a_mano = {f for f, c in llama.items() if c & LLAMADAS_A_MANO}
    while True:
        mas = {f for f, c in llama.items() if c & a_mano} - a_mano
        if not mas:
            break
        a_mano |= mas
    sueltas = [c for n in arbol.body if not isinstance(n, (ast.FunctionDef, ast.ClassDef)) for c in ast.walk(n)
               if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in LLAMADAS_A_MANO]
    return a_mano | ({"<módulo>"} if sueltas else set())


def revisar_viejos(repo):
    """Todo código del banco que pida manos debe estar en la lista: así nadie agrega pasos sueltos nuevos."""
    malos, listados = [], {}
    for v in repo.config["viejos"]:
        listados.setdefault(v["archivo"], set()).update(v["pruebas"])
        if not (repo.raiz / v["archivo"]).is_file():
            malos.append(f"viejos: no existe {v['archivo']}; quítalo de config.json")
    for d in ("scripts/bench", "tests/bench"):
        for r in sorted((repo.raiz / d).glob("*.py")):
            rel = r.relative_to(repo.raiz).as_posix()
            if r.name == "candados.py":
                continue
            faltan = funciones_a_mano(r) - listados.get(rel, set())
            if faltan:
                malos.append(f"{rel}: pide manos fuera de una ficha: {', '.join(sorted(faltan))}")
        for r in sorted((repo.raiz / d).glob("*.sh")):
            rel, t = r.relative_to(repo.raiz).as_posix(), r.read_text(encoding="utf-8")
            if re.search(r"^[^#\n]*\bread\b[^\n]*-[a-z]*p\b", t, re.M):
                malos.append(f"{rel}: espera una respuesta fuera de una ficha (read -p)")
            exento = repo.config.get("lanzadores_exentos", {}).get(rel)
            if "candados.py" not in t and not exento:
                malos.append(f"{rel}: no pasa por candados.py (y no está en lanzadores_exentos con su motivo)")
    return malos


# ------------------------------------------------------------------ 2 · no repetir
def leer_historial(repo, id_):
    """Un archivo por corrida (en orden de fecha): así una corrida nueva no deja el árbol de git con cambios."""
    out = []
    for r in sorted(repo.historial.glob(f"*_{id_}.json")):
        try:
            d = json.loads(r.read_text(encoding="utf-8"))
            if d["id"] == id_:
                out.append(d)
        except (OSError, ValueError, KeyError, TypeError):
            raise Error(f"el registro {r.name} no se entiende")
    return out


def cambio_codigo(repo, desde, codigo, hasta=None):
    """True/False si ese código cambió entre `desde` y `hasta` (None = el árbol de trabajo); None si no se puede saber."""
    for c in (desde, hasta):
        if c is not None and (not re.fullmatch(r"[0-9a-f]{7,40}", str(c)) or repo.git("cat-file", "-e", f"{c}^{{commit}}").returncode):
            return None
    r = repo.git("diff", "--quiet", str(desde), *([str(hasta)] if hasta else []), "--", *codigo)
    if r.returncode not in (0, 1):
        return None
    nuevos = "" if hasta else repo.git("ls-files", "--others", "--exclude-standard", "--", *codigo).stdout
    return r.returncode == 1 or bool(nuevos.strip())


def decidir(repo, ficha, firmware=None):
    """(«abrir» | «no_hace_falta» | «no_se», motivo). `firmware`: commit que trae el nodo, si ya se leyó."""
    id_ = ficha["id"]
    try:
        hist = [h for h in leer_historial(repo, id_) if h.get("resultado") in ("PASA", "FALLA")]
    except Error as e:
        return "no_se", str(e)
    if hist:
        u = hist[-1]
        if u["resultado"] == "FALLA":
            return "abrir", "la última vez falló"
        commit, fecha, fuente = u.get("commit_firmware") or u.get("commit"), str(u.get("hora", ""))[:10], "historial"
    else:
        t, u = repo.prueba_del_plan(ficha.get("prueba", id_)), ficha.get("ultima_pasada")
        if u:
            commit, fecha, fuente = u["commit"], u["fecha"], u["fuente"]
        elif "prueba" in ficha:                 # el estado del plan es el de la prueba entera, no el de esta parte
            return "abrir", "no consta que esta parte haya pasado"
        elif t.get("status") != "successful":
            return "abrir", f"el plan dice «{t.get('status')}»"
        else:
            commit, fecha, fuente = t.get("commit"), str(t.get("date") or ""), "plan"
    pasada = f"ya pasó el {fecha or '¿fecha?'} con el commit {str(commit)[:7]} ({fuente})"
    c = cambio_codigo(repo, commit, ficha["codigo"], firmware)
    if c:
        return "abrir", f"{pasada}, y desde entonces cambió su código"
    dudas = [] if c is False else ["no se puede comparar el código con aquel commit"]
    for p in ficha["piezas"]:
        desde = repo.config["piezas"][p].get("desde")
        if not desde or not fecha or desde == fecha:
            dudas.append(f"no consta si la pieza {p} es la misma")
        elif desde > fecha:
            return "abrir", f"{pasada}, y la pieza {p} se cambió el {desde}"
    if dudas:
        return "no_se", f"{pasada}, pero " + "; ".join(dudas)
    return "no_hace_falta", f"{pasada}, y no cambiaron su código ni sus piezas"


# ------------------------------------------------------------------ 3 · banco restaurado
class Estado:
    """Un solo estado por banco, junto al candado que comparten todas las sesiones y todos los nodos."""

    def __init__(self):
        base = pathlib.Path(os.environ["HOME"]) / "villa"
        base.mkdir(parents=True, exist_ok=True)
        self.ruta = base / "banco-restauracion.json"
        self.candado = base / "banco.lock"
        self.candado_corrida = base / "banco-corrida.lock"

    def leer(self):
        try:
            d = json.loads(self.ruta.read_text(encoding="utf-8"))
            if d["estado"] not in ("en_curso", "sin_restaurar", "restaurado"):
                raise ValueError(d["estado"])
            return d
        except FileNotFoundError:
            return {"estado": "restaurado", "prueba": None}
        except (OSError, ValueError, KeyError, TypeError):
            return {"estado": "sin_restaurar", "prueba": "?", "motivo": "el archivo de estado del banco no se entiende"}

    def escribir(self, d):
        d["hora"] = ahora()
        tmp = self.ruta.with_suffix(f".{os.getpid()}.tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.ruta)

    def impedimento(self):
        """None si se puede empezar; si no, la frase."""
        d = self.leer()
        if d["estado"] == "restaurado":
            return None
        if d["estado"] == "en_curso" and _vivo(d.get("pid")):
            return f"hay una prueba en marcha ({d['prueba']})"
        motivo = d.get("motivo") or "se cortó a mitad"
        return f"el banco no quedó restaurado tras {d['prueba']}: {motivo}. Primero: scripts/bench/candados.py restaurar"

    def en_corrida(self):
        c, d = os.environ.get("CANDADO_CORRIDA"), self.leer()
        return bool(c) and d["estado"] in ("en_curso", "sin_restaurar") and d.get("corrida") == c

    def tomar(self):
        f = open(self.candado, "a")
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Error("el candado del banco está tomado")
        return f


def _vivo(pid):
    try:
        os.kill(int(pid), 0)
        return "candados" in pathlib.Path(f"/proc/{int(pid)}/cmdline").read_text()    # un pid reciclado no cuenta
    except (OSError, TypeError, ValueError):
        return False


def _matar(p):
    for s in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, s)
        except ProcessLookupError:
            pass
        try:
            p.wait(10)
            return
        except subprocess.TimeoutExpired:
            pass


class Corrida:
    def __init__(self, repo, estado, datos, log):
        self.repo, self.estado, self.d, self.log = repo, estado, datos, log
        self.interrumpible, self.fondo = True, None
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            if signal.getsignal(s) != signal.SIG_IGN:
                signal.signal(s, self._senal)

    def _senal(self, s, _):
        if self.interrumpible:
            raise Cortado(signal.Signals(s).name)

    def decir(self, t=""):
        self.log.write(t + "\n")
        self.log.flush()
        try:
            print(t, flush=True)
        except OSError:                     # ventana cerrada: el registro y la restauración siguen
            sys.stdout = open(os.devnull, "w")

    def enter(self, t):
        self.decir(t)
        if sys.stdin.isatty():
            import termios
            termios.tcflush(sys.stdin, termios.TCIFLUSH)      # un Enter de más no adelanta el paso siguiente
        linea = sys.stdin.readline()
        if not linea:
            raise Cortado("se cerró la ventana")
        self.log.write(f"  {linea.strip()[:20]} Enter a las {ahora()}\n")
        return linea.strip().lower()

    def lanzar(self, p):
        self.log.write(f"$ {' '.join(p['programa'])}\n")
        env = dict(os.environ, CANDADO_CORRIDA=self.d["corrida"])
        pr = subprocess.Popen(p["programa"], cwd=self.repo.raiz, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
        pr.p, pr.trozos, pr.listo = p, [], threading.Event()

        def leer():
            for linea in pr.stdout:
                pr.trozos.append(linea)
                if LISTO in linea:
                    pr.listo.set()
        pr.lector = threading.Thread(target=leer, daemon=True)
        pr.lector.start()
        return pr

    def terminar(self, pr, tope_s=None):
        """(bien, código, salida). Con tope vencido el código es None."""
        try:
            rc = pr.wait(tope_s)
        except subprocess.TimeoutExpired:
            _matar(pr)
            rc = None
        except BaseException:
            _matar(pr)
            raise
        finally:
            pr.lector.join(5)
            out = "".join(list(pr.trozos))
            self.log.write(out)
        bien = (rc == 0 or pr.p.get("puede_fallar") is True) and (not pr.p.get("espera") or re.search(pr.p["espera"], out) is not None)
        return bien, rc, out

    def programa(self, p):
        """(bien, código, salida). Corre sin teclado: un programa nunca puede pedir nada por su cuenta."""
        return self.terminar(self.lanzar(p))

    def empezar_fondo(self, p):
        """True si el programa de fondo quedó midiendo y ya se puede hacer el paso siguiente."""
        self.fondo = self.lanzar(p)
        fin = time.monotonic() + LISTO_TOPE_S
        while time.monotonic() < fin and self.fondo.poll() is None:
            if self.fondo.listo.wait(0.2):
                return True
        return False

    def cerrar_fondo(self):
        """Corta el programa de fondo que siga vivo y guarda lo que dijo."""
        if self.fondo:
            pr, self.fondo = self.fondo, None
            _matar(pr)
            self.terminar(pr)

    def mostrar(self, titulo, p, coletilla=""):
        self.decir(f"\n{titulo} · {p['pieza']}")
        self.decir(f"  Haz:       {p['verbo'].capitalize()} {p['que']}")
        self.decir(f"  Dónde:     {p['posicion']}")
        self.decir(f"  Debes ver: {p['debes_ver']}")
        if coletilla:
            self.decir(f"  {coletilla}")
        if p["verbo"] != "mira":
            self.enter("Suelta y pulsa Enter (sin límite de tiempo): ")
        elif self.enter("Si es así, pulsa Enter. Si no, escribe N y pulsa Enter: la prueba para y no se mueve nada más: "):
            raise NoCoincide(p["que"])

    def restaurar(self):
        """Lo automático, lo que hay que deshacer a mano y la comprobación. True si el banco quedó restaurado."""
        self.decir("\nRESTAURANDO EL BANCO. No toques nada.")
        falta = []
        try:
            self.interrumpible = False              # una segunda señal no corta la restauración automática
            for p in self.d["restaurar"]:
                if not self.programa(p)[0]:
                    falta.append(f"no terminó bien «{' '.join(p['programa'])}»")
            self.interrumpible = True
            manos = self.d["deshacer"]
            for i, p in enumerate(manos, 1):
                self.mostrar(f"DEJAR COMO ESTABA, {i} de {len(manos)}", p, "Si ya está así, no toques nada.")
            if manos:
                self.decir("\nComprobando el banco. No toques nada.")
            self.interrumpible = False
            for p in self.d["comprobar"]:
                if not self.programa(p)[0]:
                    falta.append(f"no pasó la comprobación «{' '.join(p['programa'])}»")
        except Cortado as e:
            falta.append(f"la restauración se cortó ({e})")
        except OSError as e:
            falta.append(f"no se pudo correr la restauración ({e.strerror})")
        self.interrumpible = False
        self.d.update(estado="sin_restaurar" if falta else "restaurado", motivo="; ".join(falta) or None)
        if not falta:
            self.d["deshacer"] = []
        self.estado.escribir(self.d)
        if falta:
            self.decir("\nBANCO SIN RESTAURAR: " + "; ".join(falta) + ". Ninguna otra prueba arranca hasta arreglarlo.")
            for p in self.d["deshacer"]:
                self.decir(f"  Pendiente a mano · {p['pieza']}: {p['verbo']} {p['que']}. Dónde: {p['posicion']}")
        else:
            self.decir("\nBANCO RESTAURADO.")
        return not falta


def sin_ids(repo, ruta):
    """La salida de los programas puede traer el ID del nodo: se quita del registro antes de que llegue a la evidencia."""
    if (repo.raiz / "scripts/ci/ids_nodo.py").is_file():
        subprocess.run([sys.executable, "scripts/ci/ids_nodo.py", "--redactar", str(ruta)], cwd=repo.raiz, stdout=subprocess.DEVNULL)


def commit_de_firmware(repo, version):
    m = re.search(repo.config["firmware"].get("commit", r"(?!)"), version or "")
    return m.group(1) if m else None


def correr(repo, id_, pedida):
    ficha = repo.ficha(id_)
    estado = Estado()
    if estado.impedimento():
        raise Error(estado.impedimento())
    veredicto, motivo = decidir(repo, ficha)
    if veredicto == "no_hace_falta" and not pedida:
        print(f"NO HACE FALTA REPETIR {id_}: {motivo}.")
        return 4
    candado = estado.tomar()                                # se suelta al salir del proceso
    if estado.impedimento():                                # otra sesión pudo empezar entre medio
        raise Error(estado.impedimento())
    corrida = f"{datetime.datetime.now():%Y%m%dT%H%M%S}-{os.getpid()}"
    repo.historial.mkdir(parents=True, exist_ok=True)
    ruta_log = repo.historial / f"{corrida}_{id_}.log"
    datos = {"estado": "en_curso", "prueba": id_, "corrida": corrida, "raiz": str(repo.raiz), "pid": os.getpid(), "deshacer": [],
             "restaurar": ficha.get("restaurar", []) + repo.config["restaurar"],
             "comprobar": ficha.get("comprobar", []) + repo.config["comprobar"]}
    nivel = repo.prueba_del_plan(ficha.get("prueba", id_))["nivel"].upper().replace("CRITICO", "CRÍTICO")
    with open(ruta_log, "w", encoding="utf-8") as log:
        c = Corrida(repo, estado, datos, log)
        pasos = [x["paso"] for x in ficha["secuencia"] if "paso" in x]
        firmware, resultado, porque, tocado = None, "NO SE PUDO MEDIR", "", False
        try:
            c.decir(f"=== {id_} · {ficha['titulo']} ===\nNivel de riesgo: {nivel} · Regla que lo permite: {ficha['regla']} · {hora_visible()}")
            for x in ficha["descripcion"]:
                c.decir(f"  {x}")
            c.decir(f"Pasos con tus manos: {len(pasos)}" + ("" if pasos else ". No tienes que tocar nada."))
            for i, p in enumerate(pasos, 1):
                c.decir(f"  {i}. {p['pieza']}: {p['verbo']} {p['que']}")
            if pedida:
                c.decir(f"Repetición pedida por el propietario: {pedida} ({motivo})")
            elif veredicto == "no_se":
                c.decir(f"AVISO: {motivo}. No se da por pasada: se corre.")
            ocupado = _esperar_libre(c, repo)             # antes de pedir nada: si algo estorba se espera, no es FALLA
            if ocupado:
                raise Ocupado(ocupado)
            if pasos:
                c.enter("\nTodavía no toques nada. En cada paso: una cosa, suelta y Enter. Pulsa Enter para empezar: ")
            estado.escribir(datos)                          # desde aquí un corte deja el banco «sin restaurar»
            tocado, resultado, hechos = True, "PASA", 0
            for x in ficha["secuencia"]:
                sec_fin = x
                if "paso" in x:
                    if c.fondo and c.fondo.poll() is not None:
                        resultado, porque = "NO SE PUDO MEDIR", f"«{' '.join(c.fondo.p['programa'])}» terminó antes del paso «{x['paso']['id']}»"
                        break
                    hechos += 1
                    if not _paso(c, x["paso"], hechos, len(pasos)):
                        resultado, porque = "NO SE PUDO MEDIR", f"no se detectó el paso «{x['paso']['id']}» (regla 4.11: no se pide otra vez)"
                        break
                    continue
                c.decir("\nTrabajando sola. No toques nada.")
                if "fondo" in x:
                    if not c.empezar_fondo(x["fondo"]):
                        resultado, porque = "NO SE PUDO MEDIR", f"«{' '.join(x['fondo']['programa'])}» no llegó a estar listo"
                        break
                    continue
                if "firmware" in x:
                    out = c.programa(repo.config["firmware"])[2]
                    m = re.search(repo.config["firmware"]["patron"], out)
                    firmware = m.group(1).strip() if m else None
                    if not firmware:
                        resultado, porque = "NO SE PUDO MEDIR", "no se leyó la versión del firmware del nodo"
                        break
                    c.decir(f"Firmware leído del nodo: {firmware}")
                    cf = commit_de_firmware(repo, firmware)
                    v2, m2 = decidir(repo, ficha, cf) if cf else ("no_se", "")
                    if v2 == "no_hace_falta" and not pedida:
                        resultado, porque = "NO HACE FALTA", f"el nodo trae el mismo código que ya pasó: {m2}"
                        break
                    continue
                if "fin_fondo" in x:
                    pr, c.fondo = c.fondo, None
                    x = pr.p
                    bien, rc, _ = c.terminar(pr, sec_fin["fin_fondo"]["tope_min"] * 60)
                else:
                    bien, rc, _ = c.programa(x)
                if not bien:
                    resultado = "FALLA" if rc in (0, 1) else "NO SE PUDO MEDIR"
                    porque = f"«{' '.join(x['programa'])}» " + ("no terminó a tiempo" if rc is None else f"terminó con código {rc}") \
                        + (" sin lo que se esperaba" if rc == 0 else "")
                    break
        except Cortado as e:
            resultado, porque = "CORTADA", str(e)
        except Ocupado as e:
            porque = f"el banco siguió ocupado: {e}"
        except NoCoincide as e:
            resultado, porque = "NO SE PUDO MEDIR", f"lo que se ve no coincide con el paso «mira»: {e}"
        except Exception as e:      # noqa: BLE001 — pase lo que pase, se restaura y se anota
            resultado, porque = "NO SE PUDO MEDIR", f"{type(e).__name__}: {e}"
        c.interrumpible = False
        c.cerrar_fondo()
        c.interrumpible = True
        restaurado = c.restaurar() if tocado else True
        if tocado:
            reg = {"id": id_, "hora": ahora(), "resultado": resultado, "motivo": porque or None, "firmware": firmware,
                   "commit_firmware": commit_de_firmware(repo, firmware), "commit": repo.commit(), "piezas": ficha["piezas"],
                   "banco_restaurado": restaurado, "repeticion_pedida": pedida or None, "registro": ruta_log.name}
            ruta_log.with_suffix(".json").write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        c.decir(f"\nRESULTADO {id_}: {resultado}" + (f": {porque}" if porque else ""))
    sin_ids(repo, ruta_log)
    candado.close()
    if not restaurado:
        return 3
    return {"PASA": 0, "FALLA": 1, "NO HACE FALTA": 4}.get(resultado, 2)


def _esperar_libre(c, repo):
    """Corre los programas de «antes» hasta que todos pasen. None si el banco está libre; si no, el que siguió sin pasar."""
    fin = time.monotonic() + repo.config.get("antes_tope_s", ANTES_TOPE_S)
    avisado = False
    for p in repo.config.get("antes", []):
        while not c.programa(p)[0]:
            if time.monotonic() >= fin:
                return f"«{' '.join(p['programa'])}»"
            if not avisado:
                c.decir("\nEl banco está ocupado. Espero a que quede libre; no toques nada.")
                avisado = True
            time.sleep(repo.config.get("antes_cada_s", ANTES_CADA_S))
    return None


def _paso(c, p, n, total):
    if "deshacer" in p:                     # se anota antes de pedirlo: si se corta, no se sabe si llegó a hacerlo
        c.d["deshacer"].insert(0, dict(p["deshacer"], de=p["id"]))
        c.estado.escribir(c.d)
    for intento in range(INTENTOS_PASO):
        c.mostrar(f"PASO {n} de {total}", p)
        if "deshace" in p:                  # ya quedó como antes de aquel paso: no se pide otra vez al final
            c.d["deshacer"] = [d for d in c.d["deshacer"] if d.get("de") != p["deshace"]]
            c.estado.escribir(c.d)
        if "comprobar" not in p:
            return True
        c.decir("Comprobando. No toques nada.")
        if c.programa(p["comprobar"])[0]:
            c.decir("Detectado.")
            return True
        c.decir("NO DETECTADO." + (" Repite solo este paso." if intento + 1 < INTENTOS_PASO else ""))
    return False


def restaurar(_repo):
    estado = Estado()
    d = estado.leer()
    if d["estado"] == "restaurado":
        print("El banco ya está restaurado.")
        return 0
    if d["estado"] == "en_curso" and _vivo(d.get("pid")):
        raise Error(estado.impedimento())
    if "restaurar" not in d:        # estado ilegible: con lo general del repo, y sin saber qué quedó a mano
        d = {"prueba": "?", "deshacer": [], "restaurar": _repo.config["restaurar"], "comprobar": _repo.config["comprobar"],
             "raiz": str(_repo.raiz)}
    candado = estado.tomar()
    d.update(estado="en_curso", pid=os.getpid(), corrida=f"{datetime.datetime.now():%Y%m%dT%H%M%S}-{os.getpid()}")
    repo = Repo(d["raiz"]) if pathlib.Path(d["raiz"]).is_dir() else _repo     # la prueba pudo ser de otro nodo
    repo.historial.mkdir(parents=True, exist_ok=True)
    with open(repo.historial / f"{d['corrida']}_restaurar.log", "w", encoding="utf-8") as log:
        estado.escribir(d)
        bien = Corrida(repo, estado, d, log).restaurar()
    sin_ids(repo, repo.historial / f"{d['corrida']}_restaurar.log")
    candado.close()
    return 0 if bien else 3


# ------------------------------------------------------------------ lanzadores
def candado(repo, lanzador, casos):
    """Imprime el archivo de candado que debe tomar el lanzador. Se niega si el banco no está para otra prueba."""
    estado = Estado()
    v = viejo(repo, lanzador, casos)
    if v:
        raise Error(f"pasos físicos viejos, bloqueados hasta pasarlos a una ficha: {v}")
    if estado.en_corrida():
        print(estado.candado_corrida)
        return 0
    if set(casos) & set(repo.config.get("solo_en_corrida", {}).get(lanzador, [])):
        raise Error("esto deja el banco cambiado: solo se usa dentro de una ficha, que lo restaura al final")
    if estado.impedimento():
        raise Error(estado.impedimento())
    print(estado.candado)
    return 0


def envolver(repo, lanzador, caso, orden, limpio):
    estado = Estado()
    if estado.en_corrida():
        return subprocess.run(orden).returncode         # la corrida que lo llamó ya lleva el estado
    if estado.impedimento():
        raise Error(estado.impedimento())
    if orden[0] == "flock":                     # ese lanzador toma el candado aquí: si está ocupado, no se tocó nada
        estado.tomar().close()
    d = {"estado": "en_curso", "prueba": f"{pathlib.Path(lanzador).name} {caso}".strip(), "raiz": str(repo.raiz), "pid": os.getpid(),
         "corrida": f"{datetime.datetime.now():%Y%m%dT%H%M%S}-{os.getpid()}", "deshacer": [],
         "restaurar": repo.config["restaurar"], "comprobar": repo.config["comprobar"]}
    estado.escribir(d)
    hijo, cortes = None, []

    def senal(s, _):
        cortes.append(signal.Signals(s).name)
        if hijo and s != signal.SIGINT:                 # el Ctrl-C ya le llega por la terminal
            hijo.send_signal(s)
    for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        if signal.getsignal(s) != signal.SIG_IGN:
            signal.signal(s, senal)
    try:
        hijo = subprocess.Popen(orden)
        rc = hijo.wait()
    except OSError as e:
        print(f"no se pudo correr: {e}", file=sys.stderr)
        rc = 127
    if rc in limpio and not cortes:
        d.update(estado="restaurado", motivo=None)
    else:
        d.update(estado="sin_restaurar", motivo=f"terminó con código {rc}" + (f" ({', '.join(cortes)})" if cortes else ""))
        print("BANCO SIN RESTAURAR. Antes de otra prueba: scripts/bench/candados.py restaurar", file=sys.stderr)
    estado.escribir(d)
    return rc if rc >= 0 else 128 - rc


def abrir(repo, id_, pedida):
    """Todo se comprueba ANTES de abrir la ventana."""
    ficha = repo.ficha(id_)
    if Estado().impedimento():
        raise Error(Estado().impedimento())
    veredicto, motivo = decidir(repo, ficha)
    if veredicto == "no_hace_falta" and not pedida:
        print(f"NO SE ABRE: no hace falta repetir {id_}: {motivo}.")
        return 4
    if veredicto == "no_se":
        print(f"AVISO: {motivo}. No se da por pasada.")
    orden = ["python3", str(pathlib.Path(__file__).resolve()), "--raiz", str(repo.raiz), "correr", id_, "--ventana"]
    if pedida:
        orden += ["--pedida-por-propietario", pedida.replace(";", ",")]     # «;» separa órdenes en wt.exe
    r = subprocess.run(["wt.exe", "-w", "new", "wsl.exe", "-d", os.environ.get("WSL_DISTRO_NAME", "Ubuntu"), "--", *orden])
    print("ventana abierta" if r.returncode == 0 else "no se pudo abrir la ventana")
    return 0 if r.returncode == 0 else 2


def comprobar(repo):
    malos = []
    fichas = sorted(repo.dir.glob("*.yaml"))
    for r in fichas:
        try:
            malos += [f"{r.name}: {m}" for m in revisar_ficha(repo, repo.yaml(r), r.stem)]
        except Exception as e:      # noqa: BLE001 — una ficha que no carga es un fallo, no una traza
            malos.append(f"{r.name}: no carga ({type(e).__name__})")
    malos += revisar_viejos(repo)
    for k in ("restaurar", "comprobar"):
        if not repo.config.get(k):
            malos.append(f"config.json: «{k}» está vacío")
        for p in repo.config.get(k, []):
            malos += revisar_programa(repo, p, f"config.json, {k}")
    malos += revisar_programa(repo, {"programa": repo.config["firmware"].get("programa")}, "config.json, firmware")
    for m in malos:
        print(f"FALLA {m}")
    print(f"pruebas físicas: {len(fichas)} fichas, {len(repo.config['viejos'])} grupos de pasos viejos bloqueados, {len(malos)} fallos")
    return 1 if malos else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raiz", default=str(pathlib.Path(__file__).resolve().parents[2]))
    sub = ap.add_subparsers(dest="orden", required=True)
    for o in ("comprobar", "viejos", "restaurar", "estado"):
        sub.add_parser(o)
    for o in ("repetir", "abrir", "correr"):
        s = sub.add_parser(o)
        s.add_argument("id")
        if o != "repetir":
            s.add_argument("--pedida-por-propietario", dest="pedida")
        if o == "correr":
            s.add_argument("--ventana", action="store_true", help="espera un Enter antes de cerrar")
    s = sub.add_parser("candado")
    s.add_argument("lanzador")
    s.add_argument("casos", nargs="*")
    s = sub.add_parser("envolver")
    s.add_argument("--limpio", default="0", help="códigos de salida con los que la orden ya dejó el banco en reposo")
    s.add_argument("lanzador")
    s.add_argument("caso", nargs="?", default="")
    argv = list(sys.argv[1:] if argv is None else argv)
    orden = []
    if "envolver" in argv and "--" in argv:
        i = argv.index("--")
        argv, orden = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    rc = 2
    try:
        repo = Repo(a.raiz)
        if getattr(a, "pedida", None) is not None and len(a.pedida.strip()) < 10:
            raise Error("la repetición pedida por el propietario necesita su motivo")
        if a.orden == "comprobar":
            rc = comprobar(repo)
        elif a.orden == "viejos":
            for v in repo.config["viejos"]:
                print(f"{v['archivo']}: {', '.join(v['casos'] or v['pruebas'])}\n    falta: {v['falta']}")
            rc = 0
        elif a.orden == "restaurar":
            rc = restaurar(repo)
        elif a.orden == "estado":
            print(Estado().impedimento() or "banco restaurado: se puede empezar otra prueba")
            rc = 3 if Estado().impedimento() else 0
        elif a.orden == "repetir":
            v, m = decidir(repo, repo.ficha(a.id))
            print({"abrir": "HACE FALTA", "no_hace_falta": "NO HACE FALTA", "no_se": "NO SE SABE, no se da por pasada"}[v] + f": {m}")
            rc = {"abrir": 0, "no_hace_falta": 4, "no_se": 5}[v]
        elif a.orden == "abrir":
            rc = abrir(repo, a.id, a.pedida)
        elif a.orden == "correr":
            rc = correr(repo, a.id, a.pedida)
        elif a.orden == "candado":
            rc = candado(repo, a.lanzador, a.casos)
        elif not orden:
            raise Error("falta la orden después de --")
        else:
            rc = envolver(repo, a.lanzador, a.caso, orden, {int(x) for x in a.limpio.split(",")})
    except Error as e:
        print(f"NO SE LANZA: {e}", file=sys.stderr)
    if getattr(a, "ventana", False):
        try:
            input("\nPulsa Enter para cerrar la ventana: ")
        except (EOFError, KeyboardInterrupt, Cortado):
            pass
    return rc


if __name__ == "__main__":
    sys.exit(main())
