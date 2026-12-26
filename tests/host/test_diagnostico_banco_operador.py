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


class EsperaValido(unittest.TestCase):
    """A-29: no se graba hasta que `nivel` lleve válido; reloj simulado."""
    def correr(self, guion, tope=600.0):
        reloj = [1000.0]
        class M:
            msgs = []
            def bombear(s, espera=0.0):
                reloj[0] += 0.5
                while guion and reloj[0] - 1000.0 >= guion[0][0]:
                    _, top, payload, ret = guion.pop(0)
                    s.msgs.append({"t": reloj[0], "topic": top, "payload": payload, "retain": ret})
        M.msgs = []
        real, db.time.monotonic = db.time.monotonic, lambda: reloj[0]
        try:
            g = db.Grabacion(M(), None, "b")
            ok = g.esperar_valido(tope)
            return ok, g.mensajes(), reloj[0] - 1000.0
        finally:
            db.time.monotonic = real

    SI, NO = '{"valido": true, "v": 250}', '{"valido": false}'

    def test_el_invalido_retenido_no_queda_en_el_historial(self):
        ok, msgs, t = self.correr([(0, "b/nivel", self.NO, True), (30, "b/nivel", self.SI, False),
                                   (90, "b/nivel", self.SI, False)])
        self.assertTrue(ok)
        self.assertGreaterEqual(t, 90)
        self.assertEqual([(m["t"], m["topic"], m["payload"]["valido"]) for m in msgs], [(0, "nivel", True)])

    def test_un_invalido_reinicia_la_cuenta(self):
        ok, _, t = self.correr([(10, "b/nivel", self.SI, False), (40, "b/nivel", self.NO, False),
                                (70, "b/nivel", self.SI, False), (130, "b/nivel", self.SI, False)])
        self.assertTrue(ok)
        self.assertGreaterEqual(t, 130)

    def test_un_solo_valido_o_solo_retenidos_no_bastan(self):
        for guion in ([(10, "b/nivel", self.SI, False)], [(0, "b/nivel", self.SI, True), (80, "b/nivel", self.SI, True)],
                      [(5, "b/nivel", "no es json", False)], []):
            self.assertFalse(self.correr(list(guion), tope=200)[0])

    def test_los_eventos_viejos_no_entran(self):
        ok, msgs, _ = self.correr([(1, "b/evento", '{"tipo": "falla_adc"}', False), (2, "b/estado", '{"x": 1}', True),
                                   (10, "b/nivel", self.SI, False), (70, "b/nivel", self.SI, False)])
        self.assertTrue(ok)
        self.assertEqual(sorted(m["topic"] for m in msgs), ["estado", "nivel"])


class HastaEvento(unittest.TestCase):
    """NIV-04: el programa ve solo que el cable salió; la mano no tiene tope y un evento viejo o de otra placa no cuenta."""
    def test_espera_el_evento_de_esa_placa(self):
        reloj = [1000.0]
        pend = [(3000, '{"tipo": "falla_adc", "ads": "0x49"}'), (5000, "no es json"), (9000, '{"tipo": "falla_adc", "ads": "0x4a"}')]

        class M:
            msgs = [{"t": 0, "topic": "b/evento", "payload": '{"tipo": "falla_adc", "ads": "0x4a"}', "retain": False}]

            def bombear(s, espera=0.0):
                reloj[0] += espera
                while pend and reloj[0] - 1000 >= pend[0][0]:
                    s.msgs.append({"t": reloj[0], "topic": "b/evento", "payload": pend.pop(0)[1], "retain": False})
        real, db.time.monotonic = db.time.monotonic, lambda: reloj[0]
        dicho = []
        db.print = lambda *a, **k: dicho.append(" ".join(map(str, a)))
        try:
            db.Grabacion(M(), None, "b").hasta_evento("falla_adc", ads="0x4a")
        finally:
            db.time.monotonic = real
            db.print = lambda *a, **k: None
        self.assertGreaterEqual(reloj[0], 10000)
        self.assertIn("LISTO-PARA-LAS-MANOS", dicho)


if __name__ == "__main__":
    unittest.main(verbosity=1)
