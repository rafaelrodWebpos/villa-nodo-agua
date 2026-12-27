#!/usr/bin/env python3
"""A-34 F1 · pruebas de host del diagnóstico guiado: formato de los procedimientos, motor de reglas
con historiales simulados para cada código (y sus negativos), adaptador MQTT, guía paso a paso y
el verificador de las grabaciones del banco (con grabaciones simuladas)."""
import copy
import os
import random
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "diagnostico"))
sys.path.insert(0, os.path.join(RAIZ, "scripts", "diagnostico"))

from esquema import cargar, validar  # noqa: E402
from motor import DIA, H, Guia, desde_mqtt, diagnosticar  # noqa: E402
import verificar_banco  # noqa: E402

PROCS, ERRORES = cargar()
POR_CODIGO = {p["codigo"]: p for p in PROCS}


def muestras(senal, puntos):
    return [{"t": float(t), "senal": senal, "valor": v} for t, v in puntos]


def lazo(tramos, paso=2.0, t0=0.0):
    """nivel_ma por tramos [(segundos, mA)], una muestra cada `paso` s."""
    out, t = [], t0
    for dur, ma in tramos:
        fin = t + dur
        while t < fin:
            out.append((t, ma))
            t += paso
    return muestras("nivel_ma", out)


def codigos(h, procs=None, ahora=None):
    return [d["codigo"] for d in diagnosticar(h, procs or PROCS, ahora)]


class Formato(unittest.TestCase):
    def test_los_seis_validos(self):
        self.assertEqual(ERRORES, [])
        self.assertEqual(sorted(POR_CODIGO), [f"AGU-NIV-0{i}" for i in range(1, 7)])

    def test_errores_detectados(self):
        base = POR_CODIGO["AGU-NIV-01"]
        casos = {
            "falta «debes_ver»": lambda p: p["pasos"][0].pop("debes_ver"),
            "que no existe": lambda p: p["pasos"][0].__setitem__("si", 99),
            "ciclo": lambda p: p["pasos"][1].__setitem__("si", 1),
            "confirmar_breaker": lambda p: p["pasos"][1].__setitem__("riesgo", "solo_tecnico"),
            "bar": lambda p: p["pasos"][1].__setitem__("debes_ver", "Entre 2 y 3 bar"),
            "no sale en ningún paso": lambda p: p["causas"].append({"id": "x", "texto": "x"}),
            "preventivo": lambda p: p.__setitem__("modo", "preventivo"),
            "encender la sauna": lambda p: p["pasos"][0].__setitem__("accion", "Enciende la sauna 5 min"),
            "confirmar: true": lambda p: p["pasos"][0].__setitem__("accion", "Abre la válvula general"),
            "inalcanzable": lambda p: p["pasos"].append({"id": 9, "accion": "a", "debes_ver": "b",
                                                         "si": {"procedimiento": "AGU-NIV-04"},
                                                         "no": {"procedimiento": "AGU-NIV-04"}}),
            "desconocido": lambda p: p["pasos"][2].__setitem__("si", {"procedimiento": "AGU-XXX-99"}),
        }
        for msg, romper in casos.items():
            p = copy.deepcopy(base)
            romper(p)
            errs = validar(p, "AGU-NIV-01.yaml", list(POR_CODIGO))
            self.assertTrue(any(msg in e for e in errs), f"{msg}: {errs}")

    def test_cada_paso_con_debes_ver_y_una_salida(self):
        for p in PROCS:
            for x in p["pasos"]:
                self.assertTrue(x["debes_ver"].strip(), (p["codigo"], x["id"]))


class Lazo(unittest.TestCase):
    def test_normal_sin_diagnostico(self):
        h = lazo([(3600, 12.0)])
        self.assertEqual(codigos(h), [])

    def test_niv01_lazo_abierto_fijo(self):
        h = lazo([(300, 12.0), (120, 0.0)])
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-01"])
        self.assertEqual((d[0]["tipo"], d[0]["patron"]), ("falta", "fija"))
        self.assertEqual(d[0]["causas"][0], "borne_flojo")
        self.assertEqual(d[0]["alternativas"], [])

    def test_caida_corta_no_cuenta(self):
        self.assertEqual(codigos(lazo([(300, 12.0), (6, 0.0), (300, 12.0)])), [])

    def test_3_9_ma_es_valido(self):
        self.assertEqual(codigos(lazo([(600, 3.9)])), [])

    def test_ya_recuperado_un_solo_episodio(self):
        self.assertEqual(codigos(lazo([(300, 12.0), (60, 0.0), (600, 12.0)])), [])

    def test_invalido_sin_ma_da_01_con_alternativa_03(self):
        h = lazo([(300, 12.0), (120, "invalido")])
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-01"])
        self.assertEqual(d[0]["alternativas"], ["AGU-NIV-03"])

    def test_niv02_va_y_viene_en_una_hora(self):
        h = lazo([(60, 12.0), (15, 0.0)] * 5)
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-02"])
        self.assertEqual(d[0]["patron"], "intermitente")
        self.assertGreater(d[0]["evidencia"]["max_cambios_hora"], 3)

    def test_niv02_episodios_en_el_dia_y_la_lluvia(self):
        tr = []
        for _ in range(3):                     # 3 caídas de 20 min en el día, separadas por horas
            tr += [(4 * H, 12.0), (20 * 60, 0.0)]
        tr += [(H, 12.0)]
        h = lazo(tr, paso=30.0)
        lluvias, t = [], 0.0
        for _ in range(3):
            lluvias += [(t + 4 * H - 600, True), (t + 4 * H + 1500, False)]
            t += 4 * H + 1200
        h += muestras("lluvia", [(0, False)] + lluvias)
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-02"])
        self.assertEqual(d[0]["evidencia"]["episodios"], 3)
        self.assertEqual(d[0]["evidencia"]["contexto"]["lluvia"], 1.0)

    def test_niv03_mas_de_20_5(self):
        d = diagnosticar(lazo([(300, 12.0), (120, 21.0)]), PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-03"])
        self.assertEqual((d[0]["tipo"], d[0]["causas"][0]), ("fuera_rango", "agua_conector"))

    def test_20_5_justo_es_valido(self):
        self.assertEqual(codigos(lazo([(600, 20.5)])), [])

    def test_niv04_prevalece_sobre_el_lazo(self):
        h = lazo([(300, 12.0), (120, "invalido")]) + muestras("adc_0x4a", [(0, "ok"), (300, "falla")])
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-04"])
        self.assertEqual(d[0]["causas"][0], "cable_i2c_suelto")

    def test_niv04_recuperado_sin_diagnostico(self):
        h = muestras("adc_0x4a", [(0, "ok"), (100, "falla"), (160, "ok"), (400, "ok")])
        self.assertEqual(codigos(h), [])


def dia_con_consumo(dias, nivel, consumo_dia_gal, paso=600.0):
    """nivel_cm según la función nivel(t) y un medidor que suma consumo_dia_gal repartido de 8 a 20 h."""
    h, total, t = [], 0.0, 0.0
    while t <= dias * DIA:
        hora = (t % DIA) / H
        h.append({"t": t, "senal": "nivel_cm", "valor": nivel(t)})
        h.append({"t": t, "senal": "medidor_gal", "valor": total})
        if 8 <= hora < 20:
            total += consumo_dia_gal * paso / (12 * H)
        t += paso
    return h


class Atascada(unittest.TestCase):
    def test_niv05_nivel_fijo_con_consumo(self):
        h = dia_con_consumo(1.05, lambda t: 150.0 + (0.4 if int(t / 600) % 2 else 0.0), 80)
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-05"])
        self.assertEqual((d[0]["tipo"], d[0]["causas"][0]), ("atascada", "venteo_tapado"))

    def test_poco_consumo_no_es_atascada(self):
        self.assertEqual(codigos(dia_con_consumo(1.05, lambda t: 150.0, 26)), [])

    def test_nivel_que_baja_con_consumo_no_es_atascada(self):
        self.assertEqual(codigos(dia_con_consumo(1.05, lambda t: 150.0 - t / H, 80)), [])

    def test_historial_corto_no_decide(self):
        self.assertEqual(codigos(dia_con_consumo(0.5, lambda t: 150.0, 240)), [])


class Deriva(unittest.TestCase):
    @staticmethod
    def nivel_con_fuga(cm_dia):
        """Baja con el consumo (de día), sube con el llenado a las 21 h y además pierde cm_dia sin
        consumo, de noche; con ruido de ± 0,3 cm (al azar, con semilla fija)."""
        def f(t):
            hora = (t % DIA) / H
            base = 200.0 - min(max(hora - 8, 0), 12) * 2.0 if hora < 21 else 200.0
            noche = (hora - 21) if hora >= 21 else (hora + 3 if hora < 8 else 11)
            ruido = random.Random(int(t)).uniform(-0.3, 0.3)
            return base - cm_dia * noche / 11 + ruido
        return f

    def test_niv06_deriva_tres_semanas(self):
        h = dia_con_consumo(21, self.nivel_con_fuga(1.0), 106)
        d = diagnosticar(h, PROCS)
        self.assertEqual([x["codigo"] for x in d], ["AGU-NIV-06"])
        self.assertEqual((d[0]["patron"], d[0]["modo"], d[0]["causas"][0]), ("deriva", "preventivo", "fuga_cisterna"))

    def test_sin_fuga_no_hay_deriva(self):
        self.assertEqual(codigos(dia_con_consumo(21, self.nivel_con_fuga(0.0), 106)), [])

    def test_menos_de_14_dias_no_decide(self):
        self.assertEqual(codigos(dia_con_consumo(10, self.nivel_con_fuga(1.0), 106)), [])


class Mqtt(unittest.TestCase):
    def test_adaptador(self):
        m = [{"t": 0, "topic": "s/z/agua-a1b2c3/nivel", "payload": {"v": 250, "pct": 62.5, "valido": True}},
             {"t": 5, "topic": "evento", "payload": {"tipo": "falla_adc", "ads": "0x4a"}},
             {"t": 5, "topic": "nivel", "payload": {"valido": False}},
             {"t": 9, "topic": "nivel", "payload": {"valido": False, "ma": 21.3}},
             {"t": 20, "topic": "nivel", "payload": {"v": 125, "valido": True}},
             {"t": 21, "topic": "medidor", "payload": {"total_gal": 3.3}}]
        h = desde_mqtt(m, 500)
        por = lambda s: [(x["t"], x["valor"]) for x in h if x["senal"] == s]  # noqa: E731
        self.assertEqual(por("nivel_ma"), [(0, 12.0), (5, "invalido"), (9, 21.3), (20, 8.0)])
        self.assertEqual(por("adc_0x4a"), [(5, "falla"), (20, "ok")])
        self.assertEqual(por("nivel_cm"), [(0, 250.0), (20, 125.0)])
        self.assertEqual(por("medidor_gal"), [(21, 3.3)])
        # historial grabado antes de P-07: `total_l` (unidad anterior) se pasa a galones
        vieja = desde_mqtt([{"t": 1, "topic": "medidor", "payload": {"total_l": 37.8541}}], 500)
        self.assertAlmostEqual(vieja[0]["valor"], 10.0, places=4)

    def test_convertidor_que_va_y_viene_es_niv04(self):
        # A-40/P59: el aviso falla_adc sale una sola vez; cada caída se ve en visibilidad.lector, que vuelve a ok tras 15 s buenos
        for fuera, dentro in ((40, 15), (20, 20), (45, 30)):
            m = [{"t": 0, "topic": "visibilidad", "payload": {"lector": "ok"}},
                 {"t": 100, "topic": "evento", "payload": {"tipo": "falla_adc", "ads": "0x4a"}}]
            t = 100
            while t < 7200:
                m += [{"t": t, "topic": "visibilidad", "payload": {"lector": "falla"}},
                      {"t": t, "topic": "nivel", "payload": {"valido": False}},
                      {"t": t + fuera, "topic": "nivel", "payload": {"v": 250, "valido": True}}]
                if dentro > 15:
                    m.append({"t": t + fuera + 15, "topic": "visibilidad", "payload": {"lector": "ok"}})
                t += fuera + dentro
            h = desde_mqtt(m, 500)
            for ahora in (t, t - 2):          # con el convertidor dentro y en el último tramo
                self.assertEqual([d["codigo"] for d in diagnosticar(h, PROCS, ahora)], ["AGU-NIV-04"], (fuera, dentro, ahora))

    def test_con_visibilidad_un_nivel_valido_no_da_por_sano_el_convertidor(self):
        h = desde_mqtt([{"t": 0, "topic": "visibilidad", "payload": {"lector": "falla"}},
                        {"t": 5, "topic": "nivel", "payload": {"v": 250, "valido": True}}], 500)
        self.assertEqual([x["valor"] for x in h if x["senal"] == "adc_0x4a"], ["falla"])

    def test_falla_adc_de_otro_ads_no_cuenta(self):
        h = desde_mqtt([{"t": 0, "topic": "evento", "payload": {"tipo": "falla_adc", "ads": "0x49"}}], 500)
        self.assertEqual(h, [])


class GuiaPasoAPaso(unittest.TestCase):
    def test_niv01_cable_roto(self):
        g = Guia(POR_CODIGO["AGU-NIV-01"])
        self.assertEqual(g.paso["id"], 1)
        g.responder(si=True)
        g.responder(medicion=24.1)            # 22,8–25,2 V → sí
        g.responder(medicion=0.0)             # 0 V en el shunt → no → paso 4
        self.assertEqual(g.paso["id"], 4)
        g.responder(medicion=80.0)            # > 5 Ω → cable roto
        self.assertEqual(g.resultado["causa"], "cable_roto")
        inf = g.informe()
        self.assertEqual([x["paso"] for x in inf["pasos"]], [1, 2, 3, 4])
        self.assertTrue(inf["cierre"]["debes_ver"])

    def test_niv01_lazo_bien_salta_a_04(self):
        g = Guia(POR_CODIGO["AGU-NIV-01"])
        g.responder(si=True); g.responder(medicion=24.0); g.responder(medicion=1.8)
        self.assertEqual(g.resultado, {"procedimiento": "AGU-NIV-04"})

    def test_solo_tecnico_pide_breaker(self):
        p = copy.deepcopy(POR_CODIGO["AGU-NIV-01"])
        p["pasos"][0].update({"riesgo": "solo_tecnico", "confirmar_breaker": True})
        g = Guia(p)
        with self.assertRaises(PermissionError):
            g.responder(si=True)
        g.responder(si=True, breaker_apagado=True)
        self.assertEqual(g.paso["id"], 2)


def grabar(caso, tramos_ma, extra=(), rango=500, paso=5.0):
    """Grabación simulada como la que devuelve tests/bench/diagnostico_banco.py: el nodo publica
    `nivel` cada `paso` s; valido=false fuera de 3,8–20,5 mA, sin la mA (como hoy)."""
    msgs, t = [], 0.0
    for dur, ma in tramos_ma:
        fin = t + dur
        while t < fin:
            if ma is not None and 3.8 <= ma <= 20.5:
                p = {"v": round((ma - 4) / 16 * rango, 1), "valido": True}
            else:
                p = {"valido": False}
            msgs.append({"t": t, "topic": "nivel", "payload": p})
            t += paso
    return {"caso": caso, "mensajes": sorted(msgs + list(extra), key=lambda m: m["t"])}


class Banco(unittest.TestCase):
    """Lo que hará la laptop con las grabaciones reales, probado con grabaciones simuladas."""

    def v(self, g):
        return verificar_banco.verificar(g, PROCS, 500)[0]

    def test_01_02(self):
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-01", [(60, 12.0), (120, 0.0)])), "PASA")
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-02", [(70, 12.0), (70, 0.0)] * 5)), "PASA")

    def test_02_con_el_periodo_real_del_nodo(self):
        """El nodo publica `nivel` cada 60 s: los tramos de 70 s se ven con cualquier desfase y
        los cortes de 15 s (la versión del 22-dic) pueden quedar casi todos sin grabar."""
        def muestreada(tramos, desfase):
            g = grabar("TB-DIAG-NIV-02", tramos, paso=1.0)
            g["mensajes"] = g["mensajes"][desfase::60]
            return self.v(g)

        for desfase in range(60):
            self.assertEqual(muestreada([(70, 12.0), (70, 0.0)] * 5, desfase), "PASA", desfase)
        self.assertEqual(muestreada([(60, 12.0), (15, 0.0)] * 5, 46), "FALLA")

    def test_03_bloqueada_sin_ma(self):
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-03", [(60, 12.0), (120, 21.0)])), "BLOQUEADO")

    def test_04(self):
        ev = [{"t": 61.0, "topic": "evento", "payload": {"tipo": "falla_adc", "ads": "0x4a"}}]
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-04", [(60, 12.0), (60, None)], ev)), "PASA")

    def test_05_a_escala(self):
        med = [{"t": float(t), "topic": "medidor", "payload": {"total_gal": 5.0 * max(0, t - 30) / 600}}
               for t in range(0, 631, 30)]
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-05", [(630, 12.0)], med)), "PASA")

    def test_06_a_escala(self):
        tr = [(60, 12.0 - 0.4 * i / 30) for i in range(31)]
        med = [{"t": 0.0, "topic": "medidor", "payload": {"total_gal": 26.0}}]
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-06", tr, med)), "PASA")

    def test_falla_si_no_hay_falla(self):
        self.assertEqual(self.v(grabar("TB-DIAG-NIV-01", [(180, 12.0)])), "FALLA")


if __name__ == "__main__":
    unittest.main(verbosity=1)
