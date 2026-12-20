#!/usr/bin/env python3
"""A-05 · pruebas de host de los avisos de lectura del hub (diagnostico/avisos_lectura.py, FR-VIG-08): los casos
(a)–(h) del contrato del FSD, el filtro de tramos sin consumo de `nivel_atascado` (decisión del 16-dic), la
ventana móvil de 14 días de `nivel_deriva`, un solo aviso por episodio y que el módulo solo devuelve avisos."""
import os
import sys
import unittest

RAIZ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(RAIZ, "diagnostico"))

import avisos_lectura as al  # noqa: E402
import motor  # noqa: E402
from esquema import cargar  # noqa: E402

H, DIA = 3600.0, 86400.0


def historial(horas, nivel, entrada_gal_h, cerrada=None, bomba=None, paso=600.0):
    """Muestras cada `paso` s hasta `horas`: nivel(t) en cm, el medidor acumula entrada_gal_h(t) gal/h; `cerrada(t)` y
    `bomba(t)` (None = esa señal no existe en el historial)."""
    h, t, total = [], 0.0, 0.0
    while t <= horas * H:
        h.append({"t": t, "senal": "nivel_cm", "valor": nivel(t)})
        h.append({"t": t, "senal": "medidor_gal", "valor": total})
        if cerrada:
            h.append({"t": t, "senal": "casa_cerrada", "valor": cerrada(t)})
        if bomba:
            h.append({"t": t, "senal": "bomba_permiso", "valor": bomba(t)})
        total += entrada_gal_h(t) * paso / H
        t += paso
    return h


def hc(horas, nivel, entrada_gal_h, **k):
    """Como `historial`, con la casa cerrada todo el tiempo (la deriva solo cuenta tramos sin consumo, A-08)."""
    k.setdefault("cerrada", lambda t: True)
    return historial(horas, nivel, entrada_gal_h, **k)


def atascado(h, ahora=None):
    ahora = ahora if ahora is not None else max(m["t"] for m in h)
    return al.condicion(h, ahora)["nivel_atascado"]


class NivelAtascado(unittest.TestCase):
    QUIETO = staticmethod(lambda t: 150.0 + (0.3 if int(t / 600) % 2 else 0.0))

    def test_a_casa_cerrada_todo_el_dia_con_65_gal_avisa(self):
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: True)
        ev = atascado(h)
        self.assertIsNotNone(ev)
        self.assertGreaterEqual(ev["entrada_gal"], 50)
        self.assertLessEqual(ev["cambio_cm"], 2)

    def test_a_bomba_cortada_todo_el_dia_tambien_avisa(self):
        h = historial(25, self.QUIETO, lambda t: 65 / 24, bomba=lambda t: "cortada")
        self.assertIsNotNone(atascado(h))

    def test_casa_abierta_y_bomba_permitida_no_avisa_aunque_entren_65_gal(self):
        """El falso positivo que se quiso quitar: el flotador rellena a la par del gasto."""
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: False, bomba=lambda t: "permitida")
        self.assertIsNone(atascado(h))

    def test_sin_las_senales_de_casa_ni_bomba_no_avisa(self):
        self.assertIsNone(atascado(historial(25, self.QUIETO, lambda t: 65 / 24)))

    def test_solo_cuentan_los_tramos_sin_consumo(self):
        """Casa cerrada solo la mitad del día: los galones de la otra mitad no suman."""
        cerrada = lambda t: t < 12 * H
        h = historial(25, self.QUIETO, lambda t: 80 / 24, cerrada=cerrada, bomba=lambda t: "permitida")
        self.assertIsNone(atascado(h))                  # ~40 gal dentro de los tramos
        h = historial(25, self.QUIETO, lambda t: 130 / 24, cerrada=cerrada, bomba=lambda t: "permitida")
        ev = atascado(h)                                # ~65 gal dentro de los tramos
        self.assertIsNotNone(ev)
        self.assertLess(ev["horas_sin_consumo"], 24)

    def _con_periodo(self, h, t_evento_h, hasta_min):
        return h + [al.muestra_consumo_permitido(t_evento_h * H, hasta_min)]

    def test_a4_un_periodo_permitido_de_riego_que_cubre_el_dia_no_avisa(self):
        """Casa cerrada y 65 gal, pero todo dentro de un riego (con los 120 min de margen): la boya rellena."""
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: True)
        self.assertIsNotNone(atascado(h))
        self.assertIsNone(atascado(self._con_periodo(h, 0.5, 25 * 60)))

    def test_a5_solo_cuentan_las_horas_fuera_del_periodo(self):
        """Periodo permitido las primeras 12 h: los galones de esas horas no suman."""
        h = historial(25, self.QUIETO, lambda t: 80 / 24, cerrada=lambda t: True)
        self.assertIsNotNone(atascado(h))                                   # 80 gal en el día
        con = atascado(self._con_periodo(h, 0.0, 12 * 60))
        self.assertIsNone(con)                                              # ~40 gal fuera del periodo
        h = historial(25, self.QUIETO, lambda t: 130 / 24, cerrada=lambda t: True)
        ev = atascado(self._con_periodo(h, 0.0, 12 * 60))
        self.assertIsNotNone(ev)
        self.assertLess(ev["horas_sin_consumo"], 14)

    def test_a6_el_margen_de_120_min_ya_viene_en_hasta_min(self):
        """El periodo acabó hace 3 h (más allá de su margen): vuelve a contar; un periodo que acaba justo ahora no."""
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: True)
        self.assertIsNone(atascado(self._con_periodo(h, 0.0, 22 * 60)))       # fin a las 22 h: quedan 3 h (~8 gal)
        self.assertIsNotNone(atascado(self._con_periodo(h, 0.0, 60)))         # periodo de 1 h: casi todo el día cuenta
        self.assertIsNone(atascado(self._con_periodo(h, 0.0, 25 * 60)))       # fin a las 25 h
        self.assertEqual(al.muestra_consumo_permitido(100, 90)["valor"], 100 + 90 * 60)

    def test_a7_un_periodo_que_se_alarga_vale_el_mayor_fin(self):
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: True)
        h += [al.muestra_consumo_permitido(0.0, 25 * 60), al.muestra_consumo_permitido(1 * H, 10)]
        self.assertIsNone(atascado(h))

    def test_a8_un_periodo_futuro_o_con_valor_raro_no_cuenta(self):
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: True)
        h.append({"t": 0.0, "senal": "consumo_permitido_hasta", "valor": "mucho"})
        h.append({"t": 30 * H, "senal": "consumo_permitido_hasta", "valor": 40 * H})   # evento posterior a la ventana
        self.assertIsNotNone(atascado(h, 25 * H))

    def test_a9_valores_raros_del_periodo_no_anulan_ni_suprimen_el_aviso(self):
        nan, inf = float("nan"), float("inf")
        h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t: True)
        h.append({"t": 0.0, "senal": "consumo_permitido_hasta", "valor": nan})
        h.append({"t": 0.0, "senal": "consumo_permitido_hasta", "valor": inf})
        h.append({"t": 0.0, "senal": "consumo_permitido_hasta", "valor": True})
        self.assertIsNotNone(atascado(h))                                    # ni NaN ni inf ni bool valen
        h.append(al.muestra_consumo_permitido(0.0, 25 * 60))                 # un periodo real sigue valiendo
        self.assertIsNone(atascado(h))
        for malo in (None, nan, inf, "30", -5, 50000, True):
            self.assertIsNone(al.muestra_consumo_permitido(0.0, malo), malo)

    def test_b_40_gal_no_avisa(self):
        h = historial(25, self.QUIETO, lambda t: 40 / 24, cerrada=lambda t: True)
        self.assertIsNone(atascado(h))

    def test_el_nivel_que_se_mueve_en_un_tramo_sin_consumo_no_es_atascado(self):
        h = historial(25, lambda t: 150.0 + 6 * t / (24 * H), lambda t: 65 / 24, cerrada=lambda t: True)
        self.assertIsNone(atascado(h))

    def test_historial_corto_no_decide(self):
        h = historial(10, self.QUIETO, lambda t: 260 / 10, cerrada=lambda t: True)
        self.assertIsNone(atascado(h))

    def test_nivel_sin_lecturas_validas_con_el_medidor_contando_no_es_atascado(self):
        """Dato viejo: el nivel dejó de llegar (o es no válido) y el medidor sigue contando; no es un nivel quieto."""
        h = [m for m in historial(25, self.QUIETO, lambda t: 76 / 24, cerrada=lambda t: True)
             if not (m["senal"] == "nivel_cm" and m["t"] > 0)]
        self.assertIsNone(atascado(h, 25 * H))

    def test_casa_cerrada_como_texto_de_ha(self):
        for v, esperado in (("true", True), ("on", True), ("ON", True), ("false", False), ("off", False), ("quizas", False)):
            with self.subTest(v):
                h = historial(25, self.QUIETO, lambda t: 65 / 24, cerrada=lambda t, v=v: v)
                self.assertEqual(atascado(h) is not None, esperado)

    def test_la_guia_de_diagnostico_sigue_igual(self):
        """AGU-NIV-05 sin la marca del hub se evalúa como siempre (cuenta todo el día, con o sin casa cerrada)."""
        h = historial(25, self.QUIETO, lambda t: 65 / 24)
        procs = [p for p in cargar()[0] if p["codigo"] == "AGU-NIV-05"]
        self.assertEqual([d["codigo"] for d in motor.diagnosticar(h, procs)], ["AGU-NIV-05"])


def caida(dias_con_caida, cm_dia=0.8, llenado_dia=None, planas=()):
    """nivel(t) que baja cm_dia por día, salvo en los días de `planas` (rangos [a, b) donde queda quieto)."""
    def f(t):
        d = t / DIA
        bajado = 0.0
        for k in range(int(d) + 1):
            tramo = min(1.0, d - k)
            if not any(a <= k < b for a, b in planas) and k < dias_con_caida:
                bajado += cm_dia * tramo
        sube = 30.0 if llenado_dia is not None and d >= llenado_dia else 0.0
        return 250.0 - bajado + sube
    return f


def deriva(h, ahora=None):
    ahora = ahora if ahora is not None else max(m["t"] for m in h)
    return al.condicion(h, ahora)["nivel_deriva"]


class NivelDeriva(unittest.TestCase):
    SIN_ENTRADA = staticmethod(lambda t: 0.0)

    def test_c_15_dias_de_caida_avisa(self):
        ev = deriva(hc(15 * 24, caida(99), self.SIN_ENTRADA, paso=3600.0))
        self.assertIsNotNone(ev)
        self.assertTrue(all(x >= 0.5 for x in ev["cm_dia_por_semana"]))
        self.assertEqual(ev["dias"], 14.0)

    def test_d_10_dias_no_avisa(self):
        self.assertIsNone(deriva(hc(10 * 24, caida(99), self.SIN_ENTRADA, paso=3600.0)))

    def test_e_un_llenado_a_mitad_no_quita_la_deriva(self):
        self.assertIsNotNone(deriva(hc(15 * 24, caida(99, llenado_dia=7.5), self.SIN_ENTRADA, paso=3600.0)))

    def test_umbral_de_consumo_en_galones_0_13(self):
        """P-07: `consumo_max_gal` = 0,13 gal (0,13 gal de antes) por muestra de 1 h. Con 0,1 gal/h el medidor casi no se
        mueve y el tramo cuenta (avisa); con 0,2 gal/h pasa del umbral en cada par y ningún tramo cuenta (no avisa).
        Con el valor viejo (0,5 leído como galones) las dos entradas pasarían por quietas."""
        proc = next(p for p in cargar()[0] if p["codigo"] == "AGU-NIV-06")
        self.assertEqual(proc["deteccion"]["consumo_max_gal"], 0.13)
        self.assertNotIn("consumo_max_l", proc["deteccion"])
        self.assertIsNotNone(deriva(hc(15 * 24, caida(99), lambda t: 0.1, paso=3600.0)))
        self.assertIsNone(deriva(hc(15 * 24, caida(99), lambda t: 0.2, paso=3600.0)))

    def test_f_una_semana_sin_caida_no_avisa(self):
        h = hc(15 * 24, caida(99, planas=[(8, 15)]), self.SIN_ENTRADA, paso=3600.0)
        self.assertIsNone(deriva(h))

    def test_ventana_movil_olvida_lo_de_antes_de_14_dias(self):
        """Tres semanas planas y 14 días de caída: la ventana móvil solo mira los últimos 14."""
        h = hc(35 * 24, caida(99, planas=[(0, 21)]), self.SIN_ENTRADA, paso=3600.0)
        self.assertIsNotNone(deriva(h))
        # el motor sin ventana móvil contaría desde la primera muestra y no vería deriva (las semanas planas bajan la mínima)
        proc = next(p for p in cargar()[0] if p["codigo"] == "AGU-NIV-06")
        self.assertIsNone(motor._REGLAS["deriva"](h, proc["deteccion"], max(m["t"] for m in h)))

    def test_i_casa_abierta_y_bomba_permitida_no_avisa(self):
        """A-08: sin consumo del medidor pero con la casa gastando (flotador sin rellenar): no es fuga."""
        h = historial(15 * 24, caida(99), self.SIN_ENTRADA, cerrada=lambda t: False, bomba=lambda t: "permitida", paso=3600.0)
        self.assertIsNone(deriva(h))
        self.assertIsNone(deriva(historial(15 * 24, caida(99), self.SIN_ENTRADA, paso=3600.0)))   # sin las señales

    def test_bomba_cortada_con_la_casa_abierta_cuenta_como_sin_consumo(self):
        h = historial(15 * 24, caida(99), self.SIN_ENTRADA, cerrada=lambda t: False, bomba=lambda t: "cortada", paso=3600.0)
        self.assertIsNotNone(deriva(h))

    def test_j_una_semana_con_la_casa_abierta_rompe_la_deriva(self):
        """La caída de la semana 2 no se cuenta (casa abierta): esa semana sale con tasa 0 y no hay aviso."""
        h = hc(15 * 24, caida(99), self.SIN_ENTRADA, paso=3600.0,
               cerrada=lambda t: not (8 * DIA <= t))
        self.assertIsNone(deriva(h))

    def test_j2_un_periodo_permitido_que_cubre_una_semana_rompe_la_deriva(self):
        h = hc(15 * 24, caida(99), self.SIN_ENTRADA, paso=3600.0)
        self.assertIsNotNone(deriva(h))
        for d in (8, 10.5, 13):                       # periodos seguidos (cada uno alarga el anterior)
            h.append(al.muestra_consumo_permitido(d * DIA, 3600))
        self.assertIsNone(deriva(h))

    def test_k_el_minimo_de_24_h_sin_consumo_por_semana(self):
        """(k) La semana 2 con ~12 h sin consumo y caída real no prueba nada; con ~30 h sí."""
        def con_horas(horas):
            # casa cerrada toda la semana 1 y solo las últimas `horas` h de la semana 2
            return hc(15 * 24, caida(99), self.SIN_ENTRADA, paso=3600.0,
                      cerrada=lambda t: t < 8 * DIA or t >= 15 * DIA - horas * H)
        self.assertIsNone(deriva(con_horas(12)))
        self.assertIsNotNone(deriva(con_horas(30)))

    def test_evaluacion_de_14_dias_con_muestras_cada_minuto_es_rapida(self):
        """Las señales se arman una vez: con casa_cerrada y bomba cada minuto la evaluación no se vuelve cuadrática."""
        import time
        h = hc(15 * 24, caida(99), self.SIN_ENTRADA, bomba=lambda t: "cortada", paso=60.0)
        t0 = time.monotonic()
        self.assertIsNotNone(deriva(h))
        self.assertLess(time.monotonic() - t0, 20.0)

    def test_el_consumo_de_la_casa_se_salta_igual_que_siempre(self):
        """Cada hora de consumo no cuenta; la regla sigue siendo la del motor."""
        h = hc(15 * 24, caida(99), lambda t: 0.0 if int(t / H) % 24 else 13.0, paso=3600.0)
        self.assertIsNotNone(deriva(h))


class Episodios(unittest.TestCase):
    def correr(self, h, desde_h, hasta_h, paso_h=1):
        estado, avisos = {}, []
        for k in range(int(desde_h), int(hasta_h) + 1, paso_h):
            ahora = k * H
            av, estado = al.evaluar([m for m in h if m["t"] <= ahora], ahora, estado)
            avisos += av
        return avisos, estado

    def test_h_dos_episodios_de_deriva_dan_dos_avisos(self):
        """14 días de caída, 7 sin caída y otra vez 14 de caída; el hub evalúa cada hora."""
        h = hc(35 * 24, caida(99, planas=[(14, 21)]), lambda t: 0.0, paso=3600.0)
        avisos, estado = self.correr(h, 14 * 24, 35 * 24)
        self.assertEqual([a["aviso"] for a in avisos], ["nivel_deriva", "nivel_deriva"])
        self.assertLess(avisos[0]["t"], 15 * DIA)
        self.assertGreater(avisos[1]["t"], 28 * DIA)
        self.assertTrue(estado["nivel_deriva"]["activo"])

    def test_un_solo_aviso_por_episodio_aunque_se_evalue_cada_hora(self):
        h = hc(20 * 24, caida(99), lambda t: 0.0, paso=3600.0)
        avisos, _ = self.correr(h, 14 * 24, 20 * 24)
        self.assertEqual(len(avisos), 1)

    def test_g_atascado_vuelve_a_avisar_solo_en_un_episodio_nuevo(self):
        """Quieto con 65 gal, un día en que el nivel se mueve más de 2 cm, y otra vez quieto con 65 gal."""
        def nivel(t):
            d = t / DIA
            if 2 <= d < 3.1:
                return 150.0 + 10 * (d - 2)
            return 150.0 + (0.3 if int(t / 600) % 2 else 0.0) + (11 if d >= 3.1 else 0)
        h = historial(6 * 24, nivel, lambda t: 68 / 24, cerrada=lambda t: True)
        avisos, estado = self.correr(h, 24, 6 * 24)
        self.assertEqual([a["aviso"] for a in avisos], ["nivel_atascado", "nivel_atascado"])
        self.assertLess(avisos[0]["t"], 2.1 * DIA)
        self.assertGreater(avisos[1]["t"], 3.1 * DIA)   # después de que el nivel se movió

    def test_el_estado_solo_trae_datos_simples_y_no_se_modifica_el_que_llega(self):
        h = historial(25, TestQuieto.nivel, lambda t: 65 / 24, cerrada=lambda t: True)
        previo = {"nivel_atascado": {"activo": False, "libre_desde": None}}
        av, nuevo = al.evaluar(h, max(m["t"] for m in h), previo)
        self.assertEqual(previo["nivel_atascado"]["activo"], False)
        self.assertTrue(nuevo["nivel_atascado"]["activo"])
        self.assertEqual(set(av[0]), {"aviso", "t", "evidencia"})      # solo un aviso: ninguna orden a la válvula ni a la bomba

    def test_sin_historial_no_hay_avisos_ni_se_cae(self):
        self.assertEqual(al.evaluar([], 0.0)[0], [])
        self.assertEqual(al.evaluar([{"t": 0.0, "senal": "otra", "valor": 1}], 100.0)[0], [])


class TestQuieto:
    nivel = staticmethod(lambda t: 150.0 + (0.3 if int(t / 600) % 2 else 0.0))


if __name__ == "__main__":
    unittest.main(verbosity=1)
