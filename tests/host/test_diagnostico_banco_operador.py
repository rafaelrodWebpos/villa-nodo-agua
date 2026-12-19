"""tests/bench/diagnostico_banco.py: la espera del Enter del operador sigue enviando señal de vida MQTT
(sin eso mosquitto corta a los 90 s y la prueba muere), y los avisos del caso 05 son de aire y galones.
No toca el banco."""
import io
import os
import pathlib
import sys
import threading
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import diagnostico_banco as db  # noqa: E402

db.print = lambda *a, **k: None


class MqttFalso:
    def __init__(self, cae_tras=None):
        self.llamadas, self.cae_tras = 0, cae_tras

    def bombear(self, espera=0.0):
        self.llamadas += 1
        if self.cae_tras is not None and self.llamadas > self.cae_tras:
            raise ConnectionError("el broker cerró la conexión")
        time.sleep(min(espera, 0.02))


def con_stdin(texto_tras):
    """Pone un pipe como stdin; escribe `texto_tras[1]` tras `texto_tras[0]` s. Devuelve (viejo, hilo)."""
    r, w = os.pipe()
    viejo, db.sys.stdin = db.sys.stdin, os.fdopen(r)

    def escribir():
        time.sleep(texto_tras[0])
        try:
            os.write(w, texto_tras[1].encode())
        except BrokenPipeError:                      # el caso ya terminó (p. ej. broker caído) y cerró el pipe
            pass
        finally:
            os.close(w)
    h = threading.Thread(target=escribir)
    h.start()
    return viejo, h


class Operador(unittest.TestCase):
    def prueba(self, mqtt, retraso, texto="\n"):
        g = db.Grabacion(mqtt, None, "b")
        viejo, h = con_stdin((retraso, texto))
        try:
            g.operador("haz algo")
        finally:
            db.sys.stdin = viejo
            h.join()
        return g

    def test_bombea_mientras_espera_el_enter(self):
        m = MqttFalso()
        g = self.prueba(m, 0.6)
        self.assertGreaterEqual(m.llamadas, 10)            # señal de vida continua durante la espera
        self.assertIn("operador listo", g.notas[-1])

    def test_enter_inmediato_termina(self):
        m = MqttFalso()
        self.prueba(m, 0.0)
        self.assertLessEqual(m.llamadas, 3)

    def test_broker_caido_durante_la_espera_se_nota(self):
        with self.assertRaises(ConnectionError):
            self.prueba(MqttFalso(cae_tras=3), 1.0)

    def test_entrada_cerrada_no_cuelga(self):
        with self.assertRaises(EOFError):
            self.prueba(MqttFalso(), 0.1, texto="")


class TextosAire(unittest.TestCase):
    def textos(self):
        class G:
            avisos = []

            def lazo(self, ma): pass
            def esperar(self, s): pass
            def operador(self, t): self.avisos.append(t)
        g = G()
        db.caso_05(g)
        return g.avisos + [db.DESHACER["TB-DIAG-NIV-05"]]

    def test_sin_cubeta_ni_llave_ni_litros(self):
        for t in self.textos():
            baja = t.lower()
            for malo in ("cubeta", "llave", "manguera", " l ", " l.", "litros"):
                self.assertNotIn(malo, baja + " ")

    def test_pide_aire_galones_y_enter_antes_de_soplar(self):
        t = self.textos()[0]
        self.assertIn("aire", t)
        self.assertIn("galones", t)
        self.assertIn("Enter", t)


if __name__ == "__main__":
    unittest.main(verbosity=1)
