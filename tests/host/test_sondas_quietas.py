"""A-30: la decisión de la ventana de sondas quietas, con registros inventados. No toca el banco."""
import contextlib
import datetime
import io
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts" / "bench"))
import leer_sondas as ls  # noqa: E402
import sondas_quietas as sq  # noqa: E402

BASE = datetime.datetime(2026, 1, 1, 12, 0, 0, tzinfo=sq.RD).timestamp()
INI, FIN = BASE, BASE + 600
SECAS = [(-100 + n, f"nodo: son: s{n} seca") for n in range(1, 9)]
LATIDO = [(t, "nodo: vivo") for t in range(5, 600, 10)]


def log(entradas, ms=lambda t: int((t + 1000) * 1000)):
    out = []
    for t, texto in sorted(entradas):
        h = datetime.datetime.fromtimestamp(BASE + t, sq.RD).strftime("%Y-%m-%d %I:%M:%S %p")
        out.append(f"{h} RD [nodo1] I ({ms(t)}) {texto}")
    return "# encabezado\n" + "\n".join(out)


class Ventana(unittest.TestCase):
    def c(self, entradas, **k):
        return sq.decidir(log(entradas, **k), INI, FIN)[0]

    def test_quietas_y_secas_pasa(self):
        self.assertEqual(self.c(SECAS + LATIDO), sq.PASA)

    def test_un_cambio_en_la_ventana_no_pasa_aunque_vuelva(self):
        e = SECAS + LATIDO + [(100, "nodo: son: s1 mojada"), (101, "nodo: son: s1 seca")]
        self.assertEqual(self.c(e), sq.NO_PASA)

    def test_quieta_pero_mojada_no_pasa(self):
        self.assertEqual(self.c(SECAS + LATIDO + [(-10, "nodo: son: s3 mojada")]), sq.NO_PASA)

    def test_falta_el_estado_de_una_sonda(self):
        self.assertEqual(self.c(SECAS[:-1] + LATIDO), sq.NO_CONCLUYENTE)

    def test_sin_lineas_o_con_hueco(self):
        self.assertEqual(self.c(SECAS), sq.NO_CONCLUYENTE)
        self.assertEqual(self.c(SECAS + LATIDO[:30]), sq.NO_CONCLUYENTE)
        self.assertEqual(self.c(SECAS + LATIDO[:10] + LATIDO[30:]), sq.NO_CONCLUYENTE)

    def test_un_hueco_corto_se_tolera(self):
        self.assertEqual(self.c(SECAS + LATIDO[:10] + LATIDO[14:]), sq.PASA)

    def test_reinicio_en_la_ventana(self):
        ms = lambda t: int((t + 1000) * 1000) if t < 300 else int(t)
        self.assertEqual(self.c(SECAS + LATIDO + [(302, "nodo: son: s1 seca")], ms=ms), sq.NO_CONCLUYENTE)

    def test_una_linea_con_contador_atrasado_no_es_reinicio(self):
        ms = lambda t: 400_000 if t == 305 else int((t + 1000) * 1000)
        self.assertEqual(self.c(SECAS + LATIDO, ms=ms), sq.PASA)

    def test_lo_posterior_a_la_ventana_no_cuenta(self):
        self.assertEqual(self.c(SECAS + LATIDO + [(605, "nodo: son: s1 mojada")]), sq.PASA)

    def r(self, entradas, sondas, online=True):
        return sq.decidir(log(entradas), INI, FIN, {"online": online, "sondas": sondas})[0]

    def test_tras_un_reinicio_los_retenidos_dan_el_estado(self):
        secas = {str(n): "seca" for n in range(1, 9)}
        self.assertEqual(self.r(LATIDO, secas), sq.PASA)
        self.assertEqual(self.r(LATIDO, {**secas, "3": "mojada"}), sq.NO_PASA)
        self.assertEqual(self.r(LATIDO, {k: v for k, v in secas.items() if k != "8"}), sq.NO_CONCLUYENTE)
        self.assertEqual(self.r(LATIDO, secas, online=False), sq.NO_CONCLUYENTE)
        self.assertEqual(self.r(LATIDO + [(100, "nodo: son: s1 mojada")], secas), sq.NO_PASA)

    def test_resumir_los_retenidos(self):
        base = "a/b/n1"
        msgs = [(f"{base}/status", '{"estado":"online"}'), (f"{base}/fuga/1", '{"estado":"seca"}'),
                (f"{base}/fuga/9", '{"estado":"seca"}'), (f"{base}/fuga/2", "no es json")]
        self.assertEqual(ls.resumir(msgs), {"online": True, "sondas": {"1": "seca"}})
        self.assertFalse(ls.resumir([(f"{base}/status", '{"estado":"offline"}')])["online"])
        self.assertIsNone(ls.resumir(msgs + [("a/b/n2/status", '{"estado":"online"}')]))
        self.assertIsNone(ls.resumir([]))

    def test_la_imagen_no_mete_su_saludo_en_lo_leido(self):
        sh = (pathlib.Path(__file__).resolve().parents[2] / "scripts" / "bench" / "sondas_quietas.sh").read_text()
        self.assertIn("--entrypoint /opt/bench-venv/bin/python", sh)      # su entrypoint escribe en la salida

    def test_lo_ilegible_se_dice(self):
        with tempfile.TemporaryDirectory() as d:
            reg, ret = pathlib.Path(d, "r.txt"), pathlib.Path(d, "r.json")
            reg.write_text(log(SECAS + LATIDO), encoding="utf-8")
            ret.write_text("Activando…\n{}", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as salida:
                codigo = sq.main([str(reg), str(INI), str(FIN), str(ret)])
        self.assertEqual(codigo, sq.PASA)
        self.assertIn("no se entiende", salida.getvalue())


if __name__ == "__main__":
    unittest.main()
