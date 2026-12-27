"""scripts/bench/protoboard.sh con ssh y scp falsos (sin Pi, sin banco): el ssh lleva ServerAlive, si se
pierde la Pi sale con error (255) y el aviso, el registro se escribe al disco durante la prueba y pasa a ser
el registro si no se puede traer el de la Pi. No toca el banco."""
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
echo "${SSH_AUTH_SOCK:-}" >> "$FAKE_DIR/ssh_agente"
case " $* " in *" -O exit "*) exit 0;; esac
echo "linea 1 de la prueba"; echo "linea 2 de la prueba"
exit "${FAKE_SSH_RC:-0}"
"""
SCP = """#!/bin/bash
echo "$@" >> "$FAKE_DIR/scp_args"
[ "${FAKE_SCP_FALLA:-0}" = 1 ] && case "$*" in *protoboard_agua-*.log*) exit 1;; esac
dest="${@: -1}"; src="${@: -2:1}"
# A-21 §6.1: el registro de la Pi lleva «id_corrida=<id>» (el id sale del nombre remoto); FAKE_SCP_VIEJO = uno viejo, sin id
id="${src##*protoboard_agua-}"; id="${id%.log}"
case "$dest" in
  *.log) if [ "${FAKE_SCP_VIEJO:-0}" = 1 ]; then echo "registro viejo de la Pi" > "$dest"; else printf 'id_corrida=%s\nregistro de la Pi\n' "$id" > "$dest"; fi;;
  *.txt) echo "traza de la Pi" > "$dest";;
esac
exit 0
"""


SSH_ADD = """#!/bin/bash
exit "${FAKE_SSH_ADD_RC:-0}"
"""


def poner_agente(home):
    (home / ".ssh").mkdir(parents=True)
    with socket.socket(socket.AF_UNIX) as s:      # el archivo del socket queda; quien «responde» es el ssh-add falso
        s.bind(str(home / ".ssh/agent.sock"))


class ProtoboardSh(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        (self.tmp / "scripts/bench").mkdir(parents=True)
        (self.tmp / "scripts/ci").mkdir(parents=True)
        (self.tmp / "tests/bench").mkdir(parents=True)
        shutil.copy(RAIZ / "scripts/bench/protoboard.sh", self.tmp / "scripts/bench/")
        shutil.copy(RAIZ / "scripts/bench/verificar_corrida.py", self.tmp / "scripts/bench/")
        shutil.copy(RAIZ / "scripts/bench/candados.py", self.tmp / "scripts/bench/")     # A-41, con una configuración vacía
        (self.tmp / "testing/pruebas-fisicas").mkdir(parents=True)
        (self.tmp / "testing/pruebas-fisicas/config.json").write_text('{"viejos": [], "piezas": {}, "firmware": {}, "restaurar": [], "comprobar": []}')
        (self.tmp / "scripts/ci/ids_nodo.py").write_text("")
        (self.tmp / "tests/bench/protoboard_agua.py").write_text("")
        (self.tmp / ".env").write_text("TESTBENCH_URL=http://banco.invalido:8080\n")
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        for n, c in (("ssh", SSH), ("scp", SCP), ("ssh-add", SSH_ADD)):
            (bin_ / n).write_text(c)
            (bin_ / n).chmod(0o755)
        (self.tmp / "home/villa").mkdir(parents=True)
        poner_agente(self.tmp / "home")
        g = lambda *a: subprocess.run(["git", "-C", str(self.tmp), *a], check=True, capture_output=True)
        g("init", "-q")
        g("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
        self.env = dict(os.environ, PATH=f"{bin_}:{os.environ['PATH']}", HOME=str(self.tmp / "home"),
                        FAKE_DIR=str(self.tmp), TMPDIR=str(self.tmp))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def correr(self, **extra):
        env = dict(self.env, **extra)
        r = subprocess.run(["bash", "scripts/bench/protoboard.sh", "leer_dac"], cwd=self.tmp, env=env,
                           capture_output=True, text=True, timeout=60)
        d = self.tmp / "test-results/protoboard"
        return r, sorted(d.glob("*-vivo.log")), sorted(p for p in d.glob("*.log") if not p.name.endswith("-vivo.log"))

    def test_la_ventana_sin_llave_usa_el_agente_del_banco(self):
        self.correr(SSH_AUTH_SOCK="")
        self.assertEqual({str(self.tmp / "home/.ssh/agent.sock")}, set((self.tmp / "ssh_agente").read_text().split()))
        self.assertIn("BatchMode=yes", (self.tmp / "ssh_args").read_text())      # nunca pide la clave de la Pi

    def test_agente_que_no_responde_o_sin_llave_no_lanza(self):
        for rc in ("1", "2"):
            r, *_ = self.correr(FAKE_SSH_ADD_RC=rc)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("agente de la llave", r.stderr)
        self.assertFalse((self.tmp / "ssh_args").exists() or (self.tmp / "scp_args").exists())

    def test_sin_agente_no_lanza(self):
        (self.tmp / "home/.ssh/agent.sock").unlink()
        r, *_ = self.correr(SSH_AUTH_SOCK="/otro/agente")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertFalse((self.tmp / "ssh_args").exists() or (self.tmp / "scp_args").exists())

    def test_ssh_lleva_serveralive(self):
        self.correr()
        args = (self.tmp / "ssh_args").read_text()
        self.assertIn("ServerAliveInterval=15", args)
        self.assertIn("ServerAliveCountMax=4", args)

    def test_pasa_y_guarda_vivo_y_registro(self):
        r, vivo, reg = self.correr()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASA", r.stdout)
        self.assertIn("linea 2 de la prueba", vivo[0].read_text())
        self.assertIn("registro de la Pi", reg[0].read_text())
        self.assertTrue(reg[0].read_text().startswith("id_corrida="))

    def test_se_pierde_la_pi_sale_con_error_y_aviso(self):
        r, vivo, reg = self.correr(FAKE_SSH_RC="255")
        self.assertEqual(r.returncode, 255)
        self.assertIn("se perdió la conexión con la Pi", r.stdout)
        self.assertIn("NO SE PUDO MEDIR (código 255)", r.stdout)
        self.assertIn("linea 1 de la prueba", vivo[0].read_text())      # lo que se alcanzó a ver quedó en el disco

    def test_sin_registro_de_la_pi_el_vivo_es_el_registro(self):
        r, vivo, reg = self.correr(FAKE_SCP_FALLA="1")
        self.assertIn("queda el registro vivo", r.stdout)
        self.assertEqual(reg[0].read_text(), vivo[0].read_text())

    def test_sin_registro_de_la_pi_no_hay_pasa(self):
        r, _, _ = self.correr(FAKE_SCP_FALLA="1")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("\nPASA", r.stdout)

    def test_registro_viejo_de_la_pi_nunca_es_pasa(self):
        """A-21 §6.1: el /tmp viejo de la Pi no puede dar PASA (el PASA falso del 20-dic-2026)."""
        r, vivo, reg = self.correr(FAKE_SCP_VIEJO="1")
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("NO SE PUDO MEDIR", r.stdout)
        self.assertNotIn("\nPASA", r.stdout)
        self.assertEqual(reg[0].read_text(), vivo[0].read_text())      # queda el registro vivo, no el viejo

    def test_ssh_sin_aviso_de_conexion_compartida(self):
        self.correr()
        self.assertRegex((self.tmp / "ssh_args").read_text(), r"(^| )-q ")

    def test_el_codigo_de_la_prueba_se_conserva(self):
        r, _, _ = self.correr(FAKE_SSH_RC="1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("FALLA", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
