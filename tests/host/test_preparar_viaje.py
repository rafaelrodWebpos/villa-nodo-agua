"""scripts/bench/preparar_viaje.sh con ssh y scp falsos (sin Pi, sin banco): solo lectura, códigos 0 / 3 / 2 y
el archivo «qué quedó corrido». NO prueba la Pi real (ver la descripción del PR)."""
import fcntl
import json
import os
import re
import pathlib
import shutil
import subprocess
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]

SSH = """#!/bin/bash
echo "$@" >> "$FAKE_DIR/ssh_args"
[ -n "${FAKE_SSH_RC:-}" ] && [ "$FAKE_SSH_RC" != 0 ] && exit "$FAKE_SSH_RC"
case "$*" in
  *pgrep*) printf '%s' "${FAKE_PGREP:-}";;
  *"ls -1"*) printf '%s' "${FAKE_LS:-}";;
esac
exit 0
"""
SCP = """#!/bin/bash
echo "$@" >> "$FAKE_DIR/scp_args"
[ "${FAKE_SCP_FALLA:-0}" = 1 ] && exit 1
dest="${@: -1}"; src="${@: -2:1}"; name="${src##*/}"
echo '{"x": 1}' > "$dest/$name"
exit 0
"""


class PrepararViaje(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        for d in ("scripts/bench", "test-results/banco", "home/villa", "bin"):
            (self.tmp / d).mkdir(parents=True)
        shutil.copy(RAIZ / "scripts/bench/preparar_viaje.sh", self.tmp / "scripts/bench/")
        (self.tmp / ".env").write_text("TESTBENCH_URL=http://banco.invalido:8080\n")
        (self.tmp / "test-results/banco/20261220T121019Z-autodiagnostico.json").write_text(
            json.dumps({"codigo": 0, "frase": "Banco sano: bus y DAC estables (10 de 10).", "hora_rd": "08:10:30"}))
        for n, c in (("ssh", SSH), ("scp", SCP)):
            (self.tmp / "bin" / n).write_text(c)
            (self.tmp / "bin" / n).chmod(0o755)
        g = lambda *a: subprocess.run(["git", "-C", str(self.tmp), *a], check=True, capture_output=True)
        g("init", "-q")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
        self.env = dict(os.environ, PATH=f"{self.tmp / 'bin'}:{os.environ['PATH']}", HOME=str(self.tmp / "home"),
                        FAKE_DIR=str(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def correr(self, **extra):
        return subprocess.run(["bash", "scripts/bench/preparar_viaje.sh"], cwd=self.tmp,
                              env=dict(self.env, **extra), capture_output=True, text=True, timeout=60)

    def estados(self):
        return list((self.tmp / "test-results/banco").glob("*-estado-previo-viaje.json"))

    def test_todo_en_orden_sale_0_y_escribe_el_estado(self):
        r = self.correr(FAKE_LS="/tmp/protoboard_agua-1-abc.log\n/tmp/diagnostico_banco-1-abc.json\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("LISTO PARA APAGAR", r.stdout)
        e = self.estados()
        self.assertEqual(len(e), 1)
        d = json.loads(e[0].read_text())
        self.assertEqual(d["ultimo_autodiagnostico"]["codigo"], 0)
        self.assertEqual(d["archivos_de_la_pi_guardados"], 2)
        self.assertIn("-0400", d["hora_rd"])
        guardados = list((self.tmp / "test-results/banco").glob("pi-tmp-*/*"))
        self.assertEqual(len(guardados), 2)

    def test_solo_lee_en_la_pi(self):
        self.correr(FAKE_LS="/tmp/protoboard_agua-1-abc.log\n")
        for linea in (self.tmp / "ssh_args").read_text().splitlines():
            for prohibido in ("rm ", "shutdown", "reboot", "mv ", "> /tmp", "tee ", "kill"):
                self.assertNotIn(prohibido, linea)
        # ssh y scp: la única copia es de la Pi hacia aquí (destino local, no «rafael@…:»)
        for linea in (self.tmp / "scp_args").read_text().splitlines():
            self.assertNotIn(":test-results", linea)
            self.assertTrue(linea.split()[-1].startswith("test-results/"), linea)

    def test_sin_archivos_en_la_pi_tambien_sale_0(self):
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(list((self.tmp / "test-results/banco").glob("pi-tmp-*")))

    def test_candado_tomado_no_apagar(self):
        lock = self.tmp / "home/villa/banco.lock"
        f = open(lock, "w")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            r = self.correr()
        finally:
            f.close()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("NO APAGAR TODAVÍA", r.stdout)
        self.assertIn("candado", r.stdout)
        self.assertFalse(self.estados())

    def test_arbol_con_cambios_no_apagar(self):
        (self.tmp / "scripts/bench/preparar_viaje.sh").write_text("# cambiado\n")
        subprocess.run(["git", "-C", str(self.tmp), "add", "scripts/bench/preparar_viaje.sh"], check=True)
        subprocess.run(["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "a"], check=True)
        (self.tmp / "scripts/bench/preparar_viaje.sh").write_text("# otro cambio\n")
        # el script del repo de prueba queda distinto de su commit (un cambio sin subir)
        shutil.copy(RAIZ / "scripts/bench/preparar_viaje.sh", self.tmp / "scripts/bench/preparar_viaje.sh")
        r = self.correr()
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("cambios sin commit", r.stdout)

    def test_prueba_corriendo_en_la_pi_no_apagar(self):
        r = self.correr(FAKE_PGREP="1234 python3 /tmp/diagnostico_banco.py TB-DIAG-NIV-05\n")
        self.assertEqual(r.returncode, 3, r.stdout)
        self.assertIn("corriendo en la Pi", r.stdout)
        self.assertFalse(self.estados())

    def test_el_patron_no_se_encuentra_a_si_mismo(self):
        src = (RAIZ / "scripts/bench/preparar_viaje.sh").read_text(encoding="utf-8")
        orden = re.search(r'"(pgrep -af [^"]*)"', src).group(1)
        patron = re.search(r"'([^']*)'", orden).group(1)
        self.assertIsNone(re.search(patron, f"bash -c {orden}"), patron)
        for proceso in ("diagnostico_banco.py", "autodiagnostico_banco.py", "protoboard_agua.py"):
            self.assertIsNotNone(re.search(patron, f"python3 /tmp/{proceso} --x"), proceso)

    def test_pi_sin_respuesta_no_se_pudo_medir(self):
        r = self.correr(FAKE_SSH_RC="255")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("NO SE PUDO MEDIR", r.stdout)
        self.assertIn("ssh-add", r.stdout)
        self.assertNotIn("LISTO PARA APAGAR", r.stdout)

    def test_copia_fallida_no_se_pudo_medir_y_no_dice_listo(self):
        r = self.correr(FAKE_LS="/tmp/protoboard_agua-1-abc.log\n", FAKE_SCP_FALLA="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("no se borró nada", r.stdout)
        self.assertNotIn("LISTO PARA APAGAR", r.stdout)

    def test_sin_env_no_se_pudo_medir(self):
        (self.tmp / ".env").unlink()
        r = self.correr()
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(".env", r.stdout)

    def test_la_salida_no_trae_ip_ni_destino(self):
        r = self.correr(FAKE_LS="/tmp/protoboard_agua-1-abc.log\n")
        self.assertNotIn("banco.invalido", r.stdout + r.stderr)
        self.assertNotRegex(r.stdout, r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")


if __name__ == "__main__":
    unittest.main()
