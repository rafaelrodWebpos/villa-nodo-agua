"""A-45 · FR-VIG-11 y FR-VIG-12: los dos avisos del hub del cierre por consumo (diagnostico/avisos_consumo_hub.py),
con los casos de la tabla del FSD y sus negativos. Sin red ni hardware."""
import datetime
import json
import pathlib
import sys
import unittest
from unittest import mock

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


def niveles(cm, horas, cada=300, casa=True):
    """Nivel cm(h) desde T0, cada 5 min."""
    return [m(T0 - 60, "casa_cerrada", casa)] + [m(T0 + s, "nivel_cm", round(cm(s / 3600), 2))
                                                 for s in range(0, int(horas * 3600) + 1, cada)]


def recortado(historial, t, ventana):
    """Lo que tiene que conservar el que llama (contrato del módulo): la ventana, la última muestra de `casa_cerrada`
    anterior al recorte y los periodos que no terminaron antes de él."""
    corte = t - ventana
    casa = [x for x in historial if x["senal"] == "casa_cerrada" and x["t"] < corte][-1:]
    periodos = [x for x in historial if x["senal"] == "consumo_permitido_hasta" and x["t"] < corte <= x["valor"]]
    return casa + periodos + [x for x in historial if corte <= x["t"] <= t]


class NivelBajaSinCausa(unittest.TestCase):
    def _fuga(self, horas=80, cm_h=3):
        """Fuga pareja y, después del primer aviso, (historial, hora del aviso, estado guardado)."""
        h = niveles(lambda x: 400 - cm_h * x, horas)
        a, estado = recorrer(h, T0, T0 + 3 * 3600, cada=300)
        self.assertEqual(len(a), 1)
        return h, a[0]["t"], estado

    def test_reloj_adelantado_y_corregido_no_pierde_el_recordatorio(self):
        h, _, estado = self._fuga()
        for avisado in (T0 + 30 * 86400, float("nan")):            # aviso dado con el reloj 30 días adelante
            guardado = {**estado, "nivel_baja_sin_causa": {**estado["nivel_baja_sin_causa"], "avisado": avisado}}
            with self.subTest(avisado=avisado):
                a, _ = recorrer(h, T0 + 4 * 3600, T0 + 30 * 3600, guardado, cada=300)
                self.assertEqual([x["t"] for x in a], [T0 + 4 * 3600, T0 + 28 * 3600])

    def test_un_salto_pequeno_del_reloj_hacia_atras_no_repite_el_aviso(self):
        h, t1, estado = self._fuga()
        ahora = t1 + 3600
        guardado = {**estado, "nivel_baja_sin_causa": {**estado["nivel_baja_sin_causa"], "avisado": ahora + 120}}
        hist = [x for x in h if x["t"] <= ahora]
        self.assertIsNotNone(hub._baja(hist, ahora, hub.AJUSTES))          # sigue bajando: solo lo frena `avisado`
        self.assertEqual(hub.evaluar(hist, ahora, guardado)[0], [])

    def test_el_recordatorio_espera_si_el_nodo_acaba_de_hablar_y_no_se_da_por_dado(self):
        h, t1, _ = self._fuga()
        evento = t1 + 23 * 3600
        a, _ = recorrer(h + [m(evento, "evento", "consumo_anormal")], T0, t1 + 30 * 3600, cada=300)
        self.assertEqual(len(a), 2)
        self.assertEqual(a[1]["t"], evento + 7200 + 300)           # al salir el evento de la ventana, no 24 h después

    def test_recordatorio_ajustable(self):
        h = niveles(lambda x: 300 - 3 * x, 20)
        a, _ = recorrer(h, T0, T0 + 20 * 3600, cada=300, ajustes={"recordatorio_s": 6 * 3600})
        self.assertEqual([y["t"] - x["t"] for x, y in zip(a, a[1:])], [6 * 3600] * 3)

    def test_abrir_y_cerrar_la_casa_con_el_nodo_hablando_avisa_al_salir_el_evento(self):
        h, t1, _ = self._fuga()
        abre, cierra, evento = t1 + 3600, t1 + 7200, t1 + 7500
        h += [m(abre, "casa_cerrada", False), m(cierra, "casa_cerrada", True), m(evento, "evento", "consumo_anormal")]
        a, _ = recorrer(h, T0, t1 + 30 * 3600, cada=300)
        self.assertEqual(a[1]["t"], evento + 7200 + 300)           # unas 2 h; no a las 24 h del primero

    def test_el_episodio_cerrado_deja_el_estado_limpio(self):
        h = niveles(lambda x: 200 - 6 * min(x, 1), 30)
        _, estado = recorrer(h, T0, T0 + 30 * 3600, cada=300)
        ep = estado["nivel_baja_sin_causa"]
        self.assertEqual((ep["activo"], ep["libre_desde"]), (False, None))

    def test_una_lectura_absurda_entre_varias_del_mismo_minuto_no_avisa(self):
        h = [m(T0 - 60, "casa_cerrada", True)]                      # mediana 150; la media daría ~117
        for i in range(121):
            h += [m(T0 + i * 60 + s, "nivel_cm", 0.0 if s == 20 and i >= 60 else 150.0) for s in (0, 20, 40)]
        self.assertEqual(recorrer(h, T0 + 50, T0 + 7250)[0], [])    # a los :50, con el minuto ya completo

    def test_estado_guardado_danado_empieza_vacio_y_se_registra(self):
        h = [x for x in nivel(8) if x["t"] <= T0 + 7200]
        bueno = {"activo": True, "libre_desde": None, "avisado": T0 + 7000}
        danados = ["texto", [1], {"nivel_baja_sin_causa": "texto"}, {"nivel_baja_sin_causa": None},
                   {"consumo_nocturno": {}}, {"consumo_nocturno": {"noche": 5}}, {"consumo_nocturno": []}]
        danados += [{"nivel_baja_sin_causa": {**bueno, clave: valor}} for clave, valor in
                    (("avisado", "ayer"), ("avisado", float("nan")), ("avisado", 10 ** 400), ("libre_desde", "x"), ("activo", None),
                     ("activo", "no"))]
        danados += [{"nivel_baja_sin_causa": {k: v for k, v in bueno.items() if k != falta}}
                    for falta in ("activo", "libre_desde")]
        for estado in danados:
            with self.subTest(estado=estado), self.assertLogs(level="WARNING"):
                avisos, nuevo = hub.evaluar(h, T0 + 7200, estado)
                json.dumps(nuevo, allow_nan=False)
                # dañado lo de la fuga (o el archivo entero): la fuga se avisa igual
                if not isinstance(estado, dict) or "nivel_baja_sin_causa" in estado:
                    self.assertEqual([x["aviso"] for x in avisos], ["nivel_baja_sin_causa"])
            with self.assertNoLogs(level="WARNING"):                  # se registra una vez, no cada minuto
                hub.evaluar(h, T0 + 7260, nuevo)

    def test_estado_sano_vacio_o_sin_avisado_no_se_registra(self):
        h = [x for x in nivel(8) if x["t"] <= T0 + 7200]
        sin_avisado = {"nivel_baja_sin_causa": {"activo": True, "libre_desde": None}}
        for estado, avisos in ((None, 1), ({}, 1), (sin_avisado, 1)):
            with self.subTest(estado=estado), self.assertNoLogs(level="WARNING"):
                self.assertEqual(len(hub.evaluar(h, T0 + 7200, estado)[0]), avisos)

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

    def test_si_sigue_bajando_despues_de_que_hablo_el_nodo_el_hub_avisa_una_vez(self):
        h = niveles(lambda x: 200 - 3 * x, 48) + [m(T0 + 1800, "evento", "consumo_anormal")]
        a, _ = recorrer(h, T0, T0 + 48 * 3600, cada=300)
        self.assertEqual(len(a), 2)                              # el primero y el recordatorio
        self.assertGreater(a[0]["t"], T0 + 1800 + 7200)          # cuando el evento sale de la ventana de 2 h
        self.assertLess(a[0]["t"], T0 + 3 * 3600)

    def test_recordatorio_cada_24_h_mientras_siga_bajando(self):
        a = recorrer(niveles(lambda x: 300 - 3 * x, 60), T0, T0 + 60 * 3600, cada=300)[0]
        self.assertEqual([x["aviso"] for x in a], ["nivel_baja_sin_causa"] * 3)
        for antes, despues in zip(a, a[1:]):
            self.assertEqual(despues["t"] - antes["t"], 24 * 3600)

    def test_sin_recordatorio_cuando_deja_de_bajar(self):
        h = niveles(lambda x: 200 - 3 * min(x, 6), 60)
        self.assertEqual(len(recorrer(h, T0, T0 + 60 * 3600, cada=300)[0]), 1)

    def test_si_el_corte_funciono_el_hub_no_agrega_nada(self):
        for cm_h, corte_h in ((3, 0.5), (3, 1.5), (8, 0.5), (6, 0.75)):
            h = niveles(lambda x: 200 - cm_h * min(x, corte_h), 12, 60) + [m(T0 + corte_h * 3600, "evento", "consumo_anormal")]
            self.assertEqual(recorrer(h, T0, T0 + 12 * 3600, cada=300)[0], [], (cm_h, corte_h))

    def test_un_consumo_anormal_viejo_no_calla_al_hub(self):
        h = nivel(6) + [m(T0 - 3 * 3600, "evento", "consumo_anormal")]
        self.assertEqual(len(nivel_avisos(h)), 1)

    def test_umbral_5_cm_y_ventana_2_h(self):
        self.assertEqual(len(nivel_avisos(nivel(5.2))), 1)
        self.assertEqual(nivel_avisos(nivel(4.8)), [])
        # 3 cm/h: 6 cm en 2 h (en 1 h solo 3). 2 cm/h: 4 cm en 2 h (en 3 h, 6): límite conocido, FSD §13.1
        self.assertEqual(len(recorrer(niveles(lambda x: 200 - 3 * x, 4), T0, T0 + 4 * 3600, cada=300)[0]), 1)
        self.assertEqual(recorrer(niveles(lambda x: 200 - 2 * x, 12), T0, T0 + 12 * 3600, cada=300)[0], [])

    def test_el_episodio_termina_tras_24_h_sin_la_condicion(self):
        # dos bajadas de 6 cm en 1 h; la condición de la primera dura hasta unas 3 h después de empezar
        for segunda_h, avisos in ((20, 1), (32, 2)):
            h = niveles(lambda x: 200 - 6 * min(x, 1) - 6 * min(max(x - segunda_h, 0), 1), segunda_h + 4)
            a, _ = recorrer(h, T0, T0 + (segunda_h + 4) * 3600, cada=300)
            self.assertEqual(len(a), avisos, segunda_h)

    def test_otra_bajada_dentro_de_las_24_h_vuelve_a_contar_la_calma(self):
        # bajadas a las 0, 20 y 35 h: nunca hay 24 h seguidas de calma, así que es un solo episodio (el aviso y,
        # a las 35 h, el recordatorio; si fuera otro episodio, la de las 20 h también avisaría)
        h = niveles(lambda x: 200 - sum(6 * min(max(x - i, 0), 1) for i in (0, 20, 35)), 39)
        a = recorrer(h, T0, T0 + 39 * 3600, cada=300)[0]
        self.assertEqual(len(a), 2)
        self.assertGreater(a[1]["t"], T0 + 35 * 3600)

    def test_un_dato_no_numerico_no_cuenta_ni_rompe(self):
        for raro in (None, "invalido", float("nan"), True):
            h = nivel(6) + [m(T0 + i * 60 + 5, "nivel_cm", raro) for i in range(0, 121, 7)]
            self.assertEqual(len(nivel_avisos(h)), 1, raro)
            h = nivel(0) + [m(T0 + i * 60 + 5, "nivel_cm", raro) for i in range(0, 121)]
            self.assertEqual(nivel_avisos(h), [], raro)

    def test_casa_cerrada_4_dias_y_fuga_a_la_hora_60_con_el_historial_recortado(self):
        h = niveles(lambda x: 300 - 6 * max(x - 60, 0), 96)
        for ventana_h in (48, 5):
            avisos, estado = [], None
            for t in range(int(T0), int(T0 + 96 * 3600) + 1, 900):
                nuevos, estado = hub.evaluar(recortado(h, t, ventana_h * 3600), t, estado)
                avisos += nuevos
            self.assertEqual(len(avisos), 2, ventana_h)          # el aviso y, 24 h después, el recordatorio
            self.assertTrue(60 < (avisos[0]["t"] - T0) / 3600 < 62)
            self.assertEqual(avisos[1]["t"] - avisos[0]["t"], 24 * 3600)

    def test_historial_recortado_un_periodo_permitido_vigente_sigue_contando(self):
        h = niveles(lambda x: 300 - 6 * max(x - 6, 0), 12) + [m(T0, "consumo_permitido_hasta", T0 + 12 * 3600)]
        for t in range(int(T0), int(T0 + 12 * 3600), 900):
            self.assertEqual(hub.evaluar(recortado(h, t, 5 * 3600), t)[0], [])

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
    def test_recien_cerrada_la_casa_no_avisa_por_lo_que_entro_abierta(self):
        h = [x for x in pulsos([((0, 30), (1, 45))]) if x["t"] <= rd(1, 45)] + [m(rd(1, 46), "casa_cerrada", True)]
        self.assertEqual(hub.evaluar(h, rd(1, 50))[0], [])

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

    def test_un_consumo_anormal_de_antes_de_la_entrada_no_calla_al_hub(self):
        h = pulsos([((0, 30), (1, 45))]) + [m(rd(0) - 3600, "evento", "consumo_anormal")]
        self.assertEqual(len(de_noche(h)), 1)

    def test_un_hueco_de_17_min_ya_corta(self):
        self.assertEqual(de_noche(pulsos([((0, 30), (1, 0)), ((1, 17), (1, 45))])), [])

    def test_si_la_entrada_ya_termino_no_avisa(self):
        h = pulsos([((0, 30), (1, 45))])                      # el hub estaba apagado y vuelve a las 03:00
        self.assertEqual(hub.evaluar([x for x in h if x["t"] <= rd(3)], rd(3))[0], [])

    def test_un_dato_no_numerico_del_medidor_no_cuenta_ni_rompe(self):
        for raro in (None, "invalido", float("nan"), True):
            sueltos = [m(rd(0) + i * 60 + 5, "medidor_gal", raro) for i in range(0, 240, 7)]
            self.assertEqual(len(de_noche(pulsos([((0, 30), (1, 45))]) + sueltos)), 1, raro)
            self.assertEqual(de_noche(pulsos([]) + sueltos), [], raro)

    def _medidor(self, valor):
        """Medidor valor(minuto) cada 60 s, de 23:00 a 05:00, con la casa abierta."""
        return [m(rd(0) - 7200, "casa_cerrada", False)] + [m(rd(0) + i * 60, "medidor_gal", valor(i)) for i in range(-60, 301)]

    def test_un_contador_que_vuelve_atras_no_es_entrada(self):
        self.assertEqual(de_noche(self._medidor(lambda i: 900 - i)), [])

    def test_ceros_sueltos_del_contador_no_son_entrada(self):
        for ceros in (1, 3):                                 # uno solo, o tres seguidos, cada 10 min
            self.assertEqual(de_noche(self._medidor(lambda i: 0 if i % 10 < ceros else 500)), [], ceros)
        self.assertEqual(de_noche(self._medidor(lambda i: 0 if i % 2 else 500)), [])

    def test_ceros_sueltos_con_entrada_de_verdad_dan_el_volumen_real(self):
        a = de_noche(self._medidor(lambda i: 0 if i % 10 == 0 else 500 + max(i, 0)))
        self.assertEqual(len(a), 1)
        self.assertLessEqual(abs(a[0]["evidencia"]["gal"] - 60), 3)

    def test_un_cero_al_empezar_o_dos_bajadas_seguidas_no_inflan_el_volumen(self):
        for sueltos in ({-60: 0}, {40: 300, 41: 0}):         # el historial empieza en un cero; 540 → 300 → 0 → 542
            h = self._medidor(lambda i: sueltos.get(i, 500 + i + 60))
            gal = sum(g for _, g in hub._entradas(h))
            self.assertLessEqual(abs(gal - 360), 3, sueltos)

    def test_un_reinicio_real_a_cero_sigue_contando(self):
        def reinicio(i):
            return 500 + max(i, 0) if i < 30 else i - 30
        a = de_noche(self._medidor(reinicio))
        self.assertEqual(len(a), 1)
        self.assertEqual(datetime.datetime.fromtimestamp(a[0]["t"], hub.RD).strftime("%H:%M"), "01:02")
        self.assertLessEqual(abs(a[0]["evidencia"]["gal"] - 60), 3)
        # y con un cero suelto después del reinicio, tampoco se infla
        a = de_noche(self._medidor(lambda i: 0 if i > 40 and i % 10 == 0 else reinicio(i)))
        self.assertEqual(len(a), 1)
        self.assertLessEqual(abs(a[0]["evidencia"]["gal"] - 60), 3)

    def test_una_vez_por_noche_y_otra_la_noche_siguiente(self):
        h = pulsos([((0, 10), (1, 30)), ((2, 0), (3, 30))])
        a, estado = recorrer(h, rd(0), rd(6))
        self.assertEqual(len(a), 1)
        h2 = pulsos([((0, 30), (1, 45))], dia=11)
        self.assertEqual(len(recorrer(h2, rd(0, 0, 11), rd(6, 0, 11), estado)[0]), 1)

    def test_una_regla_danada_no_borra_el_estado_de_la_otra(self):
        h = [x for x in nivel(8) if x["t"] <= T0 + 7200]
        sano = {"nivel_baja_sin_causa": {"activo": True, "libre_desde": None, "avisado": T0 + 7000},
                "consumo_nocturno": {"noche": "2026-12-01"}}
        for mala, buena in (("consumo_nocturno", "nivel_baja_sin_causa"), ("nivel_baja_sin_causa", "consumo_nocturno")):
            with self.subTest(mala=mala), self.assertLogs(level="WARNING"):
                avisos, nuevo = hub.evaluar(h, T0 + 7200, {**sano, mala: "texto"})
                if buena == "nivel_baja_sin_causa":
                    self.assertEqual((avisos, nuevo[buena]["avisado"]), ([], T0 + 7000))     # no repite el aviso
                else:
                    self.assertEqual(nuevo[buena], sano[buena])


class CadaUnaAparte(unittest.TestCase):
    def test_solo_evalua_nada_mas_la_que_se_pide(self):
        previo = {"nivel_baja_sin_causa": {"activo": True, "libre_desde": None, "avisado": 1.0},
                  "consumo_nocturno": {"noche": "2026-12-01"}}
        for regla, otra, rota in (("nivel_baja_sin_causa", "consumo_nocturno", "_seguido"),
                                  ("consumo_nocturno", "nivel_baja_sin_causa", "_baja")):
            with self.subTest(regla=regla), mock.patch.object(hub, rota, side_effect=RuntimeError("x")):
                self.assertEqual(list(hub.evaluar([], T0, solo=regla)[1]), [regla])
                self.assertEqual(hub.evaluar([], T0, previo, solo=regla)[1][otra], previo[otra])   # la otra, intacta
                with self.assertRaises(RuntimeError):
                    hub.evaluar([], T0)


if __name__ == "__main__":
    unittest.main()
