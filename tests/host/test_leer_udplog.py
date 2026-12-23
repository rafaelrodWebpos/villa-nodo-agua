"""scripts/bench/leer_udplog.sh debe mostrar las líneas MÁS NUEVAS aunque el búfer pase de 2000."""
import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FILTRO = os.path.join(RAIZ, "scripts/bench/leer_udplog_filtro.py")


class LeerUdplog(unittest.TestCase):
    def test_se_queda_con_las_ultimas(self):
        lineas = [{"ts": 1_800_000_000 + i, "source": "a", "line": f"linea-{i:04d}"} for i in range(2500)]
        r = subprocess.run([sys.executable, "-I", FILTRO, "--todo"], input=json.dumps({"ok": True, "lines": lineas}),
                           capture_output=True, text=True, check=True).stdout
        self.assertIn("linea-2499", r)
        self.assertIn("linea-0500", r)
        self.assertNotIn("linea-0499", r)

    def test_pide_el_bufer_entero(self):
        with open(os.path.join(RAIZ, "scripts/bench/leer_udplog.sh"), encoding="utf-8") as f:
            self.assertIn("slot=SLOT2&limit=100000", f.read())


if __name__ == "__main__":
    unittest.main()
