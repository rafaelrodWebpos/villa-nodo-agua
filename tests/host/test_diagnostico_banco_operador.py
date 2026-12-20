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
    """A-21 §6.2: el caso 05 se dice como lista numerada en orden cronológico, una acción por número,
    contada desde el Enter de Rafael; sin cubeta, llave ni litros; sin «antes de» ni condiciones sueltas."""

    def secuencia(self):
        class G:
            def __init__(self):
                self.operador_txt, self.pasos, self.total = [], [], None

            def lazo(self, ma): pass
            def esperar(self, s): pass
            def operador(self, t): self.operador_txt.append(t)
            def guiado(self, total, pasos): self.total, self.pasos = total, pasos
        g = G()
        db.caso_05(g)
        return g

    def textos(self):
        g = self.secuencia()
        return g.operador_txt + [t for _, t in g.pasos] + [db.DESHACER["TB-DIAG-NIV-05"]]

    def test_sin_cubeta_ni_llave_ni_litros(self):
        for t in self.textos():
            baja = t.lower()
            for malo in ("cubeta", "llave", "manguera", " l ", " l.", "litros"):
                self.assertNotIn(malo, baja + " ")

    def test_cinco_pasos_numerados_en_orden(self):
        for n, t in enumerate(self.textos(), 1):
            self.assertTrue(t.startswith(f"PASO {n} de 5:"), t)

    def test_pide_aire_galones_y_enter_sin_prisa(self):
        t = self.textos()
        self.assertIn("Enter", t[0])
        self.assertIn("No hay prisa", t[0])
        self.assertIn("aire", t[2])
        self.assertIn("galones", t[2])

    def test_los_tiempos_se_cuentan_desde_el_enter(self):
        g = self.secuencia()
        self.assertEqual([t for t, _ in g.pasos], [0, 60, 480])
        self.assertEqual(g.total, 600)
        self.assertIn("60 segundos", g.pasos[0][1])
        self.assertIn("minuto 8:00", g.pasos[1][1])
        self.assertIn("minuto 10:00", g.pasos[2][1])

    def test_sin_condiciones_sueltas(self):
        for t in self.textos():
            baja = t.lower()
            self.assertNotIn("antes de", baja)
            self.assertNotIn("en menos de", baja)


class RelojGuiado(unittest.TestCase):
    def test_dice_cada_paso_a_su_hora_y_el_reloj_cada_10_s(self):
        impresos = []
        db.print = lambda *a, **k: impresos.append(" ".join(map(str, a)))
        try:
            reloj = [0.0]
            real = db.time.monotonic
            db.time.monotonic = lambda: reloj[0]

            class M:
                def bombear(self, espera=0.0):
                    reloj[0] += 0.5
            g = db.Grabacion(M(), None, "b")
            g.t0 = 0.0
            g.guiado(30, [(0, "PASO A"), (12, "PASO B")], cada_s=10)
        finally:
            db.time.monotonic = real
            db.print = lambda *a, **k: None
        relojes = [x for x in impresos if "desde tu Enter" in x]
        self.assertEqual(len(relojes), 3)                       # 0:00, 0:10, 0:20
        self.assertIn("t = 0:00 desde tu Enter", relojes[0])
        self.assertIn("t = 0:10 desde tu Enter", relojes[1])
        notas = " | ".join(g.notas)
        self.assertLess(notas.index("PASO A"), notas.index("PASO B"))
        self.assertRegex(notas, r"\[ *1[2-3]\.\d s\] PASO B")          # a los 12 s


if __name__ == "__main__":
    unittest.main(verbosity=1)
