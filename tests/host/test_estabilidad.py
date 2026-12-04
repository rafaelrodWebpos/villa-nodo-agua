"""Nivel host de tests/bench/estabilidad.py (TC-WDT-01): un reinicio del banco (reset=usb,
rst:0x15 USB_UART_CHIP_RESET; upstream #83, #86) no cuenta como fallo del firmware y uno del
watchdog sí, aunque la consola haya perdido la salida anterior (upstream #80). Corre con
`python3 tests/host/test_estabilidad.py`."""
import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "bench"))
import estabilidad as e  # noqa: E402

BASE = "sitio1/zona1/agua-7f9af8"


def msg(t, uptime, reset="usb", estado="online", retain=False, topic=BASE + "/status"):
    return {"t": t, "topic": topic, "retain": retain,
            "payload": json.dumps({"estado": estado, "uptime_s": uptime, "reset": reset})}


def serie(n, t0=1000.0, u0=100, reset="usb"):
    return [msg(t0 + 60 * i, u0 + 60 * i, reset) for i in range(n)]


class TestEstabilidad(unittest.TestCase):
    def test_sin_reinicios(self):
        st = e.status_vivos(serie(10), BASE)
        self.assertEqual(len(st), 10)
        self.assertEqual(e.reinicios_status(st), [])
        self.assertEqual(e.huecos(st, []), [])
        self.assertEqual(e.resets_ajenos(st, "usb"), [])

    def test_filtra_retain_offline_y_otro_topico(self):
        ms = serie(3) + [msg(5000, 1, retain=True), msg(5001, 2, estado="offline"),
                         msg(5002, 3, topic=BASE + "/nivel"), {"t": 5003, "topic": BASE + "/status",
                                                             "retain": False, "payload": "no json"}]
        self.assertEqual(len(e.status_vivos(ms, BASE)), 3)

    def test_reinicio_del_banco_no_es_del_nodo(self):
        ms = serie(5) + [msg(1000 + 60 * 5 + 20, 3, "usb"), msg(1000 + 60 * 6 + 20, 63, "usb")]
        st = e.status_vivos(ms, BASE)
        r = e.reinicios_status(st)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["origen"], "banco")
        self.assertEqual(e.huecos(st, []), [])

    def test_reinicio_jtag_tambien_es_del_banco(self):
        st = e.status_vivos(serie(3) + [msg(1200, 2, "jtag")], BASE)
        self.assertEqual(e.reinicios_status(st)[0]["origen"], "banco")

    def test_watchdog_es_del_nodo_aunque_la_consola_no_lo_vea(self):
        # #80: sin líneas en la consola, el status siguiente dice task_wdt
        ms = serie(5, reset="usb") + [msg(1000 + 60 * 5 + 35, 4, "task_wdt")]
        r = e.reinicios_status(e.status_vivos(ms, BASE))
        self.assertEqual([(x["reset"], x["origen"]) for x in r], [("task_wdt", "nodo")])

    def test_cualquier_otra_causa_es_del_nodo(self):
        for causa in ("panic", "int_wdt", "wdt", "brownout", "sw", "ext", "poweron", "otro", None):
            st = e.status_vivos(serie(2) + [msg(1150, 1, causa)], BASE)
            self.assertEqual(e.reinicios_status(st)[0]["origen"], "nodo", causa)

    def test_uptime_igual_cuenta_como_reinicio(self):
        st = e.status_vivos([msg(1000, 100), msg(1060, 100)], BASE)
        self.assertEqual(len(e.reinicios_status(st)), 1)

    def test_reset_que_cambia_sin_reinicio(self):
        st = e.status_vivos([msg(1000, 100, "usb"), msg(1060, 160, "task_wdt")], BASE)
        self.assertEqual(e.resets_ajenos(st, "usb"), ["task_wdt"])

    def test_huecos_fuera_y_dentro_de_un_corte(self):
        ms = serie(3) + [msg(1000 + 60 * 2 + 400, 100 + 60 * 2 + 400)]   # hueco de 400 s
        st = e.status_vivos(ms, BASE)
        self.assertEqual(e.huecos(st, []), [(1120.0, 400.0)])
        corte = {"t_corte": 1150, "t_vuelta": 1450}
        self.assertEqual(e.huecos(st, [corte]), [])

    def test_rst_de_la_consola(self):
        lineas = ["ESP-ROM:esp32s3-20210327", "rst:0x15 (USB_UART_CHIP_RESET),boot:0x8 (SPI_FAST_FLASH_BOOT)",
                  "rst:0x7 (TG0WDT_SYS_RST),boot:0x8 (SPI_FAST_FLASH_BOOT)",
                  "rst:0xc (RTC_SW_CPU_RST),boot:0x8 (SPI_FAST_FLASH_BOOT)"]
        r = e.rst_consola(lineas)
        self.assertEqual([(x[1], x[3]) for x in r], [("0x15", "banco"), ("0x7", "nodo"), ("0xc", "nodo")])


class TestHuecoDelSuscriptor(unittest.TestCase):
    """Anexo H-97: un hueco de 240 s en los status en vivo porque el suscriptor perdió la red
    (Errno 101) mientras el nodo seguía publicando. Réplica con los tiempos de la corrida
    20261121T232146Z-689e4b9 (relativos a t0 = 0)."""
    T0, U0 = 27427.16, 27420

    def caso(self, retenido=(27600, 27648.47), vivo=(27660, 27667.16), recon=(27648.0,), extra=(), reset="usb",
             red=(27469.0, 27600.0)):   # intentos fallidos de la Vigia (Errno 101, 03:00:29–03:03:34)
        ms = [msg(self.T0 - 60, self.U0 - 60), msg(self.T0, self.U0), msg(vivo[1], vivo[0], reset),
              msg(vivo[1] + 60, vivo[0] + 60, reset)]
        if retenido:
            ms.append(msg(retenido[1], retenido[0], reset, retain=True))
        ms = sorted(ms + list(extra), key=lambda m: m["t"])
        st = e.status_vivos(ms, BASE)
        h = e.huecos(st, [])
        self.assertEqual(len(h), 1)
        return e.separar_huecos(st, ms, BASE, h, [0.0, *recon], list(red))

    def test_replica_h97_es_del_suscriptor(self):
        nodo, sus = self.caso()
        self.assertEqual(nodo, [])
        self.assertEqual(len(sus), 1)
        self.assertEqual(sus[0]["uptime"], (27420, 27600, 27660))
        self.assertAlmostEqual(sus[0]["retenido_antes_s"], 41.3, places=1)

    def test_sin_fallo_de_red_de_la_laptop_es_del_nodo(self):
        # el nodo (o el AP o el broker) se cayó y el suscriptor se reconectó, pero la API del
        # banco siguió respondiendo: la red de la laptop no falló, el hueco es del nodo
        nodo, sus = self.caso(red=())
        self.assertEqual(sus, [])
        self.assertIn("sin fallo de red", nodo[0]["motivo"])

    def test_fallo_de_red_fuera_del_hueco_es_del_nodo(self):
        self.assertEqual(self.caso(red=(20000.0,))[1], [])

    def test_sin_retenido_es_del_nodo(self):
        nodo, sus = self.caso(retenido=None)
        self.assertEqual(sus, [])
        self.assertIn("sin status retenido", nodo[0]["motivo"])

    def test_retenido_viejo_es_del_nodo(self):
        # el nodo dejó de publicar tras uptime 27480: el retenido que entrega el broker es viejo
        nodo, sus = self.caso(retenido=(27480, 27648.47))
        self.assertEqual(sus, [])
        self.assertIn("antes de la reconexión", nodo[0]["motivo"])

    def test_retenido_de_antes_del_hueco_es_del_nodo(self):
        nodo, _ = self.caso(retenido=(27400, 27648.47))
        self.assertIn("fuera de", nodo[0]["motivo"])

    def test_salto_de_uptime_es_del_nodo(self):
        # reinicio del nodo dentro del hueco (el del banco, reset=usb, ya lo aparta huecos())
        nodo, sus = self.caso(retenido=(30, 27648.47), vivo=(60, 27667.16), reset="task_wdt")
        self.assertEqual(sus, [])
        self.assertIn("uptime_s avanza", nodo[0]["motivo"])

    def test_uptime_parado_es_del_nodo(self):
        # el nodo se colgó 180 s sin reiniciar: el uptime_s se publica pero el reloj avanzó más
        nodo, _ = self.caso(vivo=(27480, 27667.16), retenido=(27470, 27648.47))
        self.assertIn("uptime_s avanza", nodo[0]["motivo"])

    def test_reconexion_fuera_del_hueco_es_del_nodo(self):
        nodo, sus = self.caso(recon=(1000.0,))
        self.assertEqual(sus, [])
        self.assertIn("sin reconexión", nodo[0]["motivo"])

    def test_retenido_offline_no_cuenta(self):
        off = {"t": 27648.47, "topic": BASE + "/status", "retain": True,
               "payload": json.dumps({"estado": "offline", "uptime_s": 27600})}
        nodo, sus = self.caso(retenido=None, extra=[off])
        self.assertEqual(sus, [])


class Reloj:
    def __init__(self):
        self.t, self.esperas = 1000.0, []

    def __call__(self):
        return self.t

    def dormir(self, s):
        self.esperas.append(s)
        self.t += s


def llamada(reloj, fallos, error=ConnectionResetError("reset by peer"), dura=1.0):
    """fn que falla las primeras `fallos` veces (cada intento dura `dura` s) y luego responde."""
    n = {"i": 0}

    def fn():
        reloj.t += dura
        n["i"] += 1
        if n["i"] <= fallos:
            raise error
        return {"active": True}
    return fn


class TestVigia(unittest.TestCase):
    def setUp(self):
        self.r = Reloj()
        self.v = e.Vigia((OSError,), reloj=self.r, dormir=self.r.dormir)

    def test_sin_errores_no_registra(self):
        self.assertEqual(self.v.llamar("ap", llamada(self.r, 0)), (True, {"active": True}))
        self.assertEqual(self.v.eventos, [])
        self.assertFalse(self.v.caido())

    def test_transitorio_recuperado_queda_en_la_evidencia(self):
        ok, _ = self.v.llamar("wifi/ap_status", llamada(self.r, 2))
        self.assertTrue(ok)
        self.assertEqual(self.r.esperas, [5, 10])
        self.assertEqual([x.get("intento") for x in self.v.eventos], [1, 2, None])
        self.assertTrue(self.v.eventos[-1]["recuperado"])
        self.assertIn("ConnectionResetError", self.v.eventos[0]["error"])
        self.assertFalse(self.v.caido())

    def test_tres_reintentos_5_10_20_y_luego_falla(self):
        ok, val = self.v.llamar("ap", llamada(self.r, 99))
        self.assertEqual((ok, val), (False, None))
        self.assertEqual(self.r.esperas, [5, 10, 20])
        self.assertEqual(len(self.v.eventos), 4)
        self.assertFalse(self.v.caido())          # ~39 s sin responder: aún no

    def test_caido_solo_tras_mas_de_2_min_seguidos(self):
        fn = llamada(self.r, 99)
        self.v.llamar("ap", fn)
        self.r.t += 30
        self.v.llamar("ap", fn)                   # ~108 s desde el primer fallo
        self.assertFalse(self.v.caido())
        self.r.t += 30
        self.v.llamar("ap", fn)                   # > 120 s
        self.assertTrue(self.v.caido())

    def test_una_respuesta_reinicia_la_cuenta(self):
        self.v.llamar("ap", llamada(self.r, 99))
        self.r.t += 60
        self.assertTrue(self.v.llamar("ap", llamada(self.r, 0))[0])
        self.assertIsNone(self.v.sin_respuesta_desde)
        self.r.t += 200
        self.assertFalse(self.v.caido())

    def test_un_error_no_transitorio_no_se_traga(self):
        with self.assertRaises(KeyError):
            self.v.llamar("ap", llamada(self.r, 1, error=KeyError("x")))


if __name__ == "__main__":
    unittest.main(verbosity=1)
