"""scripts/bench/diagnostico.sh con ssh y scp falsos (sin Pi, sin banco). A-21 §6.1: el historial traído de la Pi
solo vale si trae el id de ESTA corrida; el /tmp viejo de la Pi nunca puede dar PASA (el PASA falso del
20-dic-2026). Sin la IP del banco en pantalla (ssh -q). No toca el banco."""
import json
import os
import pathlib
import shutil
import socket
import subprocess
import tempfile
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]

SSH = """#!/bin/bash
echo "$@" >> "$FAKE_DIR/ssh_args"
exit "${FAKE_SSH_RC:-0}"
"""
SCP = """#!/bin/bash
echo "$@" >> "$FAKE_DIR/scp_args"
dest="${@: -1}"; src="${@: -2:1}"
case "$src" in
  *diagnostico_banco-*.json)
    [ "${FAKE_SCP_FALLA:-0}" = 1 ] && exit 1
    id="${src##*diagnostico_banco-}"; id="${id%.json}"
    if [ "${FAKE_SCP_VIEJO:-0}" = 1 ]; then echo '[{"caso": "TB-DIAG-NIV-05", "mensajes": [], "notas": ["Abre la llave y pasa la cubeta"]}]' > "$dest"
    else echo "[{\\"caso\\": \\"TB-DIAG-NIV-05\\", \\"id_corrida\\": \\"$id\\", \\"mensajes\\": [], \\"notas\\": []}]" > "$dest"; fi;;
esac
exit 0
"""


SSH_ADD = """#!/bin/bash
exit "${FAKE_SSH_ADD_RC:-0}"
"""


class DiagnosticoSh(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        for d in ("scripts/bench", "scripts/ci", "scripts/diagnostico", "tests/bench", "home/villa", "bin"):
            (self.tmp / d).mkdir(parents=True)
        for f in ("diagnostico.sh", "verificar_corrida.py"):
            shutil.copy(RAIZ / "scripts/bench" / f, self.tmp / "scripts/bench/")
        (self.tmp / "scripts/ci/ids_nodo.py").write_text("")
        shutil.copy(RAIZ / "scripts/bench/candados.py", self.tmp / "scripts/bench/")     # A-41, con una configuración vacía
        (self.tmp / "testing/pruebas-fisicas").mkdir(parents=True)
        (self.tmp / "testing/pruebas-fisicas/config.json").write_text('{"viejos": [], "piezas": {}, "firmware": {}, "restaurar": [], "comprobar": []}')
        (self.tmp / "scripts/diagnostico/verificar_banco.py").write_text("print('PASA TB-DIAG-NIV-05 (verificador falso)')\n")
        (self.tmp / "tests/bench/protoboard_agua.py").write_text("")
        (self.tmp / "tests/bench/diagnostico_banco.py").write_text("")
        (self.tmp / ".env").write_text("TESTBENCH_URL=http://banco.invalido:8080\nBENCH_BASE=sitio1/zona1/nodo\n")
        for n, c in (("ssh", SSH), ("scp", SCP), ("ssh-add", SSH_ADD)):
            (self.tmp / "bin" / n).write_text(c)
            (self.tmp / "bin" / n).chmod(0o755)
        (self.tmp / "home/.ssh").mkdir()
        with socket.socket(socket.AF_UNIX) as s:
            s.bind(str(self.tmp / "home/.ssh/agent.sock"))
        g = lambda *a: subprocess.run(["git", "-C", str(self.tmp), *a], check=True, capture_output=True)
        g("init", "-q")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
        self.env = dict(os.environ, PATH=f"{self.tmp / 'bin'}:{os.environ['PATH']}", HOME=str(self.tmp / "home"),
                        FAKE_DIR=str(self.tmp), TMPDIR=str(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def correr(self, **extra):
        return subprocess.run(["bash", "scripts/bench/diagnostico.sh", "TB-DIAG-NIV-05"], cwd=self.tmp,
                              env=dict(self.env, **extra), capture_output=True, text=True, timeout=60)

    def test_historial_de_esta_corrida_pasa_por_el_verificador(self):
        r = self.correr()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASA TB-DIAG-NIV-05", r.stdout)

    def test_historial_viejo_de_la_pi_nunca_es_pasa(self):
        r = self.correr(FAKE_SCP_VIEJO="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("NO SE PUDO MEDIR", r.stdout)
        self.assertNotIn("PASA", r.stdout)

    def test_sin_historial_de_la_pi_no_se_pudo_medir(self):
        r = self.correr(FAKE_SCP_FALLA="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("NO SE PUDO MEDIR", r.stdout)
        self.assertNotIn("PASA", r.stdout)

    def test_la_corrida_lleva_su_id_y_un_nombre_remoto_propio(self):
        self.correr()
        args = (self.tmp / "ssh_args").read_text()
        self.assertRegex(args, r"--id-corrida [0-9]+-[0-9a-f]+")
        self.assertRegex(args, r"--salida /tmp/diagnostico_banco-[0-9]+-[0-9a-f]+\.json")
        self.assertNotIn("--salida /tmp/diagnostico_banco.json", args)

    def test_ssh_sin_aviso_de_conexion_compartida(self):
        self.correr()
        self.assertRegex((self.tmp / "ssh_args").read_text(), r"(^| )-q ")


if __name__ == "__main__":
    unittest.main(verbosity=1)
