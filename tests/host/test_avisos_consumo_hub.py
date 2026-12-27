"""A-45 · FR-VIG-11 y FR-VIG-12: los dos avisos del hub del cierre por consumo (diagnostico/avisos_consumo_hub.py),
con los casos de la tabla del FSD y sus negativos. Sin red ni hardware."""
import datetime
import json
import pathlib
import sys
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "diagnostico"))
import avisos_consumo_hub as hub  # noqa: E402


def rd(hora, minuto=0, dia=10):
    return datetime.datetime(2026, 12, dia, hora, minuto, tzinfo=hub.RD).timestamp()


def m(t, senal, valor):
    return {"t": t, "senal": senal, "valor": valor}


def recorrer(historial, ini, fin, estado=None, cada=60, ajustes=None):
    """Como el hub: se evalúa cada minuto con lo recibido hasta ese momento."""
    avisos, t = [], ini
    while t <= fin:
        nuevos, estado = hub.evaluar([x for x in historial if x["t"] <= t], t, estado, ajustes)
        json.dumps(estado)                       # el que llama lo guarda tal cual
        avisos += nuevos
        t += cada
    return avisos, estado


T0 = rd(10)


def nivel(baja=0.0, minutos=120, desde=30, dura=60, base=150.0, casa=True):
    """Nivel cada 60 s; baja `baja` cm de forma pareja entre `desde` y `desde+dura` min."""
    h = [m(T0 - 60, "casa_cerrada", casa)]
    for i in range(minutos + 1):
        parte = min(max(i - desde, 0) / dura, 1.0)
        h.append(m(T0 + i * 60, "nivel_cm", round(base - baja * parte, 2)))
    return h


def nivel_avisos(historial, minutos=120, **k):
    return recorrer(historial, T0, T0 + minutos * 60, **k)[0]


class NivelBajaSinCausa(unittest.TestCase):
    def test_baja_6_cm_avisa_una_sola_vez(self):
        a = nivel_avisos(nivel(6) + [m(T0 + i * 60, "nivel_cm", 144.0) for i in range(121, 241)], 240)
        self.assertEqual([x["aviso"] for x in a], ["nivel_baja_sin_causa"])
        self.assertGreaterEqual(a[0]["evidencia"]["baja_cm"], 5.0)

    def test_baja_4_cm_no_avisa(self):
        self.assertEqual(nivel_avisos(nivel(4)), [])

    def test_con_riego_no_avisa_ni_por_lo_que_bajo_durante_el_riego(self):
        h = nivel(6) + [m(T0, "consumo_permitido_hasta", T0 + 100 * 60)]
        self.assertEqual(nivel_avisos(h), [])

    def test_con_la_casa_abierta_o_sin_saberlo_no_avisa(self):
        self.assertEqual(nivel_avisos(nivel(8, casa=False)), [])
        self.assertEqual(nivel_avisos([x for x in nivel(8) if x["senal"] != "casa_cerrada"]), [])

    def test_lo_que_bajo_antes_de_cerrar_la_casa_no_cuenta(self):
        h = nivel(8, desde=10, dura=20, casa=False) + [m(T0 + 40 * 60, "casa_cerrada", True)]
        self.assertEqual(nivel_avisos(h), [])

    def test_nivel_invalido_un_tramo_no_avisa(self):
        # sin nivel válido entre los minutos 40 y 80 (no se publica nada); vuelve igual que antes
        h = [x for x in nivel(0) if not (x["senal"] == "nivel_cm" and 40 * 60 <= x["t"] - T0 <= 80 * 60)]
        self.assertEqual(nivel_avisos(h), [])
        # y sin ninguna medida nueva desde hace más de 5 min no se avisa con la vieja
        h = [x for x in nivel(6) if x["t"] - T0 <= 90 * 60]
        self.assertEqual(hub.evaluar(h, T0 + 100 * 60)[0], [])

    def test_un_dato_suelto_alto_o_bajo_no_avisa(self):
        for valor in (130.0, 170.0):
            h = nivel(0) + [m(T0 + 60 * 60 + s, "nivel_cm", valor) for s in (5, 15)]   # pico de 10 s
            self.assertEqual(nivel_avisos(h), [], valor)
            h = [x if x["t"] != T0 + 60 * 60 else m(x["t"], "nivel_cm", valor) for x in nivel(0)]
            self.assertEqual(nivel_avisos(h), [], valor)

    def test_si_el_nodo_ya_lo_dijo_el_hub_se_calla(self):
        h = nivel(8) + [m(T0 + 45 * 60, "evento", "consumo_anormal")]
        self.assertEqual(nivel_avisos(h), [])
        h = nivel(8) + [m(T0 + 45 * 60, "evento", "consumo_casa_cerrada")]      # otro aviso: este no lo tapa
        self.assertEqual(len(nivel_avisos(h)), 1)

    def test_episodio_nuevo_al_volver_a_cerrar_la_casa(self):
        h = nivel(6)
        a, estado = recorrer(h, T0, T0 + 7200)
        h += [m(T0 + 7300, "casa_cerrada", False), m(T0 + 7400, "casa_cerrada", True)]
        h += [m(T0 + 7400 + i * 60, "nivel_cm", 144.0 - min(i / 10, 6)) for i in range(121)]
        b, _ = recorrer(h, T0 + 7300, T0 + 7400 + 7200, estado)
        self.assertEqual((len(a), len(b)), (1, 1))


def pulsos(tramos, casa=False, dia=10):
    """Un galón por minuto en cada tramo ((h, min), (h, min)); el medidor se publica cada 60 s."""
    h, total = [m(rd(0, 0, dia) - 3600, "casa_cerrada", casa), m(rd(0, 0, dia) - 3600, "medidor_gal", 100.0)], 100.0
    minutos = set()
    for (h1, m1), (h2, m2) in tramos:
        minutos |= set(range(h1 * 60 + m1, h2 * 60 + m2 + 1))
    for i in range(-60, 24 * 60):
        if i in minutos:
            total += 1
        h.append(m(rd(0, 0, dia) + i * 60, "medidor_gal", total))
    return h


def de_noche(historial, dia=10):
    return recorrer(historial, rd(0, 0, dia), rd(23, 0, dia))[0]


class ConsumoNocturno(unittest.TestCase):
    def test_de_0030_a_0145_avisa_una_vez(self):
        a = de_noche(pulsos([((0, 30), (1, 45))]))
        self.assertEqual([x["aviso"] for x in a], ["consumo_nocturno"])
        self.assertEqual(a[0]["evidencia"]["noche"], "2026-12-10")
        self.assertEqual(datetime.datetime.fromtimestamp(a[0]["t"], hub.RD).strftime("%H:%M"), "01:31")

    def test_con_un_hueco_de_20_min_no_avisa(self):
        self.assertEqual(de_noche(pulsos([((0, 30), (1, 0)), ((1, 21), (1, 45))])), [])

    def test_un_hueco_de_10_min_no_lo_corta(self):
        self.assertEqual(len(de_noche(pulsos([((0, 30), (1, 0)), ((1, 10), (1, 45))]))), 1)

    def test_de_dia_o_con_la_casa_cerrada_no_avisa(self):
        self.assertEqual(de_noche(pulsos([((10, 0), (12, 0))])), [])
        self.assertEqual(de_noche(pulsos([((0, 30), (1, 45))], casa=True)), [])

    def test_lo_que_entro_con_la_casa_cerrada_no_cuenta_al_abrirla(self):
        h = pulsos([((0, 30), (1, 45))], casa=True) + [m(rd(1, 10), "casa_cerrada", False)]
        self.assertEqual(de_noche(h), [])

    def test_lo_de_antes_de_medianoche_y_lo_de_despues_de_las_cinco_no_cuenta(self):
        h = pulsos([((4, 30), (5, 45))])
        self.assertEqual(de_noche(h), [])
        h = pulsos([((0, 0), (0, 40))])                      # y 30 min de antes de las 12
        h = [x if x["t"] >= rd(0) else {**x, "valor": 70.0 + (x["t"] - rd(23, 0, 9)) / 120} if x["senal"] == "medidor_gal" else x
             for x in h]
        self.assertEqual(de_noche(h), [])

    def test_limite_conocido_un_relleno_tardio_de_la_boya_tambien_avisa(self):
        # cena y baños tarde: la boya sigue llenando de 23:00 a 01:30 sin que haya una fuga (FSD §13.1, mes de ajuste)
        h = pulsos([((0, 0), (1, 30))])
        h = [x if x["t"] >= rd(0) or x["senal"] != "medidor_gal" else {**x, "valor": 40.0 + (x["t"] - rd(23, 0, 9)) / 60}
             for x in h]
        self.assertEqual(len(de_noche(h)), 1)
        self.assertEqual(de_noche(pulsos([((0, 0), (0, 50))])), [])       # si termina antes de la hora, no

    def test_un_riego_declarado_no_cuenta(self):
        h = pulsos([((0, 30), (1, 45))]) + [m(rd(0, 20), "consumo_permitido_hasta", rd(2, 0))]
        self.assertEqual(de_noche(h), [])

    def test_si_el_nodo_ya_lo_dijo_el_hub_se_calla(self):
        h = pulsos([((0, 30), (1, 45))]) + [m(rd(1, 0), "evento", "consumo_anormal")]
        self.assertEqual(de_noche(h), [])

    def test_una_vez_por_noche_y_otra_la_noche_siguiente(self):
        h = pulsos([((0, 10), (1, 30)), ((2, 0), (3, 30))])
        a, estado = recorrer(h, rd(0), rd(6))
        self.assertEqual(len(a), 1)
        h2 = pulsos([((0, 30), (1, 45))], dia=11)
        self.assertEqual(len(recorrer(h2, rd(0, 0, 11), rd(6, 0, 11), estado)[0]), 1)


if __name__ == "__main__":
    unittest.main()
