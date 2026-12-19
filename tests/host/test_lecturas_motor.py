#!/usr/bin/env python3
"""A-02 · diagnostico/lecturas_motor.yaml: toda lectura que usan los indicios de la hoja de fallas tiene su fuente
(tópico del FSD §13.1, cuenta del hub o «pendiente» con su nota), y los tópicos citados existen en el FSD."""
import copy, pathlib, re, sys, unittest
import yaml

R = pathlib.Path(__file__).resolve().parents[2]
HOJA = yaml.safe_load(open(R / "diagnostico/historico_fallas.yaml", encoding="utf-8"))["fallas"]
FSD = (R / "docs/Functionality/FSD-nodo-agua.md").read_text(encoding="utf-8")


def topicos_fsd():
    sec = FSD.split("### 13.1 Tópicos", 1)[1].split("### 13.2", 1)[0]
    out = set()
    for fila in sec.splitlines():
        if fila.startswith("| `"):
            out |= set(re.findall(r"`([a-z_/<>0-9]+)`", fila.split("|")[1]))
    return out


def revisar(lecturas, topicos, usadas):
    err = []
    for n in sorted(usadas - set(lecturas)): err.append(f"{n}: la usa un indicio y no tiene fuente")
    for n in sorted(set(lecturas) - usadas): err.append(f"{n}: ningún indicio la usa")
    for n, d in lecturas.items():
        e = d.get("estado")
        if e not in ("publicada", "derivada", "pendiente"): err.append(f"{n}: estado inválido {e}"); continue
        if e == "pendiente":
            if not str(d.get("nota", "")).strip(): err.append(f"{n}: pendiente sin nota de qué falta")
            continue
        if e == "derivada" and not str(d.get("como", "")).strip(): err.append(f"{n}: derivada sin su cuenta")
        if e == "publicada" and not d.get("campo"): err.append(f"{n}: publicada sin campo")
        if not d.get("de"): err.append(f"{n}: sin tópico de origen")
        for t in d.get("de", []):
            if t not in topicos: err.append(f"{n}: el tópico {t} no está en FSD §13.1")
    return err


class TestLecturas(unittest.TestCase):
    L = yaml.safe_load(open(R / "diagnostico/lecturas_motor.yaml", encoding="utf-8"))["lecturas"]
    USADAS = {i["lectura"] for f in HOJA for i in f["indicios"]}

    def test_el_fsd_trae_los_topicos_que_se_citan(self):
        t = topicos_fsd()
        self.assertGreaterEqual(len(t), 12)
        self.assertTrue({"nivel", "presion", "medidor", "flotador", "valvula/state", "fuga/<n>"} <= t)

    def test_la_tabla_real_esta_completa_y_coincide_con_el_fsd(self):
        self.assertEqual(revisar(self.L, topicos_fsd(), self.USADAS), [])

    def test_negativos(self):
        t = topicos_fsd()
        for cambio, esperado in (
            (lambda l: l.pop("nivel_ma"), "nivel_ma: la usa un indicio"),
            (lambda l: l.update({"sobrante": {"estado": "pendiente", "nota": "x"}}), "sobrante: ningún indicio"),
            (lambda l: l["nivel_ma"].pop("nota"), "pendiente sin nota"),
            (lambda l: l["presion_valida"].update({"de": ["presion_inventada"]}), "no está en FSD §13.1"),
            (lambda l: l["medidor_gal_24h"].pop("como"), "derivada sin su cuenta"),
            (lambda l: l["valvula_estado"].pop("campo"), "publicada sin campo"),
            (lambda l: l["flotador_estado"].update({"estado": "quizas"}), "estado inválido"),
        ):
            l = copy.deepcopy(self.L)
            cambio(l)
            self.assertTrue(any(esperado in e for e in revisar(l, t, self.USADAS)), esperado)

    def test_una_lectura_pendiente_no_cuenta_en_el_motor(self):
        sys.path.insert(0, str(R / "diagnostico"))
        import revisiones as rv
        pend = [n for n, d in self.L.items() if d["estado"] == "pendiente"]
        self.assertTrue(pend)
        r = rv.sugerir("falla_adc", {})
        self.assertTrue(all(s["puntos"] == 0 for s in r["sugerencias"]))


if __name__ == "__main__":
    unittest.main(verbosity=1)
