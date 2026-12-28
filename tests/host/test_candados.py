"""A-41 · candados de las pruebas físicas (scripts/bench/candados.py) en un repo inventado: fichas buenas y malas, repetir o
no, cortes a mitad y banco sin restaurar. No toca el banco."""
import importlib.util
import json
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest

import yaml

RAIZ = pathlib.Path(__file__).resolve().parents[2]
GUION = RAIZ / "scripts/bench/candados.py"
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("candados", GUION)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

# Programa falso: anota que corrió y sale como diga el archivo <nombre>.rc (0 si no existe)
FALSO = """#!/bin/bash
echo "$1 ${CANDADO_CORRIDA:+dentro}" >> "$HOME/orden"
[ -f "$HOME/$1.duerme" ] && sleep 30
[ "$1" = fw ] && echo "firmware del nodo: $(cat "$HOME/version" 2>/dev/null)"
echo "salida de $1"
exit "$(cat "$HOME/$1.rc" 2>/dev/null || echo 0)"
"""


def paso(**k):
    p = {"id": "puente", "verbo": "mete", "que": "la punta del cable rojo", "pieza": "Nodo-1", "posicion": "fila derecha, 6.º agujero desde 3V3",
         "debes_ver": "la punta queda dentro", "deshacer": {"verbo": "saca", "que": "la punta del cable rojo", "pieza": "Nodo-1",
                                                            "posicion": "fila derecha, 6.º agujero desde 3V3", "debes_ver": "el agujero queda libre"}}
    p.update(k)
    return {x: v for x, v in p.items() if v is not None}


def prog(n, **k):
    return dict({"programa": ["scripts/bench/falso.sh", n]}, **k)


def ficha(**k):
    f = {"id": "TC-X-1", "titulo": "Prueba inventada", "regla": "4.1", "descripcion": ["Se pone un puente y se mide."],
         "codigo": ["main/nodo.c"], "piezas": ["Nodo-1"],
         "secuencia": [prog("prepara"), {"firmware": True}, {"paso": paso()}, prog("mide")]}
    f.update(k)
    return {x: v for x, v in f.items() if v is not None}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp())
        self.r, self.casa = self.t / "repo", self.t / "casa"
        for d in ("scripts/bench", "tests/bench", "main", "testing/pruebas-fisicas"):
            (self.r / d).mkdir(parents=True)
        self.casa.mkdir()
        (self.r / "scripts/bench/falso.sh").write_text(FALSO + "# candados.py\n")
        (self.r / "scripts/bench/falso.sh").chmod(0o755)
        (self.r / "main/nodo.c").write_text("v1\n")
        self.config = {"piezas": {"Nodo-1": {"desde": "2026-01-01"}, "Azul-9": {"desde": None}}, "viejos": [],
                       "firmware": {"programa": ["scripts/bench/falso.sh", "fw"], "patron": r"firmware del nodo: (\d\S*)", "commit": r"-([0-9a-f]{7,40})(?:-|$)"},
                       "restaurar": [prog("restaura")], "comprobar": [prog("comprueba")]}
        self.plan = {"tests": [{"id": "TC-X-1", "nivel": "critico", "status": "not_run"}, {"id": "TC-X-2", "nivel": "confort", "status": "not_run"}]}
        self.guardar(ficha())
        self.git("init", "-q")
        self.confirmar()
        (self.casa / "version").write_text(f"1.0.0-{self.sha()[:7]}-bench")
        self.env = dict(os.environ, HOME=str(self.casa))
        self.env.pop("CANDADO_CORRIDA", None)

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()

    def sha(self):
        return self.git("rev-parse", "HEAD")

    def confirmar(self):
        self.git("add", "main", "scripts", "testing")
        self.git("commit", "-q", "--allow-empty", "-m", "x")

    def guardar(self, f=None):
        d = self.r / "testing/pruebas-fisicas"
        (d / "config.json").write_text(json.dumps(self.config))
        (self.r / "testing/test-plan.yaml").write_text(yaml.safe_dump(self.plan))
        if f is not None:
            (d / "TC-X-1.yaml").write_text(yaml.safe_dump(f, allow_unicode=True))

    def rc(self, nombre, codigo):
        (self.casa / f"{nombre}.rc").write_text(str(codigo))

    def cli(self, *a, entrada="\n" * 20, **env):
        return subprocess.run([sys.executable, str(GUION), "--raiz", str(self.r), *a], input=entrada, env=dict(self.env, **env),
                              capture_output=True, text=True, timeout=40)

    def ordenes(self):
        f = self.casa / "orden"
        return [x.split()[0] for x in f.read_text().splitlines()] if f.exists() else []

    def estado(self):
        return json.loads((self.casa / "villa/banco-restauracion.json").read_text())

    def historial(self):
        return [json.loads(f.read_text()) for f in sorted((self.r / "test-results/fisicas").glob("*.json"))]


class PasosClaros(Base):
    def malos(self, **k):
        return "\n".join(C.revisar_ficha(C.Repo(self.r), ficha(**k), "TC-X-1"))

    def con_paso(self, **k):
        return self.malos(secuencia=[{"firmware": True}, {"paso": paso(**k)}])

    def test_ficha_buena(self):
        self.assertEqual(self.malos(), "")
        self.assertEqual(self.cli("comprobar").returncode, 0)

    def test_falta_un_campo_del_paso(self):
        for campo, texto in (("pieza", "etiqueta"), ("posicion", "posición"), ("debes_ver", "Debes ver"), ("que", "qué se mueve"),
                             ("verbo", "verbo"), ("id", "id"), ("deshacer", "deshacer")):
            self.assertIn(texto, self.con_paso(**{campo: None}), campo)
        self.assertIn("etiqueta", self.con_paso(pieza="la placa del SLOT2"))

    def test_dos_acciones_o_mantener(self):
        for que in ("el puente y saca el cable", "el cable sin soltar", "el cable; saca el puente", "el puente mientras miras la luz",
                    "el cable y luego espera", "el cable, después el puente", "el cable manteniendo la mano"):
            self.assertIn("más de una cosa", self.con_paso(que=que), que)
        self.assertIn("uno solo", self.con_paso(verbo="saca y mete"))

    def test_tope_de_tiempo(self):
        self.assertIn("no lleva tope", self.con_paso(tope_s=60))
        self.assertIn("pone un tiempo", self.con_paso(que="el cable rojo en 60 s"))

    def test_usb_y_fotos(self):
        self.assertIn("USB", self.con_paso(que="el cable USB-C del nodo"))
        self.assertEqual("", self.con_paso(posicion="fila derecha con el USB hacia abajo, 6.º agujero"))

    def test_deshacer_tambien_se_revisa(self):
        self.assertIn("deshacer", self.con_paso(deshacer={"verbo": "saca", "que": "el cable"}))
        self.assertEqual("", self.con_paso(deshacer=None, sin_deshacer="el puente queda puesto siempre"))

    def test_firmware_antes_del_primer_paso(self):
        self.assertIn("antes del primer paso", self.malos(secuencia=[{"paso": paso()}, {"firmware": True}]))
        self.assertIn("leer el firmware", self.malos(secuencia=[{"paso": paso()}]))

    def test_plan_nivel_y_archivos(self):
        self.assertIn("CONFORT", "\n".join(C.revisar_ficha(C.Repo(self.r), ficha(id="TC-X-2"), "TC-X-2")))
        self.assertIn("no está en el plan", "\n".join(C.revisar_ficha(C.Repo(self.r), ficha(id="TC-X-3"), "TC-X-3")))
        self.assertIn("no existe main/otro.c", self.malos(codigo=["main/otro.c"]))
        self.assertIn("no existe", self.malos(secuencia=[{"firmware": True}, {"programa": ["scripts/bench/nada.sh"]}]))

    def test_ficha_rota_no_pasa_ni_abre(self):
        (self.r / "testing/pruebas-fisicas/TC-X-1.yaml").write_text("id: [")
        self.assertEqual(self.cli("comprobar").returncode, 1)
        (self.r / "testing/pruebas-fisicas/TC-X-1.yaml").unlink()
        r = self.cli("abrir", "TC-X-1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("no hay ficha", r.stderr)

    def test_pasos_sueltos_nuevos_ponen_la_ci_en_rojo(self):
        (self.r / "tests/bench/test_nuevo.py").write_text("def _pide(tb):\n    tb.human_interaction('saca el cable')\ndef test_a(tb):\n    _pide(tb)\ndef test_b(tb):\n    pass\n")
        r = self.cli("comprobar")
        self.assertEqual(r.returncode, 1)
        self.assertIn("_pide, test_a", r.stdout)
        self.assertNotIn("test_b", r.stdout)
        self.config["viejos"] = [{"archivo": "tests/bench/test_nuevo.py", "lanzador": None, "casos": [], "pruebas": ["_pide", "test_a"], "falta": "x"}]
        self.guardar()
        self.assertEqual(self.cli("comprobar").returncode, 0)

    def test_lanzador_sin_candado_en_rojo(self):
        (self.r / "scripts/bench/suelto.sh").write_text("ssh pi corre\n")
        self.assertIn("suelto.sh: no pasa por candados.py", self.cli("comprobar").stdout)
        (self.r / "scripts/bench/suelto.sh").write_text("# candados.py\nread -r -p 'Pulsa Enter' _\n")
        self.assertIn("read -p", self.cli("comprobar").stdout)

    def test_programa_con_pasos_viejos_no_entra_en_una_ficha(self):
        self.config["viejos"] = [{"archivo": "main/nodo.c", "lanzador": "scripts/bench/falso.sh", "casos": ["mide"], "pruebas": [], "falta": "dos cosas"}]
        self.guardar()
        self.assertIn("pasos viejos", self.malos())
        r = self.cli("candado", "scripts/bench/falso.sh", "mide")
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertEqual(self.cli("candado", "scripts/bench/falso.sh", "otro").returncode, 0)


class Repetir(Base):
    def pasada(self, **k):
        d = self.r / "test-results/fisicas"
        d.mkdir(parents=True, exist_ok=True)
        x = dict({"id": "TC-X-1", "hora": "2026-06-01T10:00:00-04:00", "resultado": "PASA", "commit_firmware": self.sha()}, **k)
        (d / f"20260601T10000{len(list(d.glob('*.json')))}-1_TC-X-1.json").write_text(json.dumps(x))

    def test_nunca_corrida(self):
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 0)

    def test_paso_y_nada_cambio(self):
        self.pasada()
        r = self.cli("abrir", "TC-X-1")
        self.assertEqual(r.returncode, 4)
        self.assertIn("no cambiaron su código ni sus piezas", r.stdout)
        self.assertEqual(self.cli("correr", "TC-X-1").returncode, 4)
        self.assertEqual(self.ordenes(), [])

    def test_el_plan_tambien_vale(self):
        self.plan["tests"][0].update(status="successful", commit=self.sha()[:7], date="2026-06-01")
        self.guardar()
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 4)

    def test_cambio_el_codigo(self):
        self.pasada()
        (self.r / "main/nodo.c").write_text("v2\n")
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 0)      # sin commit todavía
        self.confirmar()
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 0)

    def test_cambio_otro_codigo(self):
        self.pasada()
        (self.r / "main/otro.c").write_text("x\n")
        self.confirmar()
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 4)

    def test_cambio_la_pieza(self):
        self.pasada()
        self.config["piezas"]["Nodo-1"]["desde"] = "2026-07-01"
        self.guardar()
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 0)

    def test_no_se_sabe_avisa_y_corre(self):
        for caso in ("pieza sin fecha", "mismo día", "commit desconocido", "sin commit"):
            with self.subTest(caso):
                shutil.rmtree(self.r / "test-results", ignore_errors=True)
                self.config["piezas"]["Nodo-1"]["desde"] = {"pieza sin fecha": None, "mismo día": "2026-06-01"}.get(caso, "2026-01-01")
                self.guardar()
                self.pasada(**({"commit_firmware": "abcdef1"} if caso == "commit desconocido" else {"commit_firmware": None} if caso == "sin commit" else {}))
                r = self.cli("repetir", "TC-X-1")
                self.assertEqual(r.returncode, 5, r.stdout)
                self.assertIn("no se da por pasada", r.stdout)
        r = self.cli("correr", "TC-X-1")
        self.assertIn("No se da por pasada", r.stdout)
        self.assertEqual(r.returncode, 0)

    def test_historial_roto_no_da_por_pasada(self):
        self.pasada()
        (self.r / "test-results/fisicas/20260602T100000-1_TC-X-1.json").write_text('{"id": "TC-X-1", "resul')
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 5)

    def test_falla_posterior_y_corridas_sin_medir(self):
        self.pasada()
        self.pasada(resultado="CORTADA")
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 4)       # una corrida sin medir no borra la pasada
        self.pasada(resultado="FALLA")
        self.assertEqual(self.cli("repetir", "TC-X-1").returncode, 0)

    def test_pedida_por_el_propietario(self):
        self.pasada()
        r = self.cli("correr", "TC-X-1", "--pedida-por-propietario", "quiero verla con la pieza nueva")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.historial()[-1]["repeticion_pedida"], "quiero verla con la pieza nueva")
        r = self.cli("correr", "TC-X-1", "--pedida-por-propietario", "")
        self.assertEqual(r.returncode, 2)

    def test_nodo_con_el_mismo_codigo_que_ya_paso(self):
        """El repo cambió, pero el nodo sigue con el firmware que ya pasó: no se piden manos."""
        self.pasada()
        (self.r / "main/nodo.c").write_text("v2\n")
        self.confirmar()
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 4)
        self.assertNotIn("PASO 1", r.stdout)
        self.assertEqual(self.estado()["estado"], "restaurado")


class Correr(Base):
    def test_pasa_y_restaura(self):
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.ordenes(), ["prepara", "fw", "mide", "restaura", "comprueba"])
        for t in ("Nivel de riesgo: CRÍTICO", "PASO 1 de 1 · Nodo-1", "Debes ver: la punta queda dentro", "sin límite de tiempo", "DEJAR COMO ESTABA, 1 de 1",
                  "BANCO RESTAURADO", "RESULTADO TC-X-1: PASA"):
            self.assertIn(t, r.stdout)
        h = self.historial()[0]
        self.assertEqual((h["resultado"], h["firmware"], h["commit_firmware"], h["banco_restaurado"]),
                         ("PASA", (self.casa / "version").read_text(), self.sha()[:7], True))
        self.assertEqual(self.estado()["deshacer"], [])

    def test_una_parte_de_una_prueba_del_plan_corre(self):
        # la ficha TC-X-1.a es una parte de TC-X-1: el plan solo trae la prueba entera (TC-VAL-B2.bateria, 27-dic)
        parte = dict(ficha(), id="TC-X-1.a", prueba="TC-X-1")
        (self.r / "testing/pruebas-fisicas/TC-X-1.a.yaml").write_text(yaml.safe_dump(parte, allow_unicode=True))
        self.confirmar()
        r = self.cli("correr", "TC-X-1.a")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Nivel de riesgo: CRÍTICO", r.stdout)

    def test_las_fichas_del_repo_que_son_parte_de_una_prueba_arrancan(self):
        """correr() con las fichas de verdad, sin teclado: imprime el encabezado y no pasa del primer Enter."""
        raiz = pathlib.Path(__file__).resolve().parents[2]
        partes = [f for f in sorted((raiz / "testing/pruebas-fisicas").glob("TC-*.yaml"))
                  if "prueba" in yaml.safe_load(f.read_text(encoding="utf-8"))]
        self.assertGreaterEqual(len(partes), 4)
        copia = self.t / "copia"
        for n in subprocess.run(["git", "-C", str(raiz), "ls-files", "-z"], check=True, capture_output=True, text=True).stdout.split("\0"):
            if n and (raiz / n).is_file():
                (copia / n).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(raiz / n, copia / n)
        cfg = copia / "testing/pruebas-fisicas/config.json"
        real = json.loads(cfg.read_text(encoding="utf-8"))
        for ficha_real in partes:
            manos = any("paso" in x for x in yaml.safe_load(ficha_real.read_text(encoding="utf-8"))["secuencia"])
            # sin pasos no hay Enter que la detenga: se deja «antes», que en la copia no puede leer el banco (sin .env)
            cfg.write_text(json.dumps(dict(real, antes=[] if manos else real["antes"], antes_tope_s=0)), encoding="utf-8")
            r = subprocess.run([sys.executable, str(GUION), "--raiz", str(copia), "correr", ficha_real.stem,
                                "--pedida-por-propietario", "prueba de la CI"],
                               input="", env=self.env, capture_output=True, text=True, timeout=40)
            self.assertIn("Nivel de riesgo:", r.stdout, ficha_real.stem + r.stderr)
            self.assertNotIn("Traceback", r.stderr, ficha_real.stem)
            self.assertEqual(self.ordenes(), [])

    def test_el_registro_no_guarda_el_id_del_nodo(self):
        (self.r / "scripts/ci").mkdir()
        shutil.copy(RAIZ / "scripts/ci/ids_nodo.py", self.r / "scripts/ci/")
        falso = "agua-" + "0f9e" + "8d"         # partido: el escáner de la CI no debe ver un ID aquí
        (self.r / "scripts/bench/habla.sh").write_text(f"#!/bin/bash\n# candados.py\necho sitio1/zona1/{falso}/nivel\n")
        (self.r / "scripts/bench/habla.sh").chmod(0o755)
        self.guardar(ficha(secuencia=[{"firmware": True}, {"programa": ["scripts/bench/habla.sh"]}]))
        self.assertEqual(self.cli("correr", "TC-X-1").returncode, 0)
        log = next((self.r / "test-results/fisicas").glob("*.log")).read_text()
        self.assertNotIn(falso, log)
        self.assertIn("sitio1/zona1/", log)

    def test_falla_y_no_medido(self):
        self.rc("mide", 1)
        self.assertEqual(self.cli("correr", "TC-X-1").returncode, 1)
        self.assertEqual(self.historial()[-1]["resultado"], "FALLA")
        self.rc("mide", 2)
        self.assertEqual(self.cli("correr", "TC-X-1").returncode, 2)
        self.assertEqual(self.estado()["estado"], "restaurado")

    def test_sin_pasos_a_mano_no_pide_enter(self):
        self.guardar(ficha(secuencia=[prog("prepara"), {"firmware": True}, prog("mide")]))
        self.confirmar()
        r = self.cli("correr", "TC-X-1", entrada="")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("Enter", r.stdout)
        self.assertEqual(self.historial()[0]["resultado"], "PASA")

    def antes(self, tope):
        self.config.update(antes=[prog("libre")], antes_tope_s=tope, antes_cada_s=0.2)
        self.guardar()
        self.rc("libre", 1)

    def test_banco_ocupado_se_espera_antes_del_enter(self):
        self.antes(20)
        t = threading.Timer(1.0, self.rc, ("libre", 0))
        t.start()
        r = self.cli("correr", "TC-X-1")
        t.join()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertLess(r.stdout.index("Espero a que quede libre"), r.stdout.index("Pulsa Enter para empezar"))
        self.assertEqual(r.stdout.count("Espero a que quede libre"), 1)

    def test_banco_que_sigue_ocupado_no_pide_nada_ni_toca(self):
        self.antes(0.5)
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("NO SE PUDO MEDIR", r.stdout)
        self.assertNotIn("Enter", r.stdout)
        self.assertEqual(set(self.ordenes()), {"libre"})
        self.assertEqual(self.historial(), [])

    def test_libre_admite_ap_y_broker_puestos(self):
        sys.path.insert(0, str(GUION.parent))
        import comprobar_reposo as cr
        datos = ({"active": True}, {"running": True}, {}, [{"label": "SLOT2", "present": True, "state": "idle"}])
        self.assertEqual(cr.que_falta(*datos, libre=True), [])
        self.assertEqual(len(cr.que_falta(*datos)), 2)
        self.assertEqual(len(cr.que_falta({}, {}, {"active": True}, [], libre=True)), 2)
        self.assertTrue(cr.contenedores("villa/nodo-clima-PILOTO x") and not cr.contenedores("espressif/idf y"))

    def test_sin_firmware_no_hay_manos(self):
        (self.casa / "version").write_text("NO LEÍDO")
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("PASO 1", r.stdout)
        self.assertEqual(self.historial()[-1]["resultado"], "NO SE PUDO MEDIR")

    def test_paso_no_detectado_dos_veces(self):
        self.guardar(ficha(secuencia=[{"firmware": True}, {"paso": paso(comprobar=prog("ve"))}, prog("mide")]))
        self.rc("ve", 1)
        r = self.cli("correr", "TC-X-1")
        self.assertEqual((r.returncode, r.stdout.count("PASO 1 de 1")), (2, 2))
        self.assertNotIn("mide", self.ordenes())

    def test_salida_sin_lo_esperado(self):
        self.guardar(ficha(secuencia=[{"firmware": True}, prog("mide", espera="PASA")]))
        self.assertEqual(self.cli("correr", "TC-X-1").returncode, 1)

    def test_no_queda_restaurado_y_bloquea(self):
        self.rc("comprueba", 1)
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 3)
        self.assertIn("Pendiente a mano · Nodo-1: saca la punta del cable rojo", r.stdout)
        for orden in (("abrir", "TC-X-1"), ("correr", "TC-X-1"), ("candado", "scripts/bench/falso.sh"), ("envolver", "scripts/bench/falso.sh", "--", "true")):
            x = self.cli(*orden)
            self.assertEqual(x.returncode, 2, orden)
            self.assertIn("no quedó restaurado", x.stderr)
        self.assertEqual(self.cli("restaurar").returncode, 3)
        self.rc("comprueba", 0)
        r = self.cli("restaurar")
        self.assertEqual(r.returncode, 0)
        self.assertIn("DEJAR COMO ESTABA, 1 de 1", r.stdout)
        self.assertEqual(self.cli("estado").returncode, 0)

    def test_ventana_cerrada_en_un_paso(self):
        r = self.cli("correr", "TC-X-1", entrada="\n")          # Enter de empezar y se cierra en el paso 1
        self.assertEqual(r.returncode, 3)
        self.assertEqual(self.historial()[-1]["resultado"], "CORTADA")
        self.assertIn("restaura", self.ordenes())               # lo automático se intentó
        self.assertEqual(len(self.estado()["deshacer"]), 1)     # y lo de la mano queda pendiente

    def lanzar(self, dormido):
        (self.casa / f"{dormido}.duerme").touch()
        p = subprocess.Popen([sys.executable, str(GUION), "--raiz", str(self.r), "correr", "TC-X-1"], env=self.env, text=True,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        p.stdin.write("\n" * 20)
        p.stdin.flush()
        fin = time.time() + 20
        while dormido not in self.ordenes() and time.time() < fin:
            time.sleep(0.05)
        self.assertIn(dormido, self.ordenes())
        return p

    def test_corte_a_mitad_con_aviso(self):
        # lanzada en segundo plano desde bash, SIGINT llega ignorada y el hijo la heredaría
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        for s in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            with self.subTest(s.name):
                (self.casa / "orden").unlink(missing_ok=True)
                p = self.lanzar("mide")
                p.send_signal(s)
                out, _ = p.communicate(timeout=30)
                self.assertIn(f"CORTADA: {s.name}", out)
                self.assertEqual(self.ordenes()[-2:], ["restaura", "comprueba"])
                self.assertEqual(self.estado()["estado"], "restaurado")

    def test_corte_a_mitad_sin_aviso(self):
        """Muerte sin limpieza (kill -9, apagón): la siguiente no arranca hasta restaurar, con el paso a mano recordado."""
        p = self.lanzar("mide")
        x = self.cli("correr", "TC-X-1")                        # todavía viva
        self.assertIn("en marcha", x.stderr)
        p.kill()
        p.communicate(timeout=10)
        x = self.cli("correr", "TC-X-1")
        self.assertEqual(x.returncode, 2)
        self.assertIn("se cortó a mitad", x.stderr)
        r = self.cli("restaurar")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("saca la punta del cable rojo".capitalize(), r.stdout)

    def test_corte_durante_la_restauracion_automatica(self):
        p = self.lanzar("restaura")
        (self.casa / "restaura.duerme").unlink()
        p.send_signal(signal.SIGTERM)
        time.sleep(0.5)
        self.assertIsNone(p.poll())                             # la señal no corta la restauración
        p.kill()
        p.communicate(timeout=10)
        self.assertEqual(self.estado()["estado"], "en_curso")
        self.assertEqual(self.cli("restaurar").returncode, 0)

    def test_estado_ilegible_no_es_restaurado(self):
        (self.casa / "villa").mkdir()
        (self.casa / "villa/banco-restauracion.json").write_text("{")
        self.assertEqual(self.cli("correr", "TC-X-1").returncode, 2)
        self.assertEqual(self.cli("restaurar").returncode, 0)


class Fondo(Base):
    """Un programa que mide mientras se hacen los pasos (A-42)."""
    def con_fondo(self, guion, pasos=None, tope=1):
        f = self.r / "scripts/bench/fondo.sh"
        f.write_text("#!/bin/bash\n# candados.py\n" + guion)
        f.chmod(0o755)
        self.guardar(ficha(secuencia=[{"firmware": True}, {"fondo": {"programa": ["scripts/bench/fondo.sh"], "espera": "MIDIÓ"}},
                                      *(pasos or [{"paso": paso()}]), {"fin_fondo": {"tope_min": tope}}]))
        return self.cli("correr", "TC-X-1")

    def test_pasa_y_el_paso_espera_a_que_este_listo(self):
        r = self.con_fondo("sleep 1; date +%s%N > $HOME/listo; echo LISTO-PARA-LAS-MANOS; sleep 1; echo MIDIÓ")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.historial()[-1]["resultado"], "PASA")
        self.assertTrue((self.casa / "listo").exists())

    def test_nunca_listo_no_pide_manos(self):
        r = self.con_fondo("echo no pude; exit 2")
        self.assertEqual(self.historial()[-1]["resultado"], "NO SE PUDO MEDIR")
        self.assertNotIn("PASO 1", r.stdout)

    def test_falla_del_programa(self):
        self.con_fondo("echo LISTO-PARA-LAS-MANOS; sleep 1; exit 1")
        self.assertEqual(self.historial()[-1]["resultado"], "FALLA")

    def con_ventana(self, guion, *entradas):
        """Como con_fondo, con dos pasos, pero la ventana recibe cada entrada (con su espera antes) y luego se cierra."""
        f = self.r / "scripts/bench/fondo.sh"
        f.write_text("#!/bin/bash\n# candados.py\n" + guion)
        f.chmod(0o755)
        self.guardar(ficha(secuencia=[{"firmware": True}, {"fondo": {"programa": ["scripts/bench/fondo.sh"]}}, {"paso": paso()},
                                      {"paso": paso(id="otro")}, {"fin_fondo": {"tope_min": 1}}]))
        p = subprocess.Popen([sys.executable, str(GUION), "--raiz", str(self.r), "correr", "TC-X-1"], env=self.env, text=True,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        for espera, texto in entradas:
            time.sleep(espera)
            p.stdin.write(texto)
            p.stdin.flush()
        return p.communicate(timeout=30)[0]

    def test_termina_antes_del_paso_siguiente(self):
        out = self.con_ventana("echo LISTO-PARA-LAS-MANOS; sleep 2", (0, "\n"), (4, "\n" * 10))
        self.assertEqual(self.historial()[-1]["resultado"], "NO SE PUDO MEDIR")
        self.assertIn("terminó antes del paso «otro»", out)

    def test_ventana_cerrada_no_deja_vivo_el_programa(self):
        self.con_ventana("echo $$ > $HOME/pid; echo LISTO-PARA-LAS-MANOS; exec sleep 60", (0, "\n"))
        self.assertEqual(self.historial()[-1]["resultado"], "CORTADA")
        with self.assertRaises(ProcessLookupError):
            os.kill(int((self.casa / "pid").read_text()), 0)

    def test_no_termina_a_tiempo(self):
        c = object.__new__(C.Corrida)
        pr = subprocess.Popen(["sleep", "30"], stdout=subprocess.PIPE, text=True, start_new_session=True)
        pr.p, pr.trozos, pr.lector = prog("mide"), [], threading.Thread(target=lambda: None)
        pr.lector.start()
        with open(os.devnull, "w") as c.log:
            self.assertEqual(c.terminar(pr, 0.2), (False, None, ""))
        self.assertIsNotNone(pr.poll())

    def test_mira_que_no_coincide_para_sin_mover_nada(self):
        mira = {k: v for k, v in paso(id="mira", verbo="mira").items() if k != "deshacer"}
        self.guardar(ficha(secuencia=[{"firmware": True}, {"paso": mira}, {"paso": paso()}, prog("mide")]))
        for entrada, resultado, rc in (("\nN\n", "NO SE PUDO MEDIR", 2), ("\n", "CORTADA", 2)):   # escribe N, o cierra la ventana
            r = self.cli("correr", "TC-X-1", entrada=entrada)
            self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
            self.assertEqual(self.historial()[-1]["resultado"], resultado)
            self.assertTrue(self.historial()[-1]["banco_restaurado"])
            self.assertNotIn("PASO 2", r.stdout)
            self.assertNotIn("DEJAR COMO ESTABA", r.stdout)
        self.assertIn("escribe N", r.stdout)

    def test_reglas_de_la_ficha(self):
        def malos(*sec):
            return "\n".join(C.revisar_ficha(C.Repo(self.r), ficha(secuencia=[{"firmware": True}, *sec]), "TC-X-1"))
        F, FIN = {"fondo": prog("mide")}, {"fin_fondo": {"tope_min": 5}}
        self.assertEqual(malos(F, {"paso": paso()}, FIN), "")
        self.assertIn("falta «fin_fondo»", malos(F, {"paso": paso()}))
        self.assertIn("sin un «fondo»", malos(FIN))
        self.assertIn("solo van pasos", malos(F, prog("otro"), FIN))
        self.assertIn("tope_min", malos(F, {"fin_fondo": {"tope_min": 0}}))
        self.assertIn("tope_min", malos(F, {"fin_fondo": {}}))
        self.assertIn("no hay «comprobar»", malos(F, {"paso": paso(comprobar=prog("ve"))}, FIN))

    def test_un_paso_que_devuelve_otro_no_se_pide_dos_veces(self):
        vuelta = paso(id="vuelta", verbo="saca", deshacer=None, deshace="puente")
        self.guardar(ficha(secuencia=[{"firmware": True}, {"paso": paso()}, {"paso": vuelta}, prog("mide")]))
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("DEJAR COMO ESTABA", r.stdout)
        malo = ficha(secuencia=[{"firmware": True}, {"paso": dict(vuelta, deshace="nadie")}])
        self.assertIn("paso anterior", "\n".join(C.revisar_ficha(C.Repo(self.r), malo, "TC-X-1")))


class Partes(Base):
    """Una prueba del plan con varias fichas: cada parte tiene su propia última pasada."""
    def parte(self, **k):
        f = ficha(id="TC-X-1.a", prueba="TC-X-1", **k)
        (self.r / "testing/pruebas-fisicas/TC-X-1.a.yaml").write_text(yaml.safe_dump(f, allow_unicode=True))
        return self.cli("repetir", "TC-X-1.a")

    def test_partes(self):
        self.plan["tests"][0].update(status="successful", commit=self.sha()[:7], date="2026-06-01")
        self.guardar()
        self.assertIn("no consta que esta parte", self.parte().stdout)      # el «successful» del plan no la da por pasada
        u = {"commit": self.sha()[:7], "fecha": "2026-06-01", "fuente": "main/nodo.c"}
        r = self.parte(ultima_pasada=u)
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        (self.r / "main/nodo.c").write_text("v2\n")
        self.confirmar()
        self.assertEqual(self.parte(ultima_pasada=u).returncode, 0)
        self.assertIn("no cumple", self.parte(ultima_pasada=dict(u, fuente="no/existe.log")).stderr)
        f = ficha(id="OTRA", prueba="TC-X-1")
        self.assertIn("<ID del plan>.<parte>", "\n".join(C.revisar_ficha(C.Repo(self.r), f, "OTRA")))


class Lanzadores(Base):
    def test_envolver(self):
        L = "scripts/bench/falso.sh"
        self.assertEqual(self.cli("envolver", L, "mide", "--", "true").returncode, 0)
        self.assertEqual(self.estado()["estado"], "restaurado")
        self.assertEqual(self.cli("envolver", "--limpio", "0,1", L, "mide", "--", "false").returncode, 1)
        self.assertEqual(self.estado()["estado"], "restaurado")
        self.assertEqual(self.cli("envolver", L, "mide", "--", "false").returncode, 1)
        self.assertEqual(self.estado()["estado"], "sin_restaurar")
        self.assertEqual(self.cli("restaurar").returncode, 0)
        self.assertEqual(self.ordenes(), ["restaura", "comprueba"])

    def test_envolver_cortado_aunque_la_orden_salga_con_0(self):
        p = subprocess.Popen([sys.executable, str(GUION), "--raiz", str(self.r), "envolver", "scripts/bench/falso.sh", "--", "bash", "-c",
                              'trap "exit 0" TERM; touch "$HOME/listo"; while :; do sleep 0.1; done'], env=self.env, stderr=subprocess.DEVNULL)
        fin = time.time() + 10
        while not (self.casa / "listo").exists() and time.time() < fin:
            time.sleep(0.05)
        p.send_signal(signal.SIGTERM)
        self.assertEqual(p.wait(10), 0)
        self.assertEqual(self.estado()["estado"], "sin_restaurar")

    def test_una_corrida_no_deja_cambios_en_archivos_versionados(self):
        self.cli("correr", "TC-X-1")
        self.git("add", "test-results")
        self.git("commit", "-q", "-m", "evidencia")
        self.cli("correr", "TC-X-1", "--pedida-por-propietario", "otra vez, por favor")
        self.assertEqual(len(self.historial()), 2)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=no"), "")

    def test_envolver_con_el_candado_tomado_por_uno_que_no_pasa_por_aqui(self):
        """medir_falla_adc, sondas_quietas y leer_dac toman el candado sin escribir el estado: el banco no se tocó y no queda «sin restaurar»."""
        (self.casa / "villa").mkdir()
        L = str(self.casa / "villa/banco.lock")
        orden = ("envolver", "scripts/bench/falso.sh", "--", "flock", "-n", L, "touch", str(self.casa / "corrio"))
        p = subprocess.Popen(["flock", L, "sleep", "30"], start_new_session=True)
        try:
            time.sleep(0.3)
            r = self.cli(*orden)
            self.assertEqual(r.returncode, 2)
            self.assertIn("candado del banco está tomado", r.stderr)
            self.assertEqual(self.cli("estado").returncode, 0)
            self.assertFalse((self.casa / "corrio").exists())
        finally:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait()
        self.assertEqual(self.cli(*orden).returncode, 0)            # libre: corre, y el candado llega al hijo
        self.assertTrue((self.casa / "corrio").exists())

    def test_dentro_de_una_corrida_usa_otro_candado(self):
        """Los lanzadores que llama una ficha no chocan con el candado que ya tiene la corrida."""
        (self.r / "scripts/bench/falso.sh").write_text(
            FALSO + f'[ "$1" = mide ] || exit 0\n')
        (self.r / "scripts/bench/hijo.sh").write_text(
            f'#!/bin/bash\n# candados.py\nL="$({sys.executable} {GUION} --raiz . candado scripts/bench/hijo.sh)" || exit 2\n'
            f'{sys.executable} {GUION} --raiz . envolver scripts/bench/hijo.sh -- flock -n "$L" echo dentro > "$HOME/hijo"\n')
        (self.r / "scripts/bench/hijo.sh").chmod(0o755)
        self.config["solo_en_corrida"] = {"scripts/bench/hijo.sh": ["fijo"]}
        self.guardar(ficha(secuencia=[{"firmware": True}, {"programa": ["scripts/bench/hijo.sh"]}]))
        r = self.cli("correr", "TC-X-1")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual((self.casa / "hijo").read_text(), "dentro\n")
        self.assertEqual(self.cli("candado", "scripts/bench/hijo.sh", "fijo").returncode, 2)
        self.assertEqual(self.cli("candado", "scripts/bench/hijo.sh", CANDADO_CORRIDA="inventada").stdout.strip(), str(self.casa / "villa/banco.lock"))

    def test_candado_tomado_por_otra_sesion(self):
        (self.casa / "villa").mkdir()
        p = subprocess.Popen(["flock", str(self.casa / "villa/banco.lock"), "sleep", "30"], start_new_session=True)
        try:
            time.sleep(0.3)
            r = self.cli("correr", "TC-X-1")
            self.assertEqual(r.returncode, 2)
            self.assertIn("candado del banco está tomado", r.stderr)
            self.assertEqual(self.ordenes(), [])
        finally:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait()

    def test_abrir_abre_la_ventana_con_correr(self):
        b = self.t / "bin"
        b.mkdir()
        (b / "wt.exe").write_text('#!/bin/bash\nprintf "%s\\n" "$@" > "$HOME/wt"\n')
        (b / "wt.exe").chmod(0o755)
        r = self.cli("abrir", "TC-X-1", "--pedida-por-propietario", "motivo uno; motivo dos", PATH=f"{b}:{os.environ['PATH']}")
        self.assertEqual(r.returncode, 0, r.stderr)
        w = (self.casa / "wt").read_text()
        self.assertIn("correr\nTC-X-1\n--ventana", w)
        self.assertNotIn(";", w)
        self.assertEqual(self.ordenes(), [])


class RepoReal(unittest.TestCase):
    def test_este_repo_cumple(self):
        r = subprocess.run([sys.executable, str(GUION), "comprobar"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_reposo(self):
        s = importlib.util.spec_from_file_location("reposo", RAIZ / "scripts/bench/comprobar_reposo.py")
        m = importlib.util.module_from_spec(s)
        s.loader.exec_module(m)
        libre = [{"label": "SLOT2", "present": True, "state": "idle"}]
        self.assertEqual(m.que_falta({"active": False}, {"running": False}, {}, libre), [])
        self.assertEqual(len(m.que_falta({"active": True}, {}, {"active": True}, [])), 4)      # un dato que falta no es «apagado»


if __name__ == "__main__":
    unittest.main()
